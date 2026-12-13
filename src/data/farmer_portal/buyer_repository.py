from __future__ import annotations

from collections.abc import Mapping, Sequence
from decimal import Decimal, InvalidOperation
import logging

from httpx import HTTPError
from postgrest.exceptions import APIError
from supabase import Client

from security.audit_logging import require_permission
from services.encryption_client import (
    EncryptionServiceUnavailable,
    encryption_service_configured,
    get_authorized_contact_number,
)
from .buyer import Buyer
from services.farmer_portal.distance import haversine_km, validate_coordinates


class FarmerBuyerRepositoryError(RuntimeError):
    pass


class InvalidHarvestQuantityError(FarmerBuyerRepositoryError):
    pass


class SupabaseFarmerBuyerRepository:
    def __init__(self, supabase: Client) -> None:
        self._supabase = supabase

    def _execute(self, table_name: str, query):
        try:
            response = query.execute()
        except (APIError, HTTPError) as error:
            raise FarmerBuyerRepositoryError(
                f"Unable to load {table_name} for Farmer Comparison Results."
            ) from error

        records = getattr(response, "data", None)
        if not isinstance(records, list) or any(
            not isinstance(record, Mapping) for record in records
        ):
            raise FarmerBuyerRepositoryError(
                f"{table_name} returned an invalid response."
            )
        return records

    def _authorized_contact_number(self, buyer_profile_id: str) -> str:
        if not encryption_service_configured():
            return ""
        try:
            return get_authorized_contact_number(
                self._supabase,
                buyer_profile_id,
            )
        except (EncryptionServiceUnavailable, ValueError):
            logging.getLogger(__name__).warning(
                "Could not retrieve authorized Buyer contact; continuing without contact."
            )
            return ""

    @staticmethod
    def _decimal(value: object, field_name: str) -> Decimal:
        try:
            number = Decimal(str(value))
        except (InvalidOperation, TypeError, ValueError) as error:
            raise FarmerBuyerRepositoryError(
                f"A buyer offer has an invalid {field_name}."
            ) from error
        if not number.is_finite():
            raise FarmerBuyerRepositoryError(
                f"A buyer offer has an invalid {field_name}."
            )
        return number

    @staticmethod
    def _harvest_quantity(value: object) -> Decimal:
        try:
            quantity = Decimal(str(value))
        except (InvalidOperation, TypeError, ValueError) as error:
            raise InvalidHarvestQuantityError(
                "Harvest quantity must be a finite positive number."
            ) from error
        if not quantity.is_finite() or quantity <= 0:
            raise InvalidHarvestQuantityError(
                "Harvest quantity must be a finite positive number."
            )
        return quantity

    def list_eligible_buyers(
        self,
        harvest_quantity_kg: object,
    ) -> tuple[Buyer, ...]:
        harvest_quantity = self._harvest_quantity(harvest_quantity_kg)
        require_permission(self._supabase, "marketplace.buyer:read")
        require_permission(self._supabase, "marketplace.offer:read")
        profiles = self._execute(
            "buyer profiles",
            self._supabase.table("buyer_profiles")
            .select(
                "id,business_name,business_type,address,"
                "verification_status,is_active,latitude,longitude,"
                "geocoding_status"
            )
            .eq("verification_status", "Verified")
            .eq("is_active", True),
        )
        eligible_profiles = {
            str(profile["id"]): profile
            for profile in profiles
            if profile.get("id") is not None
            and profile.get("verification_status") == "Verified"
            and profile.get("is_active") is True
        }
        if not eligible_profiles:
            return ()

        offers = self._execute(
            "buyer offers",
            self._supabase.table("buyer_offers")
            .select(
                "id,buyer_id,buying_price_per_kg,max_accepted_quantity_kg,"
                "payment_method,requirements,verification_status,is_current"
            )
            .eq("verification_status", "Verified")
            .eq("is_current", True)
            .in_("buyer_id", list(eligible_profiles)),
        )

        buyers = []
        for offer in offers:
            buyer_id = offer.get("buyer_id")
            profile = (
                eligible_profiles.get(str(buyer_id))
                if buyer_id is not None
                else None
            )
            if (
                profile is None
                or offer.get("verification_status") != "Verified"
                or offer.get("is_current") is not True
            ):
                continue

            offer_id = offer.get("id")
            if offer_id is None:
                raise FarmerBuyerRepositoryError(
                    "A verified current buyer offer is missing its ID."
                )
            price = self._decimal(
                offer.get("buying_price_per_kg"),
                "buying price",
            )
            if price <= 0:
                raise FarmerBuyerRepositoryError(
                    "A buyer offer has an invalid buying price."
                )
            quantity = self._decimal(
                offer.get("max_accepted_quantity_kg"),
                "maximum accepted quantity",
            )
            if quantity <= 0:
                raise FarmerBuyerRepositoryError(
                    "A buyer offer has an invalid maximum accepted quantity."
                )
            if quantity < harvest_quantity:
                continue
            quantity_label = format(quantity, ",f")
            if "." in quantity_label:
                quantity_label = quantity_label.rstrip("0").rstrip(".")
            geocoding_status = profile.get("geocoding_status")
            latitude = longitude = None
            try:
                latitude, longitude = validate_coordinates(
                    profile.get("latitude"),
                    profile.get("longitude"),
                )
            except ValueError:
                pass
            buyers.append(
                Buyer(
                    name=str(profile.get("business_name") or ""),
                    location=str(profile.get("address") or ""),
                    distance="",
                    payment=str(offer.get("payment_method") or ""),
                    price=f"₱{price:,.2f} / kg",
                    accepted_quantity=f"Up to {quantity_label} kg",
                    payment_description="",
                    description="",
                    status=str(offer["verification_status"]),
                    last_confirmed="",
                    phone_number=self._authorized_contact_number(str(profile["id"])),
                    verified=True,
                    buyer_profile_id=str(profile["id"]),
                    offer_id=str(offer_id),
                    business_type=str(profile.get("business_type") or ""),
                    requirements=str(offer.get("requirements") or ""),
                    buyer_verification_status=str(
                        profile["verification_status"]
                    ),
                    is_active=True,
                    offer_verification_status=str(
                        offer["verification_status"]
                    ),
                    is_current=True,
                    is_sample=False,
                    latitude=latitude,
                    longitude=longitude,
                    geocoding_status=(
                        geocoding_status
                        if isinstance(geocoding_status, str)
                        else None
                    ),
                    price_per_kg=price,
                )
            )

        return tuple(buyers)

    def load_comparison_result_buyers(
        self,
        result_rows: Sequence[Mapping[str, object]],
        *,
        origin_coordinates: Mapping[
            str, tuple[float | None, float | None]
        ] | None = None,
    ) -> dict[str, tuple[Buyer, ...]]:
        entries = []
        for row in result_rows:
            comparison_id = row.get("comparison_id")
            buyer_id = row.get("buyer_id")
            offer_id = row.get("offer_id")
            rank = row.get("rank")
            score = row.get("score")
            if not all(
                isinstance(value, str) and value
                for value in (comparison_id, buyer_id, offer_id)
            ):
                raise FarmerBuyerRepositoryError(
                    "A saved comparison result is missing its comparison, "
                    "buyer, or offer ID."
                )
            if rank is not None and (
                isinstance(rank, bool) or not isinstance(rank, int) or rank < 1
            ):
                raise FarmerBuyerRepositoryError(
                    "A saved comparison result has an invalid rank."
                )
            if score is not None:
                try:
                    score = float(score)
                except (TypeError, ValueError, OverflowError) as error:
                    raise FarmerBuyerRepositoryError(
                        "A saved comparison result has an invalid score."
                    ) from error
                if not Decimal(str(score)).is_finite():
                    raise FarmerBuyerRepositoryError(
                        "A saved comparison result has an invalid score."
                    )
            entries.append(
                {
                    "comparison_id": comparison_id,
                    "buyer_id": buyer_id,
                    "offer_id": offer_id,
                    "rank": rank,
                    "score": score,
                }
            )

        if not entries:
            return {}

        require_permission(self._supabase, "marketplace.buyer:read")
        require_permission(self._supabase, "marketplace.offer:read")
        buyer_ids = sorted({entry["buyer_id"] for entry in entries})
        offer_ids = sorted({entry["offer_id"] for entry in entries})
        profiles = self._execute(
            "buyer profiles",
            self._supabase.table("buyer_profiles")
            .select(
                "id,business_name,business_type,address,"
                "verification_status,is_active,latitude,longitude,"
                "geocoding_status"
            )
            .in_("id", buyer_ids),
        )
        offers = self._execute(
            "buyer offers",
            self._supabase.table("buyer_offers")
            .select(
                "id,buyer_id,buying_price_per_kg,max_accepted_quantity_kg,"
                "payment_method,requirements,verification_status,is_current"
            )
            .in_("id", offer_ids),
        )
        profiles_by_id = {
            str(profile["id"]): profile
            for profile in profiles
            if profile.get("id") is not None
        }
        offers_by_id = {
            str(offer["id"]): offer
            for offer in offers
            if offer.get("id") is not None
        }

        buyers_by_comparison: dict[str, list[Buyer]] = {}
        for entry in entries:
            comparison_id = entry["comparison_id"]
            buyer_id = entry["buyer_id"]
            offer_id = entry["offer_id"]
            profile = profiles_by_id.get(buyer_id)
            offer = offers_by_id.get(offer_id)
            if (
                profile is None
                or offer is None
                or str(offer.get("buyer_id")) != buyer_id
            ):
                logging.getLogger(__name__).warning(
                    "Could not resolve buyer or offer for saved comparison %s.",
                    comparison_id,
                )
                continue

            price = self._decimal(
                offer.get("buying_price_per_kg"),
                "buying price",
            )
            quantity = self._decimal(
                offer.get("max_accepted_quantity_kg"),
                "maximum accepted quantity",
            )
            if price <= 0 or quantity <= 0:
                raise FarmerBuyerRepositoryError(
                    "A saved buyer offer has invalid price or quantity."
                )
            quantity_label = format(quantity, ",f")
            if "." in quantity_label:
                quantity_label = quantity_label.rstrip("0").rstrip(".")

            geocoding_status = profile.get("geocoding_status")
            latitude = longitude = None
            try:
                latitude, longitude = validate_coordinates(
                    profile.get("latitude"),
                    profile.get("longitude"),
                )
            except ValueError:
                pass
            distance_km = None
            origin = (origin_coordinates or {}).get(comparison_id)
            if origin is not None and latitude is not None and longitude is not None:
                try:
                    distance_km = haversine_km(origin, (latitude, longitude))
                except ValueError:
                    pass

            buyer = Buyer(
                name=str(profile.get("business_name") or ""),
                location=str(profile.get("address") or ""),
                distance=(
                    f"{distance_km:.1f} km"
                    if distance_km is not None
                    else "Distance unavailable"
                ),
                payment=str(offer.get("payment_method") or ""),
                price=f"₱{price:,.2f} / kg",
                accepted_quantity=f"Up to {quantity_label} kg",
                payment_description="",
                description="",
                status=str(offer.get("verification_status") or ""),
                last_confirmed="",
                phone_number=self._authorized_contact_number(str(buyer_id)),
                verified=True,
                buyer_profile_id=buyer_id,
                offer_id=offer_id,
                business_type=str(profile.get("business_type") or ""),
                requirements=str(offer.get("requirements") or ""),
                buyer_verification_status=str(
                    profile.get("verification_status") or ""
                ),
                is_active=profile.get("is_active") is True,
                offer_verification_status=str(
                    offer.get("verification_status") or ""
                ),
                is_current=offer.get("is_current") is True,
                is_sample=False,
                latitude=latitude,
                longitude=longitude,
                geocoding_status=(
                    geocoding_status
                    if isinstance(geocoding_status, str)
                    else None
                ),
                distance_km=distance_km,
                price_per_kg=price,
                comparison_rank=entry["rank"],
                comparison_score=entry["score"],
            )
            buyers_by_comparison.setdefault(comparison_id, []).append(buyer)

        return {
            comparison_id: tuple(
                sorted(
                    buyers,
                    key=lambda buyer: (
                        buyer.comparison_rank is None,
                        buyer.comparison_rank or 0,
                    ),
                )
            )
            for comparison_id, buyers in buyers_by_comparison.items()
        }

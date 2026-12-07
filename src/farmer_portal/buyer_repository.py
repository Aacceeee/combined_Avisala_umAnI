from __future__ import annotations

from collections.abc import Mapping
from decimal import Decimal, InvalidOperation

from httpx import HTTPError
from postgrest.exceptions import APIError
from supabase import Client

from .buyer_details import Buyer
from .distance import validate_coordinates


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
        profiles = self._execute(
            "buyer profiles",
            self._supabase.table("buyer_profiles")
            .select(
                "id,business_name,business_type,address,contact_number,"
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
            if geocoding_status == "success":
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
                    phone_number=str(profile.get("contact_number") or ""),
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

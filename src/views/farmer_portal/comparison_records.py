from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, replace
from datetime import date
from datetime import datetime
from decimal import Decimal, InvalidOperation
import logging
from math import isfinite
from typing import Literal
from weakref import WeakKeyDictionary

from security.audit_logging import require_permission


@dataclass(frozen=True)
class ComparisonBuyerRecord:
    buyer_id: str
    offer_id: str | None
    name: str
    location: str
    distance_km: float | None
    price_per_kg: str | None
    price: str
    payment: str
    accepted_quantity: str
    payment_description: str
    description: str
    status: str
    last_confirmed: str
    phone_number: str
    business_type: str
    requirements: str
    rank: int | None
    score: float | None

    @property
    def distance_label(self) -> str:
        return (
            f"{self.distance_km:.1f} km"
            if self.distance_km is not None
            else "Distance unavailable"
        )


@dataclass(frozen=True)
class ComparisonRecord:
    id: str
    crop: str
    quantity_kg: int | Decimal
    location: str
    compared_on: date
    top_buyer: str
    top_buyer_id: str | None = None
    distance_km: float | None = None
    origin_latitude: float | None = None
    origin_longitude: float | None = None
    buyer_results: tuple[ComparisonBuyerRecord, ...] = ()

    @property
    def quantity_label(self) -> str:
        return f"{self.quantity_kg:,} kg"

    @property
    def date_label(self) -> str:
        return self.compared_on.strftime("%b %d, %Y").replace(" 0", " ")

    @property
    def distance_label(self) -> str:
        return (
            f"{self.distance_km:.1f} km"
            if self.distance_km is not None
            else "Distance unavailable"
        )


SAMPLE_COMPARISONS = (
    ComparisonRecord(
        id="comparison-2026-11-10",
        crop="Palay",
        quantity_kg=500,
        location="Pili, Camarines Sur",
        compared_on=date(2026, 11, 10),
        top_buyer="ABC Traders",
    ),
    ComparisonRecord(
        id="comparison-2026-11-13",
        crop="Palay",
        quantity_kg=900,
        location="Pili, Camarines Sur",
        compared_on=date(2026, 11, 13),
        top_buyer="ABC Traders",
    ),
    ComparisonRecord(
        id="comparison-2026-11-17",
        crop="Palay",
        quantity_kg=1200,
        location="Pili, Camarines Sur",
        compared_on=date(2026, 11, 17),
        top_buyer="ABC Traders",
    ),
    ComparisonRecord(
        id="comparison-2026-11-20",
        crop="Palay",
        quantity_kg=1500,
        location="Nabua, Camarines Sur",
        compared_on=date(2026, 11, 20),
        top_buyer="DEF Traders",
    ),
)

_LEGACY_SCHEMA_CLIENTS: WeakKeyDictionary[object, bool] = WeakKeyDictionary()


def newest_first(
    records: tuple[ComparisonRecord, ...] = (),
) -> tuple[ComparisonRecord, ...]:
    return tuple(
        sorted(records, key=lambda record: record.compared_on, reverse=True)
    )


def _authenticated_user_id(supabase) -> str:
    auth_response = supabase.auth.get_user()
    user = getattr(auth_response, "user", None)
    user_id = getattr(user, "id", None)
    if not isinstance(user_id, str) or not user_id:
        raise RuntimeError("No authenticated user is available.")
    return user_id


def _parse_date(value: object) -> date:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if isinstance(value, str):
        try:
            return datetime.fromisoformat(value.replace("Z", "+00:00")).date()
        except ValueError:
            try:
                return date.fromisoformat(value)
            except ValueError:
                pass
    raise ValueError("A saved comparison has an invalid creation date.")


def _optional_float(value: object, field: str) -> float | None:
    if isinstance(value, bool):
        raise ValueError(f"A saved comparison has an invalid {field}.")
    if value is None:
        return None
    try:
        numeric_value = float(value)
    except (TypeError, ValueError, OverflowError) as error:
        raise ValueError(f"A saved comparison has an invalid {field}.") from error
    if not isfinite(numeric_value):
        raise ValueError(f"A saved comparison has an invalid {field}.")
    return numeric_value


def _origin_coordinates(
    latitude_value: object,
    longitude_value: object,
) -> tuple[float | None, float | None]:
    latitude = _optional_float(latitude_value, "origin latitude")
    longitude = _optional_float(longitude_value, "origin longitude")
    if (latitude is None) != (longitude is None):
        raise ValueError("A saved comparison has incomplete origin coordinates.")
    if latitude is not None and not -90 <= latitude <= 90:
        raise ValueError("A saved comparison has an invalid origin latitude.")
    if longitude is not None and not -180 <= longitude <= 180:
        raise ValueError("A saved comparison has an invalid origin longitude.")
    return latitude, longitude


def _buyer_record_from_item(item: Mapping[str, object]) -> ComparisonBuyerRecord:
    buyer_id = item.get("buyer_id")
    name = item.get("name")
    location = item.get("location")
    if not isinstance(buyer_id, str) or not buyer_id.strip():
        raise ValueError("A saved buyer result is missing its ID.")
    if not isinstance(name, str) or not name.strip():
        raise ValueError("A saved buyer result is missing its name.")
    if not isinstance(location, str):
        raise ValueError("A saved buyer result has an invalid location.")

    def text(field: str) -> str:
        value = item.get(field, "")
        if not isinstance(value, str):
            raise ValueError(f"A saved buyer result has an invalid {field}.")
        return value

    offer_id = item.get("offer_id")
    if offer_id is not None and not isinstance(offer_id, str):
        raise ValueError("A saved buyer result has an invalid offer ID.")
    price_per_kg = item.get("price_per_kg")
    if price_per_kg is not None and not isinstance(price_per_kg, str):
        raise ValueError("A saved buyer result has an invalid price.")
    if price_per_kg is not None:
        try:
            numeric_price = Decimal(price_per_kg)
        except InvalidOperation as error:
            raise ValueError("A saved buyer result has an invalid price.") from error
        if not numeric_price.is_finite() or numeric_price <= 0:
            raise ValueError("A saved buyer result has an invalid price.")
    rank_value = item.get("rank")
    if rank_value is not None and (
        isinstance(rank_value, bool) or not isinstance(rank_value, int) or rank_value < 1
    ):
        raise ValueError("A saved buyer result has an invalid rank.")
    distance_km = _optional_float(item.get("distance_km"), "buyer distance")
    if distance_km is not None and distance_km < 0:
        raise ValueError("A saved buyer result has an invalid distance.")
    return ComparisonBuyerRecord(
        buyer_id=buyer_id,
        offer_id=offer_id,
        name=name,
        location=location,
        distance_km=distance_km,
        price_per_kg=price_per_kg,
        price=text("price"),
        payment=text("payment"),
        accepted_quantity=text("accepted_quantity"),
        payment_description=text("payment_description"),
        description=text("description"),
        status=text("status"),
        last_confirmed=text("last_confirmed"),
        phone_number=text("phone_number"),
        business_type=text("business_type"),
        requirements=text("requirements"),
        rank=rank_value,
        score=_optional_float(item.get("score"), "buyer score"),
    )


def _record_from_row(row: Mapping[str, object]) -> ComparisonRecord:
    record_id = row.get("id")
    crop = row.get("crop")
    quantity = row.get("quantity_kg")
    location = row.get("location")
    created_at = row.get("created_at")
    if not isinstance(record_id, (str, int)) or not str(record_id):
        raise ValueError("A saved comparison is missing its ID.")
    if not isinstance(crop, str) or not crop.strip():
        raise ValueError("A saved comparison is missing its crop.")
    if not isinstance(location, str):
        location = "Not provided"
    try:
        numeric_quantity = Decimal(str(quantity))
    except (InvalidOperation, TypeError, ValueError) as error:
        raise ValueError("A saved comparison has an invalid quantity.") from error
    if not numeric_quantity.is_finite() or numeric_quantity <= 0:
        raise ValueError("A saved comparison has an invalid quantity.")
    quantity_kg: int | Decimal = (
        int(numeric_quantity)
        if numeric_quantity == numeric_quantity.to_integral_value()
        else numeric_quantity
    )
    buyer_results_value = row.get("buyer_results")
    if buyer_results_value is None:
        buyer_results = ()
    elif isinstance(buyer_results_value, list) and all(
        isinstance(item, Mapping) for item in buyer_results_value
    ):
        buyer_results = tuple(
            _buyer_record_from_item(item) for item in buyer_results_value
        )
    else:
        raise ValueError("A saved comparison has invalid buyer results.")

    top_buyer_name = row.get("top_buyer_name")
    if not isinstance(top_buyer_name, str) or not top_buyer_name.strip():
        top_buyer_name = buyer_results[0].name if buyer_results else "Not available"
    top_buyer_id = row.get("top_buyer_id")
    if top_buyer_id is not None and not isinstance(top_buyer_id, str):
        raise ValueError("A saved comparison has an invalid top buyer ID.")
    distance_km = _optional_float(row.get("distance_km"), "distance")
    if distance_km is not None and distance_km < 0:
        raise ValueError("A saved comparison has an invalid distance.")
    if distance_km is None and buyer_results:
        distance_km = buyer_results[0].distance_km
    try:
        origin_latitude, origin_longitude = _origin_coordinates(
            row.get("origin_latitude"),
            row.get("origin_longitude"),
        )
    except ValueError as error:
        raise ValueError("A saved comparison has invalid origin coordinates.") from error

    return ComparisonRecord(
        id=str(record_id),
        crop=crop,
        quantity_kg=quantity_kg,
        location=location,
        compared_on=_parse_date(created_at),
        top_buyer=top_buyer_name,
        top_buyer_id=top_buyer_id,
        distance_km=distance_km,
        origin_latitude=origin_latitude,
        origin_longitude=origin_longitude,
        buyer_results=buyer_results,
    )


class ComparisonRecordsLoadError(RuntimeError):
    pass


class ComparisonRecordSaveError(RuntimeError):
    pass


def _buyer_record_from_buyer(buyer) -> ComparisonBuyerRecord:
    price_per_kg = buyer.price_per_kg
    return ComparisonBuyerRecord(
        buyer_id=buyer.buyer_profile_id,
        offer_id=buyer.offer_id,
        name=buyer.name,
        location=buyer.location,
        distance_km=buyer.distance_km,
        price_per_kg=(
            str(price_per_kg) if price_per_kg is not None else None
        ),
        price=buyer.price,
        payment=buyer.payment,
        accepted_quantity=buyer.accepted_quantity,
        payment_description=buyer.payment_description,
        description=buyer.description,
        status=buyer.status,
        last_confirmed=buyer.last_confirmed,
        phone_number=buyer.phone_number,
        business_type=buyer.business_type,
        requirements=buyer.requirements,
        rank=buyer.comparison_rank,
        score=buyer.comparison_score,
    )


def _load_related_buyer_results(
    supabase,
    records: tuple[ComparisonRecord, ...],
) -> tuple[ComparisonRecord, ...]:
    if not records:
        return records
    comparison_ids = [record.id for record in records]
    try:
        response = (
            supabase.table("comparison_results")
            .select("comparison_id,buyer_id,offer_id,rank,score")
            .in_("comparison_id", comparison_ids)
            .order("rank")
            .execute()
        )
    except Exception as error:
        logging.getLogger(__name__).warning(
            "Comparison trader links could not be loaded (%s).",
            type(error).__name__,
        )
        return records

    result_rows = getattr(response, "data", None)
    if not isinstance(result_rows, list) or any(
        not isinstance(row, Mapping) for row in result_rows
    ):
        logging.getLogger(__name__).warning(
            "Comparison trader links returned an invalid response."
        )
        return records
    if not result_rows:
        return records

    origins = {
        record.id: (record.origin_latitude, record.origin_longitude)
        for record in records
    }
    try:
        from data.farmer_portal import buyer_repository

        related_buyers = (
            buyer_repository.SupabaseFarmerBuyerRepository(
                supabase
            ).load_comparison_result_buyers(
                result_rows,
                origin_coordinates=origins,
            )
        )
    except Exception as error:
        logging.getLogger(__name__).warning(
            "Linked comparison trader details could not be loaded (%s).",
            type(error).__name__,
        )
        return records

    enriched_records = []
    for record in records:
        saved_by_id = {
            (buyer.buyer_id, buyer.offer_id): buyer
            for buyer in record.buyer_results
        }
        linked_buyers = related_buyers.get(record.id, ())
        merged_results = []
        linked_keys = set()
        for buyer in linked_buyers:
            key = (buyer.buyer_profile_id, buyer.offer_id)
            linked_keys.add(key)
            saved = saved_by_id.get(key)
            if saved is not None:
                merged_results.append(
                    replace(
                        saved,
                        distance_km=(
                            saved.distance_km
                            if saved.distance_km is not None
                            else buyer.distance_km
                        ),
                        rank=(
                            buyer.comparison_rank
                            if buyer.comparison_rank is not None
                            else saved.rank
                        ),
                        score=(
                            buyer.comparison_score
                            if buyer.comparison_score is not None
                            else saved.score
                        ),
                    )
                )
            else:
                merged_results.append(_buyer_record_from_buyer(buyer))
        merged_results.extend(
            buyer
            for key, buyer in saved_by_id.items()
            if key not in linked_keys
        )
        if not merged_results:
            enriched_records.append(record)
            continue

        top_buyer = next(
            (buyer for buyer in merged_results if buyer.rank == 1),
            None,
        )
        if top_buyer is None:
            enriched_records.append(
                replace(
                    record,
                    top_buyer=(
                        "Ranking incomplete"
                        if all(buyer.rank is None for buyer in merged_results)
                        else record.top_buyer
                    ),
                    top_buyer_id=None,
                    distance_km=(
                        None
                        if all(buyer.rank is None for buyer in merged_results)
                        else record.distance_km
                    ),
                    buyer_results=tuple(merged_results),
                )
            )
            continue
        enriched_records.append(
            replace(
                record,
                top_buyer=top_buyer.name,
                top_buyer_id=top_buyer.buyer_id,
                distance_km=(
                    top_buyer.distance_km
                    if top_buyer.distance_km is not None
                    else record.distance_km
                ),
                buyer_results=tuple(merged_results),
            )
        )
    return tuple(enriched_records)


def _client_uses_legacy_comparison_schema(supabase) -> bool:
    try:
        return _LEGACY_SCHEMA_CLIENTS.get(supabase, False)
    except TypeError:
        return False


def _mark_legacy_comparison_schema(supabase) -> None:
    try:
        _LEGACY_SCHEMA_CLIENTS[supabase] = True
    except TypeError:
        pass


def _load_comparison_headers(supabase, user_id: str):
    base_columns = "id,crop,quantity_kg,location,created_at"
    try:
        return (
            supabase.table("comparisons")
            .select(base_columns)
            .eq("farmer_id", user_id)
            .order("created_at", desc=True)
            .execute()
        )
    except Exception as error:
        raise ComparisonRecordsLoadError(
            "Unable to load saved comparisons for the authenticated farmer."
        ) from error


def _is_missing_extended_comparison_column(error: Exception) -> bool:
    return str(getattr(error, "code", "")) in {"42703", "PGRST204"}


def load_comparison_records(supabase) -> tuple[ComparisonRecord, ...]:
    if supabase is None:
        return ()

    user_id = _authenticated_user_id(supabase)
    require_permission(supabase, "farmer.comparison:read_own")
    extended_columns = (
        "id,crop,quantity_kg,location,created_at,top_buyer_id,"
        "top_buyer_name,distance_km,origin_latitude,origin_longitude,"
        "buyer_results"
    )
    if _client_uses_legacy_comparison_schema(supabase):
        response = _load_comparison_headers(supabase, user_id)
    else:
        try:
            response = (
                supabase.table("comparisons")
                .select(extended_columns)
                .eq("farmer_id", user_id)
                .order("created_at", desc=True)
                .execute()
            )
        except Exception as extended_error:
            if not _is_missing_extended_comparison_column(extended_error):
                raise ComparisonRecordsLoadError(
                    "Unable to load saved comparisons for the authenticated farmer."
                ) from extended_error
            _mark_legacy_comparison_schema(supabase)
            logging.getLogger(__name__).debug(
                "Comparison snapshot columns are not deployed; loading "
                "saved comparison headers (code=%s).",
                getattr(extended_error, "code", "unknown"),
            )
            response = _load_comparison_headers(supabase, user_id)

    rows = getattr(response, "data", None)
    if not isinstance(rows, list) or any(
        not isinstance(row, Mapping) for row in rows
    ):
        raise ComparisonRecordsLoadError(
            "The comparisons table returned an invalid response."
        )
    try:
        records = tuple(_record_from_row(row) for row in rows)
    except ValueError as error:
        raise ComparisonRecordsLoadError(
            "The comparisons table returned an invalid saved record."
        ) from error
    return _load_related_buyer_results(supabase, records)


def save_comparison_record(
    supabase,
    *,
    quantity_kg: object,
    location: str | None,
    origin_latitude: float | None,
    origin_longitude: float | None,
    buyer_results: tuple[ComparisonBuyerRecord, ...],
    comparison_status: Literal["ranked", "single_buyer", "incomplete"] = "ranked",
) -> ComparisonRecord:
    if supabase is None:
        raise ComparisonRecordSaveError(
            "An authenticated Supabase client is required to save a comparison."
        )
    user_id = _authenticated_user_id(supabase)
    require_permission(
        supabase,
        "farmer.comparison:create_own",
        resource_id=user_id,
    )
    try:
        quantity = Decimal(str(quantity_kg))
    except (InvalidOperation, TypeError, ValueError) as error:
        raise ComparisonRecordSaveError(
            "The comparison quantity is invalid."
        ) from error
    if not quantity.is_finite() or quantity <= 0:
        raise ComparisonRecordSaveError("The comparison quantity is invalid.")
    if not buyer_results:
        raise ComparisonRecordSaveError(
            "A saved comparison must include its buyer results."
        )
    if comparison_status not in {"ranked", "single_buyer", "incomplete"}:
        raise ComparisonRecordSaveError("The comparison status is invalid.")
    if any(
        not item.buyer_id.strip()
        or not item.offer_id
        or not item.name.strip()
        or (
            item.distance_km is not None
            and (not isfinite(item.distance_km) or item.distance_km < 0)
        )
        for item in buyer_results
    ):
        raise ComparisonRecordSaveError(
            "The comparison contains invalid buyer results."
        )
    try:
        origin_latitude, origin_longitude = _origin_coordinates(
            origin_latitude,
            origin_longitude,
        )
    except ValueError as error:
        raise ComparisonRecordSaveError(
            "The comparison origin coordinates are invalid."
        ) from error
    top_buyer = next(
        (item for item in buyer_results if item.rank == 1),
        None,
    )
    if comparison_status == "incomplete":
        top_buyer_id = None
        top_buyer_name = "Ranking incomplete"
        top_buyer_distance = None
    else:
        top_buyer = top_buyer or buyer_results[0]
        top_buyer_id = top_buyer.buyer_id
        top_buyer_name = top_buyer.name
        top_buyer_distance = top_buyer.distance_km

    payload = {
        "farmer_id": user_id,
        "crop": "Palay",
        "quantity_kg": str(quantity),
        "location": location.strip() if location and location.strip() else None,
        "origin_latitude": origin_latitude,
        "origin_longitude": origin_longitude,
        "distance_km": top_buyer_distance,
        "top_buyer_id": top_buyer_id,
        "top_buyer_name": top_buyer_name,
        "buyer_results": [
            {
                "buyer_id": item.buyer_id,
                "offer_id": item.offer_id,
                "name": item.name,
                "location": item.location,
                "distance_km": item.distance_km,
                "price_per_kg": item.price_per_kg,
                "price": item.price,
                "payment": item.payment,
                "accepted_quantity": item.accepted_quantity,
                "payment_description": item.payment_description,
                "description": item.description,
                "status": item.status,
                "last_confirmed": item.last_confirmed,
                "phone_number": "",
                "business_type": item.business_type,
                "requirements": item.requirements,
                "rank": item.rank,
                "score": item.score,
            }
            for item in buyer_results
        ],
    }
    base_payload = {
        "farmer_id": payload["farmer_id"],
        "crop": payload["crop"],
        "quantity_kg": payload["quantity_kg"],
        "location": payload["location"],
    }
    try:
        if _client_uses_legacy_comparison_schema(supabase):
            response = (
                supabase.table("comparisons")
                .insert(base_payload)
                .select("id,crop,quantity_kg,location,created_at")
                .single()
                .execute()
            )
        else:
            try:
                response = (
                    supabase.table("comparisons")
                    .insert(payload)
                    .select(
                        "id,crop,quantity_kg,location,created_at,top_buyer_id,"
                        "top_buyer_name,distance_km,origin_latitude,"
                        "origin_longitude,buyer_results"
                    )
                    .single()
                    .execute()
                )
            except Exception as extended_error:
                if not _is_missing_extended_comparison_column(extended_error):
                    raise
                _mark_legacy_comparison_schema(supabase)
                logging.getLogger(__name__).warning(
                    "Comparison snapshot columns are not deployed; saving "
                    "the comparison header and linked buyer results (code=%s).",
                    getattr(extended_error, "code", "unknown"),
                )
                response = (
                    supabase.table("comparisons")
                    .insert(base_payload)
                    .select("id,crop,quantity_kg,location,created_at")
                    .single()
                    .execute()
                )
    except Exception as error:
        raise ComparisonRecordSaveError(
            "Unable to save the comparison."
        ) from error

    row = getattr(response, "data", None)
    if not isinstance(row, Mapping):
        raise ComparisonRecordSaveError(
            "The database did not confirm the saved comparison."
        )
    try:
        saved_record = _record_from_row(row)
    except ValueError as error:
        raise ComparisonRecordSaveError(
            "The database returned an invalid saved comparison."
        ) from error

    related_rows = [
        {
            "comparison_id": saved_record.id,
            "buyer_id": item.buyer_id,
            "offer_id": item.offer_id,
            "rank": (
                1
                if comparison_status == "single_buyer"
                and item.rank is None
                and len(buyer_results) == 1
                else item.rank
            ),
            "score": item.score,
        }
        for item in buyer_results
    ]
    try:
        supabase.table("comparison_results").insert(related_rows).execute()
    except Exception as error:
        logging.getLogger(__name__).warning(
            "Comparison %s was saved with its trader snapshot, but linked "
            "comparison result rows could not be written (%s).",
            saved_record.id,
            type(error).__name__,
        )
    return saved_record


def update_comparison_record(
    supabase,
    comparison_id: str,
    *,
    quantity_kg: object,
    location: str | None,
) -> None:
    if supabase is None:
        raise ComparisonRecordSaveError(
            "An authenticated Supabase client is required to update a comparison."
        )
    if not isinstance(comparison_id, str) or not comparison_id.strip():
        raise ComparisonRecordSaveError("A comparison ID is required.")
    try:
        quantity = Decimal(str(quantity_kg))
    except (InvalidOperation, TypeError, ValueError) as error:
        raise ComparisonRecordSaveError(
            "The comparison quantity is invalid."
        ) from error
    if not quantity.is_finite() or quantity <= 0:
        raise ComparisonRecordSaveError("The comparison quantity is invalid.")
    normalized_location = location.strip() if isinstance(location, str) else ""
    if len(normalized_location) > 500:
        raise ComparisonRecordSaveError("The comparison location is too long.")

    _authenticated_user_id(supabase)
    require_permission(
        supabase,
        "farmer.comparison:update_own",
        resource_id=comparison_id,
    )
    try:
        result = supabase.rpc(
            "update_farmer_comparison",
            {
                "target_comparison_id": comparison_id,
                "new_quantity_kg": str(quantity),
                "new_location": normalized_location,
            },
        ).execute()
    except Exception as error:
        raise ComparisonRecordSaveError(
            "Unable to update the owned comparison."
        ) from error
    if getattr(result, "data", None) != comparison_id:
        raise ComparisonRecordSaveError(
            "The database did not confirm the comparison update."
        )


def delete_comparison_record(supabase, comparison_id: str) -> None:
    if supabase is None:
        raise ComparisonRecordSaveError(
            "An authenticated Supabase client is required to delete a comparison."
        )
    if not isinstance(comparison_id, str) or not comparison_id.strip():
        raise ComparisonRecordSaveError("A comparison ID is required.")

    _authenticated_user_id(supabase)
    require_permission(
        supabase,
        "farmer.comparison:delete_own",
        resource_id=comparison_id,
    )
    try:
        supabase.rpc(
            "delete_farmer_comparison",
            {"target_comparison_id": comparison_id},
        ).execute()
    except Exception as error:
        raise ComparisonRecordSaveError(
            "Unable to delete the owned comparison."
        ) from error

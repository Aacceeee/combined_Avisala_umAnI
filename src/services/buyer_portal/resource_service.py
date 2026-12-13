from __future__ import annotations

import logging
from typing import Any

from security.audit_logging import require_permission
from services.encryption_client import (
    EncryptionServiceUnavailable,
    encryption_service_configured,
    get_own_contact_number,
    update_own_contact_number,
)


_OWN_PROFILE_COLUMNS = (
    "id,user_id,business_name,business_type,address,"
    "verification_status,rejection_reason,is_active,geocoding_status"
)
_CURRENT_OFFER_COLUMNS = (
    "id,buying_price_per_kg,max_accepted_quantity_kg,payment_method,"
    "requirements,verification_status,updated_at,status_note"
)

_LOGGER = logging.getLogger(__name__)


def contact_number_storage_available() -> bool:
    return encryption_service_configured()


def load_own_profile(supabase: Any, user_id: str) -> Any:
    require_permission(supabase, "buyer.profile:read_own")
    response = (
        supabase.table("buyer_profiles")
        .select(_OWN_PROFILE_COLUMNS)
        .eq("user_id", user_id)
        .maybe_single()
        .execute()
    )
    profile = getattr(response, "data", None)
    if not isinstance(profile, dict):
        return profile

    if contact_number_storage_available():
        try:
            profile["contact_number"] = get_own_contact_number(supabase)
        except EncryptionServiceUnavailable:
            _LOGGER.warning(
                "Buyer contact lookup unavailable during profile load; continuing without contact."
            )
            profile["contact_number"] = ""
    else:
        profile["contact_number"] = ""
    return profile


def update_own_profile(
    supabase: Any,
    user_id: str,
    *,
    business_name: str,
    business_type: str,
    address: str,
    contact_number: str,
) -> None:
    require_permission(
        supabase,
        "buyer.profile:update_own",
        resource_id=user_id,
    )
    if contact_number_storage_available():
        update_own_contact_number(supabase, contact_number)
        update_values = {
            "business_name": business_name,
            "business_type": business_type,
            "address": address,
        }
    else:
        if contact_number.strip():
            raise EncryptionServiceUnavailable(
                "Secure contact storage is not configured; the contact number was not saved."
            )
        update_values = {
            "business_name": business_name,
            "business_type": business_type,
            "address": address,
        }

    response = (
        supabase.table("buyer_profiles")
        .update(update_values)
        .eq("user_id", user_id)
        .select("user_id")
        .maybe_single()
        .execute()
    )
    data = getattr(response, "data", None)
    if not isinstance(data, dict) or data.get("user_id") != user_id:
        raise RuntimeError("The buyer profile was not updated.")


def load_current_offer(supabase: Any, buyer_profile_id: str) -> Any:
    require_permission(supabase, "buyer.offer:read_own")
    response = (
        supabase.table("buyer_offers")
        .select(_CURRENT_OFFER_COLUMNS)
        .eq("buyer_id", buyer_profile_id)
        .eq("is_current", True)
        .is_("archived_at", "null")
        .maybe_single()
        .execute()
    )
    return getattr(response, "data", None)


def deactivate_own_profile(supabase: Any) -> str:
    require_permission(supabase, "buyer.profile:delete_own")
    response = supabase.rpc("deactivate_own_buyer_profile").execute()
    profile_id = getattr(response, "data", None)
    if not isinstance(profile_id, str) or not profile_id:
        raise RuntimeError("The buyer profile was not deactivated.")
    return profile_id


def archive_own_offer(supabase: Any, offer_id: str) -> str:
    if not isinstance(offer_id, str) or not offer_id.strip():
        raise ValueError("An offer ID is required.")
    require_permission(
        supabase,
        "buyer.offer:delete_own",
        resource_id=offer_id,
    )
    response = supabase.rpc(
        "archive_buyer_offer",
        {"target_offer_id": offer_id},
    ).execute()
    archived_id = getattr(response, "data", None)
    if not isinstance(archived_id, str) or archived_id != offer_id:
        raise RuntimeError("The buyer offer was not archived.")
    return archived_id

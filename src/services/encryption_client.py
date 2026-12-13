from __future__ import annotations

import os
from typing import Any, Mapping

from httpx import HTTPError
from supabase_functions.errors import FunctionsHttpError, FunctionsRelayError

from data.supabase_client import supabase_credentials_configured


EDGE_FUNCTION_NAME = "buyer-contact-protection"


class EncryptionServiceUnavailable(RuntimeError):
    pass


def encryption_service_configured() -> bool:
    enabled = os.getenv(
        "UMANI_CONTACT_PROTECTION_ENABLED",
        "",
    ).strip().casefold() in {"1", "true", "yes"}
    return enabled and supabase_credentials_configured()


def ensure_encryption_service_available() -> None:
    if not encryption_service_configured():
        raise EncryptionServiceUnavailable(
            "Supabase Edge Function contact protection is not configured."
        )


def _invoke(supabase: Any, payload: dict[str, object]) -> dict[str, object]:
    ensure_encryption_service_available()
    try:
        result = supabase.functions.invoke(
            EDGE_FUNCTION_NAME,
            {"body": payload, "responseType": "json"},
        )
    except (FunctionsHttpError, FunctionsRelayError, HTTPError) as error:
        raise EncryptionServiceUnavailable(
            "Supabase could not process the secure contact request."
        ) from error

    if not isinstance(result, Mapping):
        raise EncryptionServiceUnavailable(
            "Supabase returned an invalid secure contact response."
        )
    if result.get("status") != "success":
        message = result.get("message")
        if not isinstance(message, str) or not message.strip():
            message = "The secure contact request was rejected."
        raise EncryptionServiceUnavailable(message)
    return dict(result)


def get_own_contact_number(supabase: Any) -> str:
    result = _invoke(supabase, {"action": "get_own"})
    contact_number = result.get("contact_number")
    if not isinstance(contact_number, str):
        raise EncryptionServiceUnavailable(
            "Supabase did not return a contact number."
        )
    return contact_number


def update_own_contact_number(supabase: Any, contact_number: str) -> None:
    _invoke(
        supabase,
        {"action": "update_own", "contact_number": contact_number},
    )


def get_authorized_contact_number(
    supabase: Any,
    buyer_profile_id: str,
) -> str:
    if not isinstance(buyer_profile_id, str) or not buyer_profile_id.strip():
        raise ValueError("A buyer profile ID is required.")
    result = _invoke(
        supabase,
        {
            "action": "get_authorized",
            "buyer_profile_id": buyer_profile_id,
        },
    )
    contact_number = result.get("contact_number")
    if not isinstance(contact_number, str):
        raise EncryptionServiceUnavailable(
            "Supabase did not return a contact number."
        )
    return contact_number


def update_authorized_contact_number(
    supabase: Any,
    buyer_profile_id: str,
    contact_number: str,
) -> None:
    if not isinstance(buyer_profile_id, str) or not buyer_profile_id.strip():
        raise ValueError("A buyer profile ID is required.")
    _invoke(
        supabase,
        {
            "action": "update_authorized",
            "buyer_profile_id": buyer_profile_id,
            "contact_number": contact_number,
        },
    )


def submit_buyer_offer_with_contact(
    supabase: Any,
    *,
    price: float,
    max_quantity: int,
    payment_method: str,
    requirements: str,
    contact_number: str,
) -> str:
    result = _invoke(
        supabase,
        {
            "action": "submit_offer",
            "new_price": price,
            "new_max_quantity": max_quantity,
            "new_payment_method": payment_method,
            "new_requirements": requirements,
            "contact_number": contact_number,
        },
    )
    offer_id = result.get("offer_id")
    if not isinstance(offer_id, str) or not offer_id.strip():
        raise EncryptionServiceUnavailable(
            "Supabase did not confirm the offer submission."
        )
    return offer_id

from __future__ import annotations

import json
import os
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


class EncryptionServiceUnavailable(RuntimeError):
    pass


def ensure_encryption_service_available() -> None:
    base_url = os.getenv("UMANI_ENCRYPTION_SERVICE_URL", "").strip().rstrip("/")
    if not base_url:
        raise EncryptionServiceUnavailable(
            "The encryption service is not configured."
        )

    try:
        request = Request(f"{base_url}/health", method="GET")
        with urlopen(request, timeout=3) as response:
            if getattr(response, "status", 200) != 200:
                raise EncryptionServiceUnavailable(
                    "The encryption service health check failed."
                )
            result = json.loads(response.read().decode("utf-8"))
    except (HTTPError, URLError, TimeoutError, OSError, ValueError) as error:
        raise EncryptionServiceUnavailable(
            "The encryption service is unavailable."
        ) from error

    if not isinstance(result, dict) or result.get("status") != "ok":
        raise EncryptionServiceUnavailable(
            "The encryption service health check failed."
        )


def _bearer_token(supabase: Any) -> str:
    try:
        session_response = supabase.auth.get_session()
    except Exception as error:
        raise EncryptionServiceUnavailable(
            "The authenticated session is unavailable."
        ) from error
    session = (
        getattr(session_response, "session", None)
        if session_response is not None
        else None
    )
    access_token = getattr(session, "access_token", None)
    if not isinstance(access_token, str) or not access_token:
        raise EncryptionServiceUnavailable(
            "The authenticated session is unavailable."
        )
    return access_token


def _request(
    supabase: Any,
    method: str,
    path: str,
    *,
    body: dict[str, object] | None = None,
) -> dict[str, object]:
    base_url = os.getenv("UMANI_ENCRYPTION_SERVICE_URL", "").strip().rstrip("/")
    if not base_url:
        raise EncryptionServiceUnavailable(
            "The encryption service is not configured."
        )

    payload = json.dumps(body).encode("utf-8") if body is not None else None
    request = Request(
        f"{base_url}{path}",
        data=payload,
        method=method,
        headers={
            "Authorization": f"Bearer {_bearer_token(supabase)}",
            "Content-Type": "application/json",
        },
    )
    try:
        with urlopen(request, timeout=10) as response:
            raw = response.read()
    except HTTPError as error:
        try:
            message = json.loads(error.read().decode("utf-8")).get("error")
        except (json.JSONDecodeError, UnicodeDecodeError, AttributeError):
            message = "The encryption service rejected the request."
        raise EncryptionServiceUnavailable(str(message)) from error
    except (URLError, TimeoutError, OSError) as error:
        raise EncryptionServiceUnavailable(
            "The encryption service is unavailable."
        ) from error

    try:
        result = json.loads(raw.decode("utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError) as error:
        raise EncryptionServiceUnavailable(
            "The encryption service returned an invalid response."
        ) from error
    if not isinstance(result, dict):
        raise EncryptionServiceUnavailable(
            "The encryption service returned an invalid response."
        )
    return result


def get_own_contact_number(supabase: Any) -> str:
    result = _request(supabase, "GET", "/v1/buyer-profile/contact")
    contact_number = result.get("contact_number")
    if not isinstance(contact_number, str):
        raise EncryptionServiceUnavailable(
            "The encryption service did not return a contact number."
        )
    return contact_number


def update_own_contact_number(supabase: Any, contact_number: str) -> None:
    result = _request(
        supabase,
        "PUT",
        "/v1/buyer-profile/contact",
        body={"contact_number": contact_number},
    )
    if result.get("status") != "success":
        raise EncryptionServiceUnavailable(
            "The contact number could not be encrypted."
        )


def get_authorized_contact_number(
    supabase: Any,
    buyer_profile_id: str,
) -> str:
    if not isinstance(buyer_profile_id, str) or not buyer_profile_id.strip():
        raise ValueError("A buyer profile ID is required.")
    result = _request(
        supabase,
        "GET",
        f"/v1/buyer/{buyer_profile_id}/contact",
    )
    contact_number = result.get("contact_number")
    if not isinstance(contact_number, str):
        raise EncryptionServiceUnavailable(
            "The encryption service did not return a contact number."
        )
    return contact_number


def update_authorized_contact_number(
    supabase: Any,
    buyer_profile_id: str,
    contact_number: str,
) -> None:
    if not isinstance(buyer_profile_id, str) or not buyer_profile_id.strip():
        raise ValueError("A buyer profile ID is required.")
    result = _request(
        supabase,
        "PUT",
        f"/v1/buyer/{buyer_profile_id}/contact",
        body={"contact_number": contact_number},
    )
    if result.get("status") != "success":
        raise EncryptionServiceUnavailable(
            "The authorized contact number could not be encrypted."
        )

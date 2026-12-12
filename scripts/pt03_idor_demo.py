from __future__ import annotations

from getpass import getpass
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from supabase import create_client


EXPECTED_STAGING_REF = "nhydlftlqmqdwsvptjtb"
STAGING_ENV_FILE = Path(__file__).resolve().parents[1] / ".env.staging"


def _read_staging_settings() -> tuple[str, str]:
    if not STAGING_ENV_FILE.is_file():
        raise SystemExit("Missing .env.staging in the project folder.")

    settings: dict[str, str] = {}
    for raw_line in STAGING_ENV_FILE.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        name, value = line.split("=", 1)
        settings[name.strip()] = value.strip().strip("\"'")

    url = settings.get("SUPABASE_STAGING_URL", "").rstrip("/")
    key = settings.get("SUPABASE_STAGING_PUBLISHABLE_KEY", "")
    project_ref = urlparse(url).hostname.split(".")[0] if urlparse(url).hostname else ""
    if project_ref != EXPECTED_STAGING_REF:
        raise SystemExit(
            "Safety check failed: .env.staging does not point to the expected test project."
        )
    if not key:
        raise SystemExit("Missing SUPABASE_STAGING_PUBLISHABLE_KEY in .env.staging.")
    return url, key


def _sign_in(client: Any, label: str) -> str:
    email = input(f"{label} Buyer email: ").strip()
    password = getpass(f"{label} Buyer password (hidden): ")
    try:
        response = client.auth.sign_in_with_password(
            {"email": email, "password": password}
        )
    except Exception as error:
        message = getattr(error, "message", "")
        if not isinstance(message, str) or not message:
            message = type(error).__name__
        message = " ".join(message.split())[:120]
        raise SystemExit(
            f"{label} sign-in failed: {message}. Use the email and password for a "
            "confirmed Buyer account in staging."
        ) from None

    user = getattr(response, "user", None)
    user_id = getattr(user, "id", None)
    if not isinstance(user_id, str) or not user_id:
        raise SystemExit(f"{label} sign-in did not return a user session.")
    return user_id


def _has_own_buyer_profile(client: Any, user_id: str) -> bool:
    response = (
        client.table("buyer_profiles")
        .select("user_id")
        .eq("user_id", user_id)
        .execute()
    )
    data = getattr(response, "data", None)
    return isinstance(data, list) and bool(data)


def main() -> int:
    url, key = _read_staging_settings()
    buyer_a = create_client(url, key)
    buyer_b = create_client(url, key)

    print("This test uses the staging project and makes read-only profile requests.")
    buyer_a_id = _sign_in(buyer_a, "Buyer A")
    buyer_b_id = _sign_in(buyer_b, "Buyer B")
    if buyer_a_id == buyer_b_id:
        raise SystemExit("Use two different Buyer accounts.")
    if not _has_own_buyer_profile(buyer_a, buyer_a_id):
        raise SystemExit("Buyer A has no buyer profile; create one in the app first.")
    if not _has_own_buyer_profile(buyer_b, buyer_b_id):
        raise SystemExit("Buyer B has no buyer profile; create one in the app first.")

    try:
        response = (
            buyer_a.table("buyer_profiles")
            .select("user_id")
            .eq("user_id", buyer_b_id)
            .execute()
        )
    except Exception as error:
        code = str(getattr(error, "code", ""))
        if code in {"401", "403", "42501"}:
            print("PT03 PASS: Buyer A was denied access to Buyer B's profile.")
            return 0
        raise SystemExit(
            f"PT03 could not complete ({type(error).__name__}). No data was printed."
        ) from error

    data = getattr(response, "data", None)
    if not isinstance(data, list):
        raise SystemExit("PT03 returned an unexpected response; no data was printed.")
    if data:
        print(
            "PT03 FAIL: Buyer A received a row for Buyer B. No row contents were shown."
        )
        return 1

    print("PT03 PASS: Buyer A received 0 rows for Buyer B's profile.")
    print("Check the staging audit log separately if a DENY entry is required.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

"""Shared validation helpers for the umAnI portals."""

from __future__ import annotations

import re
import math
from typing import Any


# ------------------------------------------------------------------
# Empty validation
# ------------------------------------------------------------------

def required(
    value: Any, field_label: str = "This field"
) -> tuple[bool, str | None]:
    """Check whether a value is provided."""
    if value is None or (isinstance(value, str) and not value.strip()):
        return False, f"{field_label} is required."
    return True, None


def required_multi(
    fields: dict[str, Any],
    labels: dict[str, str] | None = None,
) -> tuple[bool, str | None]:
    """Check multiple required fields."""
    labels = labels or {}

    for key, value in fields.items():
        label = labels.get(key, key.replace("_", " ").title())
        ok, error = required(value, label)
        if not ok:
            return False, error

    return True, None


# ------------------------------------------------------------------
# Format validation
# ------------------------------------------------------------------

EMAIL_REGEX = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
PHONE_REGEX = re.compile(r"^\+?[0-9\s\-]{7,20}$")
USERNAME_REGEX = re.compile(r"^[A-Za-z0-9_]{3,30}$")
PHILIPPINE_MOBILE_REGEX = re.compile(
    r"^(?:09\d{9}|(?:\+639|639)\d{9})$"
)
BUSINESS_NAME_REGEX = re.compile(r"^[\w\s&.,'’()+\-/#]*$", re.UNICODE)
PERSON_NAME_REGEX = re.compile(r"^[^\d!@#$%^&*_=<>?;:{}[\]|\\/`~]+$", re.UNICODE)


def email(
    value: str, field_label: str = "Email address"
) -> tuple[bool, str | None]:
    """Validate email format."""
    ok, error = required(value, field_label)
    if not ok:
        return False, error

    if not EMAIL_REGEX.fullmatch(value.strip()):
        return False, f"Enter a valid {field_label.lower()}."

    return True, None


def phone(
    value: str, field_label: str = "Contact number"
) -> tuple[bool, str | None]:
    """Validate phone number format."""
    ok, error = required(value, field_label)
    if not ok:
        return False, error

    if not PHONE_REGEX.fullmatch(value.strip()):
        return False, f"Enter a valid {field_label.lower()}."

    return True, None


def username(
    value: str, field_label: str = "Username"
) -> tuple[bool, str | None]:
    """Validate username format."""
    ok, error = required(value, field_label)
    if not ok:
        return False, error

    if not USERNAME_REGEX.fullmatch(value.strip()):
        return False, (
            f"{field_label} must be 3-30 characters and contain only "
            "letters, numbers, and underscores."
        )

    return True, None


PASSWORD_MIN_LENGTH = 12
PASSWORD_MAX_UTF8_BYTES = 72
PASSWORD_SYMBOLS = frozenset("!@#$%^&*()_+-=[]{};':\"|<>?,./`~\\")


def password(
    value: str,
    field_label: str = "Password",
    min_length: int = PASSWORD_MIN_LENGTH,
) -> tuple[bool, str | None]:
    """Validate password length, Supabase character categories, and bcrypt size."""
    ok, error = required(value, field_label)
    if not ok:
        return False, error

    required_length = max(PASSWORD_MIN_LENGTH, min_length)
    if len(value) < required_length:
        return False, f"{field_label} must be at least {required_length} characters."

    try:
        encoded_length = len(value.encode("utf-8"))
    except UnicodeEncodeError:
        return False, f"{field_label} must contain valid UTF-8 characters."

    if encoded_length > PASSWORD_MAX_UTF8_BYTES:
        return False, (
            f"{field_label} must be at most {PASSWORD_MAX_UTF8_BYTES} UTF-8 bytes."
        )

    if not any("a" <= character <= "z" for character in value):
        return False, f"{field_label} must include a lowercase letter."
    if not any("A" <= character <= "Z" for character in value):
        return False, f"{field_label} must include an uppercase letter."
    if not any("0" <= character <= "9" for character in value):
        return False, f"{field_label} must include a number."
    if not any(character in PASSWORD_SYMBOLS for character in value):
        return False, f"{field_label} must include a supported symbol."

    return True, None


def confirm_password(
    password_value: str,
    confirm_value: str,
    field_label: str = "Confirm password",
) -> tuple[bool, str | None]:
    """Check whether the password confirmation matches."""
    ok, error = required(confirm_value, field_label)
    if not ok:
        return False, error

    if password_value != confirm_value:
        return False, "The passwords do not match."

    return True, None


def text_length(
    value: str,
    field_label: str = "This field",
    *,
    min_length: int = 0,
    max_length: int | None = None,
) -> tuple[bool, str | None]:
    """Validate trimmed text length."""
    if min_length == 0 and (value is None or (isinstance(value, str) and not value.strip())):
        if max_length is not None:
            return True, None
        return True, None
    ok, error = required(value, field_label)
    if not ok:
        return False, error
    length = len(value.strip())
    if length < min_length:
        return False, f"{field_label} must be at least {min_length} characters."
    if max_length is not None and length > max_length:
        return False, f"{field_label} must be at most {max_length} characters."
    return True, None


def business_name(
    value: str,
    field_label: str = "Business name",
) -> tuple[bool, str | None]:
    """Validate a plausible business-name format without claiming legitimacy."""
    ok, error = text_length(value, field_label, min_length=2, max_length=100)
    if not ok:
        return False, error
    text = value.strip()
    if not BUSINESS_NAME_REGEX.fullmatch(text):
        return False, f"Enter a valid {field_label.lower()}."
    if not any(character.isalnum() for character in text):
        return False, f"Enter a valid {field_label.lower()}."
    return True, None


def person_name(
    value: str,
    field_label: str = "Full name",
) -> tuple[bool, str | None]:
    """Validate a human name while allowing accented letters."""
    ok, error = text_length(value, field_label, min_length=2, max_length=80)
    if not ok:
        return False, error
    text = value.strip()
    if not PERSON_NAME_REGEX.fullmatch(text) or not any(character.isalpha() for character in text):
        return False, f"Enter a valid {field_label.lower()}."
    return True, None


def philippine_mobile(
    value: str,
    field_label: str = "Contact number",
) -> tuple[bool, str | None]:
    """Validate accepted Philippine mobile formats."""
    ok, error = required(value, field_label)
    if not ok:
        return False, error
    text = value.strip()
    if not PHILIPPINE_MOBILE_REGEX.fullmatch(text):
        return False, (
            f"Enter a valid {field_label.lower()} using 09XXXXXXXXX, "
            "+639XXXXXXXXX, or 639XXXXXXXXX."
        )
    return True, None


def normalize_philippine_mobile(value: str) -> str | None:
    """Normalize a valid Philippine mobile number to +639XXXXXXXXX."""
    ok, _error = philippine_mobile(value)
    if not ok:
        return None
    text = value.strip()
    if text.startswith("+"):
        return text
    if text.startswith("639"):
        return "+" + text
    return "+63" + text[1:]


def address(
    value: str,
    field_label: str = "Address / location",
) -> tuple[bool, str | None]:
    """Reject empty or obvious country-only entries while preserving geocoding."""
    ok, error = text_length(value, field_label, min_length=8, max_length=300)
    if not ok:
        return False, error
    if value.strip().casefold() in {"usa", "philippines", "philippine", "country"}:
        return False, f"Enter a specific {field_label.lower()}, not a country only."
    return True, None


def dropdown_value(
    value: str,
    allowed_values: tuple[str, ...] | list[str],
    field_label: str = "Selection",
) -> tuple[bool, str | None]:
    """Validate that a dropdown selection is one of its actual options."""
    ok, error = required(value, field_label)
    if not ok:
        return False, error
    if value not in allowed_values:
        return False, f"Select a valid {field_label.lower()}."
    return True, None


def finite_number(
    value: str | int | float,
    field_label: str = "Value",
    *,
    min_value: float | None = None,
    max_value: float | None = None,
    allow_negative: bool = False,
) -> tuple[bool, str | None]:
    """Validate a finite numeric value within optional boundaries."""
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError):
        return False, f"Enter a valid number for {field_label.lower()}."
    if not math.isfinite(number):
        return False, f"Enter a valid number for {field_label.lower()}."
    return numeric_range(
        number,
        field_label,
        min_value=min_value,
        max_value=max_value,
        allow_negative=allow_negative,
    )


# ------------------------------------------------------------------
# Range validation
# ------------------------------------------------------------------

def numeric_range(
    value: str | int | float,
    field_label: str = "Value",
    *,
    min_value: float | None = None,
    max_value: float | None = None,
    allow_negative: bool = False,
) -> tuple[bool, str | None]:
    """Validate that a number falls within an optional range."""
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError):
        return False, f"Enter a valid number for {field_label.lower()}."

    if not math.isfinite(number):
        return False, f"Enter a valid number for {field_label.lower()}."
    if not allow_negative and number < 0:
        return False, f"{field_label} cannot be negative."

    if min_value is not None and number < min_value:
        return False, f"Enter a valid {field_label.lower()}: it must be at least {min_value}."

    if max_value is not None and number > max_value:
        return False, f"{field_label} must be at most {max_value}."

    return True, None


def positive_number(
    value: str | int | float,
    field_label: str = "Value",
) -> tuple[bool, str | None]:
    """Validate that a number is greater than zero."""
    ok, error = numeric_range(
        value,
        field_label,
        min_value=0.0,
        allow_negative=False,
    )

    if not ok:
        return False, error

    if float(value) <= 0:
        return False, f"{field_label} must be greater than zero."

    return True, None


# ------------------------------------------------------------------
# Duplicate validation
# ------------------------------------------------------------------

def is_duplicate(
    value: str,
    existing: list[str],
    field_label: str = "This value",
    *,
    case_sensitive: bool = False,
) -> tuple[bool, str | None]:
    """Check whether a value already exists."""
    ok, error = required(value, field_label)
    if not ok:
        return False, error

    normalized = value if case_sensitive else value.strip().casefold()

    existing_normalized = (
        existing
        if case_sensitive
        else [item.strip().casefold() for item in existing]
    )

    if normalized in existing_normalized:
        return False, f"{field_label} is already in use."

    return True, None


# ------------------------------------------------------------------
# Combined registration validation
# ------------------------------------------------------------------

def validate_registration(
    values: dict[str, str],
    *,
    existing_usernames: list[str] | None = None,
    existing_emails: list[str] | None = None,
) -> str | None:
    """Validate registration fields and return the first error."""
    labels = {
        "full_name": "Full name",
        "email": "Email address",
        "username": "Username",
        "password": "Password",  # nosec B105
        "confirm_password": "Confirm password",  # nosec B105
        "business_name": "Business name",
        "business_type": "Business type",
        "address": "Address / location",
        "contact_number": "Contact number",
    }

    # Required fields, except optional contact number.
    for key, value in values.items():
        if key == "contact_number" and not value.strip():
            continue

        ok, error = required(value, labels.get(key, key.title()))
        if not ok:
            return error

    # Email format
    if "email" in values:
        ok, error = email(values["email"])
        if not ok:
            return error

    # Username format
    if "username" in values:
        ok, error = username(values["username"])
        if not ok:
            return error

    # Password strength
    if "password" in values:
        ok, error = password(values["password"])
        if not ok:
            return error

    # Password confirmation
    if "confirm_password" in values:
        ok, error = confirm_password(
            values.get("password", ""),
            values["confirm_password"],
        )
        if not ok:
            return error

    # Optional phone format
    if values.get("contact_number", "").strip():
        ok, error = phone(values["contact_number"])
        if not ok:
            return error

    # Duplicate username
    if existing_usernames is not None and "username" in values:
        ok, error = is_duplicate(
            values["username"],
            existing_usernames,
            "Username",
        )
        if not ok:
            return error

    # Duplicate email
    if existing_emails is not None and "email" in values:
        ok, error = is_duplicate(
            values["email"],
            existing_emails,
            "Email address",
        )
        if not ok:
            return error

    return None


# ------------------------------------------------------------------
# General string validation
# ------------------------------------------------------------------

def non_empty_string(
    value: str,
    field_label: str = "This field",
    min_length: int = 1,
) -> tuple[bool, str | None]:
    """Validate a non-empty string with a minimum length."""
    ok, error = required(value, field_label)
    if not ok:
        return False, error

    if len(value.strip()) < min_length:
        return False, (
            f"{field_label} must be at least {min_length} character(s)."
        )

    return True, None
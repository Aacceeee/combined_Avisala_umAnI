from __future__ import annotations

import logging

import flet as ft
import pytest

import services.error_handling
import services.validation


@pytest.mark.parametrize(
    ("value", "valid"),
    [
        ("", False),
        ("   ", False),
        ("09123456789", True),
        ("+639123456789", True),
        ("639123456789", True),
        ("0912345678", False),
        ("08123456789", False),
        ("0912345678A", False),
    ],
)
def test_philippine_mobile_validation(value: str, valid: bool) -> None:
    ok, _error = services.validation.philippine_mobile(value)
    assert ok is valid


def test_philippine_mobile_normalization() -> None:
    assert services.validation.normalize_philippine_mobile("09123456789") == "+639123456789"
    assert services.validation.normalize_philippine_mobile("+639123456789") == "+639123456789"
    assert services.validation.normalize_philippine_mobile("639123456789") == "+639123456789"


@pytest.mark.parametrize(
    ("value", "valid"),
    [
        ("Pili Rice Mill", True),
        ("M&S Trading Co.", True),
        ("Ñandó Farm", True),
        ("", False),
        ("   ", False),
        ("---", False),
        ("X" * 101, False),
    ],
)
def test_business_name_validation(value: str, valid: bool) -> None:
    ok, _error = services.validation.business_name(value)
    assert ok is valid


@pytest.mark.parametrize(
    ("value", "valid"),
    [
        ("María Santos", True),
        ("Juan Dela Cruz", True),
        ("Maria2", False),
        ("", False),
        ("X" * 81, False),
    ],
)
def test_full_name_validation(value: str, valid: bool) -> None:
    ok, _error = services.validation.person_name(value)
    assert ok is valid


def test_address_and_dropdown_validation() -> None:
    ok, _error = services.validation.address("Pili, Camarines Sur")
    assert ok
    ok, _error = services.validation.address("USA")
    assert not ok
    ok, _error = services.validation.dropdown_value(
        "Rice Mill",
        ("Palay Trader", "Rice Trader", "Rice Mill", "Cooperative", "Other"),
        "Business type",
    )
    assert ok
    ok, _error = services.validation.dropdown_value("Unknown", ["Rice Mill"], "Business type")
    assert not ok


def test_numeric_boundaries_and_finite_numbers() -> None:
    assert services.validation.finite_number("0.01", "Price", min_value=0.01, max_value=100000)[0]
    assert not services.validation.finite_number("-1", "Price", min_value=0)[0]
    assert not services.validation.finite_number("inf", "Price", min_value=0)[0]
    assert not services.validation.finite_number("100001", "Price", max_value=100000)[0]
    assert not services.validation.finite_number("abc", "Quantity")[0]


@pytest.mark.parametrize("value", ["nan", "inf", "-inf"])
def test_numeric_range_and_positive_number_reject_non_finite_values(
    value: str,
) -> None:
    assert not services.validation.numeric_range(value, "Quantity")[0]
    assert not services.validation.positive_number(value, "Quantity")[0]


def test_optional_requirements_allow_empty_text_but_bound_length() -> None:
    assert services.validation.text_length("", "Requirements", min_length=0, max_length=500)[0]
    assert not services.validation.text_length("x" * 501, "Requirements", min_length=0, max_length=500)[0]


def test_duplicate_email_is_case_insensitive() -> None:
    ok, _error = services.validation.is_duplicate(
        "Buyer@example.com",
        [" buyer@example.com "],
        "Email address",
    )
    assert not ok


@pytest.mark.parametrize(
    "value",
    [
        "Aa1!short",
        "PASSWORD1234!",
        "password1234!",
        "PasswordTest!",
        "Password1234",
    ],
)
def test_password_requires_length_and_all_configured_character_categories(
    value: str,
) -> None:
    ok, _error = services.validation.password(value)
    assert not ok


def test_password_minimum_cannot_be_weakened_by_a_call_site() -> None:
    ok, _error = services.validation.password("Aa1!short", min_length=1)

    assert not ok


def test_password_accepts_all_categories_at_bcrypt_utf8_byte_limit() -> None:
    value = "Aa1!" + "é" * 34

    assert len(value) > services.validation.PASSWORD_MIN_LENGTH
    assert len(value.encode("utf-8")) == services.validation.PASSWORD_MAX_UTF8_BYTES
    assert services.validation.password(value) == (True, None)


def test_password_rejects_more_than_bcrypt_utf8_byte_limit() -> None:
    value = "Aa1!" + "é" * 35

    assert len(value) < services.validation.PASSWORD_MAX_UTF8_BYTES
    assert len(value.encode("utf-8")) > services.validation.PASSWORD_MAX_UTF8_BYTES
    ok, error = services.validation.password(value)

    assert not ok
    assert error == "Password must be at most 72 UTF-8 bytes."


class FakePage:
    def __init__(self) -> None:
        self.dialogs = []

    def show_dialog(self, dialog) -> None:
        self.dialogs.append(dialog)

    def pop_dialog(self) -> None:
        if self.dialogs:
            self.dialogs.pop()


def test_database_error_uses_friendly_dialog_and_logs(caplog) -> None:
    page = FakePage()
    error = RuntimeError("raw database detail")

    with caplog.at_level(logging.ERROR):
        message = services.error_handling.handle_database_error(
            error,
            "updating buyer profile",
            page=page,
            user_message="The profile could not be saved.",
        )

    assert message == "The profile could not be saved."
    assert isinstance(page.dialogs[-1], ft.AlertDialog)
    assert page.dialogs[-1].content.value == "The profile could not be saved."
    assert "Database error" in caplog.text
    assert "updating buyer profile" in caplog.text
    assert "raw database detail" not in page.dialogs[-1].content.value


def test_network_error_uses_friendly_dialog_and_logs(caplog) -> None:
    page = FakePage()
    error = ConnectionError("network detail")

    with caplog.at_level(logging.ERROR):
        message = services.error_handling.handle_network_error(
            error,
            "submitting buyer offer",
            page=page,
        )

    assert "network error" in message.casefold()
    assert isinstance(page.dialogs[-1], ft.AlertDialog)
    assert "Network error" in caplog.text

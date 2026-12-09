from __future__ import annotations

from dataclasses import fields
from pathlib import Path
import re
from types import SimpleNamespace

import pytest

from authentication import (
    AuthenticationError,
    authenticate_user,
    logout_user,
    reauthenticate_current_user,
)
from farmer_portal import account_preview


class FakeAuth:
    def __init__(self, response=None, error=None, events=None) -> None:
        self.response = response
        self.error = error
        self.sign_in_payload = None
        self.sign_out_options = []
        self.get_user_response = response
        self.events = events if events is not None else []

    def sign_in_with_password(self, payload):
        self.sign_in_payload = payload
        if self.error is not None:
            raise self.error
        return self.response

    def get_user(self):
        return SimpleNamespace(user=self.get_user_response.user)

    def sign_out(self, options=None):
        self.sign_out_options.append(options)
        self.events.append(("sign_out", options))


class FakeAuthError(Exception):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


class FakeSupabase:
    def __init__(
        self,
        *,
        role="farmer",
        active=True,
        auth_error=None,
        locked=False,
        retry_after_seconds=0,
        lock_after_failure=False,
        clear_login_lockout=True,
    ) -> None:
        self.events = []
        self.auth = FakeAuth(
            response=SimpleNamespace(
                user=SimpleNamespace(id="user-1", email="user-1@example.com")
            ),
            error=auth_error,
            events=self.events,
        )
        self.role = role
        self.active = active
        self.rpc_calls = []
        self.revoke_error = None
        self.locked = locked
        self.retry_after_seconds = retry_after_seconds
        self.lock_after_failure = lock_after_failure
        self.clear_login_lockout_result = clear_login_lockout

    def rpc(self, name, parameters=None):
        self.rpc_calls.append((name, parameters))
        self.events.append(("rpc", name, parameters))
        if name == "revoke_current_auth_session" and self.revoke_error is not None:
            raise self.revoke_error
        if name == "revoke_current_auth_session":
            result = SimpleNamespace(data=True)
        elif name == "login_lock_status":
            result = SimpleNamespace(
                data=[
                    {
                        "is_locked": self.locked,
                        "retry_after_seconds": self.retry_after_seconds,
                    }
                ]
            )
        elif name == "clear_login_lockout":
            result = SimpleNamespace(data=self.clear_login_lockout_result)
        elif name == "record_login_failure_and_lock":
            if self.lock_after_failure:
                self.locked = True
                self.retry_after_seconds = 900
            result = SimpleNamespace(data=None)
        elif name == "current_user_access_status":
            result = SimpleNamespace(
                data=[{"role_key": self.role, "is_active": self.active}]
            )
        else:
            result = SimpleNamespace(data=None)
        return SimpleNamespace(execute=lambda: result)


@pytest.mark.parametrize(
    ("code", "message"),
    [
        ("invalid_credentials", "Invalid login credentials"),
        ("invalid_login_credentials", "No matching user"),
    ],
)
def test_unknown_user_and_wrong_password_share_the_same_message(code, message) -> None:
    supabase = FakeSupabase(auth_error=FakeAuthError(code, message))

    with pytest.raises(AuthenticationError) as raised:
        authenticate_user(supabase, "  person@example.com  ", "wrong-password")

    assert raised.value.user_message == "The email or password is incorrect."
    assert supabase.auth.sign_in_payload == {
        "email": "person@example.com",
        "password": "wrong-password",
    }
    assert supabase.rpc_calls == [
        ("login_lock_status", {"target_identifier": "person@example.com"}),
        (
            "record_login_failure_and_lock",
            {"target_identifier": "person@example.com"},
        ),
        ("login_lock_status", {"target_identifier": "person@example.com"}),
    ]
    assert "wrong-password" not in repr(supabase.rpc_calls)


def test_locked_account_is_rejected_before_password_auth() -> None:
    supabase = FakeSupabase(locked=True, retry_after_seconds=90)

    with pytest.raises(AuthenticationError) as raised:
        authenticate_user(supabase, "person@example.com", "valid-password")

    assert raised.value.user_message == (
        "Too many incorrect sign-in attempts. Please wait 2 minutes before trying again."
    )
    assert supabase.auth.sign_in_payload is None
    assert supabase.rpc_calls == [
        ("login_lock_status", {"target_identifier": "person@example.com"})
    ]


def test_fifth_failed_attempt_reports_the_new_account_lockout() -> None:
    supabase = FakeSupabase(
        auth_error=FakeAuthError("invalid_credentials", "Invalid login credentials"),
        lock_after_failure=True,
    )

    with pytest.raises(AuthenticationError) as raised:
        authenticate_user(supabase, "person@example.com", "wrong-password")

    assert raised.value.user_message == (
        "Too many incorrect sign-in attempts. Please wait 15 minutes before trying again."
    )


def test_unconfirmed_email_uses_the_generic_login_failure_message() -> None:
    supabase = FakeSupabase(
        auth_error=FakeAuthError("email_not_confirmed", "Email not confirmed")
    )

    with pytest.raises(AuthenticationError) as raised:
        authenticate_user(supabase, "person@example.com", "valid-password")

    assert raised.value.user_message == "The email or password is incorrect."


def test_successful_login_uses_supabase_role_status() -> None:
    supabase = FakeSupabase(role="auditor")

    account = authenticate_user(supabase, "audit@example.com", "valid-password")

    assert account.user_id == "user-1"
    assert account.role == "auditor"
    assert supabase.auth.sign_out_options == []
    assert supabase.rpc_calls == [
        ("login_lock_status", {"target_identifier": "audit@example.com"}),
        ("clear_login_lockout", None),
        ("record_login_success", {}),
        ("current_user_access_status", None),
    ]


def test_inactive_account_is_rejected_and_local_session_cleared() -> None:
    supabase = FakeSupabase(role="buyer", active=False)

    with pytest.raises(AuthenticationError) as raised:
        authenticate_user(supabase, "buyer@example.com", "valid-password")

    assert raised.value.user_message == "The email or password is incorrect."
    assert supabase.auth.sign_out_options == [{"scope": "local"}]


def test_logout_clears_the_current_device_session() -> None:
    supabase = FakeSupabase()

    logout_user(supabase)

    assert supabase.auth.sign_out_options == [{"scope": "local"}]
    assert supabase.events == [
        ("rpc", "revoke_current_auth_session", {}),
        ("sign_out", {"scope": "local"}),
    ]


def test_logout_clears_local_session_when_server_revocation_fails() -> None:
    supabase = FakeSupabase()
    supabase.revoke_error = RuntimeError("sensitive session detail")

    with pytest.raises(RuntimeError) as raised:
        logout_user(supabase)

    assert str(raised.value) == "The server session revocation could not be confirmed."
    assert "sensitive session detail" not in str(raised.value)
    assert supabase.auth.sign_out_options == [{"scope": "local"}]


def test_reauthentication_verifies_the_current_user_again() -> None:
    supabase = FakeSupabase()

    account = reauthenticate_current_user(supabase, "valid-password")

    assert account.user_id == "user-1"
    assert supabase.auth.sign_in_payload == {
        "email": "user-1@example.com",
        "password": "valid-password",
    }


def test_reauthentication_rejects_an_incorrect_password() -> None:
    supabase = FakeSupabase(
        auth_error=FakeAuthError("invalid_credentials", "Invalid login credentials")
    )

    with pytest.raises(AuthenticationError) as raised:
        reauthenticate_current_user(supabase, "wrong-password")

    assert raised.value.user_message == "The email or password is incorrect."


def test_reauthentication_rejects_a_different_account() -> None:
    supabase = FakeSupabase()
    supabase.auth.get_user_response = SimpleNamespace(
        user=SimpleNamespace(id="other-user", email="other@example.com")
    )

    with pytest.raises(AuthenticationError) as raised:
        reauthenticate_current_user(supabase, "valid-password")

    assert raised.value.user_message == "The email or password is incorrect."
    assert supabase.auth.sign_out_options == [{"scope": "local"}]


def test_preview_identities_do_not_store_credentials() -> None:
    account_field_names = {field.name for field in fields(account_preview.PreviewAccount)}

    assert not account_field_names.intersection(
        {"password", "password_hash", "credential", "token"}
    )
    assert not hasattr(account_preview, "hash_password")
    assert not hasattr(account_preview, "verify_password")


def test_local_supabase_auth_has_password_floor_token_expiry_and_throttling() -> None:
    config_path = (
        Path(__file__).resolve().parents[1] / "supabase" / "config.jsonc"
    )
    config_text = config_path.read_text(encoding="utf-8")

    def configured_integer(setting: str) -> int:
        match = re.search(rf'"{setting}"\s*:\s*(\d+)', config_text)
        assert match is not None, f"{setting} is not configured"
        return int(match.group(1))

    assert configured_integer("minimum_password_length") >= 12
    assert (
        '"password_requirements": "lower_upper_letters_digits_symbols"'
        in config_text
    )
    assert 0 < configured_integer("jwt_expiry") <= 3600
    assert configured_integer("sign_in_sign_ups") > 0

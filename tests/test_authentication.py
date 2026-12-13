from __future__ import annotations

from dataclasses import fields
from pathlib import Path
import re
from types import SimpleNamespace

import pytest

from security.authentication import (
    ACCOUNT_DEACTIVATED_MESSAGE,
    AccountDeactivatedError,
    AuthenticationError,
    INVALID_CREDENTIALS_MESSAGE,
    LOGIN_LOCKOUT_MESSAGE,
    authenticate_user,
    logout_user,
    reauthenticate_current_user,
)
from views.farmer_portal import account_preview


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


class FakeFunctions:
    def __init__(self, owner) -> None:
        self.owner = owner
        self.calls = []

    def invoke(self, name, options):
        self.calls.append((name, options))
        self.owner.events.append(("function", name, options))
        action = options["body"].get("action")
        if action == "check":
            return {"status": self.owner.check_login_lockout_result}
        if action == "failure":
            if self.owner.record_login_lockout_error is not None:
                raise self.owner.record_login_lockout_error
            return {"status": self.owner.record_login_lockout_result}
        if action == "clear":
            return {"status": self.owner.clear_login_lockout_result}
        return {"status": "failed"}


class FakeSupabase:
    def __init__(
        self,
        *,
        role="farmer",
        active=True,
        auth_error=None,
        check_login_lockout="ready",
        record_login_lockout_result="recorded",
        record_login_lockout_error=None,
        clear_login_lockout="cleared",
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
        self.check_login_lockout_result = check_login_lockout
        self.record_login_lockout_result = record_login_lockout_result
        self.record_login_lockout_error = record_login_lockout_error
        self.clear_login_lockout_result = clear_login_lockout
        self.functions = FakeFunctions(self)

    def rpc(self, name, parameters=None):
        self.rpc_calls.append((name, parameters))
        self.events.append(("rpc", name, parameters))
        if name == "revoke_current_auth_session" and self.revoke_error is not None:
            raise self.revoke_error
        if name == "revoke_current_auth_session":
            result = SimpleNamespace(data=True)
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

    assert raised.value.user_message == INVALID_CREDENTIALS_MESSAGE
    assert supabase.auth.sign_in_payload == {
        "email": "person@example.com",
        "password": "wrong-password",
    }
    assert supabase.rpc_calls == []
    assert supabase.functions.calls == [
        (
            "login-lockout",
            {
                "body": {"action": "check", "email": "person@example.com"},
                "responseType": "json",
            },
        ),
        (
            "login-lockout",
            {
                "body": {"action": "failure", "email": "person@example.com"},
                "responseType": "json",
            },
        ),
    ]
    assert "wrong-password" not in repr(supabase.functions.calls)


def test_locked_email_client_pair_shows_wait_message() -> None:
    supabase = FakeSupabase(check_login_lockout="locked")

    with pytest.raises(AuthenticationError) as raised:
        authenticate_user(supabase, "person@example.com", "valid-password")

    assert raised.value.user_message == LOGIN_LOCKOUT_MESSAGE
    assert "15 minutes" in raised.value.user_message
    assert supabase.auth.sign_in_payload is None
    assert supabase.auth.sign_out_options == []
    assert supabase.rpc_calls == []
    assert supabase.functions.calls == [
        (
            "login-lockout",
            {
                "body": {"action": "check", "email": "person@example.com"},
                "responseType": "json",
            },
        )
    ]


def test_failed_attempt_does_not_disclose_when_the_fifth_attempt_locks() -> None:
    supabase = FakeSupabase(
        auth_error=FakeAuthError("invalid_credentials", "Invalid login credentials")
    )

    with pytest.raises(AuthenticationError) as raised:
        authenticate_user(supabase, "person@example.com", "wrong-password")

    assert raised.value.user_message == INVALID_CREDENTIALS_MESSAGE
    assert supabase.functions.calls[0][1]["body"] == {
        "action": "check",
        "email": "person@example.com",
    }
    assert supabase.functions.calls[1][1]["body"] == {
        "action": "failure",
        "email": "person@example.com",
    }


def test_unconfirmed_email_uses_the_generic_login_failure_message() -> None:
    supabase = FakeSupabase(
        auth_error=FakeAuthError("email_not_confirmed", "Email not confirmed")
    )

    with pytest.raises(AuthenticationError) as raised:
        authenticate_user(supabase, "person@example.com", "valid-password")

    assert raised.value.user_message == INVALID_CREDENTIALS_MESSAGE
    assert supabase.functions.calls[1][1]["body"] == {
        "action": "failure",
        "email": "person@example.com",
    }


def test_failed_attempt_recording_error_is_reported_as_service_unavailable() -> None:
    supabase = FakeSupabase(
        auth_error=FakeAuthError("invalid_credentials", "Invalid login credentials"),
        record_login_lockout_error=RuntimeError("lockout function unavailable"),
    )

    with pytest.raises(AuthenticationError) as raised:
        authenticate_user(supabase, "person@example.com", "wrong-password")

    assert raised.value.user_message == "Unable to sign in right now. Please try again."


def test_successful_login_uses_supabase_role_status() -> None:
    supabase = FakeSupabase(role="auditor")

    account = authenticate_user(supabase, "audit@example.com", "valid-password")

    assert account.user_id == "user-1"
    assert account.role == "auditor"
    assert supabase.auth.sign_out_options == []
    assert supabase.rpc_calls == [
        ("record_login_success", {}),
        ("current_user_access_status", None),
    ]
    assert supabase.functions.calls == [
        (
            "login-lockout",
            {
                "body": {"action": "check", "email": "audit@example.com"},
                "responseType": "json",
            },
        ),
        (
            "login-lockout",
            {"body": {"action": "clear"}, "responseType": "json"},
        ),
    ]


def test_pending_auditor_login_is_rejected_with_approval_message() -> None:
    supabase = FakeSupabase(role="auditor_pending", active=False)

    with pytest.raises(AuthenticationError) as raised:
        authenticate_user(supabase, "audit@example.com", "valid-password")

    assert raised.value.user_message == (
        "Your Auditor access request is awaiting Admin approval."
    )
    assert supabase.auth.sign_out_options == [{"scope": "local"}]


@pytest.mark.parametrize("role", ["farmer", "buyer", "admin", "auditor"])
def test_inactive_account_is_rejected_and_local_session_cleared(role: str) -> None:
    supabase = FakeSupabase(role=role, active=False)

    with pytest.raises(AccountDeactivatedError) as raised:
        authenticate_user(supabase, "buyer@example.com", "valid-password")

    assert raised.value.user_message == ACCOUNT_DEACTIVATED_MESSAGE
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

    assert raised.value.user_message == INVALID_CREDENTIALS_MESSAGE


def test_reauthentication_rejects_a_different_account() -> None:
    supabase = FakeSupabase()
    supabase.auth.get_user_response = SimpleNamespace(
        user=SimpleNamespace(id="other-user", email="other@example.com")
    )

    with pytest.raises(AuthenticationError) as raised:
        reauthenticate_current_user(supabase, "valid-password")

    assert raised.value.user_message == INVALID_CREDENTIALS_MESSAGE
    assert supabase.auth.sign_out_options == [{"scope": "local"}]


def test_preview_identities_do_not_store_credentials() -> None:
    account_field_names = {
        field.name for field in fields(account_preview.PreviewAccount)
    }

    assert not account_field_names.intersection(
        {"password", "password_hash", "credential", "token"}
    )
    assert not hasattr(account_preview, "hash_password")
    assert not hasattr(account_preview, "verify_password")


def test_local_supabase_auth_has_password_floor_token_expiry_and_throttling() -> None:
    config_path = Path(__file__).resolve().parents[1] / "supabase" / "config.jsonc"
    config_text = config_path.read_text(encoding="utf-8")

    def configured_integer(setting: str) -> int:
        match = re.search(rf'"{setting}"\s*:\s*(\d+)', config_text)
        assert match is not None, f"{setting} is not configured"
        return int(match.group(1))

    assert configured_integer("minimum_password_length") >= 12
    assert (
        '"password_requirements": "lower_upper_letters_digits_symbols"' in config_text
    )
    assert 0 < configured_integer("jwt_expiry") <= 3600
    assert configured_integer("sign_in_sign_ups") > 0

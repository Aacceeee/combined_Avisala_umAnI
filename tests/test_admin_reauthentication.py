from __future__ import annotations

from types import SimpleNamespace

import flet as ft

from security.admin_portal.reauthentication import require_recent_authentication


class FakeAuthError(Exception):
    code = "invalid_credentials"
    message = "Invalid login credentials"


class FakeAuth:
    def __init__(self, *, error: Exception | None = None) -> None:
        self.error = error
        self.sign_in_payload = None
        self.current_user = SimpleNamespace(id="admin-1", email="admin@example.com")
        self.sign_out_calls = []

    def get_user(self):
        return SimpleNamespace(user=self.current_user)

    def sign_in_with_password(self, payload):
        self.sign_in_payload = payload
        if self.error is not None:
            raise self.error
        return SimpleNamespace(user=self.current_user)

    def sign_out(self, options=None):
        self.sign_out_calls.append(options)


class FakeQuery:
    def __init__(self, data=None) -> None:
        self.data = data

    def execute(self):
        return SimpleNamespace(data=self.data)


class FakeFunctions:
    def invoke(self, name, options):
        if name == "login-lockout":
            action = options["body"].get("action")
            return {
                "status": {
                    "check": "ready",
                    "clear": "cleared",
                    "failure": "recorded",
                }.get(action, "failed")
            }
        return {"status": "success"}


class FakeSupabase:
    def __init__(
        self,
        *,
        auth_error: Exception | None = None,
        role: str = "admin",
    ) -> None:
        self.auth = FakeAuth(error=auth_error)
        self.role = role
        self.rpc_calls = []
        self.functions = FakeFunctions()

    def rpc(self, name, parameters=None):
        self.rpc_calls.append((name, parameters))
        if name == "current_user_access_status":
            data = [{"role_key": self.role, "is_active": True}]
        else:
            data = None
        return FakeQuery(data)


class FakePage:
    def __init__(self) -> None:
        self.dialogs = []

    def show_dialog(self, dialog) -> None:
        self.dialogs.append(dialog)

    def pop_dialog(self) -> None:
        self.dialogs.pop()


def _dialog_password_field(dialog: ft.AlertDialog) -> ft.TextField:
    assert isinstance(dialog.content, ft.Column)
    return next(
        control
        for control in dialog.content.controls
        if isinstance(control, ft.TextField)
    )


def test_admin_sensitive_action_waits_for_successful_reauthentication() -> None:
    page = FakePage()
    supabase = FakeSupabase()
    verified = []
    failures = []

    require_recent_authentication(
        page,
        supabase,
        lambda: verified.append(True),
        failures.append,
    )

    assert verified == []
    dialog = page.dialogs[-1]
    password_field = _dialog_password_field(dialog)
    password_field.value = "valid-password"
    dialog.actions[1].on_click(None)

    assert verified == [True]
    assert failures == []
    assert password_field.value == ""
    assert supabase.auth.sign_in_payload == {
        "email": "admin@example.com",
        "password": "valid-password",
    }
    assert page.dialogs == []


def test_invitation_reauthentication_names_the_current_admin_identity() -> None:
    page = FakePage()

    require_recent_authentication(
        page,
        FakeSupabase(),
        lambda: None,
        lambda _message: None,
        purpose="this invitation",
    )

    dialog = page.dialogs[-1]
    assert dialog.title.value == "Confirm your Admin identity"
    assert dialog.content.controls[0].value == (
        "Enter your current Admin password to authorize this invitation."
    )
    assert _dialog_password_field(dialog).label == "Current Admin password"


def test_admin_sensitive_action_is_not_run_after_failed_reauthentication() -> None:
    page = FakePage()
    supabase = FakeSupabase(auth_error=FakeAuthError())
    verified = []
    failures = []

    require_recent_authentication(
        page,
        supabase,
        lambda: verified.append(True),
        failures.append,
    )
    dialog = page.dialogs[-1]
    password_field = _dialog_password_field(dialog)
    password_field.value = "wrong-password"
    dialog.actions[1].on_click(None)

    assert verified == []
    assert failures == ["Your identity could not be verified. Please try again."]
    assert password_field.value == ""
    assert "wrong-password" not in repr(supabase.rpc_calls)


def test_admin_sensitive_action_requires_password_input() -> None:
    page = FakePage()
    verified = []
    failures = []

    require_recent_authentication(
        page,
        FakeSupabase(),
        lambda: verified.append(True),
        failures.append,
    )
    dialog = page.dialogs[-1]
    _dialog_password_field(dialog).value = ""
    dialog.actions[1].on_click(None)

    assert verified == []
    assert failures == ["Enter your current password to continue."]
    assert len(page.dialogs) == 1


def test_non_admin_cannot_continue_after_reauthentication() -> None:
    page = FakePage()
    verified = []
    failures = []
    require_recent_authentication(
        page,
        FakeSupabase(role="farmer"),
        lambda: verified.append(True),
        failures.append,
    )
    dialog = page.dialogs[-1]
    _dialog_password_field(dialog).value = "valid-password"
    dialog.actions[1].on_click(None)

    assert verified == []
    assert failures == ["Please sign in again to continue."]

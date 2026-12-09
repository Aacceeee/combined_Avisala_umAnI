from __future__ import annotations

from types import SimpleNamespace

import flet as ft
import pytest

import authentication
import main
import password_recovery
import supabase_client


class FakePage:
    def __init__(self) -> None:
        self.width = 393
        self.height = 852
        self.controls: list[ft.Control] = []

    def add(self, *controls: ft.Control) -> None:
        self.controls.extend(controls)

    def clean(self) -> None:
        self.controls.clear()

    def update(self) -> None:
        pass


class InactiveBuyerQuery:
    def select(self, _columns: str) -> InactiveBuyerQuery:
        return self

    def eq(self, _column: str, _value: str) -> InactiveBuyerQuery:
        return self

    def maybe_single(self) -> InactiveBuyerQuery:
        return self

    def execute(self) -> SimpleNamespace:
        return SimpleNamespace(data={"is_active": False})


class FakeSupabase:
    def __init__(self) -> None:
        self.signed_out = False
        self.reset_requests = []
        self.reset_error = None
        self.client_flow_types = []
        self.auth = SimpleNamespace(
            sign_out=self.sign_out,
            reset_password_for_email=self.reset_password_for_email,
        )

    def sign_out(self, _options=None) -> None:
        self.signed_out = True

    def reset_password_for_email(self, email, options=None) -> None:
        self.reset_requests.append((email, options))
        if self.reset_error is not None:
            raise self.reset_error

    def get_for_flow_type(self, flow_type="pkce"):
        self.client_flow_types.append(flow_type)
        return self

    def rpc(self, function_name: str, _arguments=None):
        if function_name == "has_permission":
            result = True
        elif function_name == "revoke_current_auth_session":
            result = True
        else:
            raise AssertionError(f"Unexpected RPC {function_name!r}")

        class FakeRpcQuery:
            def execute(inner_self):
                return SimpleNamespace(data=result)

        return FakeRpcQuery()

    def table(self, name: str) -> InactiveBuyerQuery:
        assert name == "buyer_profiles"
        return InactiveBuyerQuery()


def _walk(control: ft.Control):
    yield control
    content = getattr(control, "content", None)
    if content is not None:
        yield from _walk(content)
    for child in getattr(control, "controls", []) or []:
        yield from _walk(child)


def test_inactive_buyer_profile_uses_generic_login_failure_message(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    supabase = FakeSupabase()
    monkeypatch.setattr(
        password_recovery,
        "start_application_recovery_server",
        lambda _client_factory: None,
    )
    monkeypatch.setattr(supabase_client, "get_supabase_client", lambda: supabase)
    monkeypatch.setattr(
        authentication,
        "authenticate_user",
        lambda *_args: authentication.AuthenticatedAccount(
            user_id="buyer-user-id",
            role="buyer",
        ),
    )

    page = FakePage()
    main.main(page, start_view="login")
    sign_in_wrapper = next(
        control
        for control in _walk(page.controls[0])
        if isinstance(control, ft.Container) and control.top == 529
    )
    sign_in_button = next(
        control
        for control in _walk(sign_in_wrapper)
        if getattr(control, "on_click", None) is not None
    )
    sign_in_button.on_click(None)

    visible_messages = {
        control.value
        for control in _walk(page.controls[0])
        if isinstance(control, ft.Text)
    }
    assert authentication.INVALID_CREDENTIALS_MESSAGE in visible_messages
    assert supabase.signed_out


def _click_forgot_password(page: FakePage, email: str) -> None:
    email_field = next(
        control
        for control in _walk(page.controls[0])
        if isinstance(control, ft.TextField)
        and control.hint_text == "Email or Username"
    )
    email_field.value = email
    email_field.on_change(SimpleNamespace(control=email_field))
    forgot_wrapper = next(
        control
        for control in _walk(page.controls[0])
        if isinstance(control, ft.Container)
        and control.top == 492
    )
    forgot_password = next(
        control
        for control in _walk(forgot_wrapper)
        if getattr(control, "on_click", None) is not None
    )
    forgot_password.on_click(None)


def _prepare_recovery_page(
    monkeypatch: pytest.MonkeyPatch,
    supabase: FakeSupabase,
) -> FakePage:
    monkeypatch.setattr(
        password_recovery,
        "start_application_recovery_server",
        lambda _client_factory: None,
    )
    monkeypatch.setattr(
        supabase_client,
        "get_supabase_client",
        supabase.get_for_flow_type,
    )
    page = FakePage()
    main.main(
        page,
        start_view="login",
        recovery_callback_factory=lambda _client_factory: None,
    )
    return page


def test_flet_page_starts_and_rechecks_callback_before_sending_email(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    supabase = FakeSupabase()
    callback_starts = []
    monkeypatch.setattr(main.ft, "Page", FakePage)
    monkeypatch.setattr(
        password_recovery,
        "start_application_recovery_server",
        lambda client_factory: callback_starts.append(client_factory),
    )
    monkeypatch.setattr(
        supabase_client,
        "get_supabase_client",
        supabase.get_for_flow_type,
    )
    page = FakePage()
    main.main(page, start_view="login")

    assert len(callback_starts) == 1
    _click_forgot_password(page, "person@example.com")

    assert len(callback_starts) == 2
    assert supabase.reset_requests == [
        (
            "person@example.com",
            {"redirect_to": "http://127.0.0.1:8765/auth/recovery"},
        )
    ]


def test_forgot_password_sends_supabase_recovery_email_with_desktop_redirect(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    supabase = FakeSupabase()
    page = _prepare_recovery_page(monkeypatch, supabase)

    _click_forgot_password(page, "  Person@Example.com ")

    assert supabase.reset_requests == [
        (
            "person@example.com",
            {"redirect_to": "http://127.0.0.1:8765/auth/recovery"},
        )
    ]
    assert supabase.client_flow_types == ["implicit"]
    assert any(
        isinstance(control, ft.Text)
        and "If an account exists for that email" in (control.value or "")
        for control in _walk(page.controls[0])
    )


def test_forgot_password_rejects_non_email_identifier_without_auth_request(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    supabase = FakeSupabase()
    page = _prepare_recovery_page(monkeypatch, supabase)

    _click_forgot_password(page, "farmer_username")

    assert not supabase.reset_requests
    assert any(
        isinstance(control, ft.Text)
        and "Enter a valid email address" in (control.value or "")
        for control in _walk(page.controls[0])
    )


def test_forgot_password_failure_message_does_not_expose_auth_error(
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    supabase = FakeSupabase()
    supabase.reset_error = RuntimeError("sensitive provider response")
    page = _prepare_recovery_page(monkeypatch, supabase)

    _click_forgot_password(page, "person@example.com")

    messages = [
        control.value
        for control in _walk(page.controls[0])
        if isinstance(control, ft.Text)
    ]
    assert "We couldn't send a reset email right now. Please try again later." in messages
    assert all("sensitive provider response" not in message for message in messages)
    assert "sensitive provider response" not in caplog.text
    assert "person@example.com" not in caplog.text

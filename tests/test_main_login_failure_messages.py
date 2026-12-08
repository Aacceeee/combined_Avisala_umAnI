from __future__ import annotations

from types import SimpleNamespace

import flet as ft
import pytest

import authentication
import main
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
        self.auth = SimpleNamespace(sign_out=self.sign_out)

    def sign_out(self, _options=None) -> None:
        self.signed_out = True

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

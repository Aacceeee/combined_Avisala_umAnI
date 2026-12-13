from __future__ import annotations

import flet as ft

from views.admin_portal.register_buyer import success_modal


def _text_values(control: ft.Control) -> set[str]:
    values: set[str] = set()
    value = getattr(control, "value", None)
    if isinstance(value, str):
        values.add(value)
    content = getattr(control, "content", None)
    if content is not None:
        values.update(_text_values(content))
    for child in getattr(control, "controls", ()) or ():
        values.update(_text_values(child))
    return values


def test_preview_registration_success_does_not_display_credentials() -> None:
    modal = success_modal(
        360,
        640,
        business_name="Preview Rice Mill",
        account_active=True,
        buyer_verified=False,
        on_go_to_buyers=lambda _event: None,
    )
    texts = _text_values(modal)

    assert "Preview mode does not issue login credentials. Use the secure account setup flow for real accounts." in texts
    assert not any("Temp PW:" in value for value in texts)

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import flet as ft

from views.buyer_portal import register


def _walk(control):
    yield control
    content = getattr(control, "content", None)
    if content is not None:
        yield from _walk(content)
    for child in getattr(control, "controls", ()) or ():
        yield from _walk(child)


def test_registration_placeholders_and_business_type_are_legible_and_centered() -> None:
    screen = register.build_screen(
        1366,
        800,
        {},
        on_change=lambda *_args: None,
        on_submit=lambda _event: None,
        on_back=lambda _event: None,
        on_sign_in=lambda _event: None,
    )
    controls = list(_walk(screen))
    dropdown = next(control for control in controls if isinstance(control, ft.Dropdown))
    dropdown_wrapper = next(
        control
        for control in controls
        if isinstance(control, ft.Container) and control.content is dropdown
    )
    text_fields = [control for control in controls if isinstance(control, ft.TextField)]

    assert dropdown.text_style.color == "#173D12"
    assert dropdown.hint_style.color == "#666666"
    assert dropdown_wrapper.alignment == ft.Alignment.CENTER_LEFT
    assert all(field.hint_style.color == "#666666" for field in text_fields)

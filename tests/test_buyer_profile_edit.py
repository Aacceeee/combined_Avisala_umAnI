import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(
    0,
    str(Path(__file__).resolve().parents[1] / "src" / "views" / "farmer_portal"),
)

import flet as ft

from views.buyer_portal import profile


def _walk(control):
    yield control
    for child in getattr(control, "controls", ()) or ():
        yield from _walk(child)
    content = getattr(control, "content", None)
    if content is not None:
        yield from _walk(content)


def test_profile_edit_fields_use_supported_flet_outline_border_api() -> None:
    card = profile._edit_profile_card(
        1,
        profile.SAMPLE_BUYER_PROFILE,
        {
            "business_name": "ABC Traders",
            "business_type": "Rice Mill",
            "location": "Pili, Camarines Sur",
            "contact_number": "0912 345 6789",
            "email": "abctraders@example.com",
        },
        lambda _key, _event: None,
        width=400,
    )

    fields = [control for control in _walk(card) if isinstance(control, ft.TextField)]

    assert len(fields) == 5
    for field in fields:
        assert field.border == ft.InputBorder.OUTLINE
        assert field.border_radius == 24
        assert field.border_width == 1.2
        assert field.border_color == "#2E6908"
        assert field.focused_border_width == 1.5
        assert field.focused_border_color == "#1E5100"

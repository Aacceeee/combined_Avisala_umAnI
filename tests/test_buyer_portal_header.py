import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(
    0,
    str(Path(__file__).resolve().parents[1] / "src" / "views" / "farmer_portal"),
)

import flet as ft

from views.buyer_portal import common


def test_wide_buyer_header_centers_brand_between_badge_and_navigation() -> None:
    header = common.buyer_desktop_header(1, width=1366)

    assert isinstance(header, ft.Row)
    left_slot, centered_brand, navigation_slot = header.controls
    assert left_slot.expand == navigation_slot.expand == 1
    assert isinstance(centered_brand, ft.Column)
    assert len(centered_brand.controls) == 2
    brand, badge = centered_brand.controls
    assert isinstance(brand, ft.Column)
    assert isinstance(badge, ft.Container)
    assert badge.content.value == "Buyer Portal  -  Palay Purchasing"
    assert navigation_slot.alignment == ft.Alignment.CENTER_RIGHT
    navigation = navigation_slot.content
    assert isinstance(navigation, ft.Container)
    assert navigation.width == 400
    buttons = navigation.content.controls
    assert [button.width for button in buttons] == [108, 84, 82, 95]
    assert [
        next(
            control.value
            for control in button.content.controls
            if isinstance(control, ft.Text)
        )
        for button in buttons
    ] == ["Dashboard", "Offers", "Profile", "Settings"]


def test_compact_buyer_header_keeps_existing_responsive_layout() -> None:
    header = common.buyer_desktop_header(0.75, width=900)

    assert isinstance(header, ft.Column)

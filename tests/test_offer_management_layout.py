import sys
from pathlib import Path

sys.path.insert(
    0,
    str(Path(__file__).resolve().parents[1] / "src" / "farmer_portal"),
)

import flet as ft
import pytest

from admin_portal import offer_management
from admin_portal.data import ManagedOffer


def _offer(
    *,
    payment_conditions: str = "",
    requirements: str = "",
) -> ManagedOffer:
    return ManagedOffer(
        buyer_name="Pili Rice Mill",
        business_type="Rice Mill",
        status="Verified",
        buying_price="₱23.50 / kg",
        accepted_quantity="2,500 kg",
        last_updated="Dec 3, 2026",
        payment_conditions=payment_conditions,
        requirements=requirements,
    )


def _screen(layout: str, offers: list[ManagedOffer]) -> ft.Stack:
    if layout == "mobile":
        return offer_management.mobile_screen(1, offers, status="All")
    return offer_management.desktop_screen(1366, 900, offers, status="All")


def _panel(screen: ft.Stack, layout: str) -> ft.Container:
    if layout == "desktop":
        return screen.controls[-1]
    return next(
        control
        for control in screen.controls
        if isinstance(control, ft.Container) and control.top == 160
    )


@pytest.mark.parametrize("layout", ["mobile", "desktop"])
@pytest.mark.parametrize(
    ("payment_conditions", "requirements", "has_details"),
    [
        ("", "", False),
        ("Cash on delivery", "", True),
        ("", "Clean and dry palay", True),
        ("Cash on delivery", "Clean and dry palay", True),
    ],
)
def test_panel_height_accounts_for_optional_offer_details(
    layout: str,
    payment_conditions: str,
    requirements: str,
    has_details: bool,
) -> None:
    baseline = _panel(_screen(layout, [_offer()]), layout)
    offer_with_details = _offer(
        payment_conditions=payment_conditions,
        requirements=requirements,
    )
    panel = _panel(_screen(layout, [offer_with_details]), layout)

    expected_extra_height = (
        (44 if layout == "mobile" else 52) if has_details else 0
    )
    assert panel.height == pytest.approx(baseline.height + expected_extra_height)
    offer_list = panel.content.controls[4]
    assert offer_list.scroll == ft.ScrollMode.AUTO


@pytest.mark.parametrize("layout", ["mobile", "desktop"])
def test_large_offer_list_keeps_panel_cap_and_single_scrollable_list(
    layout: str,
) -> None:
    offers = [
        _offer(
            payment_conditions="Cash on delivery",
            requirements="Clean and dry palay",
        )
        for _ in range(12)
    ]

    panel = _panel(_screen(layout, offers), layout)
    offer_list = panel.content.controls[4]

    expected_max_height = 608 if layout == "mobile" else 748
    assert panel.height == pytest.approx(expected_max_height)
    assert offer_list.scroll == ft.ScrollMode.AUTO
    assert offer_list.expand is True

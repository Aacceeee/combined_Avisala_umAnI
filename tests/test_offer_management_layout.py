import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(
    0,
    str(Path(__file__).resolve().parents[1] / "src" / "views" / "farmer_portal"),
)

import flet as ft
import pytest

from views.admin_portal import offer_management
from data.admin_portal.data import ManagedOffer


def _offer(
    *,
    buyer_name: str = "Pili Rice Mill",
    payment_conditions: str = "",
    requirements: str = "",
) -> ManagedOffer:
    return ManagedOffer(
        buyer_name=buyer_name,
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
        return offer_management.mobile_screen(
            1,
            offers,
            status="All",
            on_select=lambda offer: lambda _event: None,
        )
    return offer_management.desktop_screen(
        1366,
        900,
        offers,
        status="All",
        on_select=lambda offer: lambda _event: None,
    )


def _panel(screen: ft.Stack, layout: str) -> ft.Container:
    if layout == "desktop":
        return screen.controls[-1]
    return next(
        control
        for control in screen.controls
        if isinstance(control, ft.Container) and control.top == 160
    )


def _walk_controls(control):
    yield control
    content = getattr(control, "content", None)
    if content is not None:
        yield from _walk_controls(content)
    for child in getattr(control, "controls", None) or []:
        yield from _walk_controls(child)


def _text_values(control) -> list[str]:
    return [
        item.value
        for item in _walk_controls(control)
        if isinstance(item, ft.Text)
    ]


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


@pytest.mark.parametrize("layout", ["mobile", "desktop"])
def test_offer_cards_open_the_selected_offer_details(layout: str) -> None:
    selected: list[ManagedOffer] = []
    offer = _offer()
    if layout == "mobile":
        screen = offer_management.mobile_screen(
            1,
            [offer],
            status="All",
            on_select=lambda item: lambda _event: selected.append(item),
        )
    else:
        screen = offer_management.desktop_screen(
            1366,
            900,
            [offer],
            status="All",
            on_select=lambda item: lambda _event: selected.append(item),
        )

    panel = _panel(screen, layout)
    card = panel.content.controls[4].controls[0]
    assert card.on_click is not None
    card.on_click(None)
    assert selected == [offer]


@pytest.mark.parametrize("layout", ["mobile", "desktop"])
def test_offer_view_all_button_calls_filter_reset(layout: str) -> None:
    called = []

    def callback(_event) -> None:
        called.append(True)

    if layout == "mobile":
        screen = offer_management.mobile_screen(
            1,
            [_offer()],
            status="Rejected",
            query="filtered",
            on_view_all=callback,
        )
        panel = _panel(screen, layout)
    else:
        screen = offer_management.desktop_screen(
            1366,
            900,
            [_offer()],
            status="Rejected",
            query="filtered",
            on_view_all=callback,
        )
        panel = _panel(screen, layout)

    view_all = panel.content.controls[0].controls[1]
    assert view_all.on_click is callback
    view_all.on_click(None)
    assert called == [True]


@pytest.mark.parametrize("layout", ["mobile", "desktop"])
def test_offer_search_keeps_focus_and_updates_results_in_place(layout: str) -> None:
    offers = [
        _offer(buyer_name="Pili Rice Mill"),
        _offer(buyer_name="Sunrise Rice Mill"),
    ]
    screen = _screen(layout, offers)
    panel = _panel(screen, layout)
    search_row = panel.content.controls[3]
    search_field = search_row.controls[0].content.controls[1]
    offer_list = panel.content.controls[4]

    assert isinstance(search_field, ft.TextField)
    with patch.object(ft.Column, "update"):
        search_field.value = "sunrise"
        search_field.on_change(SimpleNamespace(control=search_field))
        assert search_field in [
            control
            for control in _walk_controls(screen)
            if isinstance(control, ft.TextField)
        ]
        assert "Sunrise Rice Mill" in _text_values(offer_list)
        assert "Pili Rice Mill" not in _text_values(offer_list)

        search_field.value = ""
        search_field.on_change(SimpleNamespace(control=search_field))
        assert "Sunrise Rice Mill" in _text_values(offer_list)
        assert "Pili Rice Mill" in _text_values(offer_list)

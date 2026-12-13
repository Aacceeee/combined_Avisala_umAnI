from dataclasses import replace
import sys
from types import SimpleNamespace
from unittest.mock import patch
from pathlib import Path

import flet as ft
import pytest

sys.path.insert(
    0,
    str(Path(__file__).resolve().parents[1] / "src" / "views" / "farmer_portal"),
)

from views.admin_portal import buyers as buyer_screens
from data.admin_portal.data import AdminBuyer, search_buyers
from navigation_palette import add_click_feedback


@pytest.fixture
def buyer() -> AdminBuyer:
    return AdminBuyer(
        business_name="Pili Rice Mill",
        business_type="Rice Mill",
        active=True,
        offer_status="Verified",
        address="Pili, Camarines Sur",
        contact_number="09123456789",
        email="pili@example.com",
        buyer_verification_status="Verified",
        account_identifier="pili-mill-01",
    )


@pytest.mark.parametrize(
    "query",
    [
        "pili rice",
        "rice mill",
        "camarines",
        "091234",
        "pili@example",
        "verified",
        "pili-mill-01",
    ],
)
def test_search_matches_buyer_record_fields(query: str, buyer: AdminBuyer) -> None:
    assert search_buyers([buyer], query) == [buyer]


def test_search_trims_and_ignores_case(buyer: AdminBuyer) -> None:
    assert search_buyers([buyer], "  PILI RICE  ") == [buyer]


def test_blank_search_returns_all_buyers_without_mutating_input(
    buyer: AdminBuyer,
) -> None:
    buyers = [buyer]

    result = search_buyers(buyers, " \t ")

    assert result == buyers
    assert result is not buyers


def test_search_without_matches_returns_empty_list(buyer: AdminBuyer) -> None:
    assert search_buyers([buyer], "not present") == []


def test_clickable_controls_gain_and_clear_hover_feedback() -> None:
    control = add_click_feedback(
        ft.Container(on_click=lambda _event: None, bgcolor="#245B15"),
        hover_color="#367026",
    )

    with patch.object(ft.Container, "update"):
        control.on_hover(SimpleNamespace(data="true", control=control))
        assert control.scale == 1.025
        assert control.bgcolor == "#367026"
        assert control.ink is True

        control.on_hover(SimpleNamespace(data="false", control=control))
        assert control.scale == 1.0
        assert control.bgcolor == "#245B15"


def test_search_updates_results_without_rebuilding_the_search_field(
    buyer: AdminBuyer,
) -> None:
    second_buyer = replace(buyer, business_name="Sunrise Rice Mill")
    screen = buyer_screens.desktop_screen(
        1366,
        900,
        [buyer, second_buyer],
        total_count=2,
    )

    def controls(control):
        yield control
        children = getattr(control, "controls", None) or []
        content = getattr(control, "content", None)
        if content is not None:
            children = [*children, content]
        for child in children:
            yield from controls(child)

    search_field = next(
        control for control in controls(screen) if isinstance(control, ft.TextField)
    )
    with patch.object(ft.Column, "update"):
        search_field.value = "sunrise"
        search_field.on_change(SimpleNamespace(control=search_field))
        after_filter = list(controls(screen))
        assert search_field in after_filter
        assert any(
            isinstance(control, ft.Text) and control.value == "Sunrise Rice Mill"
            for control in after_filter
        )
        assert not any(
            isinstance(control, ft.Text) and control.value == "Pili Rice Mill"
            for control in after_filter
        )

        search_field.value = ""
        search_field.on_change(SimpleNamespace(control=search_field))
        after_clear = list(controls(screen))
        assert any(
            isinstance(control, ft.Text) and control.value == "Pili Rice Mill"
            for control in after_clear
        )
        assert any(
            isinstance(control, ft.Text) and control.value == "Sunrise Rice Mill"
            for control in after_clear
        )

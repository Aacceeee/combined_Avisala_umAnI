import sys
from dataclasses import replace
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import flet as ft
import pytest

from farmer_portal import buyer_details
from farmer_portal import history_buyer_details


def _buyer() -> buyer_details.Buyer:
    return buyer_details.Buyer(
        name="Current Rice Buyer",
        location="Pili, Camarines Sur",
        distance="20.1 km",
        payment="Bank transfer",
        price="₱70.00 / kg",
        accepted_quantity="Up to 4,000 kg",
        payment_description="",
        description="",
        status="Active & Verified",
        last_confirmed="",
        phone_number="09170000001",
        business_type="Rice Trader",
        requirements="Fresh and Good Quality",
        is_sample=False,
    )


def _null_callback(_event) -> None:
    """Null callback used as a placeholder in tests."""


def _walk(control):
    yield control
    content = getattr(control, "content", None)
    if content is not None:
        yield from _walk(content)
    for child in getattr(control, "controls", ()) or ():
        yield from _walk(child)


def _texts(control) -> set[str]:
    return {
        child.value
        for child in _walk(control)
        if isinstance(child, ft.Text) and isinstance(child.value, str)
    }


def test_buyer_identity_fields_share_one_compact_container() -> None:
    card = buyer_details._buyer_profile_card(1, _buyer(), desktop=False)

    values = _texts(card)
    assert {
        "Current Rice Buyer",
        "Verified Buyer",
        "Pili, Camarines Sur",
        "Business type",
        "Rice Trader",
    }.issubset(values)
    assert card.border_radius == 16


def test_offer_price_and_quantity_share_card_with_vertical_divider() -> None:
    card = buyer_details._offer_card(1, _buyer(), compact=True)

    values = _texts(card)
    assert {"Offered Price", "₱70.00 / kg", "Accepted Quantity", "Up to 4,000 kg"}.issubset(values)
    assert card.border_radius == 16
    assert any(
        isinstance(control, ft.Container)
        and control.width == 1
        and control.height == 44
        for control in _walk(card)
    )


def test_payment_and_quality_requirements_share_one_divided_container() -> None:
    card = buyer_details._payment_requirements_card(1, _buyer(), compact=True)

    values = _texts(card)
    assert {
        "Payment Conditions",
        "Bank transfer",
        "Quality Requirements",
        "Fresh and Good Quality",
    }.issubset(values)
    assert card.border_radius == 16
    assert any(
        isinstance(control, ft.Container)
        and control.height == 1
        and control.bgcolor == "#B8C9B0"
        for control in _walk(card)
    )


def test_distance_container_keeps_illustration_and_contact_callback() -> None:
    callback = _null_callback
    distance_card = buyer_details._distance_card(1, _buyer(), compact=True)
    contact_button = buyer_details._contact_button(1, callback, width=300)

    icons = [
        control.icon
        for control in _walk(distance_card)
        if isinstance(control, ft.Icon)
    ]
    assert "20.1 km" in _texts(distance_card)
    assert ft.Icons.HOME in icons
    assert ft.Icons.LOCATION_ON in icons
    assert distance_card.border_radius == 16
    assert contact_button.on_click is callback
    assert contact_button.border_radius == 16


@pytest.mark.parametrize("layout", ["mobile", "desktop"])
def test_details_layouts_render_grouped_content_and_unavailable_distance(layout) -> None:
    buyer = replace(_buyer(), distance="Distance unavailable")
    callback = _null_callback

    if layout == "mobile":
        screen = buyer_details.mobile_screen(
            1,
            buyer,
            callback,
            callback,
        )
    else:
        screen = buyer_details.desktop_screen(
            1366,
            900,
            buyer,
            callback,
            callback,
        )

    values = _texts(screen)
    assert "Current Rice Buyer" in values
    assert "Offered Price" in values
    assert "Accepted Quantity" in values
    assert "Payment Conditions" in values
    assert "Quality Requirements" in values
    assert "Distance unavailable" in values
    assert "Contact Buyer" in values


@pytest.mark.parametrize("layout", ["mobile", "desktop"])
def test_history_details_layouts_render_shared_payment_requirements(layout) -> None:
    callback = _null_callback

    if layout == "mobile":
        screen = history_buyer_details.mobile_screen(
            1,
            _buyer(),
            callback,
            callback,
        )
    else:
        screen = history_buyer_details.desktop_screen(
            1366,
            900,
            _buyer(),
            callback,
            callback,
        )

    values = _texts(screen)
    assert "Payment Conditions" in values
    assert "Bank transfer" in values
    assert "Quality Requirements" in values
    assert "Fresh and Good Quality" in values
    assert "Contact Buyer" in values


@pytest.mark.parametrize("layout", ["mobile", "desktop"])
def test_details_glass_panel_retains_original_styling(layout) -> None:
    callback = _null_callback
    if layout == "mobile":
        screen = buyer_details.mobile_screen(1, _buyer(), callback, callback)
    else:
        screen = buyer_details.desktop_screen(
            1366,
            900,
            _buyer(),
            callback,
            callback,
        )

    panel = next(
        control
        for control in _walk(screen)
        if isinstance(control, ft.Container)
        and control.bgcolor == "#4D0A0C07"
    )
    assert panel.border_radius == 40
    assert panel.bgcolor == "#4D0A0C07"


def test_desktop_detail_rows_use_equal_stretched_columns() -> None:
    callback = _null_callback
    screen = buyer_details.desktop_screen(
        1366,
        900,
        _buyer(),
        callback,
        callback,
    )
    panel = next(
        control
        for control in screen.controls
        if isinstance(control, ft.Container)
        and isinstance(control.content, ft.Column)
        and control.bgcolor == "#4D0A0C07"
    )
    content = panel.content
    offer_payment_row = content.controls[2]
    distance_status_row = content.controls[3]

    for row in (offer_payment_row, distance_status_row):
        assert isinstance(row, ft.Row)
        assert row.vertical_alignment == ft.CrossAxisAlignment.STRETCH
        assert [control.expand for control in row.controls] == [1, 1]
        assert all(control.width is None for control in row.controls)

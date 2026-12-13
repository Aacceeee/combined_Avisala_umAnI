import sys
from pathlib import Path

sys.path.insert(
    0,
    str(Path(__file__).resolve().parents[1] / "src" / "views" / "farmer_portal"),
)

import flet as ft
import pytest

from views.admin_portal import offer_verification
from data.admin_portal.data import PendingOffer


def _offer(payment_conditions: str, requirements: str) -> PendingOffer:
    return PendingOffer(
        buyer_name="Pili Rice Mill",
        business_type="Rice Mill",
        buying_price="₱23.50 / kg",
        accepted_quantity="2,500 kg",
        payment_conditions=payment_conditions,
        submitted_at="Dec 3, 2026",
        last_updated="",
        requirements=requirements,
    )


def _screen(
    layout: str,
    offer: PendingOffer,
    *,
    other_count: int = 0,
) -> ft.Stack:
    offers = [offer]
    offers.extend(
        _offer("Cash on delivery", "Clean and dry palay")
        for _ in range(other_count)
    )
    if layout == "mobile":
        return offer_verification.mobile_screen(1, offers)
    return offer_verification.desktop_screen(1366, 900, offers)


def _panel(screen: ft.Stack, layout: str) -> ft.Container:
    if layout == "desktop":
        return screen.controls[-1]
    return next(
        control
        for control in screen.controls
        if isinstance(control, ft.Container) and control.top == 160
    )


def _walk(control: ft.Control):
    yield control
    content = getattr(control, "content", None)
    if content is not None:
        yield from _walk(content)
    for child in getattr(control, "controls", []) or []:
        yield from _walk(child)


@pytest.mark.parametrize("layout", ["mobile", "desktop"])
@pytest.mark.parametrize(
    ("payment_conditions", "requirements"),
    [
        ("Cash on delivery", "Clean and dry palay"),
        ("Electronic transfer after inspection. " * 20, "Clean and dry palay"),
        ("Cash on delivery", "All sacks must be clean and dry. " * 20),
        (
            "Electronic transfer after inspection. " * 20,
            "All sacks must be clean and dry. " * 20,
        ),
    ],
)
def test_populated_panel_fits_available_height_and_preserves_offer_details(
    layout: str,
    payment_conditions: str,
    requirements: str,
) -> None:
    screen = _screen(layout, _offer(payment_conditions, requirements))
    panel = _panel(screen, layout)
    detail_card = panel.content.controls[2]
    detail_rows = detail_card.content.controls
    displayed_values = {
        row.controls[0].value: row.controls[1]
        for row in detail_rows
        if (
            isinstance(row, ft.Row)
            and len(row.controls) == 2
            and isinstance(row.controls[0], ft.Text)
            and isinstance(row.controls[1], ft.Text)
        )
    }

    max_height = 608 if layout == "mobile" else 741
    expected_short_height = 500 if layout == "mobile" else 540
    short_panel = _panel(
        _screen(layout, _offer("Cash on delivery", "Clean and dry palay")),
        layout,
    )
    assert short_panel.height == pytest.approx(expected_short_height)
    assert short_panel.height <= panel.height <= max_height
    assert displayed_values["Payment Method:"].value == payment_conditions
    assert displayed_values["Requirements / Conditions:"].value == requirements
    assert displayed_values["Payment Method:"].max_lines is None
    assert displayed_values["Requirements / Conditions:"].max_lines is None
    assert displayed_values["Payment Method:"].overflow != ft.TextOverflow.ELLIPSIS
    assert (
        displayed_values["Requirements / Conditions:"].overflow
        != ft.TextOverflow.ELLIPSIS
    )


@pytest.mark.parametrize("layout", ["mobile", "desktop"])
def test_review_actions_remain_in_single_scrollable_panel(layout: str) -> None:
    long_value = "Detailed terms that require scrolling. " * 30
    screen = _screen(layout, _offer(long_value, long_value))
    panel = _panel(screen, layout)
    scrollable_controls = [
        control
        for control in _walk(screen)
        if getattr(control, "scroll", None) == ft.ScrollMode.AUTO
    ]

    assert scrollable_controls == [panel.content]
    card_text = {
        control.value
        for control in _walk(panel.content.controls[2])
        if isinstance(control, ft.Text)
    }
    assert ("Return" if layout == "mobile" else "Return for Correction") in card_text
    assert "Reject" in card_text
    assert "Approve" in card_text


@pytest.mark.parametrize("layout", ["mobile", "desktop"])
def test_panel_grows_with_other_pending_offers_then_caps_to_available_height(
    layout: str,
) -> None:
    current = _offer("Cash on delivery", "Clean and dry palay")
    one_offer = _panel(_screen(layout, current), layout)
    two_offers = _panel(_screen(layout, current, other_count=1), layout)
    three_offers = _panel(_screen(layout, current, other_count=2), layout)
    many_offers = _panel(_screen(layout, current, other_count=20), layout)

    max_height = 608 if layout == "mobile" else 741
    assert one_offer.height < two_offers.height < three_offers.height
    assert many_offers.height == pytest.approx(max_height)


def test_desktop_offer_panel_uses_more_height_in_landscape() -> None:
    screen_width = 796
    screen_height = 493
    screen = offer_verification.desktop_screen(
        screen_width,
        screen_height,
        [_offer("Cash on delivery", "Clean and dry palay")],
    )
    panel = screen.controls[-1]

    assert panel.height > 420
    assert panel.height < screen_height - 40 * 0.78
    assert panel.top + panel.height <= screen_height
    assert panel.top == pytest.approx((screen_height - panel.height) / 2)


def test_mobile_offer_details_keep_bottom_navigation_functional() -> None:
    calls = []
    screen = offer_verification.mobile_screen(
        1,
        [_offer("Cash upon weighing", "Dry palay")],
        on_dashboard=lambda _event: calls.append("Dashboard"),
        on_buyers=lambda _event: calls.append("Buyers"),
        on_offers=lambda _event: calls.append("Offers"),
    )
    navigation = screen.controls[-1].content
    tabs = navigation.content.controls

    for tab in tabs:
        tab.on_click(None)

    assert calls == ["Dashboard", "Buyers", "Offers"]

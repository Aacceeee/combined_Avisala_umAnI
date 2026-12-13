import sys
from dataclasses import replace
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import flet as ft
import pytest

from views.farmer_portal import buyer_details
from views.farmer_portal import history_buyer_details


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


def _text_control(control, value: str) -> ft.Text:
    return next(
        child
        for child in _walk(control)
        if isinstance(child, ft.Text) and child.value == value
    )


class FakePage:
    def __init__(self, width: int, height: int) -> None:
        self.width = width
        self.height = height
        self.controls = []

    def add(self, *controls) -> None:
        self.controls.extend(controls)

    def update(self) -> None:
        pass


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


@pytest.mark.parametrize(
    ("width", "height"),
    [
        (393, 852),
        (1366, 900),
        (1366, 721),
        (1366, 697),
        (852, 393),
        (763, 405),
    ],
)
def test_details_scroll_all_sections_and_keep_contact_accessible_at_each_orientation(
    width: int,
    height: int,
) -> None:
    buyer = _buyer()
    if width < buyer_details.MOBILE_BREAKPOINT:
        screen = buyer_details.mobile_screen(
            min(width / 393, height / 852),
            buyer,
            _null_callback,
            _null_callback,
        )
    else:
        screen = buyer_details.desktop_screen(
            width,
            height,
            buyer,
            _null_callback,
            _null_callback,
        )
    panel = next(
        control
        for control in screen.controls
        if isinstance(control, ft.Container)
        and control.bgcolor == "#4D0A0C07"
    )
    scrollable_sections = panel.content.controls[0]
    contact_area = panel.content.controls[1]

    assert scrollable_sections.scroll == ft.ScrollMode.AUTO
    if width >= buyer_details.MOBILE_BREAKPOINT:
        scale = buyer_details.assistant.clamp(
            min(width / 1366, height / 900),
            0.45 if width > height else 0.72,
            1.12,
        )
        compact_landscape = width > height and width < 1000
        header_height = (
            138 if width < 1000 and not compact_landscape else 78
        ) * scale
        panel_top_min = 40 * scale + header_height
        expected_height = max(
            260 * scale,
            height - panel_top_min - 16 * scale,
        )
        panel_height_scale = (
            700
            if width >= 1000 and width > height and height < 800
            else 620
        )
        assert panel.height == pytest.approx(
            min(panel_height_scale * scale, expected_height)
        )
        if compact_landscape:
            assert isinstance(screen.controls[0].content, ft.Row)
    assert {
        "Buyer Details",
        "Verified business profile and current offer.",
        "Current Rice Buyer",
        "Verified Buyer",
        "Rice Trader",
        "Offered Price",
        "Accepted Quantity",
        "Payment Conditions",
        "Quality Requirements",
        "Fresh and Good Quality",
        "Distance",
        "20.1 km",
    }.issubset(_texts(scrollable_sections))
    assert "Contact Buyer" in _texts(contact_area)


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


@pytest.mark.parametrize(
    ("width", "height"),
    [(763, 405), (852, 405), (1366, 697), (1366, 900)],
)
def test_history_buyer_details_landscape_uses_full_width_profile_and_two_columns(
    width: int,
    height: int,
) -> None:
    screen = history_buyer_details.desktop_screen(
        width,
        height,
        _buyer(),
        _null_callback,
        _null_callback,
    )
    panel = next(
        control
        for control in screen.controls
        if isinstance(control, ft.Container)
        and control.bgcolor == "#4D0A0C07"
    )
    content = panel.content

    assert "Buyer Details" in _texts(content.controls[0])
    assert "Current Rice Buyer" in _texts(content.controls[1])
    offer_payment = content.controls[2]
    distance_status = content.controls[3]
    assert isinstance(offer_payment, ft.Row)
    assert "Offered Price" in _texts(offer_payment.controls[0])
    assert "Payment Conditions" in _texts(offer_payment.controls[1])
    assert isinstance(distance_status, ft.Row)
    assert "20.1 km" in _texts(distance_status.controls[0])
    assert "Offer Status" in _texts(distance_status.controls[1])
    assert "Contact Buyer" in _texts(content.controls[4])
    scale = history_buyer_details.assistant.clamp(
        min(width / 1366, height / 900),
        0.45 if width > height else 0.72,
        1.12,
    )
    compact_landscape = width > height and width < 1000
    header_height = (
        138 if width < 1000 and not compact_landscape else 78
    ) * scale
    panel_top_min = 20 * scale + header_height + 20 * scale
    expected_height = max(
        260 * scale,
        height - panel_top_min - 16 * scale,
    )
    panel_height_scale = (
        700 if width >= 1000 and width > height and height < 800 else 620
    )
    assert panel.height == pytest.approx(
        min(panel_height_scale * scale, expected_height)
    )
    if width < 1000:
        assert isinstance(screen.controls[0].content, ft.Row)
        assert panel.width == pytest.approx(
            min(
                width - 2 * max(width * 0.05, 28),
                max(1160 * scale, width * 0.69),
            )
        )


@pytest.mark.parametrize(
    "module",
    [buyer_details, history_buyer_details],
    ids=["buyer-details", "history-buyer-details"],
)
@pytest.mark.parametrize(
    ("width", "height", "expected_layout"),
    [(650, 390, "desktop"), (393, 852, "mobile")],
)
def test_buyer_details_entry_points_choose_layout_by_orientation(
    monkeypatch: pytest.MonkeyPatch,
    module,
    width: int,
    height: int,
    expected_layout: str,
) -> None:
    page = FakePage(width, height)
    selected_layout = []
    expected_screen = ft.Container()

    def record_layout(layout: str):
        def build_screen(*_args, **_kwargs):
            selected_layout.append(layout)
            return expected_screen

        return build_screen

    monkeypatch.setattr(module, "desktop_screen", record_layout("desktop"))
    monkeypatch.setattr(module, "mobile_screen", record_layout("mobile"))

    module.main(page)

    assert selected_layout == [expected_layout]


@pytest.mark.parametrize(
    "module",
    [buyer_details, history_buyer_details],
    ids=["buyer-details", "history-buyer-details"],
)
@pytest.mark.parametrize(
    ("initial_size", "resized_size", "expected_layouts"),
    [
        ((393, 852), (650, 390), ["mobile", "desktop"]),
        ((650, 390), (393, 852), ["desktop", "mobile"]),
    ],
)
def test_buyer_details_pages_switch_layout_after_orientation_change(
    monkeypatch: pytest.MonkeyPatch,
    module,
    initial_size: tuple[int, int],
    resized_size: tuple[int, int],
    expected_layouts: list[str],
) -> None:
    page = FakePage(*initial_size)
    selected_layout = []

    def record_layout(layout: str):
        def build_screen(*_args, **_kwargs):
            selected_layout.append(layout)
            return ft.Container()

        return build_screen

    monkeypatch.setattr(module, "desktop_screen", record_layout("desktop"))
    monkeypatch.setattr(module, "mobile_screen", record_layout("mobile"))

    module.main(page)
    page.width, page.height = resized_size
    page.on_resize(None)

    assert selected_layout == expected_layouts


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


@pytest.mark.parametrize(
    ("width", "height"),
    [(1366, 900), (763, 405), (852, 405)],
)
def test_desktop_details_use_target_two_column_card_rows(
    width: int,
    height: int,
) -> None:
    callback = _null_callback
    screen = buyer_details.desktop_screen(
        width,
        height,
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
    details_scroll = panel.content.controls[0]
    sections = details_scroll.controls

    assert details_scroll.scroll == ft.ScrollMode.AUTO
    assert "Contact Buyer" in _texts(panel.content.controls[1])
    assert len(sections) == 4
    assert all(isinstance(section, ft.Container) for section in sections)
    assert all(section.width == sections[0].width for section in sections)
    assert "Buyer Details" in _texts(sections[0])
    assert "Current Rice Buyer" in _texts(sections[1])
    assert "Offered Price" in _texts(sections[2])
    assert "Payment Conditions" in _texts(sections[2])
    assert "20.1 km" in _texts(sections[3])
    assert "Offer Status" in _texts(sections[3])
    if width < 1000:
        assert any(
            isinstance(control, ft.Icon) and control.icon == ft.Icons.GROUPS
            for control in _walk(sections[0])
        )
    scale = buyer_details.assistant.clamp(
        min(width / 1366, height / 900),
        0.45 if width > height else 0.72,
        1.12,
    )
    expected_column_width = (sections[2].width - 12 * scale) / 2
    for section in sections[2:]:
        assert isinstance(section.content, ft.Row)
        assert section.content.width == pytest.approx(section.width)
        assert [
            card.width for card in section.content.controls
        ] == pytest.approx([expected_column_width, expected_column_width])

    contact_button = next(
        control
        for control in _walk(panel.content.controls[1])
        if isinstance(control, ft.Container)
        and control.on_click is callback
    )
    assert contact_button.width == pytest.approx(270 * scale)
    if width < 1000:
        assert isinstance(screen.controls[0].content, ft.Row)
        assert panel.width == pytest.approx(
            min(
                width - 2 * max(width * 0.05, 28),
                max(1160 * scale, width * 0.69),
            )
        )


@pytest.mark.parametrize(
    "module",
    [buyer_details, history_buyer_details],
    ids=["buyer-details", "history-buyer-details"],
)
def test_landscape_buyer_details_wraps_instead_of_truncating(
    module,
) -> None:
    buyer = replace(
        _buyer(),
        name="Current Rice Buyer with a long registered business name",
        location="Pili, Camarines Sur, Region V, Philippines",
        business_type="Registered Agricultural Rice Trading Business",
        price="₱70.00 / kg, negotiable for larger accepted quantities",
        accepted_quantity="Up to 4,000 kg per scheduled delivery",
        payment="Bank transfer after weighing and quality verification",
        payment_description=(
            "Payment is released after the accepted quantity is weighed, "
            "verified, and recorded by both parties."
        ),
        requirements=(
            "Fresh, clean palay with moisture content below the agreed "
            "threshold and no foreign matter."
        ),
        status="Active and Verified for Current Season",
        last_confirmed="December 8, 2026 after the latest offer review",
    )
    callback = _null_callback
    portrait_screen = module.mobile_screen(
        1,
        buyer,
        callback,
        callback,
    )
    screen = module.desktop_screen(
        852,
        405,
        buyer,
        callback,
        callback,
        on_home=callback,
        on_settings=callback,
    )

    text_values = (
        buyer.name,
        buyer.location,
        buyer.business_type,
        buyer.price,
        buyer.accepted_quantity,
        buyer.payment,
        buyer.payment_description,
        buyer.requirements,
        buyer.status,
        f"For ex: Last Confirmed: {buyer.last_confirmed}",
    )
    assert set(text_values).issubset(_texts(portrait_screen))
    assert set(text_values).issubset(_texts(screen))
    panel = next(
        control
        for control in _walk(screen)
        if isinstance(control, ft.Container)
        and control.bgcolor == "#4D0A0C07"
    )
    details_scroll = (
        panel.content.controls[0]
        if module is buyer_details
        else panel.content
    )
    assert details_scroll.scroll == ft.ScrollMode.AUTO
    for value in text_values:
        control = _text_control(screen, value)
        assert control.max_lines is None
        assert control.no_wrap is not True
        assert control.overflow != ft.TextOverflow.ELLIPSIS

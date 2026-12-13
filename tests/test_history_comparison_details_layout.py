import sys
from datetime import date
from dataclasses import replace
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import flet as ft
import pytest

from views.farmer_portal import buyer_details, comparison_records
from views.farmer_portal import history_comparison_details as comparison_details
from views.farmer_portal import comparison_history


def _record() -> comparison_records.ComparisonRecord:
    return comparison_records.ComparisonRecord(
        id="comparison-layout",
        crop="Palay",
        quantity_kg=1500,
        location="Nabua, Camarines Sur",
        compared_on=date(2026, 11, 20),
        top_buyer="ABC Traders",
    )


def _buyers() -> tuple[buyer_details.Buyer, ...]:
    return tuple(
        buyer_details.Buyer(
            name=name,
            location=location,
            distance=distance,
            payment=payment,
            price="₱23.50 / kg",
            accepted_quantity="Up to 2,000 kg",
            payment_description="",
            description="",
            status="Active",
            last_confirmed="Nov 10, 2026",
            phone_number="09123456789",
            business_type="Rice Trader",
            comparison_rank=rank,
        )
        for rank, (name, location, distance, payment) in enumerate(
            (
                ("ABC Traders", "Pili, Camarines Sur", "2.4 km", "Cash upon weighing"),
                ("DEF Traders", "Nabua, Camarines Sur", "10 km", "Bank Transfer"),
                ("GHI Traders", "Iriga City, Camarines Sur", "12 km", "Cash after delivery"),
            ),
            start=1,
        )
    )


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


def _callbacks():
    return (lambda _event: None, lambda _event: None, lambda _buyer: None)


class FakePage:
    def __init__(self, width: int, height: int) -> None:
        self.width = width
        self.height = height
        self.controls = []

    def add(self, *controls) -> None:
        self.controls.extend(controls)

    def update(self) -> None:
        pass


@pytest.mark.parametrize(
    ("width", "height"),
    [(763, 405), (852, 405), (1366, 697), (1366, 900)],
)
def test_comparison_details_landscape_uses_two_columns_and_compact_buyer_rows(
    width: int,
    height: int,
) -> None:
    record = _record()
    buyers = _buyers()
    on_back, on_new, on_view_buyer = _callbacks()
    screen = comparison_details.desktop_screen(
        width,
        height,
        record,
        buyers,
        on_back,
        on_new,
        on_view_buyer,
    )
    panel = screen.controls[1]
    content = panel.content
    body = content.controls[1]
    left_column, right_column = body.controls

    assert isinstance(body, ft.Row)
    assert "Comparison Details" in _texts(content.controls[0])
    assert "View the results of your previous comparison." in _texts(
        content.controls[0]
    )
    assert "Your Harvest" in _texts(left_column)
    assert "Palay – 1,500 kg" in _texts(left_column)
    assert "New Comparison" in _texts(left_column)
    assert "Top Ranked Buyers" in _texts(right_column)
    assert [buyer.name for buyer in buyers] == [
        next(name for name in _texts(row) if name == buyer.name)
        for buyer, row in zip(buyers, right_column.controls[1:], strict=True)
    ]
    assert all(row.on_click is not None for row in right_column.controls[1:])
    scale = max(
        0.45 if width > height else 0.72,
        min(width / 1366, height / 900),
    )
    panel_top_min = (
        20 * scale
        + (138 if width < 1000 and width <= height else 78) * scale
        + 20 * scale
    )
    expected_height = max(
        260 * scale,
        height - panel_top_min - 16 * scale,
    )
    panel_height_scale = (
        720 if width >= 1000 and width > height and height < 800 else 640
    )
    assert panel.height == pytest.approx(
        min(panel_height_scale * scale, expected_height)
    )
    if width < 1000:
        assert isinstance(screen.controls[0].content, ft.Row)
        scale = max(0.45, min(width / 1366, height / 900))
        assert panel.width == pytest.approx(
            min(
                width - 2 * max(width * 0.05, 28),
                max(1160 * scale, width * 0.69),
            )
        )


@pytest.mark.parametrize("layout", ["mobile", "desktop"])
def test_incomplete_history_does_not_assign_fake_ranks(layout: str) -> None:
    record = replace(_record(), top_buyer="Ranking incomplete")
    buyers = (replace(_buyers()[0], comparison_rank=None),)
    on_back, on_new, on_view_buyer = _callbacks()

    if layout == "mobile":
        screen = comparison_details.mobile_screen(
            1.0,
            record,
            buyers,
            on_back,
            on_new,
            on_view_buyer,
        )
    else:
        screen = comparison_details.desktop_screen(
            1366,
            900,
            record,
            buyers,
            on_back,
            on_new,
            on_view_buyer,
        )

    assert "Comparison Buyers" in _texts(screen)
    assert "Ranking unavailable for this comparison" in _texts(screen)
    assert "—" in _texts(screen)


def test_landscape_ranked_buyer_cards_wrap_all_details() -> None:
    buyer = replace(
        _buyers()[0],
        name="ABC Regional Agricultural Rice Trading Corporation",
        location="Pili, Camarines Sur, Bicol Region, Philippines",
        distance="24.8 km from the farmer location",
        payment=(
            "Cash upon weighing after quality verification and acceptance"
        ),
    )
    on_back, on_new, on_view_buyer = _callbacks()
    portrait_screen = comparison_details.mobile_screen(
        1,
        _record(),
        (buyer,),
        on_back,
        on_new,
        on_view_buyer,
    )
    screen = comparison_details.desktop_screen(
        763,
        405,
        _record(),
        (buyer,),
        on_back,
        on_new,
        on_view_buyer,
    )
    panel = screen.controls[1]
    content = panel.content
    right_column = content.controls[1].controls[1]

    assert content.scroll == ft.ScrollMode.AUTO
    detail_values = (
        buyer.name,
        f"{buyer.location} – {buyer.distance}",
        buyer.payment,
    )
    assert set(detail_values).issubset(_texts(portrait_screen))
    assert set(detail_values).issubset(_texts(screen))
    for value in detail_values:
        control = next(
            child
            for child in _walk(right_column)
            if isinstance(child, ft.Text) and child.value == value
        )
        assert control.no_wrap is not True
        assert control.overflow != ft.TextOverflow.ELLIPSIS


def test_landscape_harvest_card_wraps_crop_and_location() -> None:
    record = replace(
        _record(),
        crop="Palay from a long local harvest description",
        location="Nabua, Camarines Sur, Bicol Region, Philippines",
    )
    screen = comparison_details.desktop_screen(
        763,
        405,
        record,
        _buyers(),
        *_callbacks(),
    )
    left_column = screen.controls[1].content.controls[1].controls[0]
    crop_value = f"{record.crop} – {record.quantity_label}"

    for value in (crop_value, record.location, record.date_label):
        control = next(
            child
            for child in _walk(left_column)
            if isinstance(child, ft.Text) and child.value == value
        )
        assert control.no_wrap is not True
        assert control.overflow != ft.TextOverflow.ELLIPSIS


@pytest.mark.parametrize(
    ("width", "height", "use_mobile"),
    [(650, 390, False), (393, 852, True)],
)
def test_comparison_details_main_selects_layout_by_orientation(
    monkeypatch: pytest.MonkeyPatch,
    width: int,
    height: int,
    use_mobile: bool,
) -> None:
    page = FakePage(width, height)
    expected_screen = ft.Container()
    captured = []

    def record_screen(*args, **kwargs):
        captured.append(expected_screen)
        return expected_screen

    monkeypatch.setattr(comparison_details, "desktop_screen", record_screen)
    monkeypatch.setattr(comparison_details, "mobile_screen", record_screen)

    comparison_details.main(page)

    assert captured == [expected_screen]
    layout = page.controls[0].content
    if use_mobile:
        assert layout.controls[-1].content is expected_screen
    else:
        assert layout.controls[-1] is expected_screen


@pytest.mark.parametrize(
    ("initial_size", "resized_size", "expected_layouts"),
    [
        ((393, 852), (650, 390), ["mobile", "desktop"]),
        ((650, 390), (393, 852), ["desktop", "mobile"]),
    ],
)
def test_history_flow_switches_comparison_layout_after_orientation_change(
    monkeypatch: pytest.MonkeyPatch,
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

    monkeypatch.setattr(
        comparison_details,
        "desktop_screen",
        record_layout("desktop"),
    )
    monkeypatch.setattr(
        comparison_details,
        "mobile_screen",
        record_layout("mobile"),
    )

    comparison_history.main(
        page,
        initial_record=_record(),
        records=(_record(),),
        on_home=lambda _event: None,
        on_start=lambda _event: None,
    )
    page.width, page.height = resized_size
    page.on_resize(None)

    assert selected_layout == expected_layouts


def test_comparison_details_portrait_keeps_mobile_vertical_flow() -> None:
    record = _record()
    buyers = _buyers()
    on_back, on_new, on_view_buyer = _callbacks()
    screen = comparison_details.mobile_screen(
        0.9,
        record,
        buyers,
        on_back,
        on_new,
        on_view_buyer,
    )
    panel = next(
        control
        for control in screen.controls
        if isinstance(control, ft.Container)
        and control.bgcolor == "#4D0A0C07"
    )
    content = panel.content
    scrollable = content.controls[0]

    assert "Comparison Details" in _texts(scrollable.controls[0])
    assert "Palay – 1,500 kg" in _texts(scrollable)
    assert "Top Ranked Buyers" in _texts(scrollable)
    assert all(buyer.name in _texts(scrollable) for buyer in buyers)
    assert "New Comparison" in _texts(content.controls[1])

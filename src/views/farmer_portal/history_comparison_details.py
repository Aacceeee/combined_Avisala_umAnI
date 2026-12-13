from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import flet as ft
from . import buyer_screen_common as screen_common
from . import comparison_history as history
from . import comparison_records
from . import buyer_details


FRAME_WIDTH = 393
FRAME_HEIGHT = 852
MOBILE_BREAKPOINT = 720
PALAY_IMAGE = "harvest_details/palay_thumbnail.png"

# Rank badge colours: gold, silver, bronze
_RANK_COLOURS = ["#D4A017", "#8E9B9B", "#A0522D"]
_RANK_LABELS = ["1", "2", "3"]


# ---------------------------------------------------------------------------
# Shared helpers
# ---------------------------------------------------------------------------

def _rank_badge(scale: float, rank: int | None) -> ft.Container:
    """Circular badge showing a rank number or an unranked marker."""
    idx = rank - 1 if rank is not None else len(_RANK_COLOURS)
    colour = _RANK_COLOURS[idx] if idx < len(_RANK_COLOURS) else "#6B7280"
    return ft.Container(
        width=28 * scale,
        height=28 * scale,
        bgcolor=colour,
        border_radius=14 * scale,
        alignment=ft.Alignment.CENTER,
        content=ft.Text(
            str(rank) if rank is not None else "—",
            size=13 * scale,
            color="#FFFFFF",
            font_family="Inter",
            weight=ft.FontWeight.W_800,
            no_wrap=True,
        ),
    )


def _store_icon(scale: float) -> ft.Container:
    """Small store/building icon used in buyer rows."""
    return ft.Container(
        width=44 * scale,
        height=44 * scale,
        bgcolor="#265304",
        border_radius=12 * scale,
        alignment=ft.Alignment.CENTER,
        content=ft.Icon(
            ft.Icons.STORE,
            size=26 * scale,
            color="#FFFFFF",
        ),
    )


def _buyer_row(
    scale: float,
    rank: int | None,
    buyer: buyer_details.Buyer,
    on_tap: Callable[[ft.ControlEvent], None],
    *,
    compact: bool = False,
    wrap_details: bool = False,
) -> ft.Container:
    """Single saved buyer result card row."""
    return ft.Container(
        bgcolor="#D9D9D9",
        border_radius=28 * scale,
        padding=ft.Padding.symmetric(
            horizontal=(10 if compact else 12) * scale,
            vertical=(8 if compact else 10) * scale,
        ),
        shadow=history.shadow(scale, blur=5),
        on_click=on_tap,
        content=ft.Row(
            spacing=8 * scale,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            controls=[
                _rank_badge(scale, rank),
                _store_icon(scale),
                ft.Column(
                    expand=True,
                    spacing=3 * scale,
                    controls=[
                        ft.Text(
                            buyer.name,
                            size=(14 if compact else 15) * scale,
                            color="#043108",
                            font_family="Inter",
                            weight=ft.FontWeight.W_800,
                            no_wrap=not wrap_details,
                            overflow=(
                                None
                                if wrap_details
                                else ft.TextOverflow.ELLIPSIS
                            ),
                        ),
                        ft.Row(
                            spacing=4 * scale,
                            vertical_alignment=ft.CrossAxisAlignment.CENTER,
                            controls=[
                                ft.Icon(
                                    ft.Icons.LOCATION_ON,
                                    size=14 * scale,
                                    color="#347500",
                                ),
                                ft.Text(
                                    f"{buyer.location} – {buyer.distance}",
                                    size=(11 if compact else 12) * scale,
                                    color="#31562C",
                                    font_family="Inter",
                                    no_wrap=not wrap_details,
                                    overflow=(
                                        None
                                        if wrap_details
                                        else ft.TextOverflow.ELLIPSIS
                                    ),
                                    expand=True,
                                ),
                            ],
                        ),
                        ft.Row(
                            spacing=4 * scale,
                            vertical_alignment=ft.CrossAxisAlignment.CENTER,
                            controls=[
                                ft.Icon(
                                    ft.Icons.PAYMENTS,
                                    size=14 * scale,
                                    color="#347500",
                                ),
                                ft.Text(
                                    buyer.payment,
                                    size=(11 if compact else 12) * scale,
                                    color="#31562C",
                                    font_family="Inter",
                                    no_wrap=not wrap_details,
                                    overflow=(
                                        None
                                        if wrap_details
                                        else ft.TextOverflow.ELLIPSIS
                                    ),
                                    expand=True,
                                ),
                            ],
                        ),
                    ],
                ),
                ft.Icon(
                    ft.Icons.CHEVRON_RIGHT,
                    size=22 * scale,
                    color="#347500",
                ),
            ],
        ),
    )


def _history_buyer_rank(
    record: comparison_records.ComparisonRecord,
    buyer: buyer_details.Buyer,
    index: int,
) -> int | None:
    if buyer.comparison_rank is not None:
        return buyer.comparison_rank
    if record.top_buyer == "Ranking incomplete":
        return None
    return index + 1


def _harvest_summary_card(
    scale: float,
    record: comparison_records.ComparisonRecord,
    *,
    compact: bool = False,
    allow_wrapping: bool = False,
) -> ft.Container:
    """Card showing the crop, quantity, location, and date of the comparison."""
    image_size = (72 if compact else 82) * scale
    return ft.Container(
        bgcolor="#D9D9D9",
        border_radius=28 * scale,
        padding=(8 if compact else 10) * scale,
        shadow=history.shadow(scale, blur=5),
        content=ft.Row(
            spacing=10 * scale,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            controls=[
                ft.Image(
                    src=PALAY_IMAGE,
                    width=image_size,
                    height=image_size,
                    fit=ft.BoxFit.COVER,
                    border_radius=18 * scale,
                ),
                ft.Column(
                    expand=True,
                    spacing=5 * scale,
                    controls=[
                        ft.Text(
                            f"{record.crop} – {record.quantity_label}",
                            size=(15 if compact else 17) * scale,
                            color="#043108",
                            font_family="Inter",
                            weight=ft.FontWeight.W_800,
                            no_wrap=not allow_wrapping,
                            overflow=(
                                None
                                if allow_wrapping
                                else ft.TextOverflow.ELLIPSIS
                            ),
                        ),
                        ft.Row(
                            spacing=4 * scale,
                            vertical_alignment=ft.CrossAxisAlignment.CENTER,
                            controls=[
                                ft.Icon(
                                    ft.Icons.LOCATION_ON,
                                    size=15 * scale,
                                    color="#347500",
                                ),
                                ft.Text(
                                    record.location,
                                    size=(12 if compact else 13) * scale,
                                    color="#31562C",
                                    font_family="Inter",
                                    no_wrap=not allow_wrapping,
                                    overflow=(
                                        None
                                        if allow_wrapping
                                        else ft.TextOverflow.ELLIPSIS
                                    ),
                                    expand=True,
                                ),
                            ],
                        ),
                        ft.Row(
                            spacing=4 * scale,
                            vertical_alignment=ft.CrossAxisAlignment.CENTER,
                            controls=[
                                ft.Icon(
                                    ft.Icons.CALENDAR_MONTH,
                                    size=15 * scale,
                                    color="#347500",
                                ),
                                ft.Text(
                                    record.date_label,
                                    size=(12 if compact else 13) * scale,
                                    color="#31562C",
                                    font_family="Inter",
                                    no_wrap=not allow_wrapping,
                                ),
                            ],
                        ),
                    ],
                ),
            ],
        ),
    )


def _new_comparison_button(
    scale: float,
    on_new: Callable[[ft.ControlEvent], None],
    *,
    width: float,
) -> ft.Container:
    return ft.Container(
        width=width,
        height=50 * scale,
        bgcolor="#265304",
        border=ft.Border.all(scale, "#FFFFFF"),
        border_radius=28 * scale,
        alignment=ft.Alignment.CENTER,
        shadow=history.shadow(scale, blur=8, offset_y=4),
        on_click=on_new,
        content=ft.Row(
            alignment=ft.MainAxisAlignment.CENTER,
            spacing=10 * scale,
            controls=[
                ft.Icon(
                    ft.Icons.REFRESH,
                    size=21 * scale,
                    color="#FFFFFF",
                ),
                ft.Text(
                    "New Comparison",
                    size=17 * scale,
                    color="#FFFFFF",
                    font_family="Inter",
                    weight=ft.FontWeight.W_700,
                    no_wrap=True,
                ),
            ],
        ),
    )


# ---------------------------------------------------------------------------
# Mobile layout
# ---------------------------------------------------------------------------

def mobile_screen(
    scale: float,
    record: comparison_records.ComparisonRecord,
    buyers: tuple[buyer_details.Buyer, ...],
    on_back: Callable[[ft.ControlEvent], None],
    on_new: Callable[[ft.ControlEvent], None],
    on_view_buyer: Callable[[buyer_details.Buyer], None],
    on_home: Callable[[ft.ControlEvent], None] | None = None,
    on_settings: Callable[[ft.ControlEvent], None] | None = None,
) -> ft.Stack:
    panel_width = 363 * scale
    panel_height = 590 * scale

    def tap_buyer(b: buyer_details.Buyer) -> Callable[[ft.ControlEvent], None]:
        def _handler(e: ft.ControlEvent) -> None:
            on_view_buyer(b)
        return _handler

    buyer_rows: list[ft.Control] = (
        [
            _buyer_row(
                scale,
                _history_buyer_rank(record, b, rank),
                b,
                tap_buyer(b),
                compact=True,
            )
            for rank, b in enumerate(buyers)
        ]
        if buyers
        else [
            ft.Text(
                "Trader details are currently unavailable for this comparison.",
                size=12 * scale,
                color="#FFFFFF",
                font_family="Inter",
            )
        ]
    )

    return ft.Stack(
        width=FRAME_WIDTH * scale,
        height=FRAME_HEIGHT * scale,
        clip_behavior=ft.ClipBehavior.HARD_EDGE,
        controls=[
            # Back button
            ft.Container(
                left=12 * scale,
                top=62 * scale,
                width=42 * scale,
                height=36 * scale,
                on_click=on_back,
                content=ft.Image(
                    src=history.BACK_ASSET,
                    fit=ft.BoxFit.CONTAIN,
                ),
            ),
            # Brand
            *history.mobile_brand(scale),
            # Main glass panel
            ft.Container(
                left=15 * scale,
                top=166 * scale,
                width=panel_width,
                height=panel_height,
                bgcolor="#4D0A0C07",
                border=ft.Border.all(scale, "#1CFFFFFF"),
                border_radius=40 * scale,
                blur=ft.Blur(12.5 * scale, 12.5 * scale),
                shadow=history.shadow(scale),
                padding=10 * scale,
                content=ft.Column(
                    expand=True,
                    spacing=4 * scale,
                    controls=[
                        ft.Column(
                            expand=True,
                            spacing=6 * scale,
                            scroll=ft.ScrollMode.AUTO,
                            controls=[
                                # --- Comparison Details heading ---
                                ft.Row(
                                    spacing=8 * scale,
                                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                                    controls=[
                                        ft.Icon(
                                            ft.Icons.BAR_CHART,
                                            size=22 * scale,
                                            color="#FFFFFF",
                                        ),
                                        ft.Text(
                                            "Comparison Details",
                                            size=19 * scale,
                                            color="#FFFFFF",
                                            font_family="Inter",
                                            weight=ft.FontWeight.W_800,
                                            no_wrap=True,
                                        ),
                                    ],
                                ),
                                ft.Text(
                                    "View the results of your previous comparison.",
                                    size=11 * scale,
                                    color="#FFFFFF",
                                    font_family="Inter",
                                    max_lines=2,
                                ),
                                _harvest_summary_card(scale, record, compact=True),
                                # --- Top Ranked Buyers heading ---
                                ft.Row(
                                    spacing=8 * scale,
                                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                                    controls=[
                                        ft.Icon(
                                            ft.Icons.EMOJI_EVENTS,
                                            size=22 * scale,
                                            color="#FFFFFF",
                                        ),
                                        ft.Column(
                                            spacing=1 * scale,
                                            controls=[
                                                ft.Text(
                                                    (
                                                        "Comparison Buyers"
                                                        if record.top_buyer
                                                        == "Ranking incomplete"
                                                        else "Top Ranked Buyers"
                                                    ),
                                                    size=16 * scale,
                                                    color="#FFFFFF",
                                                    font_family="Inter",
                                                    weight=ft.FontWeight.W_800,
                                                    no_wrap=True,
                                                ),
                                                ft.Text(
                                                    (
                                                        "Ranking unavailable for this comparison"
                                                        if record.top_buyer
                                                        == "Ranking incomplete"
                                                        else "Based on your preferences and AHP evaluation"
                                                    ),
                                                    size=9 * scale,
                                                    color="#FFFFFF",
                                                    font_family="Inter",
                                                    max_lines=2,
                                                ),
                                            ],
                                        ),
                                    ],
                                ),
                                *buyer_rows,
                            ],
                        ),
                        # New Comparison button (pinned at bottom of panel)
                        ft.Container(
                            alignment=ft.Alignment.CENTER,
                            padding=ft.Padding.only(top=2 * scale),
                            content=_new_comparison_button(
                                scale,
                                on_new,
                                width=230 * scale,
                            ),
                        ),
                    ],
                ),
            ),
            # Bottom navigation (History active)
            ft.Container(
                left=31.5 * scale,
                top=774 * scale,
                content=history.bottom_navigation(
                    scale,
                    active="History",
                    on_home=on_home,
                ),
            ),
        ],
    )


# ---------------------------------------------------------------------------
# Desktop layout
# ---------------------------------------------------------------------------

def desktop_screen(
    width: float,
    height: float,
    record: comparison_records.ComparisonRecord,
    buyers: tuple[buyer_details.Buyer, ...],
    on_back: Callable[[ft.ControlEvent], None],
    on_new: Callable[[ft.ControlEvent], None],
    on_view_buyer: Callable[[buyer_details.Buyer], None],
    on_home: Callable[[ft.ControlEvent], None] | None = None,
    on_settings: Callable[[ft.ControlEvent], None] | None = None,
) -> ft.Stack:
    from . import ai_assistant as assistant

    landscape = width > height
    compact_landscape = width > height and width < 1000
    scale = assistant.clamp(
        min(width / 1366, height / 900),
        0.45 if width > height else 0.72,
        1.12,
    )
    side_margin = assistant.clamp(width * 0.05, 28, 84)
    content_width = width - 2 * side_margin
    header = assistant.desktop_header(
        scale,
        on_back,
        active="History",
        on_home=on_home,
        on_settings=on_settings,
        width=1000 if compact_landscape else width,
    )
    header_height = (
        138 if width < 1000 and not compact_landscape else 78
    ) * scale
    panel_top_min = 20 * scale + header_height + 20 * scale
    available_height = max(260 * scale, height - panel_top_min - 16 * scale)
    panel_width = screen_common.desktop_panel_width(
        width,
        height,
        content_width,
        scale,
    )
    panel_height_scale = (
        720
        if width >= 1000 and landscape and height < 800
        else 640
    )
    panel_height = min(panel_height_scale * scale, available_height)
    panel_top = max((height - panel_height) / 2, panel_top_min)
    panel_top = min(panel_top, max(panel_top_min, height - panel_height - 16 * scale))

    def tap_buyer(b: buyer_details.Buyer) -> Callable[[ft.ControlEvent], None]:
        def _handler(e: ft.ControlEvent) -> None:
            on_view_buyer(b)
        return _handler

    buyer_rows: list[ft.Control] = (
        [
            _buyer_row(
                scale,
                _history_buyer_rank(record, b, rank),
                b,
                tap_buyer(b),
                compact=compact_landscape,
                wrap_details=landscape,
            )
            for rank, b in enumerate(buyers)
        ]
        if buyers
        else [
            ft.Text(
                "Trader details are currently unavailable for this comparison.",
                size=13 * scale,
                color="#FFFFFF",
                font_family="Inter",
            )
        ]
    )

    left_col_width = panel_width * 0.42 - 28 * scale

    content = ft.Column(
        expand=True,
        spacing=14 * scale,
        scroll=ft.ScrollMode.AUTO,
        controls=[
            # Header row
            ft.Row(
                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                controls=[
                    ft.Column(
                        spacing=3 * scale,
                        controls=[
                            ft.Text(
                                "Comparison Details",
                                size=28 * scale,
                                color="#FFFFFF",
                                font_family="Inter",
                                weight=ft.FontWeight.W_800,
                            ),
                            ft.Text(
                                "View the results of your previous comparison.",
                                size=14 * scale,
                                color="#FFFFFF",
                                font_family="Inter",
                            ),
                        ],
                    ),
                ],
            ),
            # Two-column body
            ft.Row(
                spacing=16 * scale,
                vertical_alignment=ft.CrossAxisAlignment.START,
                controls=[
                    # Left: harvest summary + new comparison button
                    ft.Container(
                        width=left_col_width,
                        content=ft.Column(
                            spacing=12 * scale,
                            controls=[
                                ft.Row(
                                    spacing=8 * scale,
                                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                                    controls=[
                                        ft.Icon(
                                            ft.Icons.BAR_CHART,
                                            size=22 * scale,
                                            color="#FFFFFF",
                                        ),
                                        ft.Text(
                                            "Your Harvest",
                                            size=18 * scale,
                                            color="#FFFFFF",
                                            font_family="Inter",
                                            weight=ft.FontWeight.W_800,
                                        ),
                                    ],
                                ),
                                _harvest_summary_card(
                                    scale,
                                    record,
                                    allow_wrapping=landscape,
                                ),
                                _new_comparison_button(
                                    scale,
                                    on_new,
                                    width=left_col_width,
                                ),
                            ],
                        ),
                    ),
                    # Right: ranked buyers
                    ft.Column(
                        expand=True,
                        spacing=10 * scale,
                        controls=[
                            ft.Row(
                                spacing=8 * scale,
                                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                                controls=[
                                    ft.Icon(
                                        ft.Icons.EMOJI_EVENTS,
                                        size=22 * scale,
                                        color="#FFFFFF",
                                    ),
                                    ft.Column(
                                        spacing=2 * scale,
                                        controls=[
                                            ft.Text(
                                                (
                                                    "Comparison Buyers"
                                                    if record.top_buyer
                                                    == "Ranking incomplete"
                                                    else "Top Ranked Buyers"
                                                ),
                                                size=18 * scale,
                                                color="#FFFFFF",
                                                font_family="Inter",
                                                weight=ft.FontWeight.W_800,
                                            ),
                                            ft.Text(
                                                (
                                                    "Ranking unavailable for this comparison"
                                                    if record.top_buyer
                                                    == "Ranking incomplete"
                                                    else "Based on your preferences and AHP evaluation"
                                                ),
                                                size=11 * scale,
                                                color="#FFFFFF",
                                                font_family="Inter",
                                            ),
                                        ],
                                    ),
                                ],
                            ),
                            *buyer_rows,
                        ],
                    ),
                ],
            ),
        ],
    )

    return ft.Stack(
        width=width,
        height=height,
        clip_behavior=ft.ClipBehavior.NONE,
        controls=[
            ft.Container(
                left=side_margin,
                top=20 * scale,
                width=content_width,
                content=header,
            ),
            ft.Container(
                left=(width - panel_width) / 2,
                top=panel_top,
                width=panel_width,
                height=panel_height,
                bgcolor="#4D0A0C07",
                border=ft.Border.all(
                    scale,
                    ft.Colors.with_opacity(0.14, "#FFFFFF"),
                ),
                border_radius=40 * scale,
                blur=ft.Blur(18 * scale, 18 * scale),
                clip_behavior=ft.ClipBehavior.HARD_EDGE,
                shadow=history.shadow(scale, blur=18, offset_y=8),
                padding=28 * scale,
                content=content,
            ),
        ],
    )


# ---------------------------------------------------------------------------
# Standalone main
# ---------------------------------------------------------------------------

def main(page: ft.Page) -> None:
    from . import buyer_contact
    from . import buyer_screen_common as screen_common
    from . import history_buyer_details

    screen_common.configure_page(page)

    # Use the first sample record (oldest → newest: index 0 = Nov 10)
    record = comparison_records.newest_first(comparison_records.SAMPLE_COMPARISONS)[0]
    buyers = buyer_details.BUYERS
    state: dict[str, object] = {"view": "details", "buyer": None}

    def on_back(_e: ft.ControlEvent) -> None:
        screen_common.show_feedback(
            page,
            "Back navigation is available when opened from History.",
        )

    def on_new(_e: ft.ControlEvent) -> None:
        screen_common.show_feedback(
            page,
            "Start Comparing is a frontend preview and isn't connected yet.",
        )

    def on_view_buyer(b: buyer_details.Buyer) -> None:
        state["buyer"] = b
        state["view"] = "buyer"
        render()

    def on_back_to_details(_e: ft.ControlEvent) -> None:
        state["view"] = "details"
        render()

    def on_home(_e: ft.ControlEvent) -> None:
        screen_common.show_feedback(
            page,
            "Home navigation is a frontend preview and isn't connected yet.",
        )

    def on_settings(_e: ft.ControlEvent) -> None:
        screen_common.show_feedback(
            page,
            "Settings is a frontend preview and isn't connected yet.",
        )

    def on_contact(_e: ft.ControlEvent) -> None:
        state["view"] = "contact"
        render()

    def on_back_to_buyer(_e: ft.ControlEvent) -> None:
        state["view"] = "buyer"
        render()

    def on_call(_e: ft.ControlEvent) -> None:
        screen_common.show_feedback(page, "This sample number can't place calls.")

    root = ft.Container(expand=True, padding=0)
    page.add(root)

    def render(_e: ft.ControlEvent | None = None) -> None:
        width = page.width or FRAME_WIDTH
        height = page.height or FRAME_HEIGHT
        current_buyer = state.get("buyer") or buyers[0]

        if width < MOBILE_BREAKPOINT and height >= width:
            scale = min(
                width / FRAME_WIDTH,
                height / FRAME_HEIGHT,
                1.15,
            )
            if state["view"] == "contact":
                screen = buyer_contact.mobile_screen(
                    scale,
                    current_buyer,
                    on_back_to_buyer,
                    on_call,
                    on_settings,
                    on_home,
                    active="History",
                )
            elif state["view"] == "buyer":
                screen = history_buyer_details.mobile_screen(
                    scale,
                    current_buyer,
                    on_back_to_details,
                    on_contact,
                    on_home=on_home,
                    on_settings=on_settings,
                )
            else:
                screen = mobile_screen(
                    scale,
                    record,
                    buyers,
                    on_back,
                    on_new,
                    on_view_buyer,
                    on_home=on_home,
                    on_settings=on_settings,
                )
            layout = screen_common.mobile_background(width, height, scale, screen)
        else:
            if state["view"] == "contact":
                screen = buyer_contact.desktop_screen(
                    width,
                    height,
                    current_buyer,
                    on_back_to_buyer,
                    on_call,
                    on_settings,
                    on_home,
                    active="History",
                )
            elif state["view"] == "buyer":
                screen = history_buyer_details.desktop_screen(
                    width,
                    height,
                    current_buyer,
                    on_back_to_details,
                    on_contact,
                    on_home=on_home,
                    on_settings=on_settings,
                )
            else:
                screen = desktop_screen(
                    width,
                    height,
                    record,
                    buyers,
                    on_back,
                    on_new,
                    on_view_buyer,
                    on_home=on_home,
                    on_settings=on_settings,
                )
            layout = screen_common.desktop_background(width, height, screen)

        root.content = layout
        page.update()

    page.on_resize = render
    render()


if __name__ == "__main__":
    ft.run(main, assets_dir=str(Path(__file__).resolve().parent / "assets"))

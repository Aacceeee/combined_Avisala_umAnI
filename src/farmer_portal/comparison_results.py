from __future__ import annotations

from collections.abc import Callable, Sequence
from pathlib import Path

import flet as ft
import ai_assistant as assistant
import app_settings
import buyer_contact
import buyer_details
import buyer_screen_common as screen_common


MOBILE_BREAKPOINT = 720
DESKTOP_GRID_BREAKPOINT = 1100
PALAY_IMAGE = "harvest_details/palay_thumbnail.png"


def _sample_badge(scale: float) -> ft.Container:
    return ft.Container(
        bgcolor="#E7EFDF",
        border_radius=14 * scale,
        padding=ft.Padding.symmetric(
            horizontal=8 * scale,
            vertical=4 * scale,
        ),
        content=ft.Text(
            "SAMPLE RESULTS",
            size=9 * scale,
            color="#265304",
            font_family="Inter",
            weight=ft.FontWeight.W_800,
            no_wrap=True,
        ),
    )


def _rank_badge(
    scale: float,
    rank: int,
    *,
    size: float = 30,
) -> ft.Container:
    colors = ("#FFC900", "#77776D", "#A45614")
    text_color = "#173C15" if rank == 1 else "#FFFFFF"
    return ft.Container(
        width=size * scale,
        height=size * scale,
        bgcolor=colors[rank - 1],
        border_radius=size * scale / 2,
        alignment=ft.Alignment.CENTER,
        shadow=assistant.shadow(scale, blur=4, offset_y=3),
        content=ft.Text(
            str(rank),
            size=15 * scale,
            color=text_color,
            font_family="Inter",
            weight=ft.FontWeight.W_800,
        ),
    )


def _detail_button(
    scale: float,
    *,
    on_click: Callable[[ft.ControlEvent], None],
    desktop: bool,
    width: float,
) -> ft.Container:
    return ft.Container(
        width=width,
        height=(44 if desktop else 54) * scale,
        bgcolor="#A7C6A0",
        border_radius=24 * scale,
        alignment=ft.Alignment.CENTER,
        shadow=assistant.shadow(scale, blur=4, offset_y=3),
        on_click=on_click,
        content=ft.Row(
            alignment=ft.MainAxisAlignment.CENTER,
            spacing=3 * scale,
            controls=[
                ft.Text(
                    "View Details" if desktop else "View Full\nDetails",
                    size=(12 if desktop else 9) * scale,
                    color="#043108",
                    font_family="Inter",
                    weight=ft.FontWeight.W_800,
                    text_align=ft.TextAlign.CENTER,
                    max_lines=2,
                    expand=True,
                ),
                ft.Icon(
                    ft.Icons.CHEVRON_RIGHT,
                    size=16 * scale,
                    color="#265304",
                ),
            ],
        ),
    )


def _buyer_row(
    scale: float,
    buyer: buyer_details.Buyer,
    rank: int,
    *,
    width: float,
    on_details: Callable[[ft.ControlEvent], None],
    desktop: bool = False,
) -> ft.Container:
    image_size = (82 if desktop else 58) * scale
    return ft.Container(
        width=width,
        height=(102 if desktop else 82) * scale,
        bgcolor="#D9D9D9",
        border_radius=28 * scale,
        padding=(12 if desktop else 10) * scale,
        shadow=assistant.shadow(scale, blur=6, offset_y=4),
        content=ft.Row(
            spacing=(10 if desktop else 8) * scale,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            controls=[
                _rank_badge(
                    scale,
                    rank,
                    size=34 if desktop else 30,
                ),
                ft.Image(
                    src=PALAY_IMAGE,
                    width=image_size,
                    height=image_size,
                    fit=ft.BoxFit.COVER,
                    border_radius=17 * scale,
                ),
                ft.Column(
                    expand=True,
                    spacing=3 * scale,
                    controls=[
                        ft.Text(
                            buyer.name,
                            size=(17 if desktop else 14) * scale,
                            color="#043108",
                            font_family="Inter",
                            weight=ft.FontWeight.W_800,
                            no_wrap=True,
                            overflow=ft.TextOverflow.ELLIPSIS,
                        ),
                        ft.Row(
                            spacing=4 * scale,
                            controls=[
                                ft.Icon(
                                    ft.Icons.LOCATION_ON,
                                    size=(16 if desktop else 14) * scale,
                                    color="#347500",
                                ),
                                ft.Text(
                                    f"{buyer.location} · {buyer.distance}",
                                    expand=True,
                                    size=(13 if desktop else 10) * scale,
                                    color="#31562C",
                                    font_family="Inter",
                                    max_lines=2,
                                    overflow=ft.TextOverflow.ELLIPSIS,
                                ),
                            ],
                        ),
                        ft.Row(
                            spacing=4 * scale,
                            controls=[
                                ft.Icon(
                                    ft.Icons.PAYMENT,
                                    size=(15 if desktop else 13) * scale,
                                    color="#347500",
                                ),
                                ft.Text(
                                    buyer.payment,
                                    expand=True,
                                    size=(12 if desktop else 10) * scale,
                                    color="#31562C",
                                    font_family="Inter",
                                    no_wrap=True,
                                    overflow=ft.TextOverflow.ELLIPSIS,
                                ),
                            ],
                        ),
                    ],
                ),
                _detail_button(
                    scale,
                    on_click=on_details,
                    desktop=desktop,
                    width=(78 if desktop else 60) * scale,
                ),
            ],
        ),
    )


def _buyer_desktop_card(
    scale: float,
    buyer: buyer_details.Buyer,
    rank: int,
    *,
    width: float,
    on_details: Callable[[ft.ControlEvent], None],
) -> ft.Container:
    return ft.Container(
        width=width,
        height=344 * scale,
        bgcolor="#D9D9D9",
        border_radius=30 * scale,
        padding=16 * scale,
        shadow=assistant.shadow(scale, blur=7, offset_y=4),
        content=ft.Column(
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            spacing=11 * scale,
            controls=[
                ft.Row(
                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                    controls=[
                        _rank_badge(scale, rank),
                        ft.Text(
                            "TOP MATCH" if rank == 1 else f"RANK {rank}",
                            size=10 * scale,
                            color="#31562C",
                            font_family="Inter",
                            weight=ft.FontWeight.W_800,
                        ),
                    ],
                ),
                ft.Image(
                    src=PALAY_IMAGE,
                    width=92 * scale,
                    height=92 * scale,
                    fit=ft.BoxFit.COVER,
                    border_radius=22 * scale,
                ),
                ft.Text(
                    buyer.name,
                    size=19 * scale,
                    color="#043108",
                    font_family="Inter",
                    weight=ft.FontWeight.W_800,
                    no_wrap=True,
                ),
                ft.Row(
                    alignment=ft.MainAxisAlignment.CENTER,
                    spacing=5 * scale,
                    controls=[
                        ft.Icon(
                            ft.Icons.LOCATION_ON,
                            size=17 * scale,
                            color="#347500",
                        ),
                        ft.Text(
                            f"{buyer.location} · {buyer.distance}",
                            size=12 * scale,
                            color="#31562C",
                            font_family="Inter",
                            text_align=ft.TextAlign.CENTER,
                            max_lines=2,
                        ),
                    ],
                ),
                ft.Row(
                    alignment=ft.MainAxisAlignment.CENTER,
                    spacing=6 * scale,
                    controls=[
                        ft.Icon(
                            ft.Icons.PAYMENT,
                            size=17 * scale,
                            color="#347500",
                        ),
                        ft.Text(
                            buyer.payment,
                            size=12 * scale,
                            color="#31562C",
                            font_family="Inter",
                            text_align=ft.TextAlign.CENTER,
                            max_lines=1,
                            overflow=ft.TextOverflow.ELLIPSIS,
                        ),
                    ],
                ),
                _detail_button(
                    scale,
                    on_click=on_details,
                    desktop=True,
                    width=width - 48 * scale,
                ),
            ],
        ),
    )


def _results_heading(scale: float) -> ft.Column:
    return ft.Column(
        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
        spacing=4 * scale,
        controls=[
            ft.Icon(
                ft.Icons.EMOJI_EVENTS,
                size=42 * scale,
                color="#F5A000",
                shadows=[assistant.shadow(scale, blur=5, offset_y=4)],
            ),
            ft.Text(
                "Here are your top buyers!",
                size=22 * scale,
                color="#FFFFFF",
                font_family="Inter",
                weight=ft.FontWeight.W_800,
                text_align=ft.TextAlign.CENTER,
            ),
            ft.Text(
                "Ranked against your confirmed preferences.",
                size=13 * scale,
                color="#FFFFFF",
                font_family="Inter",
                text_align=ft.TextAlign.CENTER,
                max_lines=2,
            ),
            _sample_badge(scale),
        ],
    )


def _new_comparison_button(
    scale: float,
    on_click: Callable[[ft.ControlEvent], None],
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
        shadow=assistant.shadow(scale, blur=8, offset_y=4),
        on_click=on_click,
        content=ft.Row(
            alignment=ft.MainAxisAlignment.CENTER,
            spacing=10 * scale,
            controls=[
                ft.Icon(
                    ft.Icons.AUTORENEW,
                    size=25 * scale,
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


def mobile_screen(
    scale: float,
    on_details: Callable[[buyer_details.Buyer], Callable[[ft.ControlEvent], None]],
    on_back: Callable[[ft.ControlEvent], None],
    on_new_comparison: Callable[[ft.ControlEvent], None],
    on_settings: Callable[[ft.ControlEvent], None] | None = None,
    on_home: Callable[[ft.ControlEvent], None] | None = None,
    buyers: Sequence[buyer_details.Buyer] | None = None,
) -> ft.Stack:
    eligible_buyers = tuple(buyer for buyer in (buyer_details.BUYERS if buyers is None else buyers) if buyer.verified)
    panel_height = min(484 * scale, (150 + 95 * len(eligible_buyers)) * scale)
    return ft.Stack(
        width=screen_common.FRAME_WIDTH * scale,
        height=screen_common.FRAME_HEIGHT * scale,
        clip_behavior=ft.ClipBehavior.HARD_EDGE,
        controls=[
            ft.Container(
                left=12 * scale,
                top=62 * scale,
                width=42 * scale,
                height=36 * scale,
                on_click=on_back,
                content=ft.Image(
                    src=assistant.BACK_ASSET,
                    fit=ft.BoxFit.CONTAIN,
                ),
            ),
            *assistant.mobile_brand(scale),
            ft.Container(
                left=15 * scale,
                top=194 * scale,
                width=363 * scale,
                height=panel_height,
                bgcolor="#4D0A0C07",
                border=ft.Border.all(scale, "#1CFFFFFF"),
                border_radius=40 * scale,
                blur=ft.Blur(12.5 * scale, 12.5 * scale),
                shadow=assistant.shadow(scale),
                padding=13 * scale,
                content=ft.Column(
                    expand=True,
                    horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                    spacing=8 * scale,
                    scroll=ft.ScrollMode.AUTO,
                    controls=[
                        _results_heading(scale),
                        *[
                            _buyer_row(
                                scale,
                                buyer,
                                rank,
                                width=333 * scale,
                                on_details=on_details(buyer),
                            )
                            for rank, buyer in enumerate(
                                eligible_buyers,
                                start=1,
                            )
                        ],
                        _new_comparison_button(
                            scale,
                            on_new_comparison,
                            width=250 * scale,
                        ),
                    ],
                ),
            ),
            ft.Container(
                left=31.5 * scale,
                top=774 * scale,
                content=assistant.bottom_navigation(
                    scale,
                    active="Home",
                    on_home=on_home,
                    on_settings=on_settings,
                ),
            ),
        ],
    )


def desktop_screen(
    width: float,
    height: float,
    on_details: Callable[[buyer_details.Buyer], Callable[[ft.ControlEvent], None]],
    on_back: Callable[[ft.ControlEvent], None],
    on_new_comparison: Callable[[ft.ControlEvent], None],
    on_settings: Callable[[ft.ControlEvent], None] | None = None,
    on_home: Callable[[ft.ControlEvent], None] | None = None,
    buyers: Sequence[buyer_details.Buyer] | None = None,
) -> ft.Stack:
    eligible_buyers = tuple(buyer for buyer in (buyer_details.BUYERS if buyers is None else buyers) if buyer.verified)
    scale = assistant.clamp(min(width / 1366, height / 900), 0.72, 1.12)
    side_margin = assistant.clamp(width * 0.05, 28, 84)
    content_width = width - 2 * side_margin
    header = assistant.desktop_header(
        scale,
        on_back,
        on_home=on_home,
        on_settings=on_settings,
        width=width,
    )
    header_height = (138 if width < 1000 else 78) * scale
    panel_top_min = 20 * scale + header_height + 20 * scale
    available_height = max(280 * scale, height - panel_top_min - 16 * scale)
    panel_width = min(content_width, 1200 * scale)
    if width >= DESKTOP_GRID_BREAKPOINT:
        content_height = (190 if not eligible_buyers else 540) * scale
    else:
        content_height = (150 + 105 * len(eligible_buyers)) * scale
    panel_height = min(660 * scale, content_height, available_height)
    panel_top = max((height - panel_height) / 2, panel_top_min)
    panel_top = min(
        panel_top,
        max(panel_top_min, height - panel_height - 16 * scale),
    )
    inner_width = panel_width - 56 * scale
    if width >= DESKTOP_GRID_BREAKPOINT:
        card_width = (inner_width - 28 * scale) / 3
        results: ft.Control = ft.Row(
            alignment=ft.MainAxisAlignment.CENTER,
            spacing=14 * scale,
            controls=[
                _buyer_desktop_card(
                    scale,
                    buyer,
                    rank,
                    width=card_width,
                    on_details=on_details(buyer),
                )
                for rank, buyer in enumerate(eligible_buyers, start=1)
            ],
        )
    else:
        results = ft.Column(
            spacing=9 * scale,
            controls=[
                _buyer_row(
                    scale,
                    buyer,
                    rank,
                    width=inner_width,
                    on_details=on_details(buyer),
                    desktop=True,
                )
                for rank, buyer in enumerate(eligible_buyers, start=1)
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
                shadow=assistant.shadow(scale, blur=18, offset_y=8),
                padding=28 * scale,
                content=ft.Column(
                    horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                    spacing=12 * scale,
                    scroll=ft.ScrollMode.AUTO,
                    controls=[
                        _results_heading(scale),
                        results,
                        _new_comparison_button(
                            scale,
                            on_new_comparison,
                            width=300 * scale,
                        ),
                    ],
                ),
            ),
        ],
    )


def main(page: ft.Page, *, eligible_buyers: Sequence[buyer_details.Buyer] | None = None,
         on_back_callback=None) -> None:
    screen_common.configure_page(page)
    available_buyers = tuple(b for b in (buyer_details.BUYERS if eligible_buyers is None else eligible_buyers) if b.verified)
    state = {"view": "results", "buyer": available_buyers[0] if available_buyers else None}

    def show_results(_event: ft.ControlEvent | None = None) -> None:
        state["view"] = "results"
        render()

    def show_details(_event: ft.ControlEvent | None = None) -> None:
        state["view"] = "details"
        render()

    def show_contact(_event: ft.ControlEvent | None = None) -> None:
        state["view"] = "contact"
        render()

    def show_settings(_event: ft.ControlEvent | None = None) -> None:
        state["view"] = "settings"
        render()

    def on_back(_event: ft.ControlEvent) -> None:
        if on_back_callback is not None:
            on_back_callback(_event)
            return
        screen_common.show_feedback(
            page,
            "Back navigation is available when results are opened "
            "from the comparison flow.",
        )

    def on_contact(_event: ft.ControlEvent) -> None:
        show_contact()

    def on_call(_event: ft.ControlEvent) -> None:
        screen_common.show_feedback(
            page,
            "This sample number can't place calls.",
        )

    def on_settings_action(label: str) -> Callable[[ft.ControlEvent], None]:
        def show_preview(_event: ft.ControlEvent) -> None:
            screen_common.show_feedback(
                page,
                f"{label} is a frontend preview and isn't connected yet.",
            )

        return show_preview

    def on_new_comparison(_event: ft.ControlEvent) -> None:
        screen_common.show_feedback(
            page,
            "New comparison setup isn't connected in this preview yet.",
        )

    def on_details(buyer: buyer_details.Buyer) -> Callable[[ft.ControlEvent], None]:
        def open_details(_event: ft.ControlEvent) -> None:
            state["buyer"] = buyer
            state["view"] = "details"
            render()

        return open_details

    root = ft.Container(expand=True, padding=0)
    page.add(root)

    def render(_event: ft.ControlEvent | None = None) -> None:
        width = page.width or screen_common.FRAME_WIDTH
        height = page.height or screen_common.FRAME_HEIGHT
        if width < MOBILE_BREAKPOINT:
            scale = min(
                width / screen_common.FRAME_WIDTH,
                height / screen_common.FRAME_HEIGHT,
                1.15,
            )
            if state["view"] == "details":
                screen = buyer_details.mobile_screen(
                    scale,
                    state["buyer"],
                    show_results,
                    on_contact,
                    show_settings,
                    show_results,
                )
            elif state["view"] == "contact":
                screen = buyer_contact.mobile_screen(
                    scale,
                    state["buyer"],
                    show_details,
                    on_call,
                    show_settings,
                    show_results,
                )
            elif state["view"] == "settings":
                screen = app_settings.mobile_screen(
                    scale,
                    on_settings_action,
                    show_results,
                )
            else:
                screen = mobile_screen(
                    scale,
                    on_details,
                    on_back,
                    on_new_comparison,
                    show_settings,
                    show_results,
                )
            layout = screen_common.mobile_background(
                width,
                height,
                scale,
                screen,
            )
        else:
            if state["view"] == "details":
                screen = buyer_details.desktop_screen(
                    width,
                    height,
                    state["buyer"],
                    show_results,
                    on_contact,
                    show_settings,
                    show_results,
                )
            elif state["view"] == "contact":
                screen = buyer_contact.desktop_screen(
                    width,
                    height,
                    state["buyer"],
                    show_details,
                    on_call,
                    show_settings,
                    show_results,
                )
            elif state["view"] == "settings":
                screen = app_settings.desktop_screen(
                    width,
                    height,
                    on_settings_action,
                    show_results,
                )
            else:
                screen = desktop_screen(
                    width,
                    height,
                    on_details,
                    on_back,
                    on_new_comparison,
                    show_settings,
                    show_results,
                )
            layout = screen_common.desktop_background(width, height, screen)
        root.content = layout
        page.update()

    page.on_resize = render
    render()


if __name__ == "__main__":
    ft.run(main, assets_dir=str(Path(__file__).resolve().parent / "assets"))

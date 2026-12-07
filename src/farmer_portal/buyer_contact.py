from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import flet as ft
from . import ai_assistant as assistant
from . import buyer_details
from . import buyer_screen_common as screen_common


MOBILE_BREAKPOINT = 720


def _sample_badge(scale: float) -> ft.Container:
    return ft.Container(
        bgcolor="#E7EFDF",
        border_radius=14 * scale,
        padding=ft.Padding.symmetric(
            horizontal=8 * scale,
            vertical=4 * scale,
        ),
        content=ft.Text(
            "SAMPLE CONTACT",
            size=9 * scale,
            color="#265304",
            font_family="Inter",
            weight=ft.FontWeight.W_800,
            no_wrap=True,
        ),
    )


def _phone_button(
    scale: float,
    label: str,
    icon: ft.Icons,
    on_click: Callable[[ft.ControlEvent], None],
    *,
    primary: bool,
    width: float,
) -> ft.Container:
    return ft.Container(
        width=width,
        height=46 * scale,
        bgcolor="#265304" if primary else "#434543",
        border=ft.Border.all(scale, "#FFFFFF" if primary else "#777A75"),
        border_radius=28 * scale,
        alignment=ft.Alignment.CENTER,
        shadow=assistant.shadow(scale, blur=6, offset_y=4),
        on_click=on_click,
        content=ft.Row(
            alignment=ft.MainAxisAlignment.CENTER,
            spacing=8 * scale,
            controls=[
                ft.Icon(icon, size=20 * scale, color="#FFFFFF"),
                ft.Text(
                    label,
                    size=16 * scale,
                    color="#FFFFFF",
                    font_family="Inter",
                    weight=ft.FontWeight.W_700,
                    no_wrap=True,
                ),
            ],
        ),
    )


def _contact_panel(
    scale: float,
    buyer: buyer_details.Buyer,
    on_cancel: Callable[[ft.ControlEvent], None],
    on_call: Callable[[ft.ControlEvent], None],
    *,
    width: float,
    desktop: bool,
    max_height: float | None = None,
) -> ft.Container:
    pad = (32 if desktop else 22) * scale
    title_size = (28 if desktop else 22) * scale
    number_size = (34 if desktop else 25) * scale
    helper_size = (15 if desktop else 12) * scale
    button_width = (150 if desktop else 108) * scale
    return ft.Container(
        width=width,
        height=max_height,
        bgcolor="#4D0A0C07",
        border=ft.Border.all(
            scale,
            ft.Colors.with_opacity(0.14, "#FFFFFF"),
        ),
        border_radius=40 * scale,
        blur=ft.Blur(16 * scale, 16 * scale),
        clip_behavior=ft.ClipBehavior.HARD_EDGE,
        shadow=assistant.shadow(scale, blur=18, offset_y=8),
        padding=pad,
        content=ft.Column(
            alignment=ft.MainAxisAlignment.CENTER,
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            spacing=(16 if desktop else 12) * scale,
            scroll=ft.ScrollMode.AUTO,
            controls=[
                ft.Container(
                    width=52 * scale,
                    height=52 * scale,
                    bgcolor="#DCE8D5",
                    border_radius=26 * scale,
                    alignment=ft.Alignment.CENTER,
                    shadow=assistant.shadow(scale),
                    content=ft.Icon(
                        ft.Icons.PHONE,
                        size=28 * scale,
                        color="#265304",
                    ),
                ),
                ft.Text(
                    f"Contact {buyer.name}",
                    size=title_size,
                    color="#FFFFFF",
                    font_family="Inter",
                    weight=ft.FontWeight.W_800,
                    text_align=ft.TextAlign.CENTER,
                    no_wrap=True,
                    overflow=ft.TextOverflow.ELLIPSIS,
                ),
                *(
                    [_sample_badge(scale)]
                    if buyer.is_sample
                    else []
                ),
                ft.Container(
                    width=(640 if desktop else None),
                    height=(116 if desktop else 106) * scale,
                    bgcolor="#D9D9D9",
                    border_radius=48 * scale,
                    alignment=ft.Alignment.CENTER,
                    shadow=assistant.shadow(scale, blur=8, offset_y=5),
                    content=ft.Column(
                        alignment=ft.MainAxisAlignment.CENTER,
                        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                        spacing=5 * scale,
                        controls=[
                            ft.Text(
                                buyer.phone_number or "No contact number provided",
                                size=number_size,
                                color="#043108",
                                font_family="Inter",
                                weight=ft.FontWeight.W_800,
                                no_wrap=True,
                            ),
                            ft.Text(
                                (
                                    "Example buyer contact number"
                                    if buyer.is_sample
                                    else "Buyer contact number"
                                ),
                                size=helper_size,
                                color="#4F534E",
                                font_family="Inter",
                                text_align=ft.TextAlign.CENTER,
                            ),
                        ],
                    ),
                ),
                ft.Container(
                    width=(640 if desktop else None),
                    height=1 * scale,
                    bgcolor="#B7B7B0",
                ),
                ft.Row(
                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                    width=(640 if desktop else None),
                    controls=[
                        _phone_button(
                            scale,
                            "Cancel",
                            ft.Icons.CLOSE,
                            on_cancel,
                            primary=False,
                            width=button_width,
                        ),
                        _phone_button(
                            scale,
                            "Call",
                            ft.Icons.PHONE,
                            on_call,
                            primary=True,
                            width=button_width,
                        ),
                    ],
                ),
                ft.Container(
                    width=(600 if desktop else None),
                    content=ft.Row(
                        alignment=ft.MainAxisAlignment.CENTER,
                        vertical_alignment=ft.CrossAxisAlignment.START,
                        spacing=10 * scale,
                        controls=[
                            ft.Icon(
                                ft.Icons.INFO,
                                size=21 * scale,
                                color="#FFFFFF",
                            ),
                            ft.Text(
                                (
                                    "This is a demo number. When real buyer "
                                    "contact details are connected, you can call "
                                    "to ask about price and arrangements."
                                    if buyer.is_sample
                                    else "Use this number to contact the buyer "
                                    "about price and arrangements."
                                ),
                                expand=True,
                                size=(14 if desktop else 12) * scale,
                                color="#FFFFFF",
                                font_family="Inter",
                                italic=True,
                                text_align=ft.TextAlign.LEFT,
                                max_lines=3,
                            ),
                        ],
                    ),
                ),
            ],
        ),
    )


def mobile_screen(
    scale: float,
    buyer: buyer_details.Buyer,
    on_cancel: Callable[[ft.ControlEvent], None],
    on_call: Callable[[ft.ControlEvent], None],
    on_settings: Callable[[ft.ControlEvent], None] | None = None,
    on_home: Callable[[ft.ControlEvent], None] | None = None,
    *,
    active: str = "Home",
) -> ft.Stack:
    return ft.Stack(
        width=screen_common.FRAME_WIDTH * scale,
        height=screen_common.FRAME_HEIGHT * scale,
        clip_behavior=ft.ClipBehavior.HARD_EDGE,
        controls=[
            *assistant.mobile_brand(scale),
            ft.Container(
                left=15 * scale,
                top=176 * scale,
                content=_contact_panel(
                    scale,
                    buyer,
                    on_cancel,
                    on_call,
                    width=363 * scale,
                    desktop=False,
                ),
            ),
            ft.Container(
                left=31.5 * scale,
                top=774 * scale,
                content=assistant.bottom_navigation(
                    scale,
                    active=active,
                    on_home=on_home,
                    on_settings=on_settings,
                ),
            ),
        ],
    )


def desktop_screen(
    width: float,
    height: float,
    buyer: buyer_details.Buyer,
    on_cancel: Callable[[ft.ControlEvent], None],
    on_call: Callable[[ft.ControlEvent], None],
    on_settings: Callable[[ft.ControlEvent], None] | None = None,
    on_home: Callable[[ft.ControlEvent], None] | None = None,
    *,
    active: str = "Home",
) -> ft.Stack:
    scale = assistant.clamp(min(width / 1366, height / 900), 0.72, 1.12)
    side_margin = assistant.clamp(width * 0.05, 28, 84)
    content_width = width - 2 * side_margin
    header = assistant.desktop_header(
        scale,
        on_cancel,
        active=active,
        on_home=on_home,
        on_settings=on_settings,
        width=width,
    )
    header_height = (138 if width < 1000 else 78) * scale
    panel_top_min = 20 * scale + header_height + 20 * scale
    available_height = max(240 * scale, height - panel_top_min - 16 * scale)
    panel_width = min(content_width, 940 * scale)
    natural_height = 510 * scale
    constrained_height = (
        available_height if natural_height > available_height else None
    )
    rendered_height = min(natural_height, available_height)
    panel_top = max((height - rendered_height) / 2, panel_top_min)
    panel_top = min(
        panel_top,
        max(panel_top_min, height - rendered_height - 16 * scale),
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
                content=_contact_panel(
                    scale,
                    buyer,
                    on_cancel,
                    on_call,
                    width=panel_width,
                    desktop=True,
                    max_height=constrained_height,
                ),
            ),
        ],
    )


def main(page: ft.Page) -> None:
    screen_common.configure_page(page)
    buyer = buyer_details.BUYERS[0]

    def show_details(_event: ft.ControlEvent) -> None:
        screen_common.show_feedback(
            page,
            "Open this contact preview from Buyer Details to return there.",
        )

    def on_call(_event: ft.ControlEvent) -> None:
        screen_common.show_feedback(
            page,
            "This sample number can't place calls.",
        )

    def on_settings(_event: ft.ControlEvent) -> None:
        screen_common.show_feedback(page, "Settings preview is not connected.")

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
            screen = mobile_screen(
                scale, buyer, show_details, on_call, on_settings
            )
            layout = screen_common.mobile_background(
                width, height, scale, screen
            )
        else:
            screen = desktop_screen(
                width, height, buyer, show_details, on_call, on_settings
            )
            layout = screen_common.desktop_background(width, height, screen)
        root.content = layout
        page.update()

    page.on_resize = render
    render()


if __name__ == "__main__":
    ft.run(main, assets_dir=str(Path(__file__).resolve().parent / "assets"))

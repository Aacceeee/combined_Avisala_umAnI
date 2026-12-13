from __future__ import annotations

"""
history_buyer_details.py
------------------------
Buyer Details screen accessed from the Comparison History flow.
Identical visual design to buyer_details.py but:
  - Bottom nav shows "History" as active (not "Home")
  - on_back returns to history_comparison_details
  - Clicking Contact Buyer opens buyer_contact with "History" active
"""

from collections.abc import Callable
from pathlib import Path

import flet as ft
from . import comparison_history as history
from . import buyer_details
from . import ai_assistant as assistant
from . import buyer_screen_common as screen_common


FRAME_WIDTH = 393
FRAME_HEIGHT = 852
MOBILE_BREAKPOINT = 720


# ---------------------------------------------------------------------------
# Mobile layout
# ---------------------------------------------------------------------------

def mobile_screen(
    scale: float,
    buyer: buyer_details.Buyer,
    on_back: Callable[[ft.ControlEvent], None],
    on_contact: Callable[[ft.ControlEvent], None],
    on_home: Callable[[ft.ControlEvent], None] | None = None,
    on_settings: Callable[[ft.ControlEvent], None] | None = None,
) -> ft.Stack:
    panel_width = 363 * scale
    panel_height = 590 * scale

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
                            spacing=4 * scale,
                            scroll=ft.ScrollMode.AUTO,
                            controls=[
                                ft.Row(
                                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                                    controls=[
                                        ft.Row(
                                            spacing=8 * scale,
                                            vertical_alignment=ft.CrossAxisAlignment.CENTER,
                                            controls=[
                                                ft.Icon(
                                                    ft.Icons.PEOPLE,
                                                    size=22 * scale,
                                                    color="#FFFFFF",
                                                ),
                                                ft.Text(
                                                    "Buyer Details",
                                                    size=20 * scale,
                                                    color="#FFFFFF",
                                                    font_family="Inter",
                                                    weight=ft.FontWeight.W_800,
                                                    no_wrap=True,
                                                ),
                                            ],
                                        ),
                                        *(
                                            [buyer_details._sample_badge(scale)]
                                            if buyer.is_sample
                                            else []
                                        ),
                                    ],
                                ),
                                ft.Text(
                                    "View verified information about this buyer.",
                                    size=11 * scale,
                                    color="#FFFFFF",
                                    font_family="Inter",
                                    max_lines=2,
                                ),
                                buyer_details._buyer_profile_card(
                                    scale, buyer, desktop=False
                                ),
                                buyer_details._offer_card(scale, buyer, compact=True),
                                buyer_details._payment_requirements_card(
                                    scale,
                                    buyer,
                                    compact=True,
                                ),
                                buyer_details._distance_card(scale, buyer, compact=True),
                                buyer_details._status_card(scale, buyer, compact=True),
                            ],
                        ),
                        # Contact Buyer button (pinned at bottom of panel)
                        ft.Container(
                            alignment=ft.Alignment.CENTER,
                            padding=ft.Padding.only(top=2 * scale),
                            content=buyer_details._contact_button(
                                scale,
                                on_contact,
                                width=230 * scale,
                            ),
                        ),
                    ],
                ),
            ),
            # Bottom navigation — History active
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
    buyer: buyer_details.Buyer,
    on_back: Callable[[ft.ControlEvent], None],
    on_contact: Callable[[ft.ControlEvent], None],
    on_home: Callable[[ft.ControlEvent], None] | None = None,
    on_settings: Callable[[ft.ControlEvent], None] | None = None,
) -> ft.Stack:
    compact_landscape = width > height and width < 1000
    landscape = width > height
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
        700
        if width >= 1000 and width > height and height < 800
        else 620
    )
    panel_height = min(panel_height_scale * scale, available_height)
    panel_top = max((height - panel_height) / 2, panel_top_min)
    panel_top = min(
        panel_top,
        max(panel_top_min, height - panel_height - 16 * scale),
    )
    inner_width = panel_width - 56 * scale

    content = ft.Column(
        expand=True,
        spacing=12 * scale,
        scroll=ft.ScrollMode.AUTO,
        controls=[
            ft.Row(
                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                controls=[
                    ft.Column(
                        spacing=3 * scale,
                        controls=[
                            ft.Row(
                                spacing=8 * scale,
                                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                                controls=[
                                    ft.Icon(
                                        ft.Icons.PEOPLE,
                                        size=26 * scale,
                                        color="#FFFFFF",
                                    ),
                                    ft.Text(
                                        "Buyer Details",
                                        size=28 * scale,
                                        color="#FFFFFF",
                                        font_family="Inter",
                                        weight=ft.FontWeight.W_800,
                                    ),
                                ],
                            ),
                            ft.Text(
                                "View verified information about this buyer.",
                                size=14 * scale,
                                color="#FFFFFF",
                                font_family="Inter",
                            ),
                        ],
                    ),
                    *(
                        [buyer_details._sample_badge(scale)]
                        if buyer.is_sample
                        else []
                    ),
                ],
            ),
            buyer_details._buyer_profile_card(
                scale,
                buyer,
                desktop=True,
                allow_wrapping=landscape,
            ),
            ft.Row(
                spacing=12 * scale,
                controls=[
                    ft.Container(
                        width=inner_width * 0.43,
                        content=buyer_details._offer_card(
                            scale,
                            buyer,
                            allow_wrapping=landscape,
                        ),
                    ),
                    ft.Container(
                        expand=True,
                        content=buyer_details._payment_requirements_card(
                            scale,
                            buyer,
                            allow_wrapping=landscape,
                        ),
                    ),
                ],
            ),
            ft.Row(
                spacing=12 * scale,
                controls=[
                    ft.Container(
                        expand=True,
                        content=buyer_details._distance_card(scale, buyer),
                    ),
                    ft.Container(
                        expand=True,
                        content=buyer_details._status_card(
                            scale,
                            buyer,
                            allow_wrapping=landscape,
                        ),
                    ),
                ],
            ),
            ft.Container(
                alignment=ft.Alignment.CENTER,
                content=buyer_details._contact_button(
                    scale,
                    on_contact,
                    width=270 * scale,
                ),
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
# Standalone main (runs this screen directly for preview)
# ---------------------------------------------------------------------------

def main(page: ft.Page) -> None:
    from . import buyer_contact

    screen_common.configure_page(page)
    buyer = buyer_details.BUYERS[0]
    state = {"view": "buyer"}

    def on_back(_e: ft.ControlEvent) -> None:
        screen_common.show_feedback(
            page,
            "Back returns to Comparison Details when opened from History.",
        )

    def on_contact(_e: ft.ControlEvent) -> None:
        state["view"] = "contact"
        render()

    def on_back_to_buyer(_e: ft.ControlEvent) -> None:
        state["view"] = "buyer"
        render()

    def on_call(_e: ft.ControlEvent) -> None:
        screen_common.show_feedback(page, "This sample number can't place calls.")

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

    root = ft.Container(expand=True, padding=0)
    page.add(root)

    def render(_e: ft.ControlEvent | None = None) -> None:
        width = page.width or FRAME_WIDTH
        height = page.height or FRAME_HEIGHT

        if width < MOBILE_BREAKPOINT and height >= width:
            scale = min(
                width / FRAME_WIDTH,
                height / FRAME_HEIGHT,
                1.15,
            )
            if state["view"] == "contact":
                screen = buyer_contact.mobile_screen(
                    scale,
                    buyer,
                    on_back_to_buyer,
                    on_call,
                    on_settings,
                    on_home,
                    active="History",
                )
            else:
                screen = mobile_screen(
                    scale,
                    buyer,
                    on_back,
                    on_contact,
                    on_home=on_home,
                    on_settings=on_settings,
                )
            layout = screen_common.mobile_background(width, height, scale, screen)
        else:
            if state["view"] == "contact":
                screen = buyer_contact.desktop_screen(
                    width,
                    height,
                    buyer,
                    on_back_to_buyer,
                    on_call,
                    on_settings,
                    on_home,
                    active="History",
                )
            else:
                screen = desktop_screen(
                    width,
                    height,
                    buyer,
                    on_back,
                    on_contact,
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

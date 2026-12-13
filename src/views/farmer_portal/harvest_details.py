from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from pathlib import Path

import flet as ft
import services.validation

from .navigation_palette import (
    NAV_ACTIVE,
    NAV_BORDER,
    NAV_MUTED,
    NAV_RAISED,
    NAV_SURFACE,
    NAV_TEXT,
)


FRAME_WIDTH = 393
FRAME_HEIGHT = 852
MOBILE_BREAKPOINT = 720
DESKTOP_PANEL_HEIGHT = 486

BACKGROUND_ASSET = "login_background.png"
WORDMARK_ASSET = "farmer_dashboard/dashboard_logo.png"
BRAND_MARK_ASSET = "farmer_dashboard/dashboard_logo_mark.png"
BACK_ASSET = "register/register_back.svg"
HARVEST_ICON_ASSET = "harvest_details/harvest_icon.svg"
INFO_ICON_ASSET = "harvest_details/info_icon.svg"
PALAY_ASSET = "harvest_details/palay_thumbnail.png"
ARROW_ASSET = "farmer_dashboard/dashboard_arrow.svg"
HOME_ICON_ASSET = "farmer_dashboard/dashboard_home_icon.svg"
HISTORY_ICON_ASSET = "farmer_dashboard/dashboard_history_tab.svg"
PROFILE_ICON_ASSET = "farmer_dashboard/dashboard_profile_icon.svg"
SETTINGS_ICON_ASSET = "farmer_dashboard/dashboard_settings_icon.svg"
NAV_RULE_ASSET = "farmer_dashboard/dashboard_nav_divider.svg"


@dataclass
class HarvestFormState:
    quantity: str = ""


def clamp(value: float, lower: float, upper: float) -> float:
    return min(max(value, lower), upper)


def positioned(
    control: ft.Control,
    x: float,
    y: float,
    width: float,
    height: float,
    scale: float,
) -> ft.Container:
    return ft.Container(
        left=x * scale,
        top=y * scale,
        width=width * scale,
        height=height * scale,
        padding=0,
        content=control,
    )


def shadow(scale: float, *, blur: float = 4, offset_y: float = 4) -> ft.BoxShadow:
    return ft.BoxShadow(
        color=ft.Colors.with_opacity(0.25, ft.Colors.BLACK),
        blur_radius=blur * scale,
        offset=ft.Offset(0, offset_y * scale),
    )


def text_layer(
    text: str,
    x: float,
    y: float,
    width: float,
    height: float,
    scale: float,
    *,
    size: float,
    color: str = "#FFFFFF",
    weight: ft.FontWeight = ft.FontWeight.W_400,
    align: ft.TextAlign = ft.TextAlign.LEFT,
    italic: bool = False,
    no_wrap: bool = True,
    max_lines: int = 1,
) -> ft.Container:
    return positioned(
        ft.Container(
            alignment=(
                ft.Alignment.CENTER_LEFT
                if align == ft.TextAlign.LEFT
                else ft.Alignment.CENTER
            ),
            content=ft.Text(
                text,
                expand=True,
                size=size * scale,
                color=color,
                font_family="Inter",
                weight=weight,
                italic=italic,
                no_wrap=no_wrap,
                max_lines=max_lines,
                text_align=align,
                style=ft.TextStyle(shadow=shadow(scale)),
            ),
        ),
        x,
        y,
        width,
        height,
        scale,
    )


def image_layer(
    asset: str,
    x: float,
    y: float,
    width: float,
    height: float,
    scale: float,
    *,
    fit: ft.BoxFit = ft.BoxFit.CONTAIN,
) -> ft.Container:
    return positioned(
        ft.Image(
            src=asset,
            width=width * scale,
            height=height * scale,
            fit=fit,
        ),
        x,
        y,
        width,
        height,
        scale,
    )


def background_glow() -> ft.RadialGradient:
    return ft.RadialGradient(
        colors=[
            ft.Colors.with_opacity(0.16, "#A9CF41"),
            ft.Colors.with_opacity(0.08, "#A9CF41"),
            ft.Colors.with_opacity(0, "#A9CF41"),
        ],
        stops=[0, 0.58, 1],
        center=ft.Alignment(0, -0.28),
        radius=1.55,
    )


def build_mobile_brand(scale: float) -> list[ft.Control]:
    return [
        image_layer(WORDMARK_ASSET, 176, 28, 143, 173, scale, fit=ft.BoxFit.COVER),
        image_layer(
            BRAND_MARK_ASSET,
            75,
            61,
            95,
            83,
            scale,
            fit=ft.BoxFit.COVER,
        ),
        text_layer(
            "Smarter Choices for Every Palay Harvest.",
            16,
            146,
            361,
            22,
            scale,
            size=13,
            weight=ft.FontWeight.W_800,
            align=ft.TextAlign.CENTER,
            italic=True,
        ),
    ]


def build_mobile_back(
    scale: float,
    on_back: Callable[[ft.ControlEvent], None] | None = None,
) -> ft.Container:
    return positioned(
        ft.Container(
            on_click=on_back,
            content=ft.Image(
                src=BACK_ASSET,
                width=42 * scale,
                height=36 * scale,
                fit=ft.BoxFit.CONTAIN,
            ),
        ),
        10,
        61,
        42,
        36,
        scale,
    )


def glass_panel(
    width: float,
    height: float,
    *,
    radius: float,
    scale: float,
    padding: float = 0,
) -> ft.Container:
    return ft.Container(
        width=width,
        height=height,
        bgcolor="#4D0A0C07",
        border=ft.Border.all(
            scale,
            ft.Colors.with_opacity(0.12, "#FFFFFF"),
        ),
        border_radius=radius * scale,
        blur=ft.Blur(12.5 * scale, 12.5 * scale),
        shadow=shadow(scale, blur=10, offset_y=6),
        padding=padding,
    )


def build_mobile_navigation(
    scale: float,
    *,
    on_home: Callable[[ft.ControlEvent], None] | None = None,
    on_history: Callable[[ft.ControlEvent], None] | None = None,
    on_profile: Callable[[ft.ControlEvent], None] | None = None,
    on_settings: Callable[[ft.ControlEvent], None] | None = None,
) -> ft.Container:
    items = [
        ("Home", HOME_ICON_ASSET, True, on_home),
        ("History", HISTORY_ICON_ASSET, False, on_history),
        ("Profile", PROFILE_ICON_ASSET, False, on_profile),
        ("Settings", SETTINGS_ICON_ASSET, False, on_settings),
    ]
    return positioned(
        ft.Container(
            width=330 * scale,
            height=60 * scale,
            bgcolor=NAV_SURFACE,
            border=ft.Border.all(scale, NAV_BORDER),
            border_radius=40 * scale,
            shadow=shadow(scale),
            content=ft.Row(
                alignment=ft.MainAxisAlignment.SPACE_EVENLY,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                controls=[
                    ft.Container(
                        width=64 * scale,
                        height=54 * scale,
                        bgcolor=NAV_RAISED if active else None,
                        border_radius=28 * scale,
                        alignment=ft.Alignment.CENTER,
                        on_click=on_click,
                        content=ft.Column(
                            spacing=1 * scale,
                            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                            alignment=ft.MainAxisAlignment.CENTER,
                            controls=[
                                ft.Image(
                                    src=icon,
                                    width=19 * scale,
                                    height=19 * scale,
                                    fit=ft.BoxFit.CONTAIN,
                                    color=NAV_ACTIVE if active else NAV_MUTED,
                                    color_blend_mode=ft.BlendMode.SRC_IN,
                                ),
                                ft.Text(
                                    label,
                                    size=12 * scale,
                                    color=NAV_ACTIVE if active else NAV_MUTED,
                                    font_family="Inter",
                                    weight=ft.FontWeight.W_600,
                                    no_wrap=True,
                                ),
                                ft.Image(
                                    src=NAV_RULE_ASSET if active else "",
                                    width=45 * scale,
                                    height=2 * scale,
                                    fit=ft.BoxFit.FILL,
                                    color=NAV_ACTIVE if active else None,
                                    color_blend_mode=ft.BlendMode.SRC_IN if active else None,
                                )
                                if active
                                else ft.Container(
                                    width=45 * scale,
                                    height=2 * scale,
                                ),
                            ],
                        ),
                    )
                    for label, icon, active, on_click in items
                ],
            ),
        ),
        32,
        774,
        330,
        60,
        scale,
    )


def build_mobile_harvest(
    scale: float,
    state: HarvestFormState,
    on_next: Callable[[ft.ControlEvent], None],
    on_quantity_change: Callable[[ft.ControlEvent], None],
    *,
    on_back: Callable[[ft.ControlEvent], None] | None = None,
    on_home: Callable[[ft.ControlEvent], None] | None = None,
    on_history: Callable[[ft.ControlEvent], None] | None = None,
    on_profile: Callable[[ft.ControlEvent], None] | None = None,
    on_settings: Callable[[ft.ControlEvent], None] | None = None,
) -> ft.Stack:
    layers: list[ft.Control] = [
        build_mobile_back(scale, on_back),
        *build_mobile_brand(scale),
        positioned(
            glass_panel(363 * scale, 456 * scale, radius=40, scale=scale),
            15,
            212,
            363,
            456,
            scale,
        ),
        image_layer(HARVEST_ICON_ASSET, 39, 221, 54, 46, scale),
        text_layer(
            "Your Harvest Details",
            97,
            226,
            265,
            26,
            scale,
            size=20,
            weight=ft.FontWeight.W_800,
        ),
        text_layer(
            "Tell us about your harvest",
            99,
            250,
            254,
            19,
            scale,
            size=13,
        ),
        positioned(
            ft.Container(
                width=328 * scale,
                height=60 * scale,
                bgcolor="#D9D9D9",
                border_radius=20 * scale,
                shadow=shadow(scale),
                padding=ft.Padding.symmetric(horizontal=9 * scale),
                content=ft.Row(
                    spacing=17 * scale,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    controls=[
                        ft.Container(
                            width=56 * scale,
                            height=53 * scale,
                            border_radius=20 * scale,
                            clip_behavior=ft.ClipBehavior.HARD_EDGE,
                            content=ft.Image(
                                src=PALAY_ASSET,
                                width=56 * scale,
                                height=53 * scale,
                                fit=ft.BoxFit.COVER,
                            ),
                        ),
                        ft.Text(
                            "Palay Harvest",
                            size=16 * scale,
                            color="#043108",
                            font_family="Inter",
                            weight=ft.FontWeight.W_800,
                            no_wrap=True,
                            style=ft.TextStyle(shadow=shadow(scale)),
                        ),
                    ],
                ),
            ),
            32,
            289,
            328,
            60,
            scale,
        ),
        text_layer(
            "Harvest Quantity (kg)",
            33,
            357,
            260,
            24,
            scale,
            size=16,
            weight=ft.FontWeight.W_800,
        ),
        positioned(
            ft.Container(
                width=328 * scale,
                height=60 * scale,
                bgcolor="#D9D9D9",
                border_radius=20 * scale,
                shadow=shadow(scale),
                padding=ft.Padding.symmetric(horizontal=12 * scale),
                content=ft.Row(
                    spacing=8 * scale,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    controls=[
                        ft.TextField(
                            value=state.quantity,
                            expand=True,
                            height=42 * scale,
                            keyboard_type=ft.KeyboardType.NUMBER,
                            input_filter=ft.InputFilter(
                                allow=True,
                                regex_string=r"[0-9.-]",
                            ),
                            hint_text="Enter quantity...",
                            hint_style=ft.TextStyle(
                                size=16 * scale,
                                color="#5E6C5F",
                                font_family="Inter",
                                weight=ft.FontWeight.W_500,
                            ),
                            text_style=ft.TextStyle(
                                size=16 * scale,
                                color="#043108",
                                font_family="Inter",
                            ),
                            text_vertical_align=ft.VerticalAlignment.CENTER,
                            cursor_color="#336A09",
                            border=ft.InputBorder.NONE,
                            content_padding=0,
                            filled=False,
                            dense=True,
                            on_change=on_quantity_change,
                            on_submit=on_next,
                        ),
                        ft.Text(
                            "kg",
                            size=16 * scale,
                            color="#043108",
                            font_family="Inter",
                            weight=ft.FontWeight.W_800,
                            no_wrap=True,
                        ),
                    ],
                ),
            ),
            32,
            384,
            328,
            60,
            scale,
        ),
        positioned(
            ft.Container(
                width=328 * scale,
                height=49 * scale,
                bgcolor="#D9D9D9",
                border_radius=20 * scale,
                shadow=shadow(scale),
                padding=ft.Padding.symmetric(horizontal=25 * scale),
                content=ft.Row(
                    spacing=19 * scale,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    controls=[
                        ft.Image(
                            src=INFO_ICON_ASSET,
                            width=20 * scale,
                            height=20 * scale,
                            fit=ft.BoxFit.CONTAIN,
                        ),
                        ft.Text(
                            "This helps us find buyers who can accept "
                            "your harvest quantity.",
                            expand=True,
                            size=12 * scale,
                            color="#434543",
                            font_family="Inter",
                            italic=True,
                            max_lines=2,
                        ),
                    ],
                ),
            ),
            32,
            462,
            328,
            49,
            scale,
        ),
        positioned(
            ft.Container(
                width=284 * scale,
                height=48 * scale,
                bgcolor="#265304",
                border=ft.Border.all(scale, "#FFFFFF"),
                border_radius=24 * scale,
                shadow=shadow(scale),
                content=ft.Row(
                    alignment=ft.MainAxisAlignment.CENTER,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    spacing=9 * scale,
                    controls=[
                        ft.Text(
                            "Next",
                            size=18 * scale,
                            color="#FFFFFF",
                            font_family="Inter",
                            weight=ft.FontWeight.W_600,
                            no_wrap=True,
                            style=ft.TextStyle(shadow=shadow(scale)),
                        ),
                        ft.Image(
                            src=ARROW_ASSET,
                            width=23 * scale,
                            height=15 * scale,
                            fit=ft.BoxFit.CONTAIN,
                        ),
                    ],
                ),
                on_click=on_next,
            ),
            55,
            564,
            284,
            48,
            scale,
        ),
        build_mobile_navigation(
            scale,
            on_home=on_home,
            on_history=on_history,
            on_profile=on_profile,
            on_settings=on_settings,
        ),
    ]
    return ft.Stack(
        width=FRAME_WIDTH * scale,
        height=FRAME_HEIGHT * scale,
        clip_behavior=ft.ClipBehavior.HARD_EDGE,
        controls=layers,
    )


def build_desktop_brand(scale: float) -> ft.Control:
    wordmark_width = 180 * scale
    wordmark_height = 54 * scale
    wordmark = ft.Container(
        width=wordmark_width,
        height=wordmark_height,
        clip_behavior=ft.ClipBehavior.HARD_EDGE,
        content=ft.Stack(
            width=wordmark_width,
            height=wordmark_height,
            clip_behavior=ft.ClipBehavior.HARD_EDGE,
            controls=[
                ft.Image(
                    src=WORDMARK_ASSET,
                    left=0,
                    top=-80 * scale,
                    width=wordmark_width,
                    height=218 * scale,
                    fit=ft.BoxFit.FILL,
                )
            ],
        ),
    )
    return ft.Column(
        spacing=0,
        controls=[
            ft.Row(
                spacing=10 * scale,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                controls=[
                    ft.Image(
                        src=BRAND_MARK_ASSET,
                        width=54 * scale,
                        height=47 * scale,
                        fit=ft.BoxFit.CONTAIN,
                    ),
                    wordmark,
                ],
            ),
            ft.Text(
                "Smarter Choices for Every Palay Harvest.",
                size=12 * scale,
                color="#FFFFFF",
                font_family="Inter",
                weight=ft.FontWeight.W_800,
                italic=True,
                no_wrap=True,
                style=ft.TextStyle(shadow=shadow(scale)),
            ),
        ],
    )


def desktop_nav_item(
    label: str,
    icon_asset: str,
    scale: float,
    *,
    selected: bool = False,
    on_click: Callable[[ft.ControlEvent], None] | None = None,
) -> ft.Container:
    return ft.Container(
        on_click=on_click,
        border_radius=16 * scale,
        bgcolor=NAV_ACTIVE if selected else None,
        padding=ft.Padding.symmetric(
            horizontal=11 * scale,
            vertical=9 * scale,
        ),
        content=ft.Row(
            spacing=8 * scale,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            controls=[
                ft.Image(
                    src=icon_asset,
                    width=19 * scale,
                    height=19 * scale,
                    fit=ft.BoxFit.CONTAIN,
                    color=NAV_TEXT if selected else NAV_MUTED,
                    color_blend_mode=ft.BlendMode.SRC_IN,
                ),
                ft.Text(
                    label,
                    size=14 * scale,
                    color=NAV_TEXT if selected else NAV_MUTED,
                    font_family="Inter",
                    weight=ft.FontWeight.W_600,
                    no_wrap=True,
                ),
            ],
        ),
    )


def desktop_navigation(
    scale: float,
    *,
    on_home: Callable[[ft.ControlEvent], None] | None = None,
    on_history: Callable[[ft.ControlEvent], None] | None = None,
    on_profile: Callable[[ft.ControlEvent], None] | None = None,
    on_settings: Callable[[ft.ControlEvent], None] | None = None,
) -> ft.Container:
    return ft.Container(
        bgcolor=NAV_SURFACE,
        border=ft.Border.all(scale, NAV_BORDER),
        border_radius=24 * scale,
        blur=ft.Blur(12 * scale, 12 * scale),
        padding=6 * scale,
        content=ft.Row(
            spacing=3 * scale,
            controls=[
                desktop_nav_item(
                    "Home",
                    HOME_ICON_ASSET,
                    scale,
                    selected=True,
                    on_click=on_home,
                ),
                desktop_nav_item(
                    "History",
                    HISTORY_ICON_ASSET,
                    scale,
                    on_click=on_history,
                ),
                desktop_nav_item(
                    "Profile",
                    PROFILE_ICON_ASSET,
                    scale,
                    on_click=on_profile,
                ),
                desktop_nav_item(
                    "Settings",
                    SETTINGS_ICON_ASSET,
                    scale,
                    on_click=on_settings,
                ),
            ],
        ),
    )


def desktop_header(
    width: float,
    scale: float,
    *,
    on_back: Callable[[ft.ControlEvent], None] | None = None,
    on_home: Callable[[ft.ControlEvent], None] | None = None,
    on_history: Callable[[ft.ControlEvent], None] | None = None,
    on_profile: Callable[[ft.ControlEvent], None] | None = None,
    on_settings: Callable[[ft.ControlEvent], None] | None = None,
) -> ft.Control:
    back = ft.Container(
        width=42 * scale,
        height=36 * scale,
        on_click=on_back,
        content=ft.Image(
            src=BACK_ASSET,
            width=42 * scale,
            height=36 * scale,
            fit=ft.BoxFit.CONTAIN,
        ),
    )
    brand = build_desktop_brand(scale)
    if width >= 1060:
        return ft.Row(
            spacing=16 * scale,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            controls=[
                back,
                brand,
                ft.Container(expand=True),
                desktop_navigation(
                    scale,
                    on_home=on_home,
                    on_history=on_history,
                    on_profile=on_profile,
                    on_settings=on_settings,
                ),
            ],
        )
    return ft.Column(
        spacing=14 * scale,
        controls=[
            ft.Row(
                spacing=16 * scale,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                controls=[back, brand],
            ),
            ft.Container(
                alignment=ft.Alignment.CENTER,
                content=desktop_navigation(
                    scale,
                    on_home=on_home,
                    on_history=on_history,
                    on_profile=on_profile,
                    on_settings=on_settings,
                ),
            ),
        ],
    )


def desktop_heading(scale: float) -> ft.Row:
    return ft.Row(
        spacing=14 * scale,
        vertical_alignment=ft.CrossAxisAlignment.CENTER,
        controls=[
            ft.Image(
                src=HARVEST_ICON_ASSET,
                width=54 * scale,
                height=46 * scale,
                fit=ft.BoxFit.CONTAIN,
            ),
            ft.Column(
                spacing=2 * scale,
                controls=[
                    ft.Text(
                        "Your Harvest Details",
                        size=24 * scale,
                        color="#FFFFFF",
                        font_family="Inter",
                        weight=ft.FontWeight.W_800,
                        no_wrap=True,
                        style=ft.TextStyle(shadow=shadow(scale)),
                    ),
                    ft.Text(
                        "Tell us about your harvest",
                        size=15 * scale,
                        color="#FFFFFF",
                        font_family="Inter",
                        weight=ft.FontWeight.W_400,
                        no_wrap=True,
                        style=ft.TextStyle(shadow=shadow(scale)),
                    ),
                ],
            ),
        ],
    )


def desktop_harvest_picker(scale: float, *, height: float) -> ft.Container:
    return ft.Container(
        height=height,
        bgcolor="#D9D9D9",
        border_radius=20 * scale,
        shadow=shadow(scale),
        padding=10 * scale,
        content=ft.Row(
            spacing=16 * scale,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            controls=[
                ft.Container(
                    width=height - 20 * scale,
                    height=height - 20 * scale,
                    border_radius=16 * scale,
                    clip_behavior=ft.ClipBehavior.HARD_EDGE,
                    content=ft.Image(
                        src=PALAY_ASSET,
                        fit=ft.BoxFit.COVER,
                    ),
                ),
                ft.Text(
                    "Palay Harvest",
                    size=18 * scale,
                    color="#043108",
                    font_family="Inter",
                    weight=ft.FontWeight.W_800,
                    no_wrap=True,
                ),
            ],
        ),
    )


def desktop_quantity_field(
    scale: float,
    *,
    height: float,
    value: str,
    on_change: Callable[[ft.ControlEvent], None],
    on_submit: Callable[[ft.ControlEvent], None],
) -> ft.Container:
    return ft.Container(
        height=height,
        bgcolor="#D9D9D9",
        border_radius=20 * scale,
        shadow=shadow(scale),
        padding=ft.Padding.symmetric(horizontal=14 * scale),
        content=ft.Row(
            spacing=8 * scale,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            controls=[
                ft.TextField(
                    value=value,
                    expand=True,
                    height=height * 0.7,
                    keyboard_type=ft.KeyboardType.NUMBER,
                    input_filter=ft.InputFilter(
                        allow=True,
                        regex_string=r"[0-9.-]",
                    ),
                    hint_text="Enter quantity...",
                    hint_style=ft.TextStyle(
                        size=16 * scale,
                        color="#5E6C5F",
                        font_family="Inter",
                        weight=ft.FontWeight.W_500,
                    ),
                    text_style=ft.TextStyle(
                        size=16 * scale,
                        color="#043108",
                        font_family="Inter",
                    ),
                    text_vertical_align=ft.VerticalAlignment.CENTER,
                    cursor_color="#336A09",
                    border=ft.InputBorder.NONE,
                    content_padding=0,
                    filled=False,
                    dense=True,
                    on_change=on_change,
                    on_submit=on_submit,
                ),
                ft.Text(
                    "kg",
                    size=16 * scale,
                    color="#043108",
                    font_family="Inter",
                    weight=ft.FontWeight.W_800,
                ),
            ],
        ),
    )


def harvest_info(scale: float, *, height: float) -> ft.Container:
    return ft.Container(
        height=height,
        bgcolor="#D9D9D9",
        border_radius=20 * scale,
        shadow=shadow(scale),
        padding=14 * scale,
        content=ft.Row(
            spacing=14 * scale,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            controls=[
                ft.Image(
                    src=INFO_ICON_ASSET,
                    width=21 * scale,
                    height=21 * scale,
                    fit=ft.BoxFit.CONTAIN,
                ),
                ft.Text(
                    "This helps us find buyers who can accept your harvest "
                    "quantity.",
                    expand=True,
                    size=13 * scale,
                    color="#434543",
                    font_family="Inter",
                    italic=True,
                    max_lines=2,
                ),
            ],
        ),
    )


def desktop_next_button(
    scale: float,
    *,
    width: float,
    on_click: Callable[[ft.ControlEvent], None],
) -> ft.Container:
    return ft.Container(
        width=width,
        height=52 * scale,
        bgcolor="#265304",
        border=ft.Border.all(scale, "#FFFFFF"),
        border_radius=26 * scale,
        shadow=shadow(scale),
        content=ft.Row(
            alignment=ft.MainAxisAlignment.CENTER,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            spacing=10 * scale,
            controls=[
                ft.Text(
                    "Next",
                    size=18 * scale,
                    color="#FFFFFF",
                    font_family="Inter",
                    weight=ft.FontWeight.W_600,
                ),
                ft.Image(
                    src=ARROW_ASSET,
                    width=23 * scale,
                    height=15 * scale,
                    fit=ft.BoxFit.CONTAIN,
                ),
            ],
        ),
        on_click=on_click,
    )


def build_desktop_panel(
    width: float,
    scale: float,
    state: HarvestFormState,
    on_next: Callable[[ft.ControlEvent], None],
    on_quantity_change: Callable[[ft.ControlEvent], None],
    *,
    max_height: float | None = None,
) -> ft.Container:
    picker = desktop_harvest_picker(scale, height=92 * scale)
    quantity = ft.Column(
        spacing=8 * scale,
        controls=[
            ft.Text(
                "Harvest Quantity (kg)",
                size=15 * scale,
                color="#FFFFFF",
                font_family="Inter",
                weight=ft.FontWeight.W_800,
                style=ft.TextStyle(shadow=shadow(scale)),
            ),
            desktop_quantity_field(
                scale,
                height=62 * scale,
                value=state.quantity,
                on_change=on_quantity_change,
                on_submit=on_next,
            ),
        ],
    )

    return ft.Container(
        width=width,
        height=max_height,
        bgcolor="#4D0A0C07",
        border=ft.Border.all(
            scale,
            ft.Colors.with_opacity(0.14, "#FFFFFF"),
        ),
        border_radius=34 * scale,
        blur=ft.Blur(18 * scale, 18 * scale),
        clip_behavior=ft.ClipBehavior.HARD_EDGE,
        shadow=shadow(scale, blur=18, offset_y=8),
        padding=ft.Padding.symmetric(
            vertical=36 * scale,
            horizontal=40 * scale,
        ),
        content=ft.Column(
            spacing=18 * scale,
            scroll=ft.ScrollMode.AUTO,
            controls=[
                desktop_heading(scale),
                picker,
                quantity,
                harvest_info(scale, height=64 * scale),
                desktop_next_button(
                    scale,
                    width=width - 80 * scale,
                    on_click=on_next,
                ),
            ],
        ),
    )


def build_desktop_screen(
    width: float,
    height: float,
    state: HarvestFormState,
    on_next: Callable[[ft.ControlEvent], None],
    on_quantity_change: Callable[[ft.ControlEvent], None],
    *,
    on_back: Callable[[ft.ControlEvent], None] | None = None,
    on_home: Callable[[ft.ControlEvent], None] | None = None,
    on_history: Callable[[ft.ControlEvent], None] | None = None,
    on_profile: Callable[[ft.ControlEvent], None] | None = None,
    on_settings: Callable[[ft.ControlEvent], None] | None = None,
) -> ft.Control:
    side_margin = clamp(width * 0.045, 28, 84)
    scale = clamp(min(width / 1360, height / 900), 0.78, 1.12)
    content_width = width - 2 * side_margin
    header = desktop_header(
        width,
        scale,
        on_back=on_back,
        on_home=on_home,
        on_history=on_history,
        on_profile=on_profile,
        on_settings=on_settings,
    )
    header_height = (78 if width >= 1060 else 142) * scale
    panel_top_min = 20 * scale + header_height + 20 * scale
    panel_width = min(content_width, 540 * scale)
    natural_height = 508 * scale
    available_height = max(240 * scale, height - panel_top_min - 16 * scale)
    constrained_height = (
        available_height if natural_height > available_height else None
    )
    rendered_height = min(natural_height, available_height)
    panel_top = max((height - rendered_height) / 2, panel_top_min)
    panel_top = min(
        panel_top,
        max(panel_top_min, height - rendered_height - 16 * scale),
    )
    panel = build_desktop_panel(
        panel_width,
        scale,
        state,
        on_next,
        on_quantity_change,
        max_height=constrained_height,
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
                content=panel,
            ),
        ],
    )


def show_feedback(page: ft.Page, message: str) -> None:
    page.show_dialog(
        ft.SnackBar(
            content=ft.Text(message, color="#FFFFFF", font_family="Inter"),
            bgcolor="#265304",
            duration=3500,
        )
    )


def main(
    page: ft.Page,
    *,
    on_continue: Callable[[Decimal], None] | None = None,
    on_back: Callable[[ft.ControlEvent], None] | None = None,
    on_home: Callable[[ft.ControlEvent], None] | None = None,
    on_history: Callable[[ft.ControlEvent], None] | None = None,
    on_profile: Callable[[ft.ControlEvent], None] | None = None,
    on_settings: Callable[[ft.ControlEvent], None] | None = None,
) -> None:
    page.padding = 0
    page.spacing = 0
    page.bgcolor = "#337302"
    page.fonts = {"Inter": "fonts/Inter-Variable.ttf"}
    page.theme = ft.Theme(font_family="Inter")
    form_state = HarvestFormState()
    processing = False

    def on_quantity_change(event: ft.ControlEvent) -> None:
        form_state.quantity = event.control.value or ""

    def on_next(_event: ft.ControlEvent) -> None:
        nonlocal processing
        if processing:
            return
        quantity_text = form_state.quantity.strip()
        ok, error = services.validation.finite_number(
            quantity_text,
            "Harvest quantity",
            min_value=0.01,
            max_value=10000000,
        )
        if not ok:
            show_feedback(page, error)
            return
        try:
            quantity = Decimal(quantity_text)
        except InvalidOperation:
            show_feedback(page, "Enter a harvest quantity greater than 0 kg.")
            return
        if not quantity.is_finite() or quantity <= 0:
            show_feedback(page, "Enter a harvest quantity greater than 0 kg.")
            return
        processing = True
        if on_continue:
            on_continue(quantity)
            processing = False
            return
        show_feedback(page, "Harvest quantity is valid for this session.")
        processing = False

    root = ft.Stack(expand=True, clip_behavior=ft.ClipBehavior.NONE)
    page.add(root)

    def render(_event: ft.ControlEvent | None = None) -> None:
        width = page.width or FRAME_WIDTH
        height = page.height or FRAME_HEIGHT
        if width < MOBILE_BREAKPOINT:
            scale = min(
                width / FRAME_WIDTH,
                height / FRAME_HEIGHT,
                1.15,
            )
            screen_width = FRAME_WIDTH * scale
            screen_height = FRAME_HEIGHT * scale
            screen_left = (width - screen_width) / 2
            screen_top = (height - screen_height) / 2
            layers: list[ft.Control] = [
                ft.Image(
                    src=BACKGROUND_ASSET,
                    width=width,
                    height=height,
                    fit=ft.BoxFit.COVER,
                ),
                ft.Container(
                    width=width,
                    height=height,
                    bgcolor=ft.Colors.with_opacity(
                        0.38,
                        "#6F3A3A",
                    ),
                ),
                ft.Container(
                    width=width,
                    height=height,
                    gradient=background_glow(),
                ),
                ft.Container(
                    width=width,
                    height=height,
                    bgcolor=ft.Colors.with_opacity(0.08, "#D5E5C9"),
                ),
                ft.Container(
                    left=screen_left,
                    top=screen_top,
                    width=screen_width,
                    height=screen_height,
                    clip_behavior=ft.ClipBehavior.HARD_EDGE,
                    content=build_mobile_harvest(
                        scale,
                        form_state,
                        on_next,
                        on_quantity_change,
                        on_back=on_back,
                        on_home=on_home,
                        on_history=on_history,
                        on_profile=on_profile,
                        on_settings=on_settings,
                    ),
                ),
            ]
        else:
            layers = [
                ft.Image(
                    src=BACKGROUND_ASSET,
                    width=width,
                    height=height,
                    fit=ft.BoxFit.COVER,
                ),
                ft.Container(
                    width=width,
                    height=height,
                    bgcolor=ft.Colors.with_opacity(
                        0.38,
                        "#6F3A3A",
                    ),
                ),
                ft.Container(
                    width=width,
                    height=height,
                    gradient=background_glow(),
                ),
                build_desktop_screen(
                    width,
                    height,
                    form_state,
                    on_next,
                    on_quantity_change,
                    on_back=on_back,
                    on_home=on_home,
                    on_history=on_history,
                    on_profile=on_profile,
                    on_settings=on_settings,
                ),
            ]
        root.controls = layers
        page.update()

    page.on_resize = render
    render()


if __name__ == "__main__":
    ft.run(main, assets_dir=str(Path(__file__).resolve().parent / "assets"))

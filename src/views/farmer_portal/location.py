from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
import logging
from pathlib import Path
from typing import Literal

import flet as ft
import flet_geolocator as ftg
import services.validation
from .navigation_palette import (
    NAV_ACTIVE,
    NAV_BORDER,
    NAV_MUTED,
    NAV_SURFACE,
    NAV_TEXT,
)


FRAME_WIDTH = 393
FRAME_HEIGHT = 852
MOBILE_BREAKPOINT = 720

BACKGROUND_ASSET = "login_background.png"
WORDMARK_ASSET = "farmer_dashboard/dashboard_logo.png"
BRAND_MARK_ASSET = "farmer_dashboard/dashboard_logo_mark.png"
BACK_ASSET = "register/register_back.svg"
HEADER_ICON_ASSET = "location/location_header.svg"
LOCATION_PIN_ASSET = "location/location_pin.svg"
CURRENT_LOCATION_PIN_ASSET = "location/current_location_pin.svg"
DIVIDER_LEFT_ASSET = "location/divider_left.svg"
DIVIDER_RIGHT_ASSET = "location/divider_right.svg"
ARROW_ASSET = "farmer_dashboard/dashboard_arrow.svg"
HOME_ICON_ASSET = "farmer_dashboard/dashboard_home_icon.svg"
HISTORY_ICON_ASSET = "farmer_dashboard/dashboard_history_tab.svg"
PROFILE_ICON_ASSET = "farmer_dashboard/dashboard_profile_icon.svg"
SETTINGS_ICON_ASSET = "farmer_dashboard/dashboard_settings_icon.svg"


@dataclass
class LocationFormState:
    manual_visible: bool = False
    manual_location: str = ""
    gps_loading: bool = False
    gps_detected: bool = False
    gps_latitude: float | None = None
    gps_longitude: float | None = None
    status_message: str = ""
    status_is_error: bool = False


@dataclass(frozen=True)
class LocationResult:
    location_text: str | None
    latitude: float | None
    longitude: float | None
    source: Literal["gps", "manual"]


def get_or_create_geolocator(page: ft.Page) -> ftg.Geolocator:
    for service in page.services:
        if isinstance(service, ftg.Geolocator):
            return service

    geolocator = ftg.Geolocator(
        configuration=ftg.GeolocatorConfiguration(
            accuracy=ftg.GeolocatorPositionAccuracy.HIGH
        )
    )
    page.services.append(geolocator)
    return geolocator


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
    )


def manual_location_field(
    scale: float,
    *,
    width: float,
    height: float,
    value: str,
    on_change: Callable[[ft.ControlEvent], None],
    on_submit: Callable[[ft.ControlEvent], None],
) -> ft.Container:
    return ft.Container(
        width=width,
        height=height,
        bgcolor="#D9D9D9",
        border_radius=16 * scale,
        shadow=shadow(scale),
        padding=ft.Padding.symmetric(horizontal=14 * scale),
        content=ft.TextField(
            value=value,
            height=height,
            hint_text="Enter city, barangay, or address",
            hint_style=ft.TextStyle(
                size=14 * scale,
                color="#5E6C5F",
                font_family="Inter",
            ),
            text_style=ft.TextStyle(
                size=14 * scale,
                color="#043108",
                font_family="Inter",
            ),
            cursor_color="#336A09",
            border=ft.InputBorder.NONE,
            content_padding=0,
            text_vertical_align=ft.VerticalAlignment.CENTER,
            filled=False,
            dense=True,
            on_change=on_change,
            on_submit=on_submit,
        ),
    )


def build_mobile_location(
    scale: float,
    state: LocationFormState,
    on_current_location: Callable[[ft.ControlEvent], None],
    on_manual_location: Callable[[ft.ControlEvent], None],
    on_next: Callable[[ft.ControlEvent], None],
    on_location_change: Callable[[ft.ControlEvent], None],
    on_confirm_gps: Callable[[ft.ControlEvent], None] | None = None,
    *,
    on_back: Callable[[ft.ControlEvent], None] | None = None,
) -> ft.Stack:
    panel_height = 520 if state.gps_detected else 456
    layers: list[ft.Control] = [
        build_mobile_back(scale, on_back),
        *build_mobile_brand(scale),
        positioned(
            glass_panel(
                363 * scale,
                panel_height * scale,
                radius=40,
                scale=scale,
            ),
            15,
            212,
            363,
            panel_height,
            scale,
        ),
        image_layer(HEADER_ICON_ASSET, 39, 221, 54, 46, scale),
        image_layer(LOCATION_PIN_ASSET, 48, 224, 32, 37, scale),
        text_layer(
            "Your Location",
            97,
            226,
            245,
            26,
            scale,
            size=20,
            weight=ft.FontWeight.W_800,
        ),
        text_layer(
            "Allow location access for a more "
            "accurate distance calculation.",
            100,
            249,
            255,
            35,
            scale,
            size=13,
            no_wrap=False,
            max_lines=2,
        ),
        positioned(
            location_action(
                scale,
                primary=True,
                width=284 * scale,
                height=48 * scale,
                on_click=on_current_location,
                loading=state.gps_loading,
            ),
            55,
            301,
            284,
            48,
            scale,
        ),
        image_layer(DIVIDER_LEFT_ASSET, 56, 370, 121, 2, scale),
        text_layer(
            "or",
            178,
            359,
            37,
            23,
            scale,
            size=15,
            color="#FFFFFF",
            align=ft.TextAlign.CENTER,
        ),
        image_layer(DIVIDER_RIGHT_ASSET, 216, 370, 121, 2, scale),
        positioned(
            ft.Container(
                width=284 * scale,
                height=48 * scale,
                bgcolor="#D9D9D9",
                border=ft.Border.all(2 * scale, "#336A09"),
                border_radius=24 * scale,
                shadow=shadow(scale),
                alignment=ft.Alignment.CENTER,
                content=ft.Text(
                    "Enter Manually",
                    size=16 * scale,
                    color="#043108",
                    font_family="Inter",
                    weight=ft.FontWeight.W_600,
                    no_wrap=True,
                    style=ft.TextStyle(shadow=shadow(scale)),
                ),
                on_click=on_manual_location,
            ),
            55,
            388,
            284,
            48,
            scale,
        ),
        *(
            [
                positioned(
                    manual_location_field(
                        scale,
                        width=284 * scale,
                        height=48 * scale,
                        value=state.manual_location,
                        on_change=on_location_change,
                        on_submit=on_next,
                    ),
                    55,
                    444,
                    284,
                    48,
                    scale,
                )
            ]
            if state.manual_visible
            else []
        ),
        text_layer(
            (
                state.status_message
                or "Location will only be used to find nearby "
                "buyers and calculate distance."
            ),
            57,
            501 if state.manual_visible else 451,
            278,
            48,
            scale,
            size=11 if state.status_message else 13,
            color=(
                "#FFD6D6"
                if state.status_is_error
                else "#D8F4CF"
                if state.status_message
                else "#FFFFFF"
            ),
            italic=not state.status_message,
            no_wrap=False,
            max_lines=3,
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
            565,
            284,
            48,
            scale,
        ),
        *(
            [
                positioned(
                    location_confirm_action(
                        scale,
                        on_click=on_confirm_gps,
                        width=284 * scale,
                        height=48 * scale,
                    ),
                    55,
                    620,
                    284,
                    48,
                    scale,
                )
            ]
            if state.gps_detected and on_confirm_gps is not None
            else []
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
            ft.Stack(
                width=54 * scale,
                height=46 * scale,
                controls=[
                    ft.Image(
                        src=HEADER_ICON_ASSET,
                        width=54 * scale,
                        height=46 * scale,
                        fit=ft.BoxFit.CONTAIN,
                    ),
                    ft.Image(
                        src=LOCATION_PIN_ASSET,
                        left=9 * scale,
                        top=3 * scale,
                        width=32 * scale,
                        height=37 * scale,
                        fit=ft.BoxFit.CONTAIN,
                    ),
                ],
            ),
            ft.Container(
                expand=True,
                content=ft.Column(
                    spacing=2 * scale,
                    controls=[
                        ft.Text(
                            "Your Location",
                            size=24 * scale,
                            color="#FFFFFF",
                            font_family="Inter",
                            weight=ft.FontWeight.W_800,
                            no_wrap=True,
                            style=ft.TextStyle(shadow=shadow(scale)),
                        ),
                        ft.Text(
                            "Allow location access for a more accurate "
                            "distance calculation.",
                            size=15 * scale,
                            color="#FFFFFF",
                            font_family="Inter",
                            max_lines=2,
                            no_wrap=False,
                            style=ft.TextStyle(shadow=shadow(scale)),
                        ),
                    ],
                ),
            ),
        ],
    )


def location_action(
    scale: float,
    *,
    primary: bool,
    width: float,
    height: float,
    on_click: Callable[[ft.ControlEvent], None] | None = None,
    loading: bool = False,
) -> ft.Container:
    return ft.Container(
        width=width,
        height=height,
        bgcolor="#265304" if primary else "#D9D9D9",
        border=ft.Border.all(
            scale if primary else 2 * scale,
            "#FFFFFF" if primary else "#336A09",
        ),
        border_radius=24 * scale,
        shadow=shadow(scale),
        content=ft.Row(
            spacing=10 * scale,
            alignment=ft.MainAxisAlignment.CENTER,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            controls=(
                [
                    (
                        ft.ProgressRing(
                            width=20 * scale,
                            height=20 * scale,
                            color="#FFFFFF",
                            stroke_width=2 * scale,
                        )
                        if loading
                        else ft.Image(
                            src=CURRENT_LOCATION_PIN_ASSET,
                            width=25 * scale,
                            height=30 * scale,
                            fit=ft.BoxFit.CONTAIN,
                        )
                    ),
                    ft.Text(
                        (
                            "Getting current location..."
                            if loading
                            else "Use My Current Location"
                        ),
                        size=16 * scale,
                        color="#FFFFFF",
                        font_family="Inter",
                        weight=ft.FontWeight.W_600,
                        no_wrap=True,
                        style=ft.TextStyle(shadow=shadow(scale)),
                    ),
                ]
                if primary
                else [
                    ft.Text(
                        "Enter Manually",
                        size=16 * scale,
                        color="#043108",
                        font_family="Inter",
                        weight=ft.FontWeight.W_600,
                        no_wrap=True,
                        style=ft.TextStyle(shadow=shadow(scale)),
                    )
                ]
            ),
        ),
        on_click=None if loading else on_click,
    )


def location_confirm_action(
    scale: float,
    *,
    on_click: Callable[[ft.ControlEvent], None] | None,
    width: float,
    height: float,
) -> ft.Container:
    return ft.Container(
        width=width,
        height=height,
        bgcolor="#D9D9D9",
        border=ft.Border.all(2 * scale, "#336A09"),
        border_radius=24 * scale,
        shadow=shadow(scale),
        alignment=ft.Alignment.CENTER,
        content=ft.Text(
            "Confirm Current Location",
            size=15 * scale,
            color="#043108",
            font_family="Inter",
            weight=ft.FontWeight.W_700,
            no_wrap=True,
        ),
        on_click=on_click,
    )


def desktop_next_button(
    scale: float,
    *,
    width: float,
    on_click: Callable[[ft.ControlEvent], None] | None = None,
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
    state: LocationFormState,
    on_current_location: Callable[[ft.ControlEvent], None],
    on_manual_location: Callable[[ft.ControlEvent], None],
    on_next: Callable[[ft.ControlEvent], None],
    on_location_change: Callable[[ft.ControlEvent], None],
    *,
    on_confirm_gps: Callable[[ft.ControlEvent], None] | None = None,
    max_height: float | None = None,
) -> ft.Container:
    pad_v = 32 * scale
    pad_h = 36 * scale
    content_width = width - 2 * pad_h
    action_height = 56 * scale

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
        padding=ft.Padding.symmetric(vertical=pad_v, horizontal=pad_h),
        content=ft.Column(
            spacing=14 * scale,
            horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
            scroll=ft.ScrollMode.AUTO,
            controls=[
                desktop_heading(scale),
                location_action(
                    scale,
                    primary=True,
                    width=content_width,
                    height=action_height,
                    on_click=on_current_location,
                    loading=state.gps_loading,
                ),
                ft.Row(
                    spacing=12 * scale,
                    alignment=ft.MainAxisAlignment.CENTER,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    controls=[
                        ft.Image(
                            src=DIVIDER_LEFT_ASSET,
                            width=121 * scale,
                            height=2 * scale,
                            fit=ft.BoxFit.FILL,
                        ),
                        ft.Text(
                            "or",
                            size=15 * scale,
                            color="#FFFFFF",
                            font_family="Inter",
                        ),
                        ft.Image(
                            src=DIVIDER_RIGHT_ASSET,
                            width=121 * scale,
                            height=2 * scale,
                            fit=ft.BoxFit.FILL,
                        ),
                    ],
                ),
                location_action(
                    scale,
                    primary=False,
                    width=content_width,
                    height=action_height,
                    on_click=on_manual_location,
                ),
                *(
                    [
                        manual_location_field(
                            scale,
                            width=content_width,
                            height=56 * scale,
                            value=state.manual_location,
                            on_change=on_location_change,
                            on_submit=on_next,
                        )
                    ]
                    if state.manual_visible
                    else []
                ),
                ft.Text(
                    (
                        state.status_message
                        or "Location will only be used to find nearby buyers "
                        "and calculate distance."
                    ),
                    size=14 * scale,
                    color=(
                        "#FFD6D6"
                        if state.status_is_error
                        else "#D8F4CF"
                        if state.status_message
                        else "#FFFFFF"
                    ),
                    font_family="Inter",
                    italic=not state.status_message,
                    max_lines=3,
                    style=ft.TextStyle(shadow=shadow(scale)),
                ),
                *(
                    [
                        location_confirm_action(
                            scale,
                            on_click=on_confirm_gps,
                            width=content_width,
                            height=action_height,
                        )
                    ]
                    if state.gps_detected
                    and on_confirm_gps is not None
                    else []
                ),
                desktop_next_button(
                    scale,
                    width=content_width,
                    on_click=on_next,
                ),
            ],
        ),
    )


def build_desktop_screen(
    width: float,
    height: float,
    state: LocationFormState,
    on_current_location: Callable[[ft.ControlEvent], None],
    on_manual_location: Callable[[ft.ControlEvent], None],
    on_next: Callable[[ft.ControlEvent], None],
    on_location_change: Callable[[ft.ControlEvent], None],
    on_confirm_gps: Callable[[ft.ControlEvent], None] | None = None,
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
    panel_width = min(content_width, 520 * scale)
    natural_height = (
        416
        + (70 if state.manual_visible else 0)
        + (46 if state.status_message else 0)
        + (56 if state.gps_detected else 0)
    ) * scale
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
                content=build_desktop_panel(
                    panel_width,
                    scale,
                    state,
                    on_current_location,
                    on_manual_location,
                    on_next,
                    on_location_change,
                    on_confirm_gps=on_confirm_gps,
                    max_height=constrained_height,
                ),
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
    on_continue: Callable[[LocationResult], None] | None = None,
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
    form_state = LocationFormState()
    geolocator = get_or_create_geolocator(page)

    async def on_current_location(_event: ft.ControlEvent) -> None:
        if form_state.gps_loading:
            return
        form_state.gps_loading = True
        form_state.gps_detected = False
        form_state.status_message = ""
        form_state.status_is_error = False
        render()
        try:
            permission = await geolocator.request_permission()
            if permission not in (
                ftg.GeolocatorPermissionStatus.WHILE_IN_USE,
                ftg.GeolocatorPermissionStatus.ALWAYS,
            ):
                form_state.manual_visible = True
                form_state.status_is_error = True
                form_state.status_message = (
                    "Location permission is unavailable or denied. "
                    "Enter your location manually to continue."
                )
                return

            position = await geolocator.get_current_position()
            latitude = getattr(position, "latitude", None)
            longitude = getattr(position, "longitude", None)
            if latitude is None or longitude is None:
                form_state.manual_visible = True
                form_state.status_is_error = True
                form_state.status_message = (
                    "Your coordinates could not be detected. "
                    "Enter your location manually to continue."
                )
                return

            form_state.gps_latitude = float(latitude)
            form_state.gps_longitude = float(longitude)
            form_state.gps_detected = True
            form_state.status_message = (
                "Current location detected. Confirm it to continue."
            )
        except Exception:
            logging.getLogger(__name__).exception(
                "Unable to retrieve the farmer's current location"
            )
            form_state.manual_visible = True
            form_state.status_is_error = True
            form_state.status_message = (
                "Current location could not be obtained. "
                "Enter your location manually to continue."
            )
        finally:
            form_state.gps_loading = False
            render()

    def on_manual_location(_event: ft.ControlEvent) -> None:
        form_state.manual_visible = True
        render()

    def on_location_change(event: ft.ControlEvent) -> None:
        form_state.manual_location = event.control.value or ""

    def on_next(_event: ft.ControlEvent) -> None:
        if (
            form_state.gps_detected
            and form_state.gps_latitude is not None
            and form_state.gps_longitude is not None
        ):
            latitude_ok, latitude_error = services.validation.finite_number(
                form_state.gps_latitude,
                "Latitude",
                min_value=-90,
                max_value=90,
                allow_negative=True,
            )
            longitude_ok, longitude_error = services.validation.finite_number(
                form_state.gps_longitude,
                "Longitude",
                min_value=-180,
                max_value=180,
                allow_negative=True,
            )
            if not latitude_ok:
                show_feedback(page, latitude_error)
                return
            if not longitude_ok:
                show_feedback(page, longitude_error)
                return
            on_confirm_gps(_event)
            return

        location = form_state.manual_location.strip()
        ok, error = services.validation.text_length(
            location,
            "Farm location",
            min_length=2,
            max_length=120,
        )
        if not ok:
            form_state.manual_visible = True
            render()
            show_feedback(page, error)
            return
        if on_continue:
            on_continue(
                LocationResult(
                    location_text=location,
                    latitude=None,
                    longitude=None,
                    source="manual",
                )
            )
            return
        show_feedback(page, "Location entered for this session.")

    def on_confirm_gps(_event: ft.ControlEvent) -> None:
        if not form_state.gps_detected:
            return
        if on_continue:
            on_continue(
                LocationResult(
                    location_text=form_state.manual_location.strip() or None,
                    latitude=form_state.gps_latitude,
                    longitude=form_state.gps_longitude,
                    source="gps",
                )
            )
            return
        show_feedback(page, "Current location confirmed for this session.")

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
                    content=build_mobile_location(
                        scale,
                        form_state,
                        on_current_location,
                        on_manual_location,
                        on_next,
                        on_location_change,
                        on_confirm_gps,
                        on_back=on_back,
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
                    on_current_location,
                    on_manual_location,
                    on_next,
                    on_location_change,
                    on_confirm_gps,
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

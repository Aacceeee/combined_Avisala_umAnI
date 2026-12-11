from __future__ import annotations

from collections.abc import Callable
import logging
from pathlib import Path

import flet as ft

from .navigation_palette import (
    NAV_ACTIVE,
    NAV_BORDER,
    NAV_MUTED,
    NAV_RAISED,
    NAV_SURFACE,
    NAV_TEXT,
    add_click_feedback,
)
from . import comparison_records


FRAME_WIDTH = 393
FRAME_HEIGHT = 852
MAX_SCALE = 1.15

BACKGROUND_ASSET = "login_background.png"
WORDMARK_ASSET = "farmer_dashboard/dashboard_logo.png"
BRAND_MARK_ASSET = "farmer_dashboard/dashboard_logo_mark.png"
START_ICON_ASSET = "farmer_dashboard/dashboard_start_icon.svg"
ARROW_ASSET = "farmer_dashboard/dashboard_arrow.svg"
RECENT_ICON_ASSET = "farmer_dashboard/dashboard_history_icon.svg"
VIEW_ALL_ASSET = "farmer_dashboard/dashboard_view_all_icon.svg"
NAV_RULE_ASSET = "farmer_dashboard/dashboard_nav_divider.svg"
HOME_ICON_ASSET = "farmer_dashboard/dashboard_home_icon.svg"
HISTORY_ICON_ASSET = "farmer_dashboard/dashboard_history_tab.svg"
PROFILE_ICON_ASSET = "farmer_dashboard/dashboard_profile_icon.svg"
SETTINGS_ICON_ASSET = "farmer_dashboard/dashboard_settings_icon.svg"
PALAY_THUMBNAIL_ASSET = "harvest_details/palay_thumbnail.png"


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
    align: ft.TextAlign = ft.TextAlign.CENTER,
    italic: bool = False,
    shadow: bool = True,
    max_lines: int = 1,
) -> ft.Container:
    return positioned(
        ft.Container(
            alignment=ft.Alignment.CENTER,
            content=ft.Text(
                text,
                size=size * scale,
                color=color,
                font_family="Inter",
                weight=weight,
                italic=italic,
                no_wrap=max_lines == 1,
                max_lines=max_lines,
                text_align=align,
                style=ft.TextStyle(
                    shadow=(
                        ft.BoxShadow(
                            color=ft.Colors.with_opacity(0.25, ft.Colors.BLACK),
                            blur_radius=4 * scale,
                            offset=ft.Offset(0, 4 * scale),
                        )
                        if shadow
                        else None
                    )
                ),
            ),
        ),
        x,
        y,
        width,
        height,
        scale,
    )


def _recent_comparison_card(
    record: comparison_records.ComparisonRecord,
    width: float,
    height: float,
    scale: float,
    on_open: Callable[[comparison_records.ComparisonRecord], Callable[[ft.ControlEvent], None]],
) -> ft.Container:
    image_size = max(48 * scale, height - 16 * scale)
    buyer_width = (96 if width < 500 * scale else 116) * scale

    def on_buyer_badge_hover(event: ft.ControlEvent) -> None:
        event.control.bgcolor = (
            "#B7D2B1" if event.data == "true" else "#A7C6A0"
        )
        event.control.update()

    card = ft.Container(
        width=width,
        height=height,
        bgcolor="#D9D9D9",
        border_radius=40 * scale,
        padding=8 * scale,
        shadow=ft.BoxShadow(
            color=ft.Colors.with_opacity(0.25, ft.Colors.BLACK),
            blur_radius=5 * scale,
            offset=ft.Offset(0, 4 * scale),
        ),
        on_click=on_open(record),
        content=ft.Row(
            spacing=8 * scale,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            controls=[
                ft.Image(
                    src=PALAY_THUMBNAIL_ASSET,
                    width=image_size,
                    height=image_size,
                    fit=ft.BoxFit.COVER,
                    border_radius=24 * scale,
                ),
                ft.Column(
                    expand=True,
                    spacing=4 * scale,
                    alignment=ft.MainAxisAlignment.CENTER,
                    controls=[
                        ft.Text(
                            f"{record.crop} · {record.quantity_label}",
                            size=(13 if width < 500 * scale else 16) * scale,
                            color="#043108",
                            font_family="Inter",
                            weight=ft.FontWeight.W_800,
                            no_wrap=True,
                            overflow=ft.TextOverflow.ELLIPSIS,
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
                                    expand=True,
                                    size=(10 if width < 500 * scale else 12)
                                    * scale,
                                    color="#31562C",
                                    font_family="Inter",
                                    no_wrap=True,
                                    overflow=ft.TextOverflow.ELLIPSIS,
                                ),
                            ],
                        ),
                        ft.Row(
                            spacing=5 * scale,
                            vertical_alignment=ft.CrossAxisAlignment.CENTER,
                            controls=[
                                ft.Icon(
                                    ft.Icons.CALENDAR_MONTH,
                                    size=15 * scale,
                                    color="#347500",
                                ),
                                ft.Text(
                                    record.date_label,
                                    size=(10 if width < 500 * scale else 12)
                                    * scale,
                                    color="#31562C",
                                    font_family="Inter",
                                    no_wrap=True,
                                ),
                            ],
                        ),
                    ],
                ),
                ft.GestureDetector(
                    mouse_cursor=ft.MouseCursor.CLICK,
                    content=ft.Container(
                        width=buyer_width,
                        height=min(height - 16 * scale, 64 * scale),
                        bgcolor="#A7C6A0",
                        border_radius=28 * scale,
                        alignment=ft.Alignment.CENTER,
                        padding=5 * scale,
                        tooltip=f"View {record.top_buyer} comparison details",
                        on_click=on_open(record),
                        on_hover=on_buyer_badge_hover,
                        content=ft.Row(
                            spacing=2 * scale,
                            vertical_alignment=ft.CrossAxisAlignment.CENTER,
                            controls=[
                                ft.Column(
                                    expand=True,
                                    spacing=2 * scale,
                                    horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                                    alignment=ft.MainAxisAlignment.CENTER,
                                    controls=[
                                        ft.Text(
                                            "Top Buyer",
                                            size=(8 if width < 500 * scale else 10)
                                            * scale,
                                            color="#31562C",
                                            font_family="Inter",
                                            no_wrap=True,
                                        ),
                                        ft.Text(
                                            record.top_buyer,
                                            size=(9 if width < 500 * scale else 11)
                                            * scale,
                                            color="#043108",
                                            font_family="Inter",
                                            weight=ft.FontWeight.W_800,
                                            no_wrap=True,
                                            overflow=ft.TextOverflow.ELLIPSIS,
                                        ),
                                        *(
                                            [
                                                ft.Text(
                                                    record.distance_label,
                                                    size=8 * scale,
                                                    color="#31562C",
                                                    font_family="Inter",
                                                    no_wrap=True,
                                                )
                                            ]
                                            if record.distance_km is not None
                                            else []
                                        ),
                                    ],
                                ),
                                ft.Icon(
                                    ft.Icons.CHEVRON_RIGHT,
                                    size=18 * scale,
                                    color="#043108",
                                ),
                            ],
                        ),
                    ),
                ),
            ],
        ),
    )
    return add_click_feedback(
        card,
        hover_color="#E7E7DF",
        accent_color="#347500",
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
    color: str | None = None,
) -> ft.Container:
    return positioned(
        ft.Image(
            src=asset,
            width=width * scale,
            height=height * scale,
            fit=fit,
            color=color,
            color_blend_mode=ft.BlendMode.SRC_IN if color is not None else None,
        ),
        x,
        y,
        width,
        height,
        scale,
    )


def glass_panel(
    x: float,
    y: float,
    width: float,
    height: float,
    radius: float,
    scale: float,
    *,
    fill: str = "#4D0A0C07",
    border: str = "#1CFFFFFF",
    blur: float = 12.5,
) -> ft.Container:
    return positioned(
        ft.Container(
            bgcolor=fill,
            border=ft.Border.all(scale, border),
            border_radius=radius * scale,
            blur=ft.Blur(blur * scale, blur * scale),
            clip_behavior=ft.ClipBehavior.HARD_EDGE,
            shadow=ft.BoxShadow(
                color=ft.Colors.with_opacity(0.25, ft.Colors.BLACK),
                blur_radius=4 * scale,
                offset=ft.Offset(0, 4 * scale),
            ),
        ),
        x,
        y,
        width,
        height,
        scale,
    )


def dashboard_background_gradient() -> ft.RadialGradient:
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


def build_dashboard_content(
    scale: float,
    *,
    farmer_name: str = "Farmer",
    use_reference_background: bool = True,
    records: tuple[comparison_records.ComparisonRecord, ...] = (),
    records_error: str | None = None,
    on_view_all: Callable[[ft.ControlEvent], None] | None = None,
    on_home: Callable[[ft.ControlEvent], None] | None = None,
    on_history: Callable[[ft.ControlEvent], None] | None = None,
    on_profile: Callable[[ft.ControlEvent], None] | None = None,
    on_settings: Callable[[ft.ControlEvent], None] | None = None,
    on_start: Callable[[ft.ControlEvent], None] | None = None,
    on_view_result: (
        Callable[[comparison_records.ComparisonRecord], None] | None
    ) = None,
) -> ft.Stack:
    recent_records = comparison_records.newest_first(records)[:3]
    layers: list[ft.Control] = []
    if use_reference_background:
        layers.extend(
            [
                positioned(
                    ft.Image(
                        src=BACKGROUND_ASSET,
                        fit=ft.BoxFit.FILL,
                        filter_quality=ft.FilterQuality.HIGH,
                    ),
                    -96,
                    -198,
                    747,
                    1120,
                    scale,
                ),
                positioned(
                    ft.Container(
                        bgcolor=ft.Colors.with_opacity(0.38, "#6F3A3A"),
                    ),
                    -96,
                    -198,
                    747,
                    1120,
                    scale,
                ),
                positioned(
                    ft.Container(gradient=dashboard_background_gradient()),
                    0,
                    0,
                    FRAME_WIDTH,
                    FRAME_HEIGHT,
                    scale,
                ),
                positioned(
                    ft.Container(
                        bgcolor=ft.Colors.with_opacity(0.08, "#D5E5C9"),
                    ),
                    -20,
                    -23,
                    433,
                    898,
                    scale,
                ),
            ]
        )

    layers.extend(
        [
        image_layer(
            WORDMARK_ASSET,
            116,
            22,
            143,
            173,
            scale,
            fit=ft.BoxFit.COVER,
        ),
        image_layer(
            BRAND_MARK_ASSET,
            15,
            55,
            95,
            83,
            scale,
            fit=ft.BoxFit.COVER,
        ),
        text_layer(
            "Smarter Choices for Every Palay Harvest.",
            15,
            143,
            310,
            22,
            scale,
            size=13,
            weight=ft.FontWeight.W_800,
            italic=True,
        ),
        glass_panel(15, 212, 293, 80, 40, scale),
        positioned(
            ft.Row(
                alignment=ft.MainAxisAlignment.START,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                spacing=4 * scale,
                controls=[
                    ft.Text(
                        "Hello,",
                        size=25 * scale,
                        color="#FFFFFF",
                        font_family="Inter",
                        weight=ft.FontWeight.W_300,
                        no_wrap=True,
                        style=ft.TextStyle(
                            shadow=ft.BoxShadow(
                                color=ft.Colors.with_opacity(
                                    0.25, ft.Colors.BLACK
                                ),
                                blur_radius=4 * scale,
                                offset=ft.Offset(0, 4 * scale),
                            )
                        ),
                    ),
                    ft.Text(
                        f"{farmer_name}!",
                        expand=True,
                        size=25 * scale,
                        color="#FFFFFF",
                        font_family="Inter",
                        weight=ft.FontWeight.W_800,
                        no_wrap=True,
                        overflow=ft.TextOverflow.ELLIPSIS,
                        style=ft.TextStyle(
                            shadow=ft.BoxShadow(
                                color=ft.Colors.with_opacity(
                                    0.25, ft.Colors.BLACK
                                ),
                                blur_radius=4 * scale,
                                offset=ft.Offset(0, 4 * scale),
                            )
                        ),
                    ),
                ],
            ),
            36,
            222,
            257,
            35,
            scale,
        ),
        text_layer(
            "Let’s find the best buyer for your harvest.",
            15,
            260,
            293,
            20,
            scale,
            size=13,
            weight=ft.FontWeight.W_500,
        ),
        positioned(
            ft.Container(
                bgcolor="#265304",
                border=ft.Border.all(scale, "#FFFFFF"),
                border_radius=24 * scale,
                shadow=[
                    ft.BoxShadow(
                        color=ft.Colors.with_opacity(0.25, ft.Colors.BLACK),
                        blur_radius=4 * scale,
                        offset=ft.Offset(0, 4 * scale),
                    ),
                    ft.BoxShadow(
                        color=ft.Colors.with_opacity(0.25, ft.Colors.BLACK),
                        blur_radius=4 * scale,
                        offset=ft.Offset(0, 4 * scale),
                    ),
                ],
            ),
            54.5,
            324,
            284,
            48,
            scale,
        ),
        image_layer(
            START_ICON_ASSET,
            90,
            339,
            20.2009,
            19,
            scale,
        ),
        text_layer(
            "Start Comparing",
            111,
            331,
            171,
            32,
            scale,
            size=18,
            weight=ft.FontWeight.W_600,
        ),
        image_layer(
            ARROW_ASSET,
            278,
            340,
            23,
            14.7279,
            scale,
        ),
        glass_panel(
            21,
            401,
            351,
            170 if not recent_records else 176 + 108 * (len(recent_records) - 1),
            40,
            scale,
        ),
        positioned(
            ft.Container(
                bgcolor=NAV_SURFACE,
                border=ft.Border.all(scale, NAV_BORDER),
                border_radius=40 * scale,
                shadow=ft.BoxShadow(
                    color=ft.Colors.with_opacity(0.25, ft.Colors.BLACK),
                    blur_radius=4 * scale,
                    offset=ft.Offset(0, 4 * scale),
                ),
            ),
            31.5,
            763,
            330,
            60,
            scale,
        ),
        positioned(
            ft.Container(
                width=64 * scale,
                height=52 * scale,
                bgcolor=NAV_RAISED,
                border_radius=26 * scale,
            ),
            57,
            767,
            65,
            52,
            scale,
        ),
        image_layer(
            HOME_ICON_ASSET,
            79,
            774,
            19,
            19,
            scale,
            color=NAV_ACTIVE,
        ),
        image_layer(
            HISTORY_ICON_ASSET,
            146,
            775,
            21,
            21,
            scale,
            color=NAV_MUTED,
        ),
        image_layer(
            PROFILE_ICON_ASSET,
            220,
            776,
            15,
            17,
            scale,
            color=NAV_MUTED,
        ),
        image_layer(
            SETTINGS_ICON_ASSET,
            294,
            776,
            18,
            18,
            scale,
            color=NAV_MUTED,
        ),
        text_layer(
            "Home",
            57,
            791,
            65,
            22,
            scale,
            size=12,
            color=NAV_ACTIVE,
            weight=ft.FontWeight.W_600,
        ),
        text_layer(
            "History",
            127,
            791,
            65,
            22,
            scale,
            size=12,
            color=NAV_MUTED,
            weight=ft.FontWeight.W_600,
        ),
        text_layer(
            "Profile",
            195.5,
            791,
            65,
            22,
            scale,
            size=12,
            color=NAV_MUTED,
            weight=ft.FontWeight.W_600,
        ),
        text_layer(
            "Settings",
            270.5,
            791,
            66,
            22,
            scale,
            size=12,
            color=NAV_MUTED,
            weight=ft.FontWeight.W_600,
        ),
        image_layer(
            NAV_RULE_ASSET,
            67,
            814,
            45.0111,
            2,
            scale,
            color=NAV_ACTIVE,
        ),
        ]
    )
    layers.append(
        ft.Container(
            left=36 * scale,
            top=410 * scale,
            width=321 * scale,
            height=25 * scale,
            content=ft.Row(
                spacing=6 * scale,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                controls=[
                    ft.Image(
                        src=RECENT_ICON_ASSET,
                        width=19 * scale,
                        height=20 * scale,
                        fit=ft.BoxFit.CONTAIN,
                    ),
                    ft.Text(
                        "Recent Comparisons",
                        size=13 * scale,
                        color="#FFFFFF",
                        font_family="Inter",
                        weight=ft.FontWeight.W_800,
                        no_wrap=True,
                    ),
                    ft.Container(expand=True),
                    ft.Container(
                        width=58 * scale,
                        height=24 * scale,
                        alignment=ft.Alignment.CENTER,
                        on_click=on_view_all,
                        content=ft.Row(
                            spacing=3 * scale,
                            alignment=ft.MainAxisAlignment.CENTER,
                            controls=[
                                ft.Text(
                                    "View All",
                                    size=10 * scale,
                                    color="#FFFFFF",
                                    font_family="Inter",
                                    no_wrap=True,
                                ),
                                ft.Image(
                                    src=VIEW_ALL_ASSET,
                                    width=6 * scale,
                                    height=11 * scale,
                                    fit=ft.BoxFit.CONTAIN,
                                ),
                            ],
                        ),
                    ),
                ],
            ),
        )
    )
    if recent_records:
        for index, record in enumerate(recent_records):
            layers.append(
                ft.Container(
                    left=31.5 * scale,
                    top=(451 + index * 108) * scale,
                    width=330 * scale,
                    height=100 * scale,
                    content=_recent_comparison_card(
                        record,
                        330 * scale,
                        100 * scale,
                        scale,
                        lambda item: (
                            lambda _event: on_view_result(item)
                            if on_view_result is not None
                            else None
                        ),
                    ),
                )
            )
    else:
        layers.append(
            ft.Container(
                left=31.5 * scale,
                top=451 * scale,
                width=330 * scale,
                height=106 * scale,
                bgcolor="#D9D9D9",
                border_radius=38 * scale,
                padding=ft.Padding.symmetric(horizontal=18 * scale),
                shadow=ft.BoxShadow(
                    color=ft.Colors.with_opacity(0.25, ft.Colors.BLACK),
                    blur_radius=4 * scale,
                    offset=ft.Offset(0, 4 * scale),
                ),
                alignment=ft.Alignment.CENTER,
                on_click=on_start,
                content=ft.Column(
                    alignment=ft.MainAxisAlignment.CENTER,
                    horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                    spacing=4 * scale,
                    controls=[
                        ft.Text(
                            records_error or "No recent comparisons yet.",
                            size=12 * scale,
                            color="#043108",
                            font_family="Inter",
                            weight=ft.FontWeight.W_800,
                        ),
                        ft.Text(
                            (
                                "Please try again later."
                                if records_error
                                else "Your previous buyer comparisons will appear "
                                "here once you start comparing."
                            ),
                            size=10 * scale,
                            color="#2A4F27",
                            font_family="Inter",
                            text_align=ft.TextAlign.CENTER,
                            max_lines=2,
                        ),
                        *(
                            []
                            if records_error
                            else [
                                ft.Text(
                                    "Start your first comparison",
                                    size=10 * scale,
                                    color="#043108",
                                    font_family="Inter",
                                    weight=ft.FontWeight.W_700,
                                    text_align=ft.TextAlign.CENTER,
                                )
                            ]
                        ),
                    ],
                ),
            )
        )
    if on_start is not None:
        layers.append(
            ft.Container(
                left=54.5 * scale,
                top=324 * scale,
                width=284 * scale,
                height=48 * scale,
                bgcolor=ft.Colors.with_opacity(0, "#000000"),
                on_click=on_start,
            )
        )
    if on_history is not None:
        layers.append(
            ft.Container(
                left=126 * scale,
                top=763 * scale,
                width=74 * scale,
                height=60 * scale,
                bgcolor=ft.Colors.with_opacity(0, "#000000"),
                on_click=on_history,
            )
        )
    if on_home is not None:
        layers.append(
            ft.Container(
                left=52 * scale,
                top=763 * scale,
                width=74 * scale,
                height=60 * scale,
                bgcolor=ft.Colors.with_opacity(0, "#000000"),
                on_click=on_home,
            )
        )
    if on_profile is not None:
        layers.append(ft.Container(left=201 * scale, top=763 * scale, width=70 * scale,
                                   height=60 * scale, bgcolor=ft.Colors.with_opacity(0, "#000000"),
                                   on_click=on_profile))
    if on_settings is not None:
        layers.append(ft.Container(left=270 * scale, top=763 * scale, width=70 * scale,
                                   height=60 * scale, bgcolor=ft.Colors.with_opacity(0, "#000000"),
                                   on_click=on_settings))

    for control in layers:
        if isinstance(control, ft.Container) and control.on_click is not None:
            add_click_feedback(control, accent_color=NAV_ACTIVE)

    return ft.Stack(
        width=FRAME_WIDTH * scale,
        height=FRAME_HEIGHT * scale,
        clip_behavior=ft.ClipBehavior.NONE,
        controls=layers,
    )


def clamp(value: float, lower: float, upper: float) -> float:
    return min(max(value, lower), upper)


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
                style=ft.TextStyle(
                    shadow=ft.BoxShadow(
                        color=ft.Colors.with_opacity(0.25, ft.Colors.BLACK),
                        blur_radius=4 * scale,
                        offset=ft.Offset(0, 3 * scale),
                    )
                ),
            ),
        ],
    )


def build_desktop_nav_item(
    label: str,
    icon_asset: str,
    scale: float,
    *,
    selected: bool = False,
    on_click=None,
) -> ft.Container:
    return add_click_feedback(
        ft.Container(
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
        ),
        hover_color="#D2F79B" if selected else NAV_RAISED,
        accent_color=NAV_ACTIVE,
    )


def build_desktop_nav(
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
                build_desktop_nav_item(
                    "Home",
                    HOME_ICON_ASSET,
                    scale,
                    selected=True,
                    on_click=on_home,
                ),
                add_click_feedback(
                    ft.Container(
                        on_click=on_history,
                        content=build_desktop_nav_item(
                            "History", HISTORY_ICON_ASSET, scale
                        ),
                    ),
                    hover_color=NAV_RAISED,
                    accent_color=NAV_ACTIVE,
                ),
                build_desktop_nav_item("Profile", PROFILE_ICON_ASSET, scale, on_click=on_profile),
                build_desktop_nav_item(
                    "Settings", SETTINGS_ICON_ASSET, scale, on_click=on_settings
                ),
            ],
        ),
    )


def build_desktop_welcome(
    width: float,
    scale: float,
    farmer_name: str = "Farmer",
) -> ft.Container:
    return ft.Container(
        width=width,
        bgcolor="#4D0A0C07",
        border=ft.Border.all(
            scale,
            ft.Colors.with_opacity(0.14, "#FFFFFF"),
        ),
        border_radius=30 * scale,
        blur=ft.Blur(18 * scale, 18 * scale),
        clip_behavior=ft.ClipBehavior.HARD_EDGE,
        shadow=ft.BoxShadow(
            color=ft.Colors.with_opacity(0.28, ft.Colors.BLACK),
            blur_radius=18 * scale,
            offset=ft.Offset(0, 8 * scale),
        ),
        padding=26 * scale,
        content=ft.Column(
            spacing=10 * scale,
            controls=[
                ft.Row(
                    spacing=7 * scale,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    controls=[
                        ft.Text(
                            "Hello,",
                            size=34 * scale,
                            color="#FFFFFF",
                            font_family="Inter",
                            weight=ft.FontWeight.W_300,
                            no_wrap=True,
                        ),
                        ft.Text(
                            f"{farmer_name}!",
                            expand=True,
                            size=34 * scale,
                            color="#FFFFFF",
                            font_family="Inter",
                            weight=ft.FontWeight.W_800,
                            no_wrap=True,
                            overflow=ft.TextOverflow.ELLIPSIS,
                        ),
                    ],
                ),
                ft.Text(
                    "Let’s find the best buyer for your harvest.",
                    size=16 * scale,
                    color="#FFFFFF",
                    font_family="Inter",
                    weight=ft.FontWeight.W_500,
                    max_lines=2,
                ),
            ],
        ),
    )


def build_desktop_start_action(
    width: float,
    scale: float,
    on_click: Callable[[ft.ControlEvent], None] | None = None,
) -> ft.Container:
    return add_click_feedback(
        ft.Container(
            width=width,
            height=68 * scale,
            bgcolor="#265304",
            border=ft.Border.all(scale, "#FFFFFF"),
            border_radius=34 * scale,
            shadow=ft.BoxShadow(
                color=ft.Colors.with_opacity(0.32, ft.Colors.BLACK),
                blur_radius=12 * scale,
                offset=ft.Offset(0, 6 * scale),
            ),
            on_click=on_click,
            padding=ft.Padding.symmetric(horizontal=22 * scale),
            content=ft.Row(
                spacing=14 * scale,
                alignment=ft.MainAxisAlignment.CENTER,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                controls=[
                    ft.Image(
                        src=START_ICON_ASSET,
                        width=26 * scale,
                        height=26 * scale,
                        fit=ft.BoxFit.CONTAIN,
                    ),
                    ft.Text(
                        "Start Comparing",
                        size=20 * scale,
                        color="#FFFFFF",
                        font_family="Inter",
                        weight=ft.FontWeight.W_600,
                        no_wrap=True,
                    ),
                    ft.Image(
                        src=ARROW_ASSET,
                        width=25 * scale,
                        height=18 * scale,
                        fit=ft.BoxFit.CONTAIN,
                    ),
                ],
            ),
        ),
        hover_color="#367026",
        accent_color=NAV_ACTIVE,
    )


def build_desktop_recent(
    width: float,
    height: float,
    scale: float,
    *,
    records: tuple[comparison_records.ComparisonRecord, ...] = (),
    records_error: str | None = None,
    on_start: Callable[[ft.ControlEvent], None] | None = None,
    on_view_all: Callable[[ft.ControlEvent], None] | None = None,
    on_view_result: (
        Callable[[comparison_records.ComparisonRecord], None] | None
    ) = None,
) -> ft.Container:
    recent_records = comparison_records.newest_first(records)[:3]
    header = ft.Row(
        spacing=12 * scale,
        vertical_alignment=ft.CrossAxisAlignment.CENTER,
        controls=[
            ft.Image(
                src=RECENT_ICON_ASSET,
                width=23 * scale,
                height=23 * scale,
                fit=ft.BoxFit.CONTAIN,
            ),
            ft.Text(
                "Recent Comparisons",
                size=19 * scale,
                color="#FFFFFF",
                font_family="Inter",
                weight=ft.FontWeight.W_800,
            ),
            ft.Container(expand=True),
            ft.Container(
                on_click=on_view_all,
                content=ft.Row(
                    spacing=5 * scale,
                    controls=[
                        ft.Text(
                            "View All",
                            size=14 * scale,
                            color="#FFFFFF",
                            font_family="Inter",
                            weight=ft.FontWeight.W_500,
                            no_wrap=True,
                        ),
                        ft.Image(
                            src=VIEW_ALL_ASSET,
                            width=8 * scale,
                            height=14 * scale,
                            fit=ft.BoxFit.CONTAIN,
                        ),
                    ],
                ),
            ),
        ],
    )
    if recent_records:
        rows: ft.Control = ft.Column(
            expand=True,
            spacing=10 * scale,
            scroll=ft.ScrollMode.AUTO,
            controls=[
                _recent_comparison_card(
                    record,
                    width - 48 * scale,
                    max(
                        68 * scale,
                        min(
                            94 * scale,
                            (height - 116 * scale) / len(recent_records),
                        ),
                    ),
                    scale,
                    lambda item: (
                        lambda _event: on_view_result(item)
                        if on_view_result is not None
                        else None
                    ),
                )
                for record in recent_records
            ],
        )
    else:
        rows = ft.Container(
            expand=True,
            bgcolor="#D9D9D9",
            border_radius=30 * scale,
            padding=24 * scale,
            alignment=ft.Alignment.CENTER,
            shadow=ft.BoxShadow(
                color=ft.Colors.with_opacity(0.25, ft.Colors.BLACK),
                blur_radius=8 * scale,
                offset=ft.Offset(0, 4 * scale),
            ),
            content=ft.Column(
                alignment=ft.MainAxisAlignment.CENTER,
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                spacing=10 * scale,
                scroll=ft.ScrollMode.AUTO,
                controls=[
                    ft.Text(
                        records_error or "No recent comparisons yet.",
                        size=17 * scale,
                        color="#043108",
                        font_family="Inter",
                        weight=ft.FontWeight.W_800,
                        text_align=ft.TextAlign.CENTER,
                    ),
                    ft.Text(
                        (
                            "Please try again later."
                            if records_error
                            else "Your previous buyer comparisons will appear "
                            "here once you start comparing."
                        ),
                        size=14 * scale,
                        color="#2A4F27",
                        font_family="Inter",
                        weight=ft.FontWeight.W_500,
                        text_align=ft.TextAlign.CENTER,
                    ),
                    *(
                        []
                        if records_error
                        else [
                            ft.Container(
                                on_click=on_start,
                                content=ft.Text(
                                    "Start your first comparison",
                                    size=14 * scale,
                                    color="#043108",
                                    font_family="Inter",
                                    weight=ft.FontWeight.W_700,
                                    text_align=ft.TextAlign.CENTER,
                                ),
                            )
                        ]
                    ),
                ],
            ),
        )
    return ft.Container(
        width=width,
        height=height,
        bgcolor="#4D0A0C07",
        border=ft.Border.all(
            scale,
            ft.Colors.with_opacity(0.14, "#FFFFFF"),
        ),
        border_radius=32 * scale,
        blur=ft.Blur(18 * scale, 18 * scale),
        clip_behavior=ft.ClipBehavior.HARD_EDGE,
        shadow=ft.BoxShadow(
            color=ft.Colors.with_opacity(0.3, ft.Colors.BLACK),
            blur_radius=18 * scale,
            offset=ft.Offset(0, 8 * scale),
        ),
        padding=24 * scale,
        content=ft.Column(
            spacing=18 * scale,
            controls=[header, rows],
        ),
    )


def build_responsive_dashboard(
    width: float,
    height: float,
    *,
    farmer_name: str = "Farmer",
    records: tuple[comparison_records.ComparisonRecord, ...] = (),
    records_error: str | None = None,
    on_view_all: Callable[[ft.ControlEvent], None] | None = None,
    on_history: Callable[[ft.ControlEvent], None] | None = None,
    on_profile: Callable[[ft.ControlEvent], None] | None = None,
    on_settings: Callable[[ft.ControlEvent], None] | None = None,
    on_start: Callable[[ft.ControlEvent], None] | None = None,
    on_view_result: (
        Callable[[comparison_records.ComparisonRecord], None] | None
    ) = None,
    on_home: Callable[[ft.ControlEvent], None] | None = None,
) -> ft.Control:
    scale = clamp(width / 1000, 0.82, 1.15)
    side_margin = clamp(width * 0.055, 24, 84)
    content_width = min(width - 2 * side_margin, 1360)
    gap = clamp(width * 0.028, 18, 38)
    inline_header = width >= 920
    wide_layout = width >= 1000

    brand = build_desktop_brand(scale)
    navigation = build_desktop_nav(
        scale,
        on_home=on_home,
        on_history=on_history,
        on_profile=on_profile,
        on_settings=on_settings,
    )
    if inline_header:
        header: ft.Control = ft.Row(
            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            controls=[brand, navigation],
        )
        header_height = 78 * scale
    else:
        header = ft.Column(
            spacing=14 * scale,
            controls=[
                brand,
                ft.Container(
                    alignment=ft.Alignment.CENTER,
                    content=navigation,
                ),
            ],
        )
        header_height = 138 * scale

    if wide_layout:
        recent_height = min(
            460 * scale,
            max(270 * scale, height * 0.48),
        )
        column_gap = gap
        left_width = (content_width - column_gap) * 0.46
        right_width = content_width - column_gap - left_width
        action_width = min(left_width, 380 * scale)
        main_content: ft.Control = ft.Row(
            spacing=column_gap,
            vertical_alignment=ft.CrossAxisAlignment.START,
            controls=[
                ft.Column(
                    width=left_width,
                    horizontal_alignment=ft.CrossAxisAlignment.START,
                    spacing=22 * scale,
                    controls=[
                        build_desktop_welcome(left_width, scale, farmer_name),
                        build_desktop_start_action(
                            action_width, scale, on_click=on_start
                        ),
                    ],
                ),
                build_desktop_recent(
                    right_width,
                    recent_height,
                    scale,
                    records=records,
                    records_error=records_error,
                    on_start=on_start,
                    on_view_all=on_view_all,
                    on_view_result=on_view_result,
                ),
            ],
        )
    else:
        action_width = clamp(
            content_width * 0.42,
            240 * scale,
            360 * scale,
        )
        welcome_width = max(
            260 * scale,
            content_width - action_width - gap,
        )
        recent_height = min(
            340 * scale,
            max(245 * scale, height * 0.35),
        )
        main_content = ft.Column(
            spacing=gap,
            controls=[
                ft.Row(
                    spacing=gap,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    controls=[
                        build_desktop_welcome(welcome_width, scale, farmer_name),
                        build_desktop_start_action(
                            action_width, scale, on_click=on_start
                        ),
                    ],
                ),
                build_desktop_recent(
                    content_width,
                    recent_height,
                    scale,
                    records=records,
                    records_error=records_error,
                    on_start=on_start,
                    on_view_all=on_view_all,
                    on_view_result=on_view_result,
                ),
            ],
        )

    top_margin = 24 * scale
    stage_height = max(
        1,
        height - top_margin - 24 * scale - header_height,
    )
    body_height = (
        recent_height
        if wide_layout
        else 150 * scale + gap + recent_height
    )
    body_shift = min(
        clamp(height * 0.09, 36 * scale, 72 * scale),
        max(0, (stage_height - body_height) / 2),
    )
    return ft.Container(
        left=side_margin,
        top=top_margin,
        width=content_width,
        height=height - top_margin,
        content=ft.Column(
            spacing=0,
            controls=[
                header,
                ft.Container(
                    height=stage_height,
                    alignment=ft.Alignment.CENTER,
                    padding=ft.Padding.only(top=2 * body_shift),
                    content=ft.Column(
                        spacing=0,
                        scroll=ft.ScrollMode.AUTO,
                        controls=[main_content],
                    ),
                ),
            ],
        ),
    )


def main(
    page: ft.Page,
    *,
    supabase=None,
    on_start=None,
    on_home=None,
    on_history=None,
    on_profile=None,
    on_settings=None,
    on_view_result=None,
    on_shared_logout=None,
) -> None:
    page.padding = 0
    page.spacing = 0
    page.bgcolor = "#337302"
    page.fonts = {"Inter": "fonts/Inter-Variable.ttf"}
    page.theme = ft.Theme(font_family="Inter")
    farmer_name = "Farmer"
    if supabase is not None:
        try:
            from .farmer_profile import load_farmer_profile

            profile = load_farmer_profile(supabase)
            if profile.name != "Name not provided":
                farmer_name = profile.name.strip().split()[0]
        except Exception as error:
            logging.getLogger(__name__).warning(
                "Farmer dashboard profile load failed (%s)",
                type(error).__name__,
            )
    records: tuple[comparison_records.ComparisonRecord, ...] = ()
    records_error: str | None = None
    if supabase is not None:
        try:
            records = comparison_records.load_comparison_records(supabase)
        except Exception as error:
            logging.getLogger(__name__).warning(
                "Farmer comparison history load failed (%s)",
                type(error).__name__,
            )
            records = ()
            records_error = "Comparison history could not be loaded."

    root = ft.Stack(expand=True, clip_behavior=ft.ClipBehavior.NONE)
    page.add(root)

    def render(_event: ft.ControlEvent | None = None) -> None:
        width = page.width or FRAME_WIDTH
        height = page.height or FRAME_HEIGHT
        render_records = records
        if width <= 620:
            scale = min(width / FRAME_WIDTH, height / FRAME_HEIGHT, MAX_SCALE)
            screen_width = FRAME_WIDTH * scale
            screen_height = FRAME_HEIGHT * scale
            offset_x = (width - screen_width) / 2
            offset_y = (height - screen_height) / 2
            controls: list[ft.Control] = [
                ft.Image(
                    src=BACKGROUND_ASSET,
                    width=width,
                    height=height,
                    fit=ft.BoxFit.COVER,
                ),
                ft.Container(
                    width=width,
                    height=height,
                    bgcolor=ft.Colors.with_opacity(0.38, "#6F3A3A"),
                ),
                ft.Container(
                    width=width,
                    height=height,
                    gradient=dashboard_background_gradient(),
                ),
                ft.Container(
                    width=width,
                    height=height,
                    bgcolor=ft.Colors.with_opacity(0.08, "#D5E5C9"),
                ),
                ft.Container(
                    left=offset_x,
                    top=offset_y,
                    width=screen_width,
                    height=screen_height,
                    clip_behavior=ft.ClipBehavior.HARD_EDGE,
                    content=build_dashboard_content(
                        scale,
                        farmer_name=farmer_name,
                        use_reference_background=False,
                        records=render_records,
                        records_error=records_error,
                        on_home=on_home,
                        on_start=on_start,
                        on_history=on_history,
                        on_profile=on_profile,
                        on_settings=on_settings,
                        on_view_all=on_history,
                        on_view_result=on_view_result,
                    ),
                ),
            ]
        else:
            controls = [
                ft.Image(
                    src=BACKGROUND_ASSET,
                    width=width,
                    height=height,
                    fit=ft.BoxFit.COVER,
                ),
                ft.Container(
                    width=width,
                    height=height,
                    bgcolor=ft.Colors.with_opacity(0.38, "#6F3A3A"),
                ),
                ft.Container(
                    width=width,
                    height=height,
                    gradient=dashboard_background_gradient(),
                ),
                build_responsive_dashboard(width, height, farmer_name=farmer_name,
                                           records=render_records,
                                           records_error=records_error,
                                           on_start=on_start, on_history=on_history,
                                           on_profile=on_profile, on_settings=on_settings,
                                           on_home=on_home,
                                           on_view_all=on_history,
                                           on_view_result=on_view_result),
            ]

        root.controls = controls
        page.update()

    page.on_resize = render
    render()


if __name__ == "__main__":
    ft.run(main, assets_dir=str(Path(__file__).resolve().parent / "assets"))

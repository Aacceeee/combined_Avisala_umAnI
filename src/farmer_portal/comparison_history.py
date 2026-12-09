from __future__ import annotations

from collections.abc import Callable
from decimal import Decimal, InvalidOperation
import logging
from pathlib import Path

import flet as ft
from . import buyer_details
from . import ai_assistant as assistant
from . import farmer_dashboard as dashboard
from . import comparison_records
from .navigation_palette import (
    NAV_ACTIVE,
    NAV_BORDER,
    NAV_MUTED,
    NAV_RAISED,
    NAV_SURFACE,
)


FRAME_WIDTH = 393
FRAME_HEIGHT = 852
MOBILE_BREAKPOINT = 720
BACKGROUND_ASSET = dashboard.BACKGROUND_ASSET
BACK_ASSET = "register/register_back.svg"
HISTORY_ICON_ASSET = dashboard.RECENT_ICON_ASSET
START_ICON_ASSET = dashboard.START_ICON_ASSET
ARROW_ASSET = dashboard.ARROW_ASSET


def clamp(value: float, lower: float, upper: float) -> float:
    return min(max(value, lower), upper)


def shadow(scale: float, blur: float = 4, offset_y: float = 4) -> ft.BoxShadow:
    return ft.BoxShadow(
        color=ft.Colors.with_opacity(0.25, ft.Colors.BLACK),
        blur_radius=blur * scale,
        offset=ft.Offset(0, offset_y * scale),
    )


def _buyers_for_record(
    record: comparison_records.ComparisonRecord | None,
) -> tuple[buyer_details.Buyer, ...]:
    if record is None:
        return ()

    buyers = []
    for saved_buyer in record.buyer_results:
        try:
            price_per_kg = (
                Decimal(saved_buyer.price_per_kg)
                if saved_buyer.price_per_kg is not None
                else None
            )
        except InvalidOperation as error:
            raise ValueError(
                f"Saved price for {saved_buyer.name} is invalid."
            ) from error
        buyers.append(
            buyer_details.Buyer(
                name=saved_buyer.name,
                location=saved_buyer.location,
                distance=saved_buyer.distance_label,
                payment=saved_buyer.payment,
                price=saved_buyer.price,
                accepted_quantity=saved_buyer.accepted_quantity,
                payment_description=saved_buyer.payment_description,
                description=saved_buyer.description,
                status=saved_buyer.status,
                last_confirmed=saved_buyer.last_confirmed,
                phone_number=saved_buyer.phone_number,
                verified=True,
                buyer_profile_id=saved_buyer.buyer_id,
                offer_id=saved_buyer.offer_id,
                business_type=saved_buyer.business_type,
                requirements=saved_buyer.requirements,
                buyer_verification_status="verified",
                is_active=True,
                offer_verification_status="verified",
                is_current=True,
                is_sample=False,
                distance_km=saved_buyer.distance_km,
                price_per_kg=price_per_kg,
                comparison_rank=saved_buyer.rank,
                comparison_score=saved_buyer.score,
            )
        )
    return tuple(buyers)


def mobile_brand(scale: float) -> list[ft.Control]:
    return [
        ft.Image(
            src=dashboard.WORDMARK_ASSET,
            left=176 * scale,
            top=28 * scale,
            width=143 * scale,
            height=173 * scale,
            fit=ft.BoxFit.COVER,
        ),
        ft.Image(
            src=dashboard.BRAND_MARK_ASSET,
            left=75 * scale,
            top=61 * scale,
            width=95 * scale,
            height=83 * scale,
            fit=ft.BoxFit.COVER,
        ),
        ft.Container(
            left=16 * scale,
            top=146 * scale,
            width=361 * scale,
            height=22 * scale,
            alignment=ft.Alignment.CENTER,
            content=ft.Text(
                "Smarter Choices for Every Palay Harvest.",
                size=13 * scale,
                color="#FFFFFF",
                font_family="Inter",
                weight=ft.FontWeight.W_800,
                italic=True,
                no_wrap=True,
                text_align=ft.TextAlign.CENTER,
                style=ft.TextStyle(shadow=shadow(scale)),
            ),
        ),
    ]


def bottom_navigation(
    scale: float,
    *,
    active: str,
    on_home: Callable[[ft.ControlEvent], None] | None = None,
) -> ft.Container:
    items = [
        ("Home", dashboard.HOME_ICON_ASSET),
        ("History", dashboard.HISTORY_ICON_ASSET),
        ("Profile", dashboard.PROFILE_ICON_ASSET),
        ("Settings", dashboard.SETTINGS_ICON_ASSET),
    ]
    return ft.Container(
        width=330 * scale,
        height=60 * scale,
        bgcolor=NAV_SURFACE,
        border=ft.Border.all(scale, NAV_BORDER),
        border_radius=40 * scale,
        blur=ft.Blur(12 * scale, 12 * scale),
        shadow=shadow(scale),
        content=ft.Row(
            alignment=ft.MainAxisAlignment.SPACE_EVENLY,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            controls=[
                ft.Container(
                    width=64 * scale,
                    height=54 * scale,
                    bgcolor=NAV_RAISED if label == active else None,
                    border_radius=28 * scale,
                    alignment=ft.Alignment.CENTER,
                    on_click=(on_home if label == "Home" and on_home is not None
                              else assistant.NAV_ACTIONS.get(label)),
                    content=ft.Column(
                        alignment=ft.MainAxisAlignment.CENTER,
                        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                        spacing=1 * scale,
                        controls=[
                            ft.Image(
                                src=icon,
                                width=19 * scale,
                                height=19 * scale,
                                fit=ft.BoxFit.CONTAIN,
                                color=NAV_ACTIVE if label == active else NAV_MUTED,
                                color_blend_mode=ft.BlendMode.SRC_IN,
                            ),
                            ft.Text(
                                label,
                                size=12 * scale,
                                color=NAV_ACTIVE if label == active else NAV_MUTED,
                                font_family="Inter",
                                weight=ft.FontWeight.W_600,
                                no_wrap=True,
                            ),
                            ft.Container(
                                width=45 * scale,
                                height=2 * scale,
                                bgcolor=NAV_ACTIVE if label == active else None,
                            ),
                        ],
                    ),
                )
                for label, icon in items
            ],
        ),
    )


def empty_illustration(scale: float) -> ft.Control:
    return ft.Stack(
        width=132 * scale,
        height=110 * scale,
        controls=[
            ft.Icon(
                ft.Icons.ECO,
                left=11 * scale,
                top=10 * scale,
                size=88 * scale,
                color="#BFC7B4",
            ),
            ft.Icon(
                ft.Icons.ECO,
                left=57 * scale,
                top=17 * scale,
                size=72 * scale,
                color="#BFC7B4",
            ),
            ft.Container(
                left=46 * scale,
                top=8 * scale,
                width=48 * scale,
                height=68 * scale,
                bgcolor="#265304",
                border_radius=10 * scale,
                alignment=ft.Alignment.CENTER,
                content=ft.Icon(
                    ft.Icons.CHECKLIST,
                    size=50 * scale,
                    color="#E5EBDD",
                ),
            ),
            ft.Container(
                left=65 * scale,
                top=55 * scale,
                width=45 * scale,
                height=40 * scale,
                bgcolor="#D9D9D9",
                border_radius=22 * scale,
                alignment=ft.Alignment.CENTER,
                content=ft.Icon(
                    ft.Icons.VISIBILITY,
                    size=34 * scale,
                    color="#265304",
                ),
            ),
        ],
    )


def start_comparing_button(
    scale: float,
    *,
    width: float,
    on_click: Callable[[ft.ControlEvent], None],
) -> ft.Container:
    return ft.Container(
        width=width,
        height=48 * scale,
        bgcolor="#265304",
        border=ft.Border.all(scale, "#FFFFFF"),
        border_radius=24 * scale,
        shadow=shadow(scale),
        on_click=on_click,
        content=ft.Row(
            alignment=ft.MainAxisAlignment.CENTER,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            spacing=9 * scale,
            controls=[
                ft.Image(
                    src=START_ICON_ASSET,
                    width=20 * scale,
                    height=19 * scale,
                    fit=ft.BoxFit.CONTAIN,
                ),
                ft.Text(
                    "Start Comparing",
                    size=16 * scale,
                    color="#FFFFFF",
                    font_family="Inter",
                    weight=ft.FontWeight.W_600,
                    no_wrap=True,
                ),
                ft.Image(
                    src=ARROW_ASSET,
                    width=23 * scale,
                    height=15 * scale,
                    fit=ft.BoxFit.CONTAIN,
                ),
            ],
        ),
    )


def comparison_card(
    scale: float,
    width: float,
    record: comparison_records.ComparisonRecord,
    on_view_result: Callable[[comparison_records.ComparisonRecord], None],
    on_delete: Callable[[comparison_records.ComparisonRecord], None],
    *,
    desktop: bool = False,
) -> ft.Container:
    height = (104 if desktop else 100) * scale
    image_size = (84 if desktop else 82) * scale
    button_width = (112 if desktop else 82) * scale
    view_height = (58 if desktop else 48) * scale
    delete_height = (28 if desktop else 24) * scale
    return ft.Container(
        width=width,
        height=height,
        bgcolor="#D9D9D9",
        border_radius=40 * scale,
        padding=8 * scale,
        shadow=shadow(scale, blur=6),
        content=ft.Row(
            spacing=9 * scale,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            controls=[
                ft.Image(
                    src=dashboard.PALAY_THUMBNAIL_ASSET,
                    width=image_size,
                    height=image_size,
                    fit=ft.BoxFit.COVER,
                    border_radius=24 * scale,
                ),
                ft.Column(
                    expand=True,
                    spacing=5 * scale,
                    alignment=ft.MainAxisAlignment.CENTER,
                    controls=[
                        ft.Text(
                            f"{record.crop} · {record.quantity_label}",
                            size=(17 if desktop else 13) * scale,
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
                                    size=16 * scale,
                                    color="#347500",
                                ),
                                ft.Text(
                                    record.location,
                                    expand=True,
                                    size=(13 if desktop else 10) * scale,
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
                                    size=16 * scale,
                                    color="#347500",
                                ),
                                ft.Text(
                                    record.date_label,
                                    size=(13 if desktop else 10) * scale,
                                    color="#31562C",
                                    font_family="Inter",
                                    no_wrap=True,
                                ),
                            ],
                        ),
                    ],
                ),
                ft.Column(
                    spacing=3 * scale,
                    alignment=ft.MainAxisAlignment.CENTER,
                    horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                    controls=[
                        ft.Container(
                            width=button_width,
                            height=view_height,
                            bgcolor="#A7C6A0",
                            border_radius=32 * scale,
                            alignment=ft.Alignment.CENTER,
                            shadow=shadow(scale, blur=4),
                            on_click=lambda _event: on_view_result(record),
                            content=ft.Row(
                                alignment=ft.MainAxisAlignment.CENTER,
                                spacing=1 * scale,
                                controls=[
                                    ft.Text(
                                        "View Result",
                                        size=(12 if desktop else 9) * scale,
                                        color="#043108",
                                        font_family="Inter",
                                        weight=ft.FontWeight.W_800,
                                        no_wrap=True,
                                    ),
                                    ft.Icon(
                                        ft.Icons.CHEVRON_RIGHT,
                                        size=18 * scale,
                                        color="#043108",
                                    ),
                                ],
                            ),
                        ),
                        ft.Container(
    width=button_width,
    height=delete_height,
    alignment=ft.Alignment.CENTER,
    on_click=lambda _event: on_delete(record),
    content=ft.Row(
        alignment=ft.MainAxisAlignment.CENTER,
        spacing=4 * scale,
        controls=[
            ft.Icon(
                ft.Icons.DELETE_OUTLINE,
                size=(15 if desktop else 13) * scale,
                color="#8A3933",
            ),
            ft.Text(
                "Delete",
                size=(11 if desktop else 9) * scale,
                color="#8A3933",
                font_family="Inter",
                weight=ft.FontWeight.W_700,
                no_wrap=True,
            ),
        ],
    ),
),
                    ],
                ),
            ],
        ),
    )

def mobile_history(
    scale: float,
    on_start: Callable[[ft.ControlEvent], None],
    *,
    records: tuple[comparison_records.ComparisonRecord, ...] = (),
    records_load_error: bool = False,
    on_back: Callable[[ft.ControlEvent], None] | None = None,
    on_home: Callable[[ft.ControlEvent], None] | None = None,
    on_view_result: (
        Callable[[comparison_records.ComparisonRecord], None] | None
    ) = None,
    on_delete: Callable[[comparison_records.ComparisonRecord], None] | None = None,
) -> ft.Stack:
    ordered_records = comparison_records.newest_first(records)
    glass = ft.Container(
        left=15 * scale,
        top=212 * scale,
        width=363 * scale,
        height=456 * scale,
        bgcolor="#4D0A0C07",
        border=ft.Border.all(scale, "#1CFFFFFF"),
        border_radius=40 * scale,
        blur=ft.Blur(12.5 * scale, 12.5 * scale),
        shadow=shadow(scale),
    )
    heading = ft.Row(
        spacing=13 * scale,
        vertical_alignment=ft.CrossAxisAlignment.CENTER,
        controls=[
            ft.Image(
                src=HISTORY_ICON_ASSET,
                width=34 * scale,
                height=32 * scale,
                fit=ft.BoxFit.CONTAIN,
            ),
            ft.Column(
                spacing=1 * scale,
                controls=[
                    ft.Text(
                        "Comparison History",
                        size=20 * scale,
                        color="#FFFFFF",
                        font_family="Inter",
                        weight=ft.FontWeight.W_800,
                        no_wrap=True,
                        style=ft.TextStyle(shadow=shadow(scale)),
                    ),
                    ft.Text(
                        "Your past buyer comparisons",
                        size=13 * scale,
                        color="#FFFFFF",
                        font_family="Inter",
                        no_wrap=True,
                        style=ft.TextStyle(shadow=shadow(scale)),
                    ),
                ],
            ),
        ],
    )
    empty_card = ft.Container(
        width=328 * scale,
        height=330 * scale,
        bgcolor="#D9D9D9",
        border_radius=30 * scale,
        padding=16 * scale,
        shadow=shadow(scale, blur=8),
        content=ft.Column(
            alignment=ft.MainAxisAlignment.CENTER,
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            spacing=10 * scale,
            controls=[
                empty_illustration(scale),
                ft.Text(
                    (
                        "Comparison history could not be loaded."
                        if records_load_error
                        else "No comparison history yet."
                    ),
                    size=18 * scale,
                    color="#043108",
                    font_family="Inter",
                    weight=ft.FontWeight.W_800,
                    text_align=ft.TextAlign.CENTER,
                    no_wrap=True,
                    style=ft.TextStyle(shadow=shadow(scale)),
                ),
                ft.Text(
                    (
                        "Please try again later."
                        if records_load_error
                        else "Your previous buyer comparisons will appear here "
                        "once you start comparing."
                    ),
                    width=260 * scale,
                    size=13 * scale,
                    color="#2A4F27",
                    font_family="Inter",
                    weight=ft.FontWeight.W_600,
                    text_align=ft.TextAlign.CENTER,
                    max_lines=3,
                ),
                *(
                    []
                    if records_load_error
                    else [
                        start_comparing_button(
                            scale,
                            width=284 * scale,
                            on_click=on_start,
                        )
                    ]
                ),
            ],
        ),
    )
    history_items: list[ft.Control] = (
        [
            comparison_card(
                scale,
                328 * scale,
                record,
                on_view_result or (lambda _record: None),
                on_delete or (lambda _record: None),
            )
            for record in ordered_records
        ]
        if ordered_records
        else [empty_card]
    )
    return ft.Stack(
        width=FRAME_WIDTH * scale,
        height=FRAME_HEIGHT * scale,
        clip_behavior=ft.ClipBehavior.HARD_EDGE,
        controls=[
            ft.Container(
                left=12 * scale,
                top=62 * scale,
                width=42 * scale,
                height=36 * scale,
                on_click=on_back,
                content=ft.Image(
                    src=BACK_ASSET,
                    fit=ft.BoxFit.CONTAIN,
                ),
            ),
            *mobile_brand(scale),
            glass,
            ft.Container(
                left=30 * scale,
                top=226 * scale,
                width=333 * scale,
                height=44 * scale,
                content=heading,
            ),
            ft.Container(
                left=30 * scale,
                top=286 * scale,
                width=333 * scale,
                height=372 * scale,
                content=ft.Column(
                    spacing=12 * scale,
                    scroll=ft.ScrollMode.AUTO,
                    controls=history_items,
                ),
            ),
            ft.Container(
                left=31.5 * scale,
                top=763 * scale,
                content=bottom_navigation(
                    scale,
                    active="History",
                    on_home=on_home,
                ),
            ),
        ],
    )


def desktop_navigation(
    scale: float,
    *,
    on_home: Callable[[ft.ControlEvent], None] | None = None,
) -> ft.Container:
    items = [
        ("Home", dashboard.HOME_ICON_ASSET),
        ("History", dashboard.HISTORY_ICON_ASSET),
        ("Profile", dashboard.PROFILE_ICON_ASSET),
        ("Settings", dashboard.SETTINGS_ICON_ASSET),
    ]
    return ft.Container(
        bgcolor=NAV_SURFACE,
        border=ft.Border.all(scale, NAV_BORDER),
        border_radius=24 * scale,
        blur=ft.Blur(12 * scale, 12 * scale),
        padding=6 * scale,
        content=ft.Row(
            spacing=3 * scale,
            controls=[
                ft.Container(
                    on_click=(
                        on_home
                        if label == "Home"
                        else assistant.NAV_ACTIONS.get(label)
                    ),
                    content=dashboard.build_desktop_nav_item(
                        label,
                        icon,
                        scale,
                        selected=label == "History",
                    ),
                )
                for label, icon in items
            ],
        ),
    )


def desktop_header(
    scale: float,
    on_back: Callable[[ft.ControlEvent], None] | None = None,
    on_home: Callable[[ft.ControlEvent], None] | None = None,
    *,
    width: float | None = None,
) -> ft.Control:
    back = ft.Container(
        width=42 * scale,
        height=36 * scale,
        on_click=on_back,
        content=ft.Image(src=BACK_ASSET, fit=ft.BoxFit.CONTAIN),
    )
    brand = dashboard.build_desktop_brand(scale)
    navigation = desktop_navigation(scale, on_home=on_home)
    if width is not None and width < 1000:
        return ft.Column(
            spacing=12 * scale,
            controls=[
                ft.Row(
                    spacing=16 * scale,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    controls=[back, brand],
                ),
                ft.Container(
                    alignment=ft.Alignment.CENTER,
                    content=navigation,
                ),
            ],
        )
    return ft.Row(
        spacing=16 * scale,
        vertical_alignment=ft.CrossAxisAlignment.CENTER,
        controls=[
            back,
            brand,
            ft.Container(expand=True),
            navigation,
        ],
    )


def desktop_empty_card(
    scale: float,
    width: float,
    on_start: Callable[[ft.ControlEvent], None],
    *,
    records_load_error: bool = False,
) -> ft.Container:
    return ft.Container(
        width=width,
        expand=True,
        bgcolor="#D9D9D9",
        border_radius=30 * scale,
        padding=28 * scale,
        shadow=shadow(scale, blur=8),
        content=ft.Column(
            alignment=ft.MainAxisAlignment.CENTER,
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            spacing=16 * scale,
            scroll=ft.ScrollMode.AUTO,
            controls=[
                empty_illustration(scale * 1.15),
                ft.Text(
                    (
                        "Comparison history could not be loaded."
                        if records_load_error
                        else "No comparison history yet."
                    ),
                    size=22 * scale,
                    color="#043108",
                    font_family="Inter",
                    weight=ft.FontWeight.W_800,
                    text_align=ft.TextAlign.CENTER,
                    style=ft.TextStyle(shadow=shadow(scale)),
                ),
                ft.Text(
                    (
                        "Please try again later."
                        if records_load_error
                        else "Your previous buyer comparisons will appear here "
                        "once you start comparing."
                    ),
                    size=16 * scale,
                    color="#2A4F27",
                    font_family="Inter",
                    weight=ft.FontWeight.W_600,
                    text_align=ft.TextAlign.CENTER,
                ),
                *(
                    []
                    if records_load_error
                    else [
                        start_comparing_button(
                            scale,
                            width=330 * scale,
                            on_click=on_start,
                        )
                    ]
                ),
            ],
        ),
    )


def desktop_history(
    width: float,
    height: float,
    on_start: Callable[[ft.ControlEvent], None],
    *,
    records: tuple[comparison_records.ComparisonRecord, ...] = (),
    records_load_error: bool = False,
    on_back: Callable[[ft.ControlEvent], None] | None = None,
    on_home: Callable[[ft.ControlEvent], None] | None = None,
    on_view_result: (
        Callable[[comparison_records.ComparisonRecord], None] | None
    ) = None,
    on_delete: Callable[[comparison_records.ComparisonRecord], None] | None = None,
) -> ft.Control:
    ordered_records = comparison_records.newest_first(records)
    scale = clamp(min(width / 1360, height / 900), 0.65, 1.12)
    side_margin = clamp(width * 0.05, 28, 84)
    content_width = width - 2 * side_margin
    header = desktop_header(
        scale,
        on_back=on_back,
        on_home=on_home,
        width=width,
    )
    header_height = (138 if width < 1000 else 78) * scale
    panel_top_min = 20 * scale + header_height + 20 * scale
    available_height = max(240 * scale, height - panel_top_min - 20 * scale)
    target_panel_height = clamp(height * 0.62, 420 * scale, 580 * scale)
    panel_height = min(target_panel_height, available_height)
    panel_top = max((height - panel_height) / 2, panel_top_min)
    panel_top = min(panel_top, max(panel_top_min, height - panel_height - 16 * scale))
    panel_width = min(content_width, 1000 * scale)
    inner_width = panel_width - 48 * scale
    card_width = min(900 * scale, inner_width)
    body: ft.Control = (
        ft.Container(
            width=card_width,
            expand=True,
            content=ft.Column(
                spacing=12 * scale,
                scroll=ft.ScrollMode.AUTO,
                controls=[
                    comparison_card(
                        scale,
                        card_width - 8 * scale,
                        record,
                        on_view_result or (lambda _record: None),
                        on_delete or (lambda _record: None),
                        desktop=True,
                    )
                    for record in ordered_records
                ],
            ),
        )
        if ordered_records
        else desktop_empty_card(
            scale,
            card_width,
            on_start,
            records_load_error=records_load_error,
        )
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
                border_radius=34 * scale,
                blur=ft.Blur(18 * scale, 18 * scale),
                shadow=shadow(scale, blur=18, offset_y=8),
                padding=24 * scale,
                content=ft.Column(
                    width=inner_width,
                    expand=True,
                    spacing=16 * scale,
                    horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                    controls=[
                        ft.Container(
                            width=card_width,
                            content=ft.Row(
                                spacing=12 * scale,
                                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                                controls=[
                                    ft.Image(
                                        src=HISTORY_ICON_ASSET,
                                        width=30 * scale,
                                        height=30 * scale,
                                        fit=ft.BoxFit.CONTAIN,
                                    ),
                                    ft.Column(
                                        spacing=2 * scale,
                                        controls=[
                                            ft.Text(
                                                "Comparison History",
                                                size=24 * scale,
                                                color="#FFFFFF",
                                                font_family="Inter",
                                                weight=ft.FontWeight.W_800,
                                            ),
                                            ft.Text(
                                                "Your past buyer comparisons",
                                                size=15 * scale,
                                                color="#FFFFFF",
                                                font_family="Inter",
                                            ),
                                        ],
                                    ),
                                ],
                            ),
                        ),
                        body,
                    ],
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
    initial_record=None,
    initial_record_id: str | None = None,
    records: tuple[comparison_records.ComparisonRecord, ...] | None = None,
    supabase=None,
    on_home=None,
    on_start=None,
) -> None:
    page.padding = 0
    page.spacing = 0
    page.bgcolor = "#337302"
    page.fonts = {"Inter": "fonts/Inter-Variable.ttf"}
    page.theme = ft.Theme(font_family="Inter")
    external_home = on_home
    records_load_error = False
    if records is None:
        if supabase is None:
            records = ()
        else:
            try:
                records = comparison_records.load_comparison_records(supabase)
            except Exception as error:
                logging.getLogger(__name__).warning(
                    "Farmer comparison history load failed (%s)",
                    type(error).__name__,
                )
                records = ()
                records_load_error = True
    records = records or ()
    if initial_record_id is None and isinstance(
        initial_record,
        comparison_records.ComparisonRecord,
    ):
        initial_record_id = initial_record.id
    if initial_record_id is not None:
        initial_record = next(
            (record for record in records if record.id == initial_record_id),
            None,
        )
    elif supabase is not None and isinstance(
        initial_record,
        comparison_records.ComparisonRecord,
    ):
        initial_record = next(
            (
                record
                for record in records
                if record.id == initial_record.id
            ),
            None,
        )

    def on_start_comparing(_event: ft.ControlEvent) -> None:
        if on_start is not None:
            on_start(_event)
            return
        show_feedback(
            page,
            "Comparison setup isn't connected in this preview yet.",
        )

    def on_back(_event: ft.ControlEvent) -> None:
        if external_home is not None:
            external_home(_event)
            return
        show_feedback(
            page,
            "Back navigation is available when History is opened from another screen.",
        )

    def on_home(_event: ft.ControlEvent) -> None:
        if external_home is not None:
            external_home(_event)
            return
        show_feedback(page, "Home is not connected in this preview.")

    from . import history_comparison_details
    from . import history_buyer_details
    from . import buyer_contact
    from . import buyer_details as bd

    state: dict[str, object] = {
        "view": "details" if initial_record is not None else "history",
        "record": initial_record,
        "buyer": None,
        "records": (
            records or ()
        ),
    }

    def on_view_result(record: comparison_records.ComparisonRecord) -> None:
        state["record"] = record
        state["buyer"] = None
        state["view"] = "details"
        render()

    def on_delete(record: comparison_records.ComparisonRecord) -> None:
        dialog: ft.AlertDialog

        def close_dialog(_event: ft.ControlEvent) -> None:
            dialog.open = False
            dialog.update()

        def confirm_delete(_event: ft.ControlEvent) -> None:
            close_dialog(_event)
            if supabase is not None:
                try:
                    comparison_records.delete_comparison_record(
                        supabase,
                        record.id,
                    )
                except Exception as error:
                    logging.getLogger(__name__).warning(
                        "Comparison deletion failed (%s).",
                        type(error).__name__,
                    )
                    show_feedback(
                        page,
                        "The comparison could not be deleted. Check your account permissions and try again.",
                    )
                    return

            current_records = state["records"]
            if isinstance(current_records, tuple):
                state["records"] = tuple(
                    item
                    for item in current_records
                    if item.id != record.id
                )

            current_record = state.get("record")
            if (
                isinstance(current_record, comparison_records.ComparisonRecord)
                and current_record.id == record.id
            ):
                state["record"] = None
                if state["view"] == "details":
                    state["view"] = "history"
            render()

        dialog = ft.AlertDialog(
            modal=True,
            title=ft.Text(
                "Delete comparison?",
                color="#043108",
                font_family="Inter",
                weight=ft.FontWeight.W_800,
            ),
            content=ft.Text(
                f"Remove {record.crop} · {record.quantity_label} from your history?",
                color="#31562C",
                font_family="Inter",
            ),
            bgcolor="#D9D9D9",
            actions=[
                ft.TextButton(
                    "Cancel",
                    on_click=close_dialog,
                    style=ft.ButtonStyle(color="#31562C"),
                ),
                ft.TextButton(
                    "Delete",
                    on_click=confirm_delete,
                    style=ft.ButtonStyle(color="#8A1F1A"),
                ),
            ],
            actions_alignment=ft.MainAxisAlignment.END,
        )
        page.show_dialog(dialog)

    def on_back_to_history(_event: ft.ControlEvent) -> None:
        state["view"] = "history"
        render()

    def on_view_buyer(buyer: bd.Buyer) -> None:
        state["buyer"] = buyer
        state["view"] = "buyer"
        render()

    def on_back_to_details(_event: ft.ControlEvent) -> None:
        state["view"] = "details"
        render()

    def on_new_comparison(_event: ft.ControlEvent) -> None:
        on_start_comparing(_event)

    def on_contact(_event: ft.ControlEvent) -> None:
        state["view"] = "contact"
        render()

    def on_back_to_buyer(_event: ft.ControlEvent) -> None:
        state["view"] = "buyer"
        render()

    def on_call(_event: ft.ControlEvent) -> None:
        show_feedback(
            page,
            "Calling is not connected yet. Use the displayed trader number "
            "to contact them.",
        )

    def on_settings(_event: ft.ControlEvent) -> None:
        show_feedback(page, "Settings is a frontend preview and isn't connected yet.")

    root = ft.Stack(expand=True, clip_behavior=ft.ClipBehavior.NONE)
    page.add(root)

    def render(_event: ft.ControlEvent | None = None) -> None:
        width = page.width or FRAME_WIDTH
        height = page.height or FRAME_HEIGHT
        current_records = state["records"]
        ordered_records = comparison_records.newest_first(
            current_records if isinstance(current_records, tuple) else ()
        )
        current_record = state.get("record") or (
            ordered_records[0] if ordered_records else None
        )
        if not isinstance(current_record, comparison_records.ComparisonRecord):
            current_record = None
        if state["view"] == "details" and current_record is None:
            state["view"] = "history"
        current_buyers = _buyers_for_record(current_record)
        current_buyer = state.get("buyer")
        if not isinstance(current_buyer, bd.Buyer):
            current_buyer = None
        if state["view"] in ("buyer", "contact") and current_buyer is None:
            state["view"] = "details"

        if width < MOBILE_BREAKPOINT and height >= width:
            scale = min(width / FRAME_WIDTH, height / FRAME_HEIGHT, 1.15)
            screen_width = FRAME_WIDTH * scale
            screen_height = FRAME_HEIGHT * scale
            screen_left = (width - screen_width) / 2
            screen_top = (height - screen_height) / 2

            if state["view"] == "contact" and current_buyer is not None:
                inner = buyer_contact.mobile_screen(
                    scale,
                    current_buyer,
                    on_back_to_buyer,
                    on_call,
                    on_settings,
                    on_home,
                    active="History",
                )
            elif state["view"] == "buyer" and current_buyer is not None:
                inner = history_buyer_details.mobile_screen(
                    scale,
                    current_buyer,
                    on_back_to_details,
                    on_contact,
                    on_home=on_home,
                    on_settings=on_settings,
                )
            elif state["view"] == "details" and current_record is not None:
                inner = history_comparison_details.mobile_screen(
                    scale,
                    current_record,
                    current_buyers,
                    on_back_to_history,
                    on_new_comparison,
                    on_view_buyer,
                    on_home=on_home,
                    on_settings=on_settings,
                )
            else:
                inner = mobile_history(
                    scale,
                    on_start_comparing,
                    records=current_records
                    if isinstance(current_records, tuple)
                    else (),
                    records_load_error=records_load_error,
                    on_back=on_back,
                    on_home=on_home,
                    on_view_result=on_view_result,
                    on_delete=on_delete,
                )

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
                    bgcolor=ft.Colors.with_opacity(0.38, "#6F3A3A"),
                ),
                ft.Container(
                    width=width,
                    height=height,
                    gradient=dashboard.dashboard_background_gradient(),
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
                    content=inner,
                ),
            ]
        else:
            if state["view"] == "contact" and current_buyer is not None:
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
            elif state["view"] == "buyer" and current_buyer is not None:
                screen = history_buyer_details.desktop_screen(
                    width,
                    height,
                    current_buyer,
                    on_back_to_details,
                    on_contact,
                    on_home=on_home,
                    on_settings=on_settings,
                )
            elif state["view"] == "details" and current_record is not None:
                screen = history_comparison_details.desktop_screen(
                    width,
                    height,
                    current_record,
                    current_buyers,
                    on_back_to_history,
                    on_new_comparison,
                    on_view_buyer,
                    on_home=on_home,
                    on_settings=on_settings,
                )
            else:
                screen = desktop_history(
                    width,
                    height,
                    on_start_comparing,
                    records=current_records
                    if isinstance(current_records, tuple)
                    else (),
                    records_load_error=records_load_error,
                    on_back=on_back,
                    on_home=on_home,
                    on_view_result=on_view_result,
                    on_delete=on_delete,
                )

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
                    bgcolor=ft.Colors.with_opacity(0.38, "#6F3A3A"),
                ),
                ft.Container(
                    width=width,
                    height=height,
                    gradient=dashboard.dashboard_background_gradient(),
                ),
                screen,
            ]
        root.controls = layers
        page.update()

    page.on_resize = render
    render()


if __name__ == "__main__":
    ft.run(main, assets_dir=str(Path(__file__).resolve().parent / "assets"))

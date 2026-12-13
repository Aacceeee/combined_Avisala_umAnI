from __future__ import annotations

"""Buyer form for creating or updating a palay purchasing offer."""

import sys
from collections.abc import Callable
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import flet as ft
from views.buyer_portal import common
from views.buyer_portal.dashboard import BuyerAccount


FRAME_WIDTH = common.FRAME_WIDTH
FRAME_HEIGHT = common.FRAME_HEIGHT
MOBILE_BREAKPOINT = common.MOBILE_BREAKPOINT
PAYMENT_METHODS = (
    "Cash upon weighing",
    "Bank transfer",
    "Cash on delivery",
)


def _heading(scale: float, *, compact: bool = False) -> ft.Row:
    return ft.Row(
        spacing=12 * scale,
        vertical_alignment=ft.CrossAxisAlignment.CENTER,
        controls=[
            ft.Icon(ft.Icons.SHARE, size=34 * scale, color="#FFFFFF"),
            ft.Column(
                expand=True,
                spacing=2 * scale,
                controls=[
                    ft.Text(
                        "Manage Palay Offer",
                        size=(21 if compact else 27) * scale,
                        color="#FFFFFF",
                        font_family="Inter",
                        weight=ft.FontWeight.W_800,
                    ),
                    ft.Text(
                        "Set your buying price, contact number, accepted volume, and terms.",
                        size=(11 if compact else 14) * scale,
                        color="#FFFFFF",
                        font_family="Inter",
                        max_lines=2,
                    ),
                ],
            ),
        ],
    )


def _field_label(scale: float, label: str) -> ft.Text:
    return ft.Text(
        label,
        size=14 * scale,
        color="#043108",
        font_family="Inter",
        weight=ft.FontWeight.W_500,
    )


def _input(
    scale: float,
    width: float,
    hint: str,
    value: str,
    on_change: Callable[[ft.ControlEvent], None],
    *,
    multiline: bool = False,
    keyboard_type: ft.KeyboardType | None = None,
) -> ft.TextField:
    return ft.TextField(
        width=width,
        value=value,
        hint_text=hint,
        on_change=on_change,
        multiline=multiline,
        min_lines=3 if multiline else 1,
        max_lines=4 if multiline else 1,
        keyboard_type=keyboard_type,
        text_size=13 * scale,
        color="#173D12",
        cursor_color="#000000",
        hint_style=ft.TextStyle(color="#9BA696", size=13 * scale),
        filled=True,
        fill_color="#FFF9F8",
        border=ft.InputBorder.OUTLINE,
        border_radius=24 * scale,
        border_width=1.2 * scale,
        border_color="#2E6908",
        focused_border_width=1.5 * scale,
        focused_border_color="#1E5100",
        content_padding=ft.Padding.symmetric(
            horizontal=12 * scale,
            vertical=(12 if multiline else 10) * scale,
        ),
        height=(68 if multiline else 44) * scale,
        dense=True,
    )


def _payment_dropdown(
    scale: float,
    width: float,
    value: str,
    on_change: Callable[[ft.ControlEvent], None],
) -> ft.Dropdown:
    options = [
        ft.DropdownOption(key=option, text=option)
        for option in PAYMENT_METHODS
    ]
    return ft.Dropdown(
        width=width,
        value=value or None,
        options=options,
        hint_text="Select payment method",
        on_select=on_change,
        text_size=13 * scale,
        color="#173D12",
        hint_style=ft.TextStyle(color="#9BA696", size=13 * scale),
        filled=True,
        fill_color="#FFF9F8",
        border=ft.InputBorder.OUTLINE,
        border_radius=24 * scale,
        border_width=1.2 * scale,
        border_color="#2E6908",
        focused_border_width=1.5 * scale,
        focused_border_color="#1E5100",
        content_padding=ft.Padding.symmetric(horizontal=12 * scale),
        height=44 * scale,
        dense=True,
    )


def _form_card(
    scale: float,
    values: dict[str, str],
    on_change: Callable[[str, ft.ControlEvent], None],
    *,
    width: float,
) -> ft.Container:
    field_width = max(0, width - 28 * scale)
    fields: list[ft.Control] = [
        ft.Text(
            "Update Purchasing Offer",
            size=17 * scale,
            color="#043108",
            font_family="Inter",
            weight=ft.FontWeight.W_600,
        ),
        _field_label(scale, "Buying Price (₱ per kg)"),
        _input(
            scale,
            field_width,
            "Enter buying price (e.g., 23.00)",
            values.get("buying_price", ""),
            lambda e: on_change("buying_price", e),
            keyboard_type=ft.KeyboardType.NUMBER,
        ),
        _field_label(scale, "Max Accepted Quantity (kg)"),
        _input(
            scale,
            field_width,
            "Enter accepted quantity (e.g., 2000)",
            values.get("accepted_quantity", ""),
            lambda e: on_change("accepted_quantity", e),
            keyboard_type=ft.KeyboardType.NUMBER,
        ),
        _field_label(scale, "Contact Number"),
        _input(
            scale,
            field_width,
            "Enter a Philippine mobile number",
            values.get("contact_number", ""),
            lambda e: on_change("contact_number", e),
            keyboard_type=ft.KeyboardType.PHONE,
        ),
        _field_label(scale, "Payment Method"),
        _payment_dropdown(
            scale,
            field_width,
            values.get("payment_method", ""),
            lambda e: on_change("payment_method", e),
        ),
        ft.Container(
            padding=ft.Padding.only(top=14 * scale),
            content=_field_label(scale, "Purchasing Requirements / Notes"),
        ),
        _input(
            scale,
            field_width,
            "Enter purchasing requirements / notes...",
            values.get("requirements", ""),
            lambda e: on_change("requirements", e),
            multiline=True,
        ),
        ft.Row(
            spacing=7 * scale,
            vertical_alignment=ft.CrossAxisAlignment.START,
            controls=[
                ft.Icon(ft.Icons.INFO, size=15 * scale, color="#4A4D4A"),
                ft.Text(
                    "Your contact number is encrypted and saved with your Buyer profile.",
                    expand=True,
                    size=11 * scale,
                    color="#043108",
                    font_family="Inter",
                    max_lines=2,
                ),
            ],
        ),
    ]
    return ft.Container(
        bgcolor="#D9D9D9",
        border_radius=24 * scale,
        padding=14 * scale,
        shadow=common.shadow(scale, blur=6),
        content=ft.Column(
            spacing=7 * scale,
            horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
            controls=fields,
        ),
    )


def _submit_button(
    scale: float,
    on_submit: Callable[[ft.ControlEvent], None] | None,
    *,
    width: float,
) -> ft.Container:
    return ft.Container(
        width=width,
        height=46 * scale,
        bgcolor="#265304",
        border=ft.Border.all(scale, "#FFFFFF"),
        border_radius=26 * scale,
        alignment=ft.Alignment.CENTER,
        shadow=common.shadow(scale, blur=6, offset_y=3),
        on_click=on_submit,
        content=ft.Row(
            alignment=ft.MainAxisAlignment.CENTER,
            spacing=8 * scale,
            controls=[
                ft.Icon(ft.Icons.SYNC, size=19 * scale, color="#FFFFFF"),
                ft.Text(
                    "Submit offer for verification",
                    size=14 * scale,
                    color="#FFFFFF",
                    font_family="Inter",
                    weight=ft.FontWeight.W_700,
                    no_wrap=True,
                ),
            ],
        ),
    )


def _back_button(scale: float, on_back: Callable[[ft.ControlEvent], None] | None) -> ft.Container:
    return ft.Container(
        left=14 * scale,
        top=62 * scale,
        width=36 * scale,
        height=36 * scale,
        bgcolor="#FFFFFF",
        border_radius=20 * scale,
        alignment=ft.Alignment.CENTER,
        shadow=common.shadow(scale, blur=4, offset_y=2),
        on_click=on_back,
        content=ft.Icon(ft.Icons.ARROW_BACK, size=22 * scale, color="#53632B"),
    )


def mobile_screen(
    scale: float,
    buyer: BuyerAccount,
    values: dict[str, str],
    *,
    on_change: Callable[[str, ft.ControlEvent], None],
    on_submit: Callable[[ft.ControlEvent], None] | None = None,
    on_back: Callable[[ft.ControlEvent], None] | None = None,
    on_dashboard: Callable[[ft.ControlEvent], None] | None = None,
    on_offers: Callable[[ft.ControlEvent], None] | None = None,
    on_profile: Callable[[ft.ControlEvent], None] | None = None,
    on_settings: Callable[[ft.ControlEvent], None] | None = None,
) -> ft.Stack:
    panel_width = 363 * scale
    panel_height = 534 * scale
    return ft.Stack(
        width=FRAME_WIDTH * scale,
        height=FRAME_HEIGHT * scale,
        clip_behavior=ft.ClipBehavior.HARD_EDGE,
        controls=[
            *common.mobile_brand(scale),
            _back_button(scale, on_back),
            ft.Container(
                left=0,
                top=174 * scale,
                width=FRAME_WIDTH * scale,
                alignment=ft.Alignment.CENTER,
                content=common.portal_badge(scale, compact=True),
            ),
            ft.Container(
                left=15 * scale,
                top=216 * scale,
                width=panel_width,
                height=panel_height,
                bgcolor="#4D0A0C07",
                border=ft.Border.all(scale, "#1CFFFFFF"),
                border_radius=36 * scale,
                blur=ft.Blur(12.5 * scale, 12.5 * scale),
                clip_behavior=ft.ClipBehavior.HARD_EDGE,
                shadow=common.shadow(scale),
                padding=ft.Padding.symmetric(horizontal=14 * scale, vertical=12 * scale),
                content=ft.Column(
                    expand=True,
                    spacing=8 * scale,
                    controls=[
                        ft.Column(
                            expand=True,
                            spacing=9 * scale,
                            scroll=ft.ScrollMode.AUTO,
                            controls=[
                                _heading(scale, compact=True),
                                _form_card(
                                    scale,
                                    values,
                                    on_change,
                                    width=335 * scale,
                                ),
                                ft.Container(
                                    alignment=ft.Alignment.CENTER,
                                    content=_submit_button(
                                        scale, on_submit, width=285 * scale
                                    ),
                                ),
                            ],
                        )
                    ],
                ),
            ),
            ft.Container(
                left=21.5 * scale,
                top=763 * scale,
                content=common.buyer_bottom_navigation(
                    scale,
                    active="Offers",
                    on_dashboard=on_dashboard,
                    on_offers=on_offers,
                    on_profile=on_profile,
                    on_settings=on_settings,
                ),
            ),
        ],
    )


def desktop_screen(
    width: float,
    height: float,
    buyer: BuyerAccount,
    values: dict[str, str],
    *,
    on_change: Callable[[str, ft.ControlEvent], None],
    on_submit: Callable[[ft.ControlEvent], None] | None = None,
    on_back: Callable[[ft.ControlEvent], None] | None = None,
    on_dashboard: Callable[[ft.ControlEvent], None] | None = None,
    on_offers: Callable[[ft.ControlEvent], None] | None = None,
    on_profile: Callable[[ft.ControlEvent], None] | None = None,
    on_settings: Callable[[ft.ControlEvent], None] | None = None,
) -> ft.Stack:
    scale = common.clamp(min(width / 1366, height / 900), 0.72, 1.12)
    side_margin = common.clamp(width * 0.05, 28, 84)
    content_width = width - 2 * side_margin
    header = common.buyer_desktop_header(
        scale,
        active="Offers",
        on_dashboard=on_dashboard,
        on_offers=on_offers,
        on_profile=on_profile,
        on_settings=on_settings,
        width=width,
    )
    header_height = (138 if width < 1000 else 78) * scale
    panel_top_min = 20 * scale + header_height + 18 * scale
    available_height = max(300 * scale, height - panel_top_min - 18 * scale)
    panel_width = min(content_width, 820 * scale)
    panel_height = min(590 * scale, available_height)
    panel_top = max((height - panel_height) / 2, panel_top_min)
    panel_top = min(panel_top, max(panel_top_min, height - panel_height - 18 * scale))
    form_width = min(panel_width - 56 * scale, 700 * scale)
    panel = ft.Container(
        width=panel_width,
        height=panel_height,
        bgcolor="#4D0A0C07",
        border=ft.Border.all(scale, "#1CFFFFFF"),
        border_radius=36 * scale,
        blur=ft.Blur(12.5 * scale, 12.5 * scale),
        clip_behavior=ft.ClipBehavior.HARD_EDGE,
        shadow=common.shadow(scale),
        padding=ft.Padding.symmetric(horizontal=24 * scale, vertical=18 * scale),
        content=ft.Column(
            expand=True,
            scroll=ft.ScrollMode.AUTO,
            alignment=ft.MainAxisAlignment.CENTER,
            spacing=12 * scale,
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            controls=[
                ft.Container(width=form_width, content=_heading(scale)),
                ft.Container(
                    width=form_width,
                    content=_form_card(
                        scale,
                        values,
                        on_change,
                        width=form_width,
                    ),
                ),
                _submit_button(scale, on_submit, width=340 * scale),
            ],
        ),
    )
    return ft.Stack(
        width=width,
        height=height,
        clip_behavior=ft.ClipBehavior.NONE,
        controls=[
            ft.Container(left=side_margin, top=20 * scale, width=content_width, content=header),
            ft.Container(
                left=(width - panel_width) / 2,
                top=panel_top,
                width=panel_width,
                height=panel_height,
                content=panel,
            ),
        ],
    )

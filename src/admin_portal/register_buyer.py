from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

import flet as ft

from admin_portal import common


FRAME_WIDTH = common.FRAME_WIDTH
FRAME_HEIGHT = common.FRAME_HEIGHT
BUSINESS_TYPES = ("Palay Trader", "Rice Trader", "Rice Mill", "Cooperative", "Other")
PREVIEW_CREDENTIALS = "Username: jkl_traders\nTemporary password: Sample-Only-4821"


@dataclass
class BuyerRegistrationState:
    business_name: str = ""
    business_type: str = ""
    address: str = ""
    contact_number: str = ""
    email: str = ""
    account_active: bool = True
    buyer_verification_status: str = "Verified"


def _back_button(
    scale: float,
    on_back: Callable[[ft.ControlEvent], None] | None,
    *,
    left: float = 14,
    top: float = 62,
) -> ft.Container:
    return ft.Container(
        left=left * scale,
        top=top * scale,
        width=36 * scale,
        height=30 * scale,
        bgcolor="#FFFFFF",
        border_radius=24 * scale,
        alignment=ft.Alignment.CENTER,
        shadow=common.shadow(scale, blur=4, offset_y=3),
        on_click=on_back,
        content=ft.Icon(ft.Icons.ARROW_BACK, size=22 * scale, color="#53632B"),
    )


def _required_label(scale: float, label: str, *, required: bool = True) -> ft.Row:
    controls: list[ft.Control] = [
        ft.Text(
            label,
            size=13 * scale,
            color="#173D12",
            font_family="Inter",
            weight=ft.FontWeight.W_600,
            no_wrap=True,
            style=common.text_shadow(scale),
        )
    ]
    if required:
        controls.append(
            ft.Text(
                "*",
                size=14 * scale,
                color="#A33B2B",
                font_family="Inter",
                weight=ft.FontWeight.W_800,
            )
        )
    return ft.Row(spacing=2 * scale, controls=controls)


def _field(
    scale: float,
    label: str,
    icon: ft.Icons,
    value: str,
    hint: str,
    on_change: Callable[[ft.ControlEvent], None],
    *,
    keyboard_type: ft.KeyboardType | None = None,
    error_text: str | None = None,
) -> ft.Column:
    border_color = "#A33B2B" if error_text else "#347500"
    border_width = 1.5 * scale if error_text else 1 * scale
    return ft.Column(
        spacing=4 * scale,
        controls=[
            _required_label(scale, label),
            ft.Container(
                height=42 * scale,
                bgcolor="#F7F7EF",
                border=ft.Border.all(border_width, border_color),
                border_radius=24 * scale,
                shadow=common.shadow(scale, blur=3, offset_y=2),
                padding=ft.Padding.symmetric(horizontal=10 * scale),
                content=ft.Row(
                    height=40 * scale,
                    spacing=8 * scale,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    controls=[
                        ft.Icon(icon, size=20 * scale, color="#347500"),
                        ft.TextField(
                            value=value,
                            expand=True,
                            height=40 * scale,
                            hint_text=hint,
                            hint_style=ft.TextStyle(
                                size=13 * scale,
                                color="#888888",
                                font_family="Inter",
                            ),
                            text_style=ft.TextStyle(
                                size=13 * scale,
                                color="#173D12",
                                font_family="Inter",
                            ),
                            text_vertical_align=ft.VerticalAlignment.CENTER,
                            offset=ft.Offset(0, 0.14),
                            border=ft.InputBorder.NONE,
                            content_padding=0,
                            filled=False,
                            dense=True,
                            keyboard_type=keyboard_type,
                            on_change=on_change,
                        ),
                    ],
                ),
            ),
            *(
                [
                    ft.Container(
                        padding=ft.Padding.only(left=4 * scale, top=2 * scale),
                        content=ft.Text(
                            error_text,
                            size=11 * scale,
                            color="#A33B2B",
                            font_family="Inter",
                            weight=ft.FontWeight.W_600,
                        ),
                    )
                ]
                if error_text
                else []
            ),
        ],
    )


def _business_type_field(
    scale: float,
    value: str,
    on_select: Callable[[ft.ControlEvent], None],
    *,
    error_text: str | None = None,
) -> ft.Column:
    border_color = "#A33B2B" if error_text else "#347500"
    border_width = 1.5 * scale if error_text else 1 * scale
    return ft.Column(
        spacing=4 * scale,
        controls=[
            _required_label(scale, "Business Type"),
            ft.Container(
                height=42 * scale,
                bgcolor="#F7F7EF",
                border=ft.Border.all(border_width, border_color),
                border_radius=24 * scale,
                shadow=common.shadow(scale, blur=3, offset_y=2),
                padding=ft.Padding.symmetric(horizontal=10 * scale),
                content=ft.Row(
                    height=40 * scale,
                    spacing=8 * scale,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    controls=[
                        ft.Icon(ft.Icons.INVENTORY_2, size=20 * scale, color="#347500"),
                        ft.Dropdown(
                            expand=True,
                            value=value or None,
                            options=[ft.DropdownOption(key=item, text=item) for item in BUSINESS_TYPES],
                            hint_text="Select business type...",
                            hint_style=ft.TextStyle(
                                size=13 * scale,
                                color="#888888",
                                font_family="Inter",
                            ),
                            text_size=13 * scale,
                            color="#173D12",
                            border=ft.InputBorder.NONE,
                            filled=False,
                            content_padding=0,
                            height=40 * scale,
                            offset=ft.Offset(0, 0.14),
                            dense=True,
                            on_select=on_select,
                        ),
                    ],
                ),
            ),
            *(
                [
                    ft.Container(
                        padding=ft.Padding.only(left=4 * scale, top=2 * scale),
                        content=ft.Text(
                            error_text,
                            size=11 * scale,
                            color="#A33B2B",
                            font_family="Inter",
                            weight=ft.FontWeight.W_600,
                        ),
                    )
                ]
                if error_text
                else []
            ),
        ],
    )


def _section(
    scale: float,
    title: str,
    icon: ft.Icons,
    children: list[ft.Control],
) -> ft.Container:
    return ft.Container(
        bgcolor="#EEEFE1",
        border_radius=24 * scale,
        shadow=common.shadow(scale, blur=4, offset_y=3),
        padding=12 * scale,
        content=ft.Column(
            spacing=8 * scale,
            horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
            controls=[
                ft.Row(
                    spacing=9 * scale,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    controls=[
                        ft.Icon(icon, size=23 * scale, color="#245B15"),
                        ft.Text(
                            title,
                            size=16 * scale,
                            color="#043108",
                            font_family="Inter",
                            weight=ft.FontWeight.W_800,
                            no_wrap=True,
                            style=common.text_shadow(scale),
                        ),
                    ],
                ),
                ft.Divider(height=1 * scale, thickness=1 * scale, color="#AEB4A4"),
                *children,
            ],
        ),
    )


def _segmented_setting(
    scale: float,
    label: str,
    first: str,
    second: str,
    selected_first: bool,
    on_select: Callable[[bool], None],
    *,
    compact: bool,
) -> ft.Row:
    segment_width = (170 if compact else 225) * scale

    def option(text: str, selected: bool, value: bool) -> ft.Container:
        return ft.Container(
            expand=True,
            height=28 * scale,
            bgcolor="#347500" if selected else "#D9D9D9",
            border_radius=20 * scale,
            alignment=ft.Alignment.CENTER,
            on_click=lambda _event: on_select(value),
            content=ft.Row(
                tight=True,
                alignment=ft.MainAxisAlignment.CENTER,
                spacing=5 * scale,
                controls=[
                    ft.Icon(
                        ft.Icons.CIRCLE,
                        size=10 * scale,
                        color="#FFFFFF" if selected else "#777777",
                    ),
                    ft.Text(
                        text,
                        size=11 * scale,
                        color="#FFFFFF" if selected else "#343934",
                        font_family="Inter",
                        weight=ft.FontWeight.W_700 if selected else ft.FontWeight.W_500,
                        no_wrap=True,
                    ),
                ],
            ),
        )

    return ft.Row(
        spacing=6 * scale,
        vertical_alignment=ft.CrossAxisAlignment.CENTER,
        controls=[
            ft.Text(
                label,
                width=(136 if compact else 180) * scale,
                size=13 * scale,
                color="#173D12",
                font_family="Inter",
                weight=ft.FontWeight.W_600,
                no_wrap=True,
                style=common.text_shadow(scale),
            ),
            ft.Container(
                width=segment_width,
                bgcolor="#D9D9D9",
                border_radius=20 * scale,
                padding=2 * scale,
                content=ft.Row(
                    spacing=2 * scale,
                    controls=[
                        option(first, selected_first, True),
                        option(second, not selected_first, False),
                    ],
                ),
            ),
        ],
    )


def _account_settings(
    scale: float,
    state: BuyerRegistrationState,
    on_setting: Callable[[str, bool | str], None],
    *,
    compact: bool,
) -> ft.Container:
    return _section(
        scale,
        "Account Settings",
        ft.Icons.VERIFIED_USER,
        [
            _segmented_setting(
                scale,
                "Account Status",
                "Active",
                "Inactive",
                state.account_active,
                lambda value: on_setting("account_active", value),
                compact=compact,
            ),
            ft.Row(
                spacing=6 * scale,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                controls=[
                    ft.Text(
                        "Buyer Verification",
                        width=(136 if compact else 180) * scale,
                        size=13 * scale,
                        color="#173D12",
                        font_family="Inter",
                        weight=ft.FontWeight.W_600,
                        no_wrap=True,
                        style=common.text_shadow(scale),
                    ),
                    ft.Container(
                        width=(170 if compact else 225) * scale,
                        height=34 * scale,
                        bgcolor="#F7F7EF",
                        border=ft.Border.all(1 * scale, "#347500"),
                        border_radius=20 * scale,
                        padding=ft.Padding.symmetric(horizontal=8 * scale),
                        content=ft.Dropdown(
                            expand=True,
                            value=state.buyer_verification_status,
                            options=[
                                ft.DropdownOption(key=status, text=status)
                                for status in (
                                    "Pending Verification",
                                    "Verified",
                                    "Rejected",
                                )
                            ],
                            text_size=11 * scale,
                            color="#173D12",
                            border=ft.InputBorder.NONE,
                            content_padding=0,
                            height=32 * scale,
                            offset=ft.Offset(0, 0.14),
                            dense=True,
                            on_select=lambda event: on_setting(
                                "buyer_verification_status",
                                event.control.value or "Pending Verification",
                            ),
                        ),
                    ),
                ],
            ),
        ],
    )


def _actions(
    scale: float,
    on_reset: Callable[[ft.ControlEvent], None],
    on_register: Callable[[ft.ControlEvent], None],
) -> ft.Row:
    def button(label: str, icon: ft.Icons, *, primary: bool, handler) -> ft.Container:
        return ft.Container(
            expand=True,
            height=40 * scale,
            bgcolor="#245B15" if primary else "#EEEFE1",
            border=ft.Border.all(1 * scale, "#FFFFFF") if primary else None,
            border_radius=24 * scale,
            alignment=ft.Alignment.CENTER,
            shadow=common.shadow(scale, blur=4, offset_y=3),
            on_click=handler,
            content=ft.Row(
                tight=True,
                alignment=ft.MainAxisAlignment.CENTER,
                spacing=8 * scale,
                controls=[
                    ft.Icon(icon, size=20 * scale, color="#FFFFFF" if primary else "#173D12"),
                    ft.Text(
                        label,
                        size=14 * scale,
                        color="#FFFFFF" if primary else "#173D12",
                        font_family="Inter",
                        weight=ft.FontWeight.W_700,
                        no_wrap=True,
                        style=common.text_shadow(scale),
                    ),
                ],
            ),
        )

    return ft.Row(
        spacing=10 * scale,
        controls=[
            button("Reset", ft.Icons.RESTART_ALT, primary=False, handler=on_reset),
            button("Register Buyer", ft.Icons.PERSON_ADD, primary=True, handler=on_register),
        ],
    )


def _form_content(
    scale: float,
    state: BuyerRegistrationState,
    on_field_change: Callable[[str, ft.ControlEvent], None],
    on_type_change: Callable[[ft.ControlEvent], None],
    on_setting: Callable[[str, bool], None],
    on_reset: Callable[[ft.ControlEvent], None],
    on_register: Callable[[ft.ControlEvent], None],
    *,
    compact: bool,
    field_errors: dict[str, str] | None = None,
) -> list[ft.Control]:
    field_errors = field_errors or {}
    business = _section(
        scale,
        "Business Information",
        ft.Icons.STORE,
        [
            _field(scale, "Business Name", ft.Icons.BUSINESS, state.business_name,
                   "Enter business name...", lambda event: on_field_change("business_name", event),
                   error_text=field_errors.get("business_name")),
            _business_type_field(scale, state.business_type, on_type_change,
                                 error_text=field_errors.get("business_type")),
            _field(scale, "Address / Location", ft.Icons.LOCATION_ON, state.address,
                   "Enter address or location...", lambda event: on_field_change("address", event),
                   error_text=field_errors.get("address")),
        ],
    )
    contact = _section(
        scale,
        "Contact Information",
        ft.Icons.PHONE,
        [
            _field(scale, "Contact Number", ft.Icons.PHONE, state.contact_number,
                   "Enter phone number...", lambda event: on_field_change("contact_number", event),
                   keyboard_type=ft.KeyboardType.PHONE,
                   error_text=field_errors.get("contact_number")),
            _field(scale, "Email Address", ft.Icons.EMAIL, state.email,
                   "Enter email address...", lambda event: on_field_change("email", event),
                   keyboard_type=ft.KeyboardType.EMAIL,
                   error_text=field_errors.get("email")),
        ],
    )
    settings = _account_settings(scale, state, on_setting, compact=compact)
    actions = _actions(scale, on_reset, on_register)
    heading = ft.Column(
        spacing=1 * scale,
        controls=[
            ft.Text(
                "Register New Buyer",
                size=(22 if compact else 28) * scale,
                color="#FFFFFF",
                font_family="Inter",
                weight=ft.FontWeight.W_800,
                no_wrap=True,
                style=common.text_shadow(scale),
            ),
            ft.Text(
                "Create a new buyer account for umAnI.",
                size=(12 if compact else 15) * scale,
                color="#FFFFFF",
                font_family="Inter",
                no_wrap=True,
                style=common.text_shadow(scale),
            ),
        ],
    )
    if compact:
        return [heading, business, contact, settings, actions]
    return [
        heading,
        ft.Row(
            spacing=10 * scale,
            vertical_alignment=ft.CrossAxisAlignment.START,
            controls=[
                ft.Container(expand=5, content=business),
                ft.Container(expand=4, content=contact),
            ],
        ),
        settings,
        actions,
    ]


def success_modal(
    width: float,
    height: float,
    *,
    business_name: str,
    account_active: bool,
    buyer_verified: bool,
    on_copy: Callable[[ft.ControlEvent], None],
    on_go_to_buyers: Callable[[ft.ControlEvent], None],
) -> ft.Stack:
    compact = width < common.MOBILE_BREAKPOINT
    scale = common.clamp(
        min(width / FRAME_WIDTH, height / FRAME_HEIGHT) if compact else min(width / 1366, height / 900),
        0.72,
        1.15,
    )
    modal_width = min(width - 28 * scale, (316 if compact else 620) * scale)
    modal_height = min(height - 32 * scale, (570 if compact else 700) * scale)
    sample_username = "jkl_traders"
    sample_password = "Sample-Only-4821"

    def badge(label: str, *, verified: bool = False) -> ft.Container:
        return ft.Container(
            bgcolor="#B7E99B",
            border_radius=18 * scale,
            padding=ft.Padding.symmetric(horizontal=10 * scale, vertical=5 * scale),
            content=ft.Row(
                tight=True,
                spacing=5 * scale,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                controls=[
                    ft.Icon(
                        ft.Icons.VERIFIED_USER if verified else ft.Icons.CIRCLE,
                        size=14 * scale,
                        color="#347500",
                    ),
                    ft.Text(
                        label,
                        size=12 * scale,
                        color="#173D12",
                        font_family="Inter",
                        weight=ft.FontWeight.W_700,
                        no_wrap=True,
                    ),
                ],
            ),
        )

    def detail_row(label: str, value: str, *, verified_icon: bool = False) -> ft.Row:
        return ft.Row(
            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            controls=[
                ft.Text(
                    label,
                    size=13 * scale,
                    color="#343934",
                    font_family="Inter",
                ),
                badge(value, verified=verified_icon),
            ],
        )

    details = ft.Container(
        bgcolor="#E2E2E2",
        border_radius=20 * scale,
        padding=14 * scale,
        content=ft.Column(
            spacing=8 * scale,
            horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
            controls=[
                ft.Text("Business Name", size=13 * scale, color="#343934", font_family="Inter"),
                ft.Text(
                    business_name,
                    size=18 * scale,
                    color="#101B10",
                    font_family="Inter",
                    weight=ft.FontWeight.W_700,
                ),
                detail_row("Account Status", "Active" if account_active else "Inactive"),
                detail_row("Buyer Verification", "Verified" if buyer_verified else "Unverified", verified_icon=buyer_verified),
                ft.Divider(height=1 * scale, color="#C6C6C6"),
                ft.Text(
                    "Credential Details (Optional)",
                    size=14 * scale,
                    color="#252825",
                    font_family="Inter",
                    weight=ft.FontWeight.W_600,
                ),
                ft.Text(
                    "Temporary login credentials have been generated for this frontend preview.",
                    size=12 * scale,
                    color="#484B48",
                    font_family="Inter",
                ),
                ft.Container(
                    bgcolor="#F7F7EF",
                    border=ft.Border.all(1 * scale, "#C5C9C0"),
                    border_radius=12 * scale,
                    padding=8 * scale,
                    on_click=on_copy,
                    content=ft.Row(
                        spacing=8 * scale,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                        controls=[
                            ft.Column(
                                expand=True,
                                spacing=2 * scale,
                                controls=[
                                    ft.Text(f"Username: {sample_username}", size=11 * scale, color="#252825", font_family="Inter"),
                                    ft.Text(f"Temp PW: {sample_password}", size=11 * scale, color="#252825", font_family="Inter"),
                                ],
                            ),
                            ft.Row(
                                tight=True,
                                spacing=3 * scale,
                                controls=[
                                    ft.Icon(ft.Icons.CONTENT_COPY, size=14 * scale, color="#245B15"),
                                    ft.Text("Copy", size=12 * scale, color="#245B15", font_family="Inter", weight=ft.FontWeight.W_700),
                                ],
                            ),
                        ],
                    ),
                ),
                ft.Text(
                    "Login credentials sent to buyer's email.",
                    size=12 * scale,
                    color="#343934",
                    font_family="Inter",
                ),
            ],
        ),
    )

    body = ft.Column(
        expand=True,
        scroll=ft.ScrollMode.AUTO,
        spacing=8 * scale,
        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
        controls=[
            ft.Container(
                width=68 * scale,
                height=68 * scale,
                border=ft.Border.all(3 * scale, "#B7E99B"),
                border_radius=40 * scale,
                alignment=ft.Alignment.CENTER,
                content=ft.Container(
                    width=54 * scale,
                    height=54 * scale,
                    bgcolor="#35A928",
                    border_radius=32 * scale,
                    alignment=ft.Alignment.CENTER,
                    content=ft.Icon(ft.Icons.CHECK, size=36 * scale, color="#FFFFFF"),
                ),
            ),
            ft.Text(
                "Success!",
                size=26 * scale,
                color="#0B3A11",
                font_family="Inter",
                weight=ft.FontWeight.W_800,
                text_align=ft.TextAlign.CENTER,
            ),
            ft.Text(
                "Registration Successful!",
                size=21 * scale,
                color="#0B3A11",
                font_family="Inter",
                weight=ft.FontWeight.W_700,
                text_align=ft.TextAlign.CENTER,
            ),
            ft.Text(
                "New buyer has been registered successfully.",
                size=13 * scale,
                color="#252825",
                font_family="Inter",
                text_align=ft.TextAlign.CENTER,
            ),
            details,
        ],
    )
    primary_action = ft.Container(
        height=48 * scale,
        bgcolor="#245B15",
        border_radius=28 * scale,
        alignment=ft.Alignment.CENTER,
        shadow=common.shadow(scale, blur=4, offset_y=3),
        on_click=on_go_to_buyers,
        content=ft.Text(
            "Go to Buyers List",
            size=16 * scale,
            color="#FFFFFF",
            font_family="Inter",
            weight=ft.FontWeight.W_700,
            no_wrap=True,
        ),
    )
    modal = ft.Container(
        width=modal_width,
        height=modal_height,
        bgcolor="#F8F8F3",
        border_radius=34 * scale,
        shadow=common.shadow(scale, blur=16, offset_y=8),
        padding=18 * scale,
        content=ft.Column(
            expand=True,
            spacing=10 * scale,
            horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
            controls=[body, primary_action],
        ),
    )
    return ft.Stack(
        width=width,
        height=height,
        alignment=ft.Alignment.CENTER,
        controls=[
            ft.Container(width=width, height=height, bgcolor=ft.Colors.with_opacity(0.68, "#000000")),
            ft.Container(width=width, height=height, alignment=ft.Alignment.CENTER, content=modal),
        ],
    )


def mobile_screen(
    scale: float,
    state: BuyerRegistrationState,
    *,
    on_back: Callable[[ft.ControlEvent], None] | None = None,
    on_field_change: Callable[[str, ft.ControlEvent], None],
    on_type_change: Callable[[ft.ControlEvent], None],
    on_setting: Callable[[str, bool], None],
    on_reset: Callable[[ft.ControlEvent], None],
    on_register: Callable[[ft.ControlEvent], None],
    on_dashboard: Callable[[ft.ControlEvent], None] | None = None,
    on_buyers: Callable[[ft.ControlEvent], None] | None = None,
    on_offers: Callable[[ft.ControlEvent], None] | None = None,
    field_errors: dict[str, str] | None = None,
) -> ft.Stack:
    return ft.Stack(
        width=FRAME_WIDTH * scale,
        height=FRAME_HEIGHT * scale,
        clip_behavior=ft.ClipBehavior.HARD_EDGE,
        controls=[
            *common.mobile_brand(scale),
            _back_button(scale, on_back),
            ft.Container(
                left=15 * scale,
                top=160 * scale,
                width=363 * scale,
                height=600 * scale,
                bgcolor="#4D0A0C07",
                border=ft.Border.all(scale, ft.Colors.with_opacity(0.15, "#FFFFFF")),
                border_radius=40 * scale,
                blur=ft.Blur(13 * scale, 13 * scale),
                shadow=common.shadow(scale, blur=10, offset_y=7),
                padding=12 * scale,
                content=ft.Column(
                    expand=True,
                    scroll=ft.ScrollMode.AUTO,
                    horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
                    spacing=8 * scale,
                    controls=_form_content(
                        scale,
                        state,
                        on_field_change,
                        on_type_change,
                        on_setting,
                        on_reset,
                        on_register,
                        compact=True,
                        field_errors=field_errors,
                    ),
                ),
            ),
            ft.Container(
                left=(FRAME_WIDTH - 297) / 2 * scale,
                top=782 * scale,
                content=common.mobile_navigation(
                    scale,
                    active="Buyers",
                    on_dashboard=on_dashboard,
                    on_buyers=on_buyers,
                    on_offers=on_offers,
                ),
            ),
        ],
    )


def desktop_screen(
    width: float,
    height: float,
    state: BuyerRegistrationState,
    *,
    on_back: Callable[[ft.ControlEvent], None] | None = None,
    on_field_change: Callable[[str, ft.ControlEvent], None],
    on_type_change: Callable[[ft.ControlEvent], None],
    on_setting: Callable[[str, bool], None],
    on_reset: Callable[[ft.ControlEvent], None],
    on_register: Callable[[ft.ControlEvent], None],
    on_dashboard: Callable[[ft.ControlEvent], None] | None = None,
    on_buyers: Callable[[ft.ControlEvent], None] | None = None,
    on_offers: Callable[[ft.ControlEvent], None] | None = None,
    field_errors: dict[str, str] | None = None,
) -> ft.Stack:
    scale = common.clamp(min(width / 1366, height / 900), 0.78, 1.15)
    side = common.clamp(width * 0.05, 30, 84)
    content_width = width - 2 * side
    panel_width = min(content_width - 40 * scale, 980 * scale)
    header = common.desktop_header(
        scale,
        active="Buyers",
        on_dashboard=on_dashboard,
        on_buyers=on_buyers,
        on_offers=on_offers,
        width=content_width,
    )
    panel = ft.Container(
        left=(width - panel_width) / 2,
        top=112 * scale,
        width=panel_width,
        bgcolor="#4D0A0C07",
        border=ft.Border.all(scale, ft.Colors.with_opacity(0.15, "#FFFFFF")),
        border_radius=40 * scale,
        blur=ft.Blur(13 * scale, 13 * scale),
        shadow=common.shadow(scale, blur=10, offset_y=7),
        padding=14 * scale,
        content=ft.Column(
            horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
            spacing=9 * scale,
            controls=_form_content(
                scale,
                state,
                on_field_change,
                on_type_change,
                on_setting,
                on_reset,
                on_register,
                compact=False,
                field_errors=field_errors,
            ),
        ),
    )
    return ft.Stack(
        width=width,
        height=height,
        clip_behavior=ft.ClipBehavior.NONE,
        controls=[
            ft.Container(left=side, top=17 * scale, width=content_width, content=header),
            _back_button(scale, on_back, left=side, top=76),
            panel,
        ],
    )

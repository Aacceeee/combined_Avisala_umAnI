from __future__ import annotations

from collections.abc import Callable

import flet as ft

from views.buyer_portal import common


BUSINESS_TYPES = ("Palay Trader", "Rice Trader", "Rice Mill", "Cooperative", "Other")


def _field(label: str, key: str, hint: str, values: dict[str, str], scale: float,
           on_change: Callable[[str, ft.ControlEvent], None], *, password: bool = False,
           keyboard_type: ft.KeyboardType | None = None,
           error_text: str | None = None, disabled: bool = False) -> ft.Column:
    border_color = "#A33B2B" if error_text else "#347500"
    border_width = 1.5 * scale if error_text else scale
    return ft.Column(
        spacing=4 * scale,
        controls=[
            ft.Text(label, size=12 * scale, color="#173D12", font_family="Inter",
                    weight=ft.FontWeight.W_700),
            ft.Container(
                height=42 * scale, bgcolor="#F7F7EF",
                border=ft.Border.all(border_width, border_color), border_radius=24 * scale,
                shadow=common.shadow(scale, blur=3, offset_y=2),
                padding=ft.Padding.symmetric(horizontal=11 * scale),
                content=ft.TextField(
                    value=values.get(key, ""), hint_text=hint, expand=True, height=40 * scale,
                    text_size=13 * scale, color="#173D12", hint_style=ft.TextStyle(color="#666666"),
                    border=ft.InputBorder.NONE, content_padding=0, dense=True,
                    text_vertical_align=ft.VerticalAlignment.CENTER, password=password,
                    can_reveal_password=password, keyboard_type=keyboard_type,
                    disabled=disabled,
                    on_change=lambda event, field_key=key: on_change(field_key, event),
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


def _section(title: str, icon: ft.Icons, controls: list[ft.Control], scale: float) -> ft.Container:
    return ft.Container(
        bgcolor="#EEEFE1", border_radius=22 * scale, padding=12 * scale,
        shadow=common.shadow(scale, blur=4, offset_y=3),
        content=ft.Column(
            spacing=8 * scale,
            controls=[
                ft.Row(spacing=8 * scale, controls=[
                    ft.Icon(icon, size=20 * scale, color="#245B15"),
                    ft.Text(title, size=15 * scale, color="#043108", font_family="Inter",
                            weight=ft.FontWeight.W_800),
                ]),
                ft.Divider(height=1 * scale, color="#AEB4A4"),
                *controls,
            ],
        ),
    )


def build_screen(width: float, height: float, values: dict[str, str], *, on_change,
                 on_submit, on_back, on_sign_in,
                 field_errors: dict[str, str] | None = None,
                 processing: bool = False) -> ft.Stack:
    field_errors = field_errors or {}
    compact = width < common.MOBILE_BREAKPOINT
    scale = common.clamp(
        min(width / 393, height / 852) if compact else min(width / 1366, height / 900),
        0.72, 1.12,
    )
    business_fields = [
        _field("Business Name", "business_name", "Enter business name...", values, scale, on_change,
               error_text=field_errors.get("business_name"), disabled=processing),
        ft.Column(spacing=4 * scale, controls=[
            ft.Text("Business Type", size=12 * scale, color="#173D12", font_family="Inter", weight=ft.FontWeight.W_700),
            ft.Container(
                height=42 * scale, bgcolor="#F7F7EF", border=ft.Border.all(scale, "#347500"),
                border_radius=24 * scale, padding=ft.Padding.symmetric(horizontal=11 * scale),
                content=ft.Container(
                    height=40 * scale,
                    alignment=ft.Alignment.CENTER_LEFT,
                    content=ft.Dropdown(
                        value=values.get("business_type") or None,
                        options=[ft.DropdownOption(key=kind, text=kind) for kind in BUSINESS_TYPES],
                        hint_text="Select business type...",
                        expand=True,
                        text_size=13 * scale,
                        text_style=ft.TextStyle(color="#173D12", font_family="Inter"),
                        hint_style=ft.TextStyle(
                            color="#666666",
                            size=13 * scale,
                            font_family="Inter",
                        ),
                        color="#173D12",
                        border=ft.InputBorder.NONE,
                        content_padding=0,
                        height=40 * scale,
                        dense=True,
                        offset=ft.Offset(0, 0.14),
                        disabled=processing,
                        on_select=lambda event: on_change("business_type", event),
                    ),
                ),
            ),
            *(
                [
                    ft.Container(
                        padding=ft.Padding.only(left=4 * scale, top=2 * scale),
                        content=ft.Text(
                            field_errors.get("business_type", ""),
                            size=11 * scale,
                            color="#A33B2B",
                            font_family="Inter",
                            weight=ft.FontWeight.W_600,
                        ),
                    )
                ]
                if field_errors.get("business_type")
                else []
            ),
        ]),
        _field("Address / Location", "address", "Enter address or location...", values, scale, on_change,
               error_text=field_errors.get("address"), disabled=processing),
    ]
    contact_fields = [
        _field("Full Name", "full_name", "Enter account holder's full name...", values, scale, on_change,
               error_text=field_errors.get("full_name"), disabled=processing),
        _field("Email Address", "email", "Enter email address...", values, scale, on_change,
               keyboard_type=ft.KeyboardType.EMAIL,
               error_text=field_errors.get("email"), disabled=processing),
        ft.Text(
            "Contact numbers are not collected during registration because secure contact storage is unavailable.",
            size=11 * scale,
            color="#4F6047",
            font_family="Inter",
        ),
    ]
    credential_fields = [
        _field("Username", "username", "Choose a username...", values, scale, on_change,
               error_text=field_errors.get("username"), disabled=processing),
        _field("Password", "password", "Create a password...", values, scale, on_change, password=True,
               error_text=field_errors.get("password"), disabled=processing),
        _field("Confirm Password", "confirm_password", "Re-enter your password...", values, scale, on_change, password=True,
               error_text=field_errors.get("confirm_password"), disabled=processing),
    ]
    business = _section("Business Information", ft.Icons.STORE, business_fields, scale)
    contact = _section("Contact Information", ft.Icons.CONTACT_PHONE, contact_fields, scale)
    credentials = _section("Account Credentials", ft.Icons.LOCK, credential_fields, scale)
    submit = common.add_click_feedback(
        ft.Container(
            height=42 * scale,
            bgcolor="#55734B" if processing else "#245B15",
            border=ft.Border.all(scale, "#FFFFFF"),
            border_radius=24 * scale,
            alignment=ft.Alignment.CENTER,
            shadow=common.shadow(scale),
            on_click=None if processing else on_submit,
            content=(
                ft.Row(
                    alignment=ft.MainAxisAlignment.CENTER,
                    spacing=8 * scale,
                    controls=[
                        ft.ProgressRing(
                            width=15 * scale,
                            height=15 * scale,
                            stroke_width=2 * scale,
                            color="#FFFFFF",
                        ),
                        ft.Text(
                            "Creating account...",
                            size=14 * scale,
                            color="#FFFFFF",
                            font_family="Inter",
                            weight=ft.FontWeight.W_700,
                        ),
                    ],
                )
                if processing
                else ft.Text(
                    "Create Buyer Account",
                    size=14 * scale,
                    color="#FFFFFF",
                    font_family="Inter",
                    weight=ft.FontWeight.W_700,
                )
            ),
        ),
        hover_color="#367026",
        accent_color="#B7F05B",
    )
    body = ft.Column(
        scroll=ft.ScrollMode.AUTO, spacing=10 * scale,
        horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
        controls=[
            ft.Text("Buyer Registration", size=23 * scale, color="#FFFFFF", font_family="Inter",
                    weight=ft.FontWeight.W_800, style=common.text_shadow(scale)),
            ft.Text("Register your business to join umAnI.", size=12 * scale, color="#FFFFFF",
                    font_family="Inter", style=common.text_shadow(scale)),
            business,
            contact,
            credentials,
            ft.Text("Contact numbers are not collected during registration. Admin verification is required before buyer functions are enabled.",
                    size=11 * scale, color="#FFFFFF", font_family="Inter", text_align=ft.TextAlign.CENTER,
                    style=common.text_shadow(scale)),
            submit,
            ft.TextButton(
                          "Already have an account? Sign In",
                          on_click=None if processing else on_sign_in,
                          style=ft.ButtonStyle(color="#FFFFFF")),
        ],
    )
    if compact:
        panel = ft.Container(
            left=15 * scale, top=178 * scale, width=363 * scale, height=600 * scale,
            bgcolor="#4D0A0C07", border=ft.Border.all(scale, ft.Colors.with_opacity(0.15, "#FFFFFF")),
            border_radius=36 * scale, blur=ft.Blur(12.5 * scale, 12.5 * scale),
            shadow=common.shadow(scale), padding=12 * scale,
            content=ft.Column(expand=True, scroll=ft.ScrollMode.AUTO, controls=[body]),
        )
        screen = ft.Stack(
            width=393 * scale, height=852 * scale, clip_behavior=ft.ClipBehavior.HARD_EDGE,
            controls=[
                *common.mobile_brand(scale),
                ft.Container(left=14 * scale, top=62 * scale, width=36 * scale, height=30 * scale,
                             bgcolor="#FFFFFF", border_radius=24 * scale, alignment=ft.Alignment.CENTER,
                             on_click=None if processing else on_back,
                             content=ft.Icon(ft.Icons.ARROW_BACK, color="#53632B")),
                panel,
            ],
        )
        return common.mobile_background(width, height, scale, screen)
    side = common.clamp(width * 0.05, 30, 84)
    content_width = width - 2 * side
    panel_width = min(content_width - 40 * scale, 900 * scale)
    header = common.desktop_brand(scale)
    panel = ft.Container(
        left=(width - panel_width) / 2, top=100 * scale, width=panel_width,
        height=min(height - 125 * scale, 710 * scale), bgcolor="#4D0A0C07",
        border=ft.Border.all(scale, ft.Colors.with_opacity(0.15, "#FFFFFF")),
        border_radius=36 * scale, blur=ft.Blur(12.5 * scale, 12.5 * scale),
        padding=18 * scale, content=body,
    )
    return common.desktop_background(width, height, ft.Stack(
        width=width, height=height, controls=[
            ft.Container(left=side, top=18 * scale, content=header),
            ft.Container(left=side, top=100 * scale,
                         on_click=None if processing else on_back,
                         content=ft.Icon(ft.Icons.ARROW_BACK, color="#FFFFFF", size=25 * scale)),
            panel,
        ],
    ))

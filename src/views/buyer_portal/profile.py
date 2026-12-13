from __future__ import annotations

"""
views.buyer_portal.profile
-------------------
Buyer Profile screen matching the Buyer Profile Figma design:
  - umAnI brand header + 'Buyer Portal - Palay Purchasing' pill
  - Dark frosted glass container with 'My Profile' heading
  - Avatar + business name, verified badge
  - Business type & location
  - Contact number, email, member since
  - Edit Profile button
  - 4-tab Buyer bottom navigation ('Dashboard', 'Offers', 'Profile', 'Settings')
"""

import sys
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import flet as ft
from views.buyer_portal import common


FRAME_WIDTH = common.FRAME_WIDTH
FRAME_HEIGHT = common.FRAME_HEIGHT
MOBILE_BREAKPOINT = common.MOBILE_BREAKPOINT


@dataclass(frozen=True)
class BuyerProfile:
    business_name: str
    business_type: str
    location: str
    verification_status: str
    contact_number: str
    email: str
    member_since: str
    verification_reason: str = ""


SAMPLE_BUYER_PROFILE = BuyerProfile(
    business_name="ABC Traders",
    business_type="Rice Mill",
    location="Pili, Camarines Sur",
    verification_status="Verified",
    contact_number="0912 345 6789",
    email="abctraders@example.com",
    member_since="November 2026",
)


# ---------------------------------------------------------------------------
# Shared controls
# ---------------------------------------------------------------------------

def _avatar(scale: float, *, size: float = 80) -> ft.Container:
    sz = size * scale
    return ft.Container(
        width=sz,
        height=sz,
        bgcolor="#265304",
        border_radius=sz / 2,
        border=ft.Border.all(3 * scale, "#A2E66C"),
        alignment=ft.Alignment.CENTER,
        padding=10 * scale,
        content=ft.Image(
            src=common.DASHBOARD_MARK_ASSET,
            fit=ft.BoxFit.CONTAIN,
        ),
    )


def _verification_badge(
    scale: float,
    status: str,
    *,
    compact: bool = False,
) -> ft.Container:
    if status == "Verified":
        label, bgcolor, foreground, icon = (
            "Verified", "#A2E66C", "#043108", ft.Icons.VERIFIED
        )
    elif status == "Rejected":
        label, bgcolor, foreground, icon = (
            "Rejected", "#FFD1D1", "#B00000", ft.Icons.CANCEL
        )
    else:
        label, bgcolor, foreground, icon = (
            "Pending Verification", "#F2D27B", "#4B3600", ft.Icons.HOURGLASS_TOP
        )
    return ft.Container(
        bgcolor=bgcolor,
        border_radius=16 * scale,
        padding=ft.Padding.symmetric(
            horizontal=(8 if compact else 10) * scale,
            vertical=(3 if compact else 4) * scale,
        ),
        shadow=common.shadow(scale, blur=3, offset_y=2),
        content=ft.Row(
            tight=True,
            spacing=4 * scale,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            controls=[
                ft.Icon(
                    icon,
                    size=(12 if compact else 14) * scale,
                    color=foreground,
                ),
                ft.Text(
                    label,
                    size=(9 if compact else 11) * scale,
                    color=foreground,
                    font_family="Inter",
                    weight=ft.FontWeight.W_700,
                    no_wrap=True,
                ),
            ],
        ),
    )


def _info_row(
    scale: float,
    icon: ft.Icons,
    label: str,
    value: str,
    *,
    compact: bool = False,
) -> ft.Row:
    return ft.Row(
        spacing=10 * scale,
        vertical_alignment=ft.CrossAxisAlignment.CENTER,
        controls=[
            ft.Container(
                width=36 * scale,
                height=36 * scale,
                bgcolor="#265304",
                border_radius=12 * scale,
                alignment=ft.Alignment.CENTER,
                content=ft.Icon(
                    icon,
                    size=(16 if compact else 18) * scale,
                    color="#A2E66C",
                ),
            ),
            ft.Column(
                expand=True,
                spacing=1 * scale,
                controls=[
                    ft.Text(
                        label,
                        size=(10 if compact else 11) * scale,
                        color="#31562C",
                        font_family="Inter",
                        weight=ft.FontWeight.W_600,
                        no_wrap=True,
                    ),
                    ft.Text(
                        value,
                        size=(12 if compact else 13) * scale,
                        color="#043108",
                        font_family="Inter",
                        weight=ft.FontWeight.W_700,
                        no_wrap=True,
                        overflow=ft.TextOverflow.ELLIPSIS,
                    ),
                ],
            ),
        ],
    )


def _divider(scale: float) -> ft.Container:
    return ft.Container(
        height=1 * scale,
        bgcolor="#B8C9B0",
        margin=ft.Margin(left=0, right=0, top=2 * scale, bottom=2 * scale),
    )


def _action_button(
    scale: float,
    label: str,
    icon: ft.Icons,
    on_click: Callable[[ft.ControlEvent], None],
    *,
    width: float,
    filled: bool = True,
    text_color: str | None = None,
    icon_color: str | None = None,
) -> ft.Container:
    return ft.Container(
        width=width,
        height=44 * scale,
        bgcolor="#265304" if filled else "#D9D9D9",
        border=ft.Border.all(scale, "#FFFFFF" if filled else ft.Colors.with_opacity(0.4, "#FFFFFF")),
        border_radius=26 * scale,
        alignment=ft.Alignment.CENTER,
        shadow=common.shadow(scale, blur=6, offset_y=3),
        on_click=on_click,
        content=ft.Row(
            alignment=ft.MainAxisAlignment.CENTER,
            spacing=9 * scale,
            controls=[
                ft.Icon(
                    icon,
                    size=18 * scale,
                    color=icon_color or "#FFFFFF",
                ),
                ft.Text(
                    label,
                    size=14 * scale,
                    color=text_color or "#FFFFFF",
                    font_family="Inter",
                    weight=ft.FontWeight.W_700,
                    no_wrap=True,
                ),
            ],
        ),
    )


def _profile_heading(scale: float, *, compact: bool = False) -> ft.Row:
    return ft.Row(
        spacing=10 * scale,
        vertical_alignment=ft.CrossAxisAlignment.CENTER,
        controls=[
            ft.Icon(ft.Icons.GROUPS_OUTLINED, size=28 * scale, color="#FFFFFF"),
            ft.Column(
                expand=True,
                spacing=1 * scale,
                controls=[
                    ft.Text(
                        "Buyer Profile",
                        size=(19 if compact else 25) * scale,
                        color="#FFFFFF",
                        font_family="Inter",
                        weight=ft.FontWeight.W_800,
                        no_wrap=True,
                    ),
                    ft.Text(
                        "View and update your business information.",
                        size=(10 if compact else 13) * scale,
                        color="#FFFFFF",
                        font_family="Inter",
                        max_lines=2,
                    ),
                ],
            ),
        ],
    )


def _detail_field(
    scale: float,
    label: str,
    value: str,
    *,
    compact: bool = False,
) -> ft.Column:
    return ft.Column(
        spacing=1 * scale,
        controls=[
            ft.Text(
                label,
                size=(10 if compact else 12) * scale,
                color="#31562C",
                font_family="Inter",
                weight=ft.FontWeight.W_600,
                no_wrap=True,
            ),
            ft.Text(
                value,
                size=(13 if compact else 16) * scale,
                color="#043108",
                font_family="Inter",
                weight=ft.FontWeight.W_600,
                max_lines=2,
                overflow=ft.TextOverflow.ELLIPSIS,
            ),
        ],
    )


def _card_value_row(
    scale: float,
    icon: ft.Icons,
    value: str,
    *,
    compact: bool = False,
) -> ft.Row:
    return ft.Row(
        spacing=8 * scale,
        vertical_alignment=ft.CrossAxisAlignment.CENTER,
        controls=[
            ft.Icon(
                icon,
                size=(16 if compact else 18) * scale,
                color="#434543",
            ),
            ft.Text(
                value,
                expand=True,
                size=(13 if compact else 15) * scale,
                color="#043108",
                font_family="Inter",
                weight=ft.FontWeight.W_600,
                max_lines=2,
                overflow=ft.TextOverflow.ELLIPSIS,
            ),
        ],
    )


def _business_details_card(
    scale: float,
    buyer: BuyerProfile,
    *,
    compact: bool = False,
    desktop_grid: bool = False,
    width: float | None = None,
) -> ft.Container:
    if desktop_grid:
        card_content: ft.Control = ft.Row(
            spacing=16 * scale,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            controls=[
                _avatar(scale, size=92),
                ft.Column(
                    expand=True,
                    spacing=9 * scale,
                    controls=[
                        ft.Row(
                            spacing=8 * scale,
                            vertical_alignment=ft.CrossAxisAlignment.CENTER,
                            controls=[
                                ft.Text(
                                    buyer.business_name,
                                    expand=True,
                                    size=19 * scale,
                                    color="#043108",
                                    font_family="Inter",
                                    weight=ft.FontWeight.W_800,
                                    max_lines=1,
                                    overflow=ft.TextOverflow.ELLIPSIS,
                                ),
                                _verification_badge(
                                    scale, buyer.verification_status, compact=True
                                ),
                            ],
                        ),
                        _card_value_row(scale, ft.Icons.STORE, buyer.business_type),
                        _card_value_row(scale, ft.Icons.LOCATION_ON, buyer.location),
                    ],
                ),
                ft.Container(
                    width=1 * scale,
                    height=104 * scale,
                    bgcolor="#B8C9B0",
                    margin=ft.Margin.symmetric(horizontal=2 * scale),
                ),
                ft.Column(
                    expand=True,
                    spacing=9 * scale,
                    controls=[
                        _card_value_row(scale, ft.Icons.PHONE, buyer.contact_number),
                        _card_value_row(scale, ft.Icons.EMAIL, buyer.email),
                        ft.Row(
                            spacing=8 * scale,
                            vertical_alignment=ft.CrossAxisAlignment.CENTER,
                            controls=[
                                ft.Icon(
                                    ft.Icons.PERSON,
                                    size=18 * scale,
                                    color="#434543",
                                ),
                                ft.Column(
                                    expand=True,
                                    spacing=1 * scale,
                                    controls=[
                                        ft.Text(
                                            "Member Since",
                                            size=11 * scale,
                                            color="#31562C",
                                            font_family="Inter",
                                            weight=ft.FontWeight.W_600,
                                            no_wrap=True,
                                        ),
                                        ft.Text(
                                            buyer.member_since,
                                            size=15 * scale,
                                            color="#043108",
                                            font_family="Inter",
                                            weight=ft.FontWeight.W_600,
                                            max_lines=1,
                                            overflow=ft.TextOverflow.ELLIPSIS,
                                        ),
                                    ],
                                ),
                            ],
                        ),
                    ],
                ),
            ],
        )
        return ft.Container(
            width=width,
            bgcolor="#D9D9D9",
            border_radius=24 * scale,
            padding=ft.Padding.symmetric(horizontal=22 * scale, vertical=15 * scale),
            shadow=common.shadow(scale, blur=6),
            content=card_content,
        )

    card_content = ft.Column(
        spacing=10 * scale,
        controls=[
            ft.Row(
                spacing=10 * scale,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                controls=[
                    _avatar(scale, size=66),
                    ft.Column(
                        expand=True,
                        spacing=6 * scale,
                        controls=[
                            ft.Text(
                                buyer.business_name,
                                size=17 * scale,
                                color="#043108",
                                font_family="Inter",
                                weight=ft.FontWeight.W_800,
                                max_lines=1,
                                overflow=ft.TextOverflow.ELLIPSIS,
                            ),
                            _verification_badge(
                                scale, buyer.verification_status, compact=True
                            ),
                        ],
                    ),
                ],
            ),
            _divider(scale),
            ft.Column(
                spacing=10 * scale,
                controls=[
                    _card_value_row(
                        scale, ft.Icons.STORE, buyer.business_type, compact=True
                    ),
                    _card_value_row(
                        scale, ft.Icons.LOCATION_ON, buyer.location, compact=True
                    ),
                ],
            ),
            _divider(scale),
            ft.Column(
                spacing=10 * scale,
                controls=[
                    _card_value_row(
                        scale, ft.Icons.PHONE, buyer.contact_number, compact=True
                    ),
                    _card_value_row(
                        scale, ft.Icons.EMAIL, buyer.email, compact=True
                    ),
                ],
            ),
            _divider(scale),
            ft.Row(
                spacing=8 * scale,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                controls=[
                    ft.Icon(
                        ft.Icons.PERSON,
                        size=16 * scale,
                        color="#434543",
                    ),
                    ft.Column(
                        expand=True,
                        spacing=1 * scale,
                        controls=[
                            ft.Text(
                                "Member Since",
                                size=10 * scale,
                                color="#31562C",
                                font_family="Inter",
                                weight=ft.FontWeight.W_600,
                                no_wrap=True,
                            ),
                            ft.Text(
                                buyer.member_since,
                                size=13 * scale,
                                color="#043108",
                                font_family="Inter",
                                weight=ft.FontWeight.W_600,
                                max_lines=1,
                                overflow=ft.TextOverflow.ELLIPSIS,
                            ),
                        ],
                    ),
                ],
            ),
        ],
    )
    return ft.Container(
        width=335 * scale,
        bgcolor="#D9D9D9",
        border_radius=24 * scale,
        padding=ft.Padding.symmetric(horizontal=12 * scale, vertical=14 * scale),
        shadow=common.shadow(scale, blur=6),
        content=card_content,
    )


def _profile_actions(
    scale: float,
    on_edit: Callable[[ft.ControlEvent], None] | None,
    *,
    compact: bool = False,
    horizontal: bool = False,
) -> ft.Control:
    button_width = (200 if compact else 190) * scale
    controls = [
        _action_button(
            scale, "Edit Profile", ft.Icons.EDIT, on_edit, width=button_width
        ),
    ]
    if horizontal:
        return ft.Row(
            alignment=ft.MainAxisAlignment.CENTER,
            spacing=14 * scale,
            controls=controls,
        )
    return ft.Column(
        spacing=6 * scale,
        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
        controls=controls,
    )


# ---------------------------------------------------------------------------
# Mobile layout
# ---------------------------------------------------------------------------

def mobile_screen(
    scale: float,
    buyer: BuyerProfile,
    on_edit: Callable[[ft.ControlEvent], None] | None = None,
    on_dashboard: Callable[[ft.ControlEvent], None] | None = None,
    on_offers: Callable[[ft.ControlEvent], None] | None = None,
    on_profile: Callable[[ft.ControlEvent], None] | None = None,
    on_settings: Callable[[ft.ControlEvent], None] | None = None,
) -> ft.Stack:
    panel_width = 363 * scale
    panel_height = 520 * scale

    return ft.Stack(
        width=FRAME_WIDTH * scale,
        height=FRAME_HEIGHT * scale,
        clip_behavior=ft.ClipBehavior.HARD_EDGE,
        controls=[
            *common.mobile_brand(scale),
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
                padding=ft.Padding.symmetric(horizontal=14 * scale, vertical=18 * scale),
                content=ft.Column(
                    expand=True,
                    spacing=18 * scale,
                    horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
                    alignment=ft.MainAxisAlignment.START,
                    scroll=ft.ScrollMode.AUTO,
                    controls=[
                        _profile_heading(scale, compact=True),
                        _business_details_card(scale, buyer, compact=True),
                        _profile_actions(
                            scale,
                            on_edit,
                            compact=True,
                        ),
                    ],
                ),
            ),
            ft.Container(
                left=21.5 * scale,
                top=763 * scale,
                content=common.buyer_bottom_navigation(
                    scale,
                    active="Profile",
                    on_dashboard=on_dashboard,
                    on_offers=on_offers,
                    on_profile=on_profile,
                    on_settings=on_settings,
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
    buyer: BuyerProfile,
    on_edit: Callable[[ft.ControlEvent], None] | None = None,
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
        active="Profile",
        on_dashboard=on_dashboard,
        on_offers=on_offers,
        on_profile=on_profile,
        on_settings=on_settings,
        width=width,
    )
    header_height = (138 if width < 1000 else 78) * scale
    panel_top_min = 20 * scale + header_height + 20 * scale
    available_height = max(260 * scale, height - panel_top_min - 20 * scale)
    panel_width = min(content_width, 800 * scale)
    panel_height = min(340 * scale, available_height)
    panel_top = max((height - panel_height) / 2, panel_top_min)
    panel_top = min(
        panel_top,
        max(panel_top_min, height - panel_height - 20 * scale),
    )
    details_width = min(panel_width - 64 * scale, 720 * scale)

    panel = ft.Container(
        width=panel_width,
        height=panel_height,
        bgcolor="#4D0A0C07",
        border=ft.Border.all(scale, "#1CFFFFFF"),
        border_radius=36 * scale,
        blur=ft.Blur(12.5 * scale, 12.5 * scale),
        clip_behavior=ft.ClipBehavior.HARD_EDGE,
        shadow=common.shadow(scale),
        padding=ft.Padding.symmetric(horizontal=22 * scale, vertical=16 * scale),
        content=ft.Column(
            expand=True,
            scroll=ft.ScrollMode.AUTO,
            spacing=8 * scale,
            alignment=ft.MainAxisAlignment.CENTER,
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            controls=[
                _profile_heading(scale),
                ft.Container(
                    width=details_width,
                    content=_business_details_card(
                        scale,
                        buyer,
                        desktop_grid=True,
                        width=details_width,
                    ),
                ),
                _profile_actions(
                    scale,
                    on_edit,
                    horizontal=True,
                ),
            ],
        ),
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
                content=panel,
            ),
        ],
    )


def _edit_profile_card(
    scale: float,
    buyer: BuyerProfile,
    values: dict[str, str],
    on_change: Callable[[str, ft.ControlEvent], None],
    *,
    width: float,
    contact_editable: bool = True,
) -> ft.Container:
    field_width = max(0, width - 28 * scale)

    def field(
        label: str,
        key: str,
        hint: str,
        *,
        keyboard_type=None,
        disabled: bool = False,
    ) -> list[ft.Control]:
        field_controls: list[ft.Control] = []
        if label:
            field_controls.append(
                ft.Text(
                    label,
                    size=13 * scale,
                    color="#043108",
                    font_family="Inter",
                    weight=ft.FontWeight.W_500,
                )
            )
        field_controls.append(
            ft.TextField(
                width=field_width,
                value=values.get(key, ""),
                hint_text=hint,
                on_change=lambda e, field_key=key: on_change(field_key, e),
                keyboard_type=keyboard_type,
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
                content_padding=ft.Padding.symmetric(horizontal=12 * scale, vertical=10 * scale),
                height=44 * scale,
                dense=True,
                disabled=disabled,
            )
        )
        return field_controls

    controls: list[ft.Control] = [
        ft.Row(
            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            controls=[
                ft.Text(
                    "Business Details",
                    size=17 * scale,
                    color="#043108",
                    font_family="Inter",
                    weight=ft.FontWeight.W_600,
                ),
                _verification_badge(
                    scale, buyer.verification_status, compact=True
                ),
            ],
        ),
        *field("Business Name", "business_name", "Enter the name of your business..."),
        *field("Business Type", "business_type", "e.g., Palay Trader, Rice Mill"),
        *field("Address / Location", "location", "Enter your address / location..."),
        ft.Text(
            "Contact Information",
            size=13 * scale,
            color="#043108",
            font_family="Inter",
            weight=ft.FontWeight.W_500,
        ),
        *field(
            "",
            "contact_number",
            "Enter your phone number (e.g., 09123456789)",
            keyboard_type=ft.KeyboardType.PHONE,
            disabled=not contact_editable,
        ),
        *(
            [
                ft.Text(
                    "Contact editing is unavailable until secure contact storage is configured.",
                    size=11 * scale,
                    color="#6B725F",
                    font_family="Inter",
                )
            ]
            if not contact_editable
            else []
        ),
        *field(
            "",
            "email",
            "Enter your email address (e.g., abc@gmail.com)",
            keyboard_type=ft.KeyboardType.EMAIL,
        ),
    ]
    return ft.Container(
        bgcolor="#D9D9D9",
        border_radius=24 * scale,
        padding=14 * scale,
        shadow=common.shadow(scale, blur=6),
        content=ft.Column(
            spacing=5 * scale,
            horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
            controls=controls,
        ),
    )


def _edit_action(
    scale: float,
    label: str,
    on_click: Callable[[ft.ControlEvent], None] | None,
    *,
    logout: bool = False,
    width: float,
) -> ft.Container:
    return ft.Container(
        width=width,
        height=46 * scale,
        bgcolor="#D9D9D9" if logout else "#265304",
        border=ft.Border.all(scale, "#FFFFFF"),
        border_radius=26 * scale,
        alignment=ft.Alignment.CENTER,
        shadow=common.shadow(scale, blur=6, offset_y=3),
        on_click=on_click,
        content=ft.Row(
            alignment=ft.MainAxisAlignment.CENTER,
            spacing=8 * scale,
            controls=[
                *(
                    [ft.Icon(ft.Icons.LOGOUT, size=18 * scale, color="#D00000")]
                    if logout
                    else []
                ),
                ft.Text(
                    label,
                    size=14 * scale,
                    color="#D00000" if logout else "#FFFFFF",
                    font_family="Inter",
                    weight=ft.FontWeight.W_700,
                    no_wrap=True,
                ),
            ],
        ),
    )


def edit_mobile_screen(
    scale: float,
    buyer: BuyerProfile,
    values: dict[str, str],
    *,
    on_change: Callable[[str, ft.ControlEvent], None],
    on_save: Callable[[ft.ControlEvent], None] | None = None,
    on_dashboard: Callable[[ft.ControlEvent], None] | None = None,
    on_offers: Callable[[ft.ControlEvent], None] | None = None,
    on_profile: Callable[[ft.ControlEvent], None] | None = None,
    on_settings: Callable[[ft.ControlEvent], None] | None = None,
    contact_editable: bool = True,
) -> ft.Stack:
    return ft.Stack(
        width=FRAME_WIDTH * scale,
        height=FRAME_HEIGHT * scale,
        clip_behavior=ft.ClipBehavior.HARD_EDGE,
        controls=[
            *common.mobile_brand(scale),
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
                width=363 * scale,
                height=534 * scale,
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
                                _profile_heading(scale, compact=True),
                                _edit_profile_card(
                                    scale,
                                    buyer,
                                    values,
                                    on_change,
                                    width=335 * scale,
                                    contact_editable=contact_editable,
                                ),
                                ft.Container(
                                    width=335 * scale,
                                    alignment=ft.Alignment.CENTER,
                                    content=_edit_action(
                                        scale,
                                        "Save Profile Changes",
                                        on_save,
                                        width=300 * scale,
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
                    active="Profile",
                    on_dashboard=on_dashboard,
                    on_offers=on_offers,
                    on_profile=on_profile,
                    on_settings=on_settings,
                ),
            ),
        ],
    )


def edit_desktop_screen(
    width: float,
    height: float,
    buyer: BuyerProfile,
    values: dict[str, str],
    *,
    on_change: Callable[[str, ft.ControlEvent], None],
    on_save: Callable[[ft.ControlEvent], None] | None = None,
    on_dashboard: Callable[[ft.ControlEvent], None] | None = None,
    on_offers: Callable[[ft.ControlEvent], None] | None = None,
    on_profile: Callable[[ft.ControlEvent], None] | None = None,
    on_settings: Callable[[ft.ControlEvent], None] | None = None,
    contact_editable: bool = True,
) -> ft.Stack:
    scale = common.clamp(min(width / 1366, height / 900), 0.72, 1.12)
    side_margin = common.clamp(width * 0.05, 28, 84)
    content_width = width - 2 * side_margin
    header = common.buyer_desktop_header(
        scale,
        active="Profile",
        on_dashboard=on_dashboard,
        on_offers=on_offers,
        on_profile=on_profile,
        on_settings=on_settings,
        width=width,
    )
    panel_width = min(content_width, 780 * scale)
    header_height = (138 if width < 1000 else 78) * scale
    panel_top_min = 20 * scale + header_height + 18 * scale
    available_height = max(300 * scale, height - panel_top_min - 18 * scale)
    panel_height = min(620 * scale, available_height)
    panel_top = max((height - panel_height) / 2, panel_top_min)
    form_width = min(panel_width - 56 * scale, 600 * scale)
    panel = ft.Container(
        width=panel_width,
        height=panel_height,
        bgcolor="#4D0A0C07",
        border=ft.Border.all(scale, "#1CFFFFFF"),
        border_radius=36 * scale,
        blur=ft.Blur(12.5 * scale, 12.5 * scale),
        clip_behavior=ft.ClipBehavior.HARD_EDGE,
        shadow=common.shadow(scale),
        padding=18 * scale,
        content=ft.Column(
            expand=True,
            scroll=ft.ScrollMode.AUTO,
            alignment=ft.MainAxisAlignment.CENTER,
            spacing=10 * scale,
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            controls=[
                ft.Container(width=form_width, content=_profile_heading(scale)),
                ft.Container(
                    width=form_width,
                    content=_edit_profile_card(
                        scale,
                        buyer,
                        values,
                        on_change,
                        width=form_width,
                        contact_editable=contact_editable,
                    ),
                ),
                _edit_action(scale, "Save Profile Changes", on_save, width=250 * scale),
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

# ---------------------------------------------------------------------------
# Standalone main
# ---------------------------------------------------------------------------

def main(page: ft.Page) -> None:
    common.configure_page(page, title="umAnI – Buyer Profile")
    buyer = SAMPLE_BUYER_PROFILE

    def on_edit(_event: ft.ControlEvent) -> None:
        common.show_feedback(
            page,
            "Edit Profile is a frontend preview and isn't connected yet.",
        )

    def on_dashboard(_event: ft.ControlEvent) -> None:
        common.show_feedback(
            page,
            "Dashboard navigation is a frontend preview and isn't connected yet.",
        )

    def on_offers(_event: ft.ControlEvent) -> None:
        common.show_feedback(
            page,
            "Offers navigation is a frontend preview and isn't connected yet.",
        )

    def on_profile(_event: ft.ControlEvent) -> None:
        common.show_feedback(
            page,
            "Already on the Profile screen.",
        )

    def on_settings(_event: ft.ControlEvent) -> None:
        common.show_feedback(page, "Settings is a frontend preview.")

    root = ft.Container(expand=True, padding=0)
    page.add(root)

    def render(_event: ft.ControlEvent | None = None) -> None:
        width = page.width or FRAME_WIDTH
        height = page.height or FRAME_HEIGHT
        if width < MOBILE_BREAKPOINT:
            scale = min(width / FRAME_WIDTH, height / FRAME_HEIGHT, common.MAX_SCALE)
            screen = mobile_screen(
                scale,
                buyer,
                on_edit=on_edit,
                on_dashboard=on_dashboard,
                on_offers=on_offers,
                on_profile=on_profile,
                on_settings=on_settings,
            )
            layout = common.mobile_background(width, height, scale, screen)
        else:
            screen = desktop_screen(
                width,
                height,
                buyer,
                on_edit=on_edit,
                on_dashboard=on_dashboard,
                on_offers=on_offers,
                on_profile=on_profile,
                on_settings=on_settings,
            )
            layout = common.desktop_background(width, height, screen)
        root.content = layout
        page.update()

    page.on_resize = render
    render()


if __name__ == "__main__":
    ft.run(main, assets_dir=str(common.ASSETS_DIR))



from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import flet as ft

from views.farmer_portal.navigation_palette import (
    add_click_feedback,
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
MAX_SCALE = 1.15
ADMIN_PAGE_BG = "#303D1D"
ASSETS_DIR = Path(__file__).resolve().parent.parent / "assets"
BACKGROUND_ASSET = "login_background.png"
MARK_ASSET = "login_brand_mark.png"
WORDMARK_ASSET = "farmer_dashboard/dashboard_logo.png"
USER_ICON_ASSET = "login_user.svg"
PASSWORD_ICON_ASSET = "login_password.svg"  # nosec B105
EYE_OFF_ASSET = "login_eye.svg"

ADMIN_PANEL = "#1E270F"
ADMIN_CONTROL = "#202A12"
ADMIN_CONTROL_RAISED = "#303A21"
ADMIN_LIME = "#B7F05B"
ADMIN_LIME_DARK = "#91CE39"
ADMIN_COUNT_BG = "#39442B"
ADMIN_SAGE = "#C7CCBE"
ADMIN_SAGE_MUTED = "#A1A894"
ADMIN_BORDER = "#3A4829"
ADMIN_LIGHT_SURFACE = "#F1F1EC"
ADMIN_TEXT = "#14200C"


def clamp(value: float, minimum: float, maximum: float) -> float:
    return min(max(value, minimum), maximum)


def shadow(scale: float, blur: float = 5, offset_y: float = 4) -> ft.BoxShadow:
    return ft.BoxShadow(
        color=ft.Colors.with_opacity(0.25, ft.Colors.BLACK),
        blur_radius=blur * scale,
        offset=ft.Offset(0, offset_y * scale),
    )


def text_shadow(scale: float) -> ft.TextStyle:
    return ft.TextStyle(shadow=shadow(scale, blur=4, offset_y=3))


def configure_page(page: ft.Page, title: str = "umAnI – Admin Portal") -> None:
    page.title = title
    page.padding = 0
    page.spacing = 0
    page.bgcolor = "#337302"
    page.fonts = {"Inter": "fonts/Inter-Variable.ttf"}
    page.theme = ft.Theme(font_family="Inter")


def show_feedback(page: ft.Page, message: str) -> None:
    page.show_dialog(
        ft.SnackBar(
            content=ft.Text(message, color="#173D12", font_family="Inter"),
            bgcolor="#D9D9D9",
            duration=3500,
        )
    )


def mobile_background(
    width: float,
    height: float,
    scale: float,
    screen: ft.Control,
    *,
    palette_background: bool = False,
) -> ft.Stack:
    frame_width = FRAME_WIDTH * scale
    frame_height = FRAME_HEIGHT * scale
    controls: list[ft.Control] = [
        ft.Image(
            src=BACKGROUND_ASSET,
            width=width,
            height=height,
            fit=ft.BoxFit.COVER,
        )
    ]
    if palette_background:
        controls.extend(
            [
                ft.Container(
                    width=width,
                    height=height,
                    bgcolor=ft.Colors.with_opacity(0.48, ADMIN_PAGE_BG),
                ),
                ft.Container(
                    width=width,
                    height=height,
                    gradient=ft.RadialGradient(
                        colors=[
                            ft.Colors.with_opacity(0.14, ADMIN_LIME_DARK),
                            ft.Colors.with_opacity(0.07, ADMIN_LIME_DARK),
                            ft.Colors.with_opacity(0, ADMIN_LIME_DARK),
                        ],
                        stops=[0, 0.58, 1],
                        center=ft.Alignment(0, -0.28),
                        radius=1.55,
                    ),
                ),
                ft.Container(
                    width=width,
                    height=height,
                    bgcolor=ft.Colors.with_opacity(0.06, ADMIN_SAGE),
                ),
            ]
        )
    else:
        controls.append(
            ft.Container(
                width=width,
                height=height,
                bgcolor=ft.Colors.with_opacity(0.38, "#6F3A3A"),
            )
        )
    controls.append(
        ft.Container(
            left=(width - frame_width) / 2,
            top=(height - frame_height) / 2,
            width=frame_width,
            height=frame_height,
            clip_behavior=ft.ClipBehavior.HARD_EDGE,
            content=screen,
        )
    )
    return ft.Stack(
        expand=True,
        clip_behavior=ft.ClipBehavior.NONE,
        controls=controls,
    )


def desktop_background(
    width: float,
    height: float,
    screen: ft.Control,
    *,
    palette_background: bool = False,
) -> ft.Stack:
    controls: list[ft.Control] = [
        ft.Image(
            src=BACKGROUND_ASSET,
            width=width,
            height=height,
            fit=ft.BoxFit.COVER,
        )
    ]
    if palette_background:
        controls.extend(
            [
                ft.Container(
                    width=width,
                    height=height,
                    bgcolor=ft.Colors.with_opacity(0.48, ADMIN_PAGE_BG),
                ),
                ft.Container(
                    width=width,
                    height=height,
                    gradient=ft.RadialGradient(
                        colors=[
                            ft.Colors.with_opacity(0.14, ADMIN_LIME_DARK),
                            ft.Colors.with_opacity(0.07, ADMIN_LIME_DARK),
                            ft.Colors.with_opacity(0, ADMIN_LIME_DARK),
                        ],
                        stops=[0, 0.58, 1],
                        center=ft.Alignment(0, -0.28),
                        radius=1.55,
                    ),
                ),
                ft.Container(
                    width=width,
                    height=height,
                    bgcolor=ft.Colors.with_opacity(0.06, ADMIN_SAGE),
                ),
            ]
        )
    else:
        controls.append(
            ft.Container(
                width=width,
                height=height,
                bgcolor=ft.Colors.with_opacity(0.38, "#6F3A3A"),
            )
        )
    controls.append(screen)
    return ft.Stack(
        expand=True,
        clip_behavior=ft.ClipBehavior.NONE,
        controls=controls,
    )


def mobile_brand(scale: float, *, mark_only: bool = False) -> list[ft.Control]:
    if mark_only:
        size = 104 * scale
        return [
            ft.Image(
                src=MARK_ASSET,
                left=(FRAME_WIDTH - 104) / 2 * scale,
                top=126 * scale,
                width=size,
                height=91 * scale,
                fit=ft.BoxFit.CONTAIN,
            )
        ]
    return [
        ft.Image(
            src=WORDMARK_ASSET,
            left=176 * scale,
            top=25 * scale,
            width=143 * scale,
            height=173 * scale,
            fit=ft.BoxFit.COVER,
        ),
        ft.Image(
            src=MARK_ASSET,
            left=75 * scale,
            top=55 * scale,
            width=95 * scale,
            height=83 * scale,
            fit=ft.BoxFit.CONTAIN,
        ),
        ft.Container(
            left=10 * scale,
            top=137 * scale,
            width=373 * scale,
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
                style=text_shadow(scale),
            ),
        ),
    ]


def mobile_navigation(
    scale: float,
    *,
    active: str,
    on_dashboard: Callable[[ft.ControlEvent], None] | None = None,
    on_buyers: Callable[[ft.ControlEvent], None] | None = None,
    on_offers: Callable[[ft.ControlEvent], None] | None = None,
) -> ft.Container:
    tabs = (
        ("Dashboard", ft.Icons.HOME, on_dashboard),
        ("Buyers", ft.Icons.GROUPS, on_buyers),
        ("Offers", ft.Icons.LOCAL_OFFER, on_offers),
    )
    return ft.Container(
        width=297 * scale,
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
                add_click_feedback(
                    ft.Container(
                        width=86 * scale,
                        height=54 * scale,
                        bgcolor=NAV_RAISED if label == active else None,
                        border_radius=28 * scale,
                        alignment=ft.Alignment.CENTER,
                        on_click=handler,
                        content=ft.Column(
                            alignment=ft.MainAxisAlignment.CENTER,
                            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                            spacing=1 * scale,
                            controls=[
                                ft.Icon(
                                    icon,
                                    size=21 * scale,
                                    color=NAV_ACTIVE if label == active else NAV_MUTED,
                                ),
                                ft.Text(
                                    label,
                                    size=12 * scale,
                                    color=NAV_ACTIVE if label == active else NAV_MUTED,
                                    font_family="Inter",
                                    weight=ft.FontWeight.W_700
                                    if label == active
                                    else ft.FontWeight.W_600,
                                    no_wrap=True,
                                ),
                                ft.Container(
                                    width=52 * scale,
                                    height=2 * scale,
                                    bgcolor=NAV_ACTIVE if label == active else None,
                                ),
                            ],
                        ),
                    ),
                    hover_color="#D2F79B" if label == active else NAV_RAISED,
                    accent_color=NAV_ACTIVE,
                )
                for label, icon, handler in tabs
            ],
        ),
    )


def desktop_header(
    scale: float,
    *,
    active: str,
    on_dashboard: Callable[[ft.ControlEvent], None] | None = None,
    on_buyers: Callable[[ft.ControlEvent], None] | None = None,
    on_offers: Callable[[ft.ControlEvent], None] | None = None,
    width: float,
) -> ft.Row:
    brand = ft.Row(
        spacing=8 * scale,
        vertical_alignment=ft.CrossAxisAlignment.CENTER,
        controls=[
            ft.Image(
                src=MARK_ASSET,
                width=42 * scale,
                height=37 * scale,
                fit=ft.BoxFit.CONTAIN,
            ),
            ft.Column(
                spacing=0,
                controls=[
                    ft.Container(
                        width=148 * scale,
                        height=38 * scale,
                        clip_behavior=ft.ClipBehavior.HARD_EDGE,
                        content=ft.Stack(
                            width=148 * scale,
                            height=38 * scale,
                            clip_behavior=ft.ClipBehavior.HARD_EDGE,
                            controls=[
                                ft.Image(
                                    src=WORDMARK_ASSET,
                                    left=0,
                                    top=-65 * scale,
                                    width=148 * scale,
                                    height=180 * scale,
                                    fit=ft.BoxFit.FILL,
                                )
                            ],
                        ),
                    ),
                    ft.Text(
                        "Smarter Choices for Every Palay Harvest.",
                        size=9 * scale,
                        color="#FFFFFF",
                        font_family="Inter",
                        weight=ft.FontWeight.W_800,
                        italic=True,
                        no_wrap=True,
                    ),
                ],
            ),
        ],
    )
    tab_items = (
        ("Dashboard", ft.Icons.HOME, on_dashboard),
        ("Buyers", ft.Icons.GROUPS, on_buyers),
        ("Offers", ft.Icons.LOCAL_OFFER, on_offers),
    )
    navigation = ft.Container(
        width=300 * scale,
        height=52 * scale,
        bgcolor=NAV_SURFACE,
        border=ft.Border.all(scale, NAV_BORDER),
        border_radius=24 * scale,
        padding=6 * scale,
        content=ft.Row(
            alignment=ft.MainAxisAlignment.CENTER,
            spacing=3 * scale,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            controls=[
                add_click_feedback(
                    ft.Container(
                        on_click=handler,
                        width=(110 if label == "Dashboard" else 86) * scale,
                        height=40 * scale,
                        border_radius=16 * scale,
                        bgcolor=NAV_ACTIVE if label == active else None,
                        alignment=ft.Alignment.CENTER,
                        content=ft.Row(
                            alignment=ft.MainAxisAlignment.CENTER,
                            spacing=6 * scale,
                            vertical_alignment=ft.CrossAxisAlignment.CENTER,
                            controls=[
                                ft.Icon(
                                    icon,
                                    size=17 * scale,
                                    color=NAV_TEXT if label == active else NAV_MUTED,
                                ),
                                ft.Text(
                                    label,
                                    size=12 * scale,
                                    color=NAV_TEXT if label == active else NAV_MUTED,
                                    font_family="Inter",
                                    weight=ft.FontWeight.W_700
                                    if label == active
                                    else ft.FontWeight.W_600,
                                    no_wrap=True,
                                ),
                            ],
                        ),
                    ),
                    hover_color="#D2F79B" if label == active else NAV_RAISED,
                    accent_color=NAV_ACTIVE,
                )
                for label, icon, handler in tab_items
            ],
        ),
    )
    return ft.Row(
        width=width,
        spacing=16 * scale,
        vertical_alignment=ft.CrossAxisAlignment.CENTER,
        controls=[brand, ft.Container(expand=True), navigation],
    )

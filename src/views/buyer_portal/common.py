from __future__ import annotations

"""
views.buyer_portal.common
-------------------
Shared UI helpers, backgrounds, brand chrome, and 3-tab navigation strictly
for the Buyer Portal screens.
"""

from collections.abc import Callable
from pathlib import Path
from typing import Literal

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

ASSETS_DIR = Path(__file__).resolve().parent.parent / "assets"

BACKGROUND_ASSET = "login_background.png"
BRAND_MARK_ASSET = "login_brand_mark.png"
PANEL_ASSET = "login_panel.svg"
WORDMARK_ASSET = "farmer_dashboard/dashboard_logo.png"
DASHBOARD_MARK_ASSET = "farmer_dashboard/dashboard_logo_mark.png"
ARROW_ASSET = "login_arrow.svg"
USER_ASSET = "login_user.svg"
PASSWORD_ASSET = "login_password.svg"  # nosec B105
EYE_ASSET = "login_eye.svg"


def clamp(value: float, lower: float, upper: float) -> float:
    return min(max(value, lower), upper)


def shadow(scale: float, blur: float = 4, offset_y: float = 4) -> ft.BoxShadow:
    return ft.BoxShadow(
        color=ft.Colors.with_opacity(0.25, ft.Colors.BLACK),
        blur_radius=blur * scale,
        offset=ft.Offset(0, offset_y * scale),
    )


def text_shadow(scale: float, blur: float = 4, offset_y: float = 4) -> ft.TextStyle:
    return ft.TextStyle(shadow=shadow(scale, blur=blur, offset_y=offset_y))


def buyer_background_gradient() -> ft.RadialGradient:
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


def configure_page(
    page: ft.Page,
    *,
    title: str = "umAnI – Buyer Portal",
    bgcolor: str = "#337302",
) -> None:
    page.title = title
    page.padding = 0
    page.spacing = 0
    page.bgcolor = bgcolor
    page.fonts = {"Inter": "fonts/Inter-Variable.ttf"}
    page.theme = ft.Theme(font_family="Inter")


def show_feedback(page: ft.Page, message: str) -> None:
    page.show_dialog(
        ft.SnackBar(
            content=ft.Text(message, color="#FFFFFF", font_family="Inter"),
            bgcolor="#265304",
            duration=3500,
        )
    )


def show_result_dialog(
    page: ft.Page,
    *,
    title: str,
    message: str,
    outcome: Literal["success", "warning", "failure"],
) -> None:
    visuals = {
        "success": (ft.Icons.CHECK_CIRCLE_OUTLINE, "#265304"),
        "warning": (ft.Icons.WARNING_AMBER_ROUNDED, "#8A5A00"),
        "failure": (ft.Icons.ERROR_OUTLINE, "#8A1F1A"),
    }
    icon, accent_color = visuals[outcome]
    screen_width = page.width or FRAME_WIDTH
    dialog_width = min(460, max(0, screen_width - 40))
    content_width = max(0, dialog_width - 48)

    def close_dialog(_event: ft.ControlEvent) -> None:
        page.pop_dialog()

    page.show_dialog(
        ft.AlertDialog(
            modal=True,
            alignment=ft.Alignment.CENTER,
            title=ft.Text(
                title,
                color="#043108",
                font_family="Inter",
                size=24,
                weight=ft.FontWeight.W_800,
                text_align=ft.TextAlign.CENTER,
                max_lines=2,
                overflow=ft.TextOverflow.ELLIPSIS,
            ),
            content=ft.Container(
                width=content_width,
                content=ft.Text(
                    message,
                    color="#31562C",
                    font_family="Inter",
                    size=16,
                    weight=ft.FontWeight.W_600,
                    text_align=ft.TextAlign.LEFT,
                    style=ft.TextStyle(height=1.3),
                ),
            ),
            icon=ft.Container(
                width=content_width,
                alignment=ft.Alignment.CENTER,
                content=ft.Icon(icon, color=accent_color, size=32),
            ),
            bgcolor="#D9D9D9",
            shape=ft.RoundedRectangleBorder(radius=24),
            inset_padding=ft.Padding.symmetric(horizontal=20, vertical=24),
            icon_padding=ft.Padding.only(left=24, top=14, right=24, bottom=0),
            title_padding=ft.Padding.only(left=24, top=6, right=24, bottom=4),
            content_padding=ft.Padding.only(left=24, top=4, right=24, bottom=0),
            actions_padding=ft.Padding.only(left=20, top=0, right=16, bottom=12),
            scrollable=True,
            actions=[
                ft.TextButton(
                    ft.Text(
                        "Okay",
                        font_family="Inter",
                        size=16,
                        weight=ft.FontWeight.W_700,
                    ),
                    on_click=close_dialog,
                    style=ft.ButtonStyle(color=accent_color),
                )
            ],
            actions_alignment=ft.MainAxisAlignment.END,
        )
    )


def mobile_background(
    width: float,
    height: float,
    scale: float,
    screen: ft.Control,
    *,
    show_gradient: bool = True,
    show_wash: bool = True,
) -> ft.Stack:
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
            bgcolor=ft.Colors.with_opacity(0.38, "#6F3A3A"),
        ),
    ]
    if show_gradient:
        layers.append(
            ft.Container(
                width=width,
                height=height,
                gradient=buyer_background_gradient(),
            )
        )
    if show_wash:
        layers.append(
            ft.Container(
                width=width,
                height=height,
                bgcolor=ft.Colors.with_opacity(0.08, "#D5E5C9"),
            )
        )
    layers.append(
        ft.Container(
            left=screen_left,
            top=screen_top,
            width=screen_width,
            height=screen_height,
            clip_behavior=ft.ClipBehavior.HARD_EDGE,
            content=screen,
        )
    )
    return ft.Stack(
        expand=True,
        clip_behavior=ft.ClipBehavior.NONE,
        controls=layers,
    )


def desktop_background(
    width: float,
    height: float,
    screen: ft.Control,
    *,
    show_gradient: bool = True,
) -> ft.Stack:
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
    ]
    if show_gradient:
        layers.append(
            ft.Container(
                width=width,
                height=height,
                gradient=buyer_background_gradient(),
            )
        )
    layers.append(screen)
    return ft.Stack(
        expand=True,
        clip_behavior=ft.ClipBehavior.NONE,
        controls=layers,
    )


def mobile_brand(scale: float) -> list[ft.Control]:
    """Centered brand logo + tagline used on mobile Buyer Portal screens."""
    return [
        ft.Image(
            src=WORDMARK_ASSET,
            left=176 * scale,
            top=28 * scale,
            width=143 * scale,
            height=173 * scale,
            fit=ft.BoxFit.COVER,
        ),
        ft.Image(
            src=DASHBOARD_MARK_ASSET,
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
                style=text_shadow(scale),
            ),
        ),
    ]


def desktop_brand(scale: float) -> ft.Control:
    """Horizontal brand mark + tagline for desktop Buyer Portal headers."""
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
                        src=DASHBOARD_MARK_ASSET,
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
                style=text_shadow(scale, offset_y=3),
            ),
        ],
    )


def portal_badge(scale: float, *, compact: bool = False) -> ft.Container:
    """'Buyer Portal - Palay Purchasing' frosted pill banner."""
    return ft.Container(
        bgcolor="#4D0A0C07",
        border=ft.Border.all(
            scale,
            ft.Colors.with_opacity(0.18, "#FFFFFF"),
        ),
        border_radius=20 * scale,
        blur=ft.Blur(10 * scale, 10 * scale),
        clip_behavior=ft.ClipBehavior.HARD_EDGE,
        shadow=shadow(scale, blur=6, offset_y=3),
        padding=ft.Padding.symmetric(
            horizontal=(18 if compact else 20) * scale,
            vertical=(6 if compact else 7) * scale,
        ),
        content=ft.Text(
            "Buyer Portal  -  Palay Purchasing",
            size=(13 if compact else 14) * scale,
            color="#FFFFFF",
            font_family="Inter",
            weight=ft.FontWeight.W_500,
            no_wrap=True,
            text_align=ft.TextAlign.CENTER,
        ),
    )


def buyer_bottom_navigation(
    scale: float,
    *,
    active: str = "Dashboard",
    on_dashboard: Callable[[ft.ControlEvent], None] | None = None,
    on_offers: Callable[[ft.ControlEvent], None] | None = None,
    on_profile: Callable[[ft.ControlEvent], None] | None = None,
    on_settings: Callable[[ft.ControlEvent], None] | None = None,
) -> ft.Container:
    """4-tab mobile navigation bar tailored for Buyer Portal."""
    items: list[tuple[str, ft.Icons, Callable[[ft.ControlEvent], None] | None]] = [
        ("Dashboard", ft.Icons.HOME, on_dashboard),
        ("Offers", ft.Icons.LOCAL_OFFER, on_offers),
        ("Profile", ft.Icons.PERSON, on_profile),
        ("Settings", ft.Icons.SETTINGS, on_settings),
    ]
    return ft.Container(
        width=350 * scale,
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
                        width=82 * scale,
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
                                    width=54 * scale,
                                    height=2 * scale,
                                    bgcolor=NAV_ACTIVE if label == active else None,
                                ),
                            ],
                        ),
                    ),
                    hover_color="#D2F79B" if label == active else NAV_RAISED,
                    accent_color=NAV_ACTIVE,
                )
                for label, icon, handler in items
            ],
        ),
    )


def buyer_desktop_navigation(
    scale: float,
    *,
    active: str = "Dashboard",
    on_dashboard: Callable[[ft.ControlEvent], None] | None = None,
    on_offers: Callable[[ft.ControlEvent], None] | None = None,
    on_profile: Callable[[ft.ControlEvent], None] | None = None,
    on_settings: Callable[[ft.ControlEvent], None] | None = None,
) -> ft.Container:
    """4-tab frosted top-right navigation bar for desktop Buyer screens."""
    items: list[tuple[str, ft.Icons, Callable[[ft.ControlEvent], None] | None]] = [
        ("Dashboard", ft.Icons.HOME, on_dashboard),
        ("Offers", ft.Icons.LOCAL_OFFER, on_offers),
        ("Profile", ft.Icons.PERSON, on_profile),
        ("Settings", ft.Icons.SETTINGS, on_settings),
    ]
    return ft.Container(
        width=400 * scale,
        height=54 * scale,
        bgcolor=NAV_SURFACE,
        border=ft.Border.all(scale, NAV_BORDER),
        border_radius=24 * scale,
        blur=ft.Blur(12 * scale, 12 * scale),
        padding=6 * scale,
        content=ft.Row(
            alignment=ft.MainAxisAlignment.CENTER,
            spacing=4 * scale,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            controls=[
                add_click_feedback(
                    ft.Container(
                        on_click=handler,
                        width={
                            "Dashboard": 108,
                            "Offers": 84,
                            "Profile": 82,
                            "Settings": 95,
                        }[label] * scale,
                        height=42 * scale,
                        border_radius=16 * scale,
                        bgcolor=NAV_ACTIVE if label == active else None,
                        alignment=ft.Alignment.CENTER,
                        content=ft.Row(
                            alignment=ft.MainAxisAlignment.CENTER,
                            spacing=8 * scale,
                            vertical_alignment=ft.CrossAxisAlignment.CENTER,
                            controls=[
                                ft.Icon(
                                    icon,
                                    size=19 * scale,
                                    color=NAV_TEXT if label == active else NAV_MUTED,
                                ),
                                ft.Text(
                                    label,
                                    size=14 * scale,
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
                for label, icon, handler in items
            ],
        ),
    )


def buyer_desktop_header(
    scale: float,
    *,
    active: str = "Dashboard",
    on_dashboard: Callable[[ft.ControlEvent], None] | None = None,
    on_offers: Callable[[ft.ControlEvent], None] | None = None,
    on_profile: Callable[[ft.ControlEvent], None] | None = None,
    on_settings: Callable[[ft.ControlEvent], None] | None = None,
    width: float | None = None,
) -> ft.Control:
    brand = desktop_brand(scale)
    badge = portal_badge(scale)
    navigation = buyer_desktop_navigation(
        scale,
        active=active,
        on_dashboard=on_dashboard,
        on_offers=on_offers,
        on_profile=on_profile,
        on_settings=on_settings,
    )
    if width is not None and width < 1000:
        return ft.Column(
            spacing=12 * scale,
            controls=[
                ft.Row(
                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    controls=[brand, badge],
                ),
                ft.Container(
                    alignment=ft.Alignment.CENTER,
                    content=navigation,
                ),
            ],
        )
    centered_brand = ft.Column(
        spacing=4 * scale,
        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
        controls=[brand, badge],
    )
    return ft.Row(
        vertical_alignment=ft.CrossAxisAlignment.CENTER,
        controls=[
            ft.Container(
                expand=1,
            ),
            centered_brand,
            ft.Container(
                expand=1,
                alignment=ft.Alignment.CENTER_RIGHT,
                content=navigation,
            ),
        ],
    )

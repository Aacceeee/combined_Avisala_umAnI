from __future__ import annotations

from collections.abc import Callable

import flet as ft
from buyer_portal import common


def _row(
    scale: float,
    icon: ft.Icons,
    title: str,
    subtitle: str,
    on_click: Callable[[ft.ControlEvent], None],
    *,
    trailing: str | None = None,
) -> ft.Container:
    return ft.Container(
        padding=ft.Padding.symmetric(horizontal=12 * scale, vertical=10 * scale),
        on_click=on_click,
        content=ft.Row(
            spacing=10 * scale,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            controls=[
                ft.Icon(icon, size=23 * scale, color="#347500"),
                ft.Column(
                    expand=True,
                    spacing=2 * scale,
                    controls=[
                        ft.Text(
                            title,
                            size=14 * scale,
                            color="#043108",
                            font_family="Inter",
                            weight=ft.FontWeight.W_600,
                            no_wrap=True,
                        ),
                        ft.Text(
                            subtitle,
                            size=10 * scale,
                            color="#31562C",
                            font_family="Inter",
                            max_lines=1,
                            overflow=ft.TextOverflow.ELLIPSIS,
                        ),
                    ],
                ),
                *(
                    [
                        ft.Text(
                            trailing,
                            size=12 * scale,
                            color="#043108",
                            font_family="Inter",
                            no_wrap=True,
                        )
                    ]
                    if trailing
                    else []
                ),
                ft.Icon(
                    ft.Icons.CHEVRON_RIGHT,
                    size=21 * scale,
                    color="#043108",
                ),
            ],
        ),
    )


def _group(scale: float, rows: list[ft.Control]) -> ft.Container:
    children: list[ft.Control] = []
    for index, row in enumerate(rows):
        if index:
            children.append(
                ft.Divider(height=1 * scale, thickness=1 * scale, color="#AAA9A5")
            )
        children.append(row)
    return ft.Container(
        bgcolor="#D9D9D9",
        border_radius=24 * scale,
        shadow=common.shadow(scale, blur=5),
        content=ft.Column(spacing=0, controls=children),
    )


def _content(
    scale: float,
    on_logout: Callable[[ft.ControlEvent], None],
    on_preview: Callable[[str], Callable[[ft.ControlEvent], None]],
) -> ft.Column:
    return ft.Column(
        expand=True,
        spacing=8 * scale,
        scroll=ft.ScrollMode.AUTO,
        controls=[
            ft.Row(
                spacing=10 * scale,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                controls=[
                    ft.Icon(
                        ft.Icons.SETTINGS,
                        size=27 * scale,
                        color="#FFFFFF",
                    ),
                    ft.Column(
                        spacing=1 * scale,
                        controls=[
                            ft.Text(
                                "Settings",
                                size=21 * scale,
                                color="#FFFFFF",
                                font_family="Inter",
                                weight=ft.FontWeight.W_800,
                            ),
                            ft.Text(
                                "Manage your app preferences and account settings.",
                                size=11 * scale,
                                color="#FFFFFF",
                                font_family="Inter",
                                max_lines=2,
                            ),
                        ],
                    ),
                ],
            ),
            ft.Text(
                "App Preferences",
                size=15 * scale,
                color="#FFFFFF",
                font_family="Inter",
                weight=ft.FontWeight.W_500,
            ),
            _group(
                scale,
                [
                    _row(
                        scale,
                        ft.Icons.LANGUAGE,
                        "Language",
                        "Choose your preferred language",
                        on_preview("Language"),
                        trailing="English",
                    ),
                    _row(
                        scale,
                        ft.Icons.NOTIFICATIONS,
                        "Notifications",
                        "Manage app notifications",
                        on_preview("Notifications"),
                    ),
                ],
            ),
            ft.Text(
                "Account",
                size=15 * scale,
                color="#FFFFFF",
                font_family="Inter",
                weight=ft.FontWeight.W_500,
            ),
            _group(
                scale,
                [
                    _row(
                        scale,
                        ft.Icons.PASSWORD,
                        "Change Password",
                        "Update your account password",
                        on_preview("Change Password"),
                    )
                ],
            ),
            ft.Text(
                "Support & Information",
                size=15 * scale,
                color="#FFFFFF",
                font_family="Inter",
                weight=ft.FontWeight.W_500,
            ),
            _group(
                scale,
                [
                    _row(
                        scale,
                        ft.Icons.HELP,
                        "Help & Support",
                        "Get help with your account",
                        on_preview("Help & Support"),
                    ),
                    _row(
                        scale,
                        ft.Icons.INFO,
                        "About umAnI",
                        "Application information and version",
                        on_preview("About umAnI"),
                    ),
                ],
            ),
            ft.Container(
                alignment=ft.Alignment.CENTER,
                padding=ft.Padding.only(top=3 * scale),
                content=ft.Container(
                    width=196 * scale,
                    height=40 * scale,
                    bgcolor="#D9D9D9",
                    border_radius=24 * scale,
                    alignment=ft.Alignment.CENTER,
                    shadow=common.shadow(scale),
                    on_click=on_logout,
                    content=ft.Row(
                        tight=True,
                        alignment=ft.MainAxisAlignment.CENTER,
                        spacing=7 * scale,
                        controls=[
                            ft.Icon(
                                ft.Icons.LOGOUT,
                                size=19 * scale,
                                color="#CC1010",
                            ),
                            ft.Text(
                                "Log-Out",
                                size=15 * scale,
                                color="#CC1010",
                                font_family="Inter",
                                weight=ft.FontWeight.W_600,
                            ),
                        ],
                    ),
                ),
            ),
            ft.Text(
                "umAnI Version 1.0.0",
                size=10 * scale,
                color="#FFFFFF",
                font_family="Inter",
                text_align=ft.TextAlign.CENTER,
            ),
        ],
    )


def mobile_screen(
    scale: float,
    *,
    on_dashboard: Callable[[ft.ControlEvent], None],
    on_offers: Callable[[ft.ControlEvent], None],
    on_profile: Callable[[ft.ControlEvent], None],
    on_settings: Callable[[ft.ControlEvent], None],
    on_logout: Callable[[ft.ControlEvent], None],
    on_preview: Callable[[str], Callable[[ft.ControlEvent], None]],
) -> ft.Stack:
    return ft.Stack(
        width=common.FRAME_WIDTH * scale,
        height=common.FRAME_HEIGHT * scale,
        clip_behavior=ft.ClipBehavior.HARD_EDGE,
        controls=[
            *common.mobile_brand(scale),
            ft.Container(
                left=15 * scale,
                top=190 * scale,
                width=363 * scale,
                height=560 * scale,
                bgcolor="#4D0A0C07",
                border=ft.Border.all(scale, "#1CFFFFFF"),
                border_radius=36 * scale,
                blur=ft.Blur(12.5 * scale, 12.5 * scale),
                clip_behavior=ft.ClipBehavior.HARD_EDGE,
                shadow=common.shadow(scale),
                padding=12 * scale,
                content=_content(scale, on_logout, on_preview),
            ),
            ft.Container(
                left=21.5 * scale,
                top=763 * scale,
                content=common.buyer_bottom_navigation(
                    scale,
                    active="Settings",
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
    *,
    on_dashboard: Callable[[ft.ControlEvent], None],
    on_offers: Callable[[ft.ControlEvent], None],
    on_profile: Callable[[ft.ControlEvent], None],
    on_settings: Callable[[ft.ControlEvent], None],
    on_logout: Callable[[ft.ControlEvent], None],
    on_preview: Callable[[str], Callable[[ft.ControlEvent], None]],
) -> ft.Stack:
    scale = common.clamp(min(width / 1366, height / 900), 0.72, 1.12)
    side_margin = common.clamp(width * 0.05, 28, 84)
    content_width = width - 2 * side_margin
    header = common.buyer_desktop_header(
        scale,
        active="Settings",
        on_dashboard=on_dashboard,
        on_offers=on_offers,
        on_profile=on_profile,
        on_settings=on_settings,
        width=width,
    )
    panel_width = min(content_width, 850 * scale)
    header_height = (138 if width < 1000 else 78) * scale
    panel_top = 20 * scale + header_height + 18 * scale
    panel_height = max(260 * scale, height - panel_top - 18 * scale)
    panel = ft.Container(
        left=(width - panel_width) / 2,
        top=panel_top,
        width=panel_width,
        height=panel_height,
        bgcolor="#4D0A0C07",
        border=ft.Border.all(scale, "#1CFFFFFF"),
        border_radius=36 * scale,
        blur=ft.Blur(12.5 * scale, 12.5 * scale),
        clip_behavior=ft.ClipBehavior.HARD_EDGE,
        shadow=common.shadow(scale),
        padding=20 * scale,
        content=_content(scale, on_logout, on_preview),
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
            panel,
        ],
    )

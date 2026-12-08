from __future__ import annotations

from collections.abc import Callable, Sequence

import flet as ft

from admin_portal import common
from admin_portal.data import AdminActivity


FRAME_WIDTH = common.FRAME_WIDTH
FRAME_HEIGHT = common.FRAME_HEIGHT


def _stat_card(
    scale: float,
    label: str,
    value: int,
    *,
    compact: bool = False,
    on_view_all: Callable[[ft.ControlEvent], None] | None = None,
) -> ft.Container:
    controls: list[ft.Control] = [
        ft.Text(
            label,
            size=(13 if compact else 14) * scale,
            color="#043108",
            font_family="Inter",
            weight=ft.FontWeight.W_500,
            max_lines=1,
            overflow=ft.TextOverflow.ELLIPSIS,
            style=common.text_shadow(scale),
        ),
        ft.Text(
            str(value),
            size=25 * scale,
            color="#043108",
            font_family="Inter",
            weight=ft.FontWeight.W_800,
            style=common.text_shadow(scale),
        ),
    ]
    if on_view_all:
        controls.append(
            ft.Container(
                on_click=on_view_all,
                content=ft.Row(
                    tight=True,
                    spacing=2 * scale,
                    controls=[
                        ft.Text(
                            "View All",
                            size=(9 if compact else 11) * scale,
                            color="#245B15",
                            font_family="Inter",
                            weight=ft.FontWeight.W_700,
                            no_wrap=True,
                        ),
                        ft.Icon(
                            ft.Icons.CHEVRON_RIGHT,
                            size=14 * scale,
                            color="#245B15",
                        ),
                    ],
                ),
            )
        )
    return ft.Container(
        bgcolor="#D9D9D9",
        border_radius=13 * scale,
        shadow=common.shadow(scale, blur=5, offset_y=4),
        padding=ft.Padding.symmetric(
            horizontal=(8 if compact else 12) * scale,
            vertical=(6 if compact and on_view_all else 10) * scale,
        ),
        content=ft.Column(
            spacing=(2 if compact and on_view_all else 6) * scale,
            alignment=ft.MainAxisAlignment.CENTER,
            controls=controls,
        ),
    )


def _admin_heading(scale: float, *, compact: bool = False) -> ft.Row:
    return ft.Row(
        spacing=10 * scale,
        vertical_alignment=ft.CrossAxisAlignment.CENTER,
        controls=[
            ft.Icon(
                ft.Icons.ADMIN_PANEL_SETTINGS,
                size=(32 if compact else 38) * scale,
                color="#FFFFFF",
            ),
            ft.Column(
                expand=True,
                spacing=1 * scale,
                controls=[
                    ft.Text(
                        "Admin Portal",
                        size=(22 if compact else 27) * scale,
                        color="#FFFFFF",
                        font_family="Inter",
                        weight=ft.FontWeight.W_800,
                        no_wrap=True,
                        style=common.text_shadow(scale),
                    ),
                    ft.Text(
                        "System Overview",
                        size=(13 if compact else 16) * scale,
                        color="#FFFFFF",
                        font_family="Inter",
                        no_wrap=True,
                        style=common.text_shadow(scale),
                    ),
                ],
            ),
        ],
    )


def _action_button(
    scale: float,
    label: str,
    icon: ft.Icons,
    on_click: Callable[[ft.ControlEvent], None] | None,
    *,
    primary: bool = True,
    width: float | None = None,
) -> ft.Container:
    return ft.Container(
        width=width,
        height=40 * scale,
        bgcolor="#245B15" if primary else "#EEEFE1",
        border=ft.Border.all(scale, "#FFFFFF") if primary else None,
        border_radius=24 * scale,
        alignment=ft.Alignment.CENTER,
        shadow=common.shadow(scale, blur=5, offset_y=3),
        on_click=on_click,
        content=ft.Row(
            alignment=ft.MainAxisAlignment.CENTER,
            spacing=7 * scale,
            controls=[
                ft.Text(
                    label,
                    size=14 * scale,
                    color="#FFFFFF" if primary else "#173D12",
                    font_family="Inter",
                    weight=ft.FontWeight.W_700,
                    no_wrap=True,
                ),
                ft.Icon(
                    icon,
                    size=20 * scale,
                    color="#FFFFFF" if primary else "#173D12",
                ),
            ],
        ),
    )


def _activity_card(scale: float, activity: AdminActivity) -> ft.Container:
    return ft.Container(
        bgcolor="#D9D9D9",
        border_radius=11 * scale,
        shadow=common.shadow(scale, blur=3, offset_y=3),
        padding=ft.Padding.symmetric(horizontal=9 * scale, vertical=6 * scale),
        content=ft.Column(
            spacing=1 * scale,
            controls=[
                ft.Text(
                    activity.title,
                    size=14 * scale,
                    color="#043108",
                    font_family="Inter",
                    weight=ft.FontWeight.W_600,
                    no_wrap=True,
                    style=common.text_shadow(scale),
                ),
                ft.Text(
                    activity.description,
                    size=11 * scale,
                    color="#343934",
                    font_family="Inter",
                    max_lines=2,
                    style=common.text_shadow(scale),
                ),
                ft.Text(
                    activity.when,
                    size=10 * scale,
                    color="#888888",
                    font_family="Inter",
                    no_wrap=True,
                    style=common.text_shadow(scale),
                ),
            ],
        ),
    )


def _mobile_panel(
    scale: float,
    *,
    pending_count: int,
    active_offer_count: int,
    activities: Sequence[AdminActivity],
    on_settings: Callable[[ft.ControlEvent], None] | None,
    on_review_offers: Callable[[ft.ControlEvent], None] | None,
    on_view_all_buyers: Callable[[ft.ControlEvent], None] | None,
    on_view_all_offers: Callable[[ft.ControlEvent], None] | None,
) -> ft.Container:
    stat_width = 159 * scale
    stat_height = 80 * scale
    content = ft.Stack(
        width=363 * scale,
        height=376 * scale,
        controls=[
            ft.Container(
                left=22 * scale,
                top=12 * scale,
                width=274 * scale,
                height=44 * scale,
                content=_admin_heading(scale, compact=True),
            ),
            ft.Container(
                left=306 * scale,
                top=12 * scale,
                width=40 * scale,
                height=36 * scale,
                bgcolor="#D9D9D9",
                border_radius=22 * scale,
                alignment=ft.Alignment.CENTER,
                shadow=common.shadow(scale, blur=4, offset_y=3),
                on_click=on_settings,
                content=ft.Icon(
                    ft.Icons.SETTINGS,
                    size=23 * scale,
                    color="#173D12",
                ),
            ),
            ft.Container(
                left=21 * scale,
                top=64 * scale,
                width=stat_width,
                height=stat_height,
                content=_stat_card(
                    scale,
                    "Registered Buyers",
                    28,
                    compact=True,
                    on_view_all=on_view_all_buyers,
                ),
            ),
            ft.Container(
                left=192 * scale,
                top=64 * scale,
                width=stat_width,
                height=stat_height,
                content=_stat_card(
                    scale,
                    "Pending Verification",
                    pending_count,
                    compact=True,
                ),
            ),
            ft.Container(
                left=21 * scale,
                top=158 * scale,
                width=stat_width,
                height=stat_height,
                content=_stat_card(
                    scale,
                    "Active Verified Offers",
                    active_offer_count,
                    compact=True,
                    on_view_all=on_view_all_offers,
                ),
            ),
            ft.Container(
                left=192 * scale,
                top=158 * scale,
                width=stat_width,
                height=stat_height,
                content=_stat_card(scale, "Inactive Buyers", 1, compact=True),
            ),
            ft.Container(
                left=20 * scale,
                top=247 * scale,
                content=ft.Text(
                    "Quick Actions",
                    size=15 * scale,
                    color="#FFFFFF",
                    font_family="Inter",
                    weight=ft.FontWeight.W_500,
                    style=common.text_shadow(scale),
                ),
            ),
            ft.Container(
                left=61 * scale,
                top=292 * scale,
                content=_action_button(
                    scale,
                    "Review Pending Offers",
                    ft.Icons.SEARCH,
                    on_review_offers,
                    width=243 * scale,
                ),
            ),
        ],
    )
    return ft.Stack(
        left=15 * scale,
        top=160 * scale,
        width=363 * scale,
        height=376 * scale,
        clip_behavior=ft.ClipBehavior.NONE,
        controls=[
            ft.Container(
                width=363 * scale,
                height=364 * scale,
                bgcolor="#4D0A0C07",
                border=ft.Border.all(scale, ft.Colors.with_opacity(0.15, "#FFFFFF")),
                border_radius=40 * scale,
                blur=ft.Blur(13 * scale, 13 * scale),
                shadow=common.shadow(scale, blur=10, offset_y=7),
            ),
            content,
        ],
    )


def _recent_activity_mobile(
    scale: float,
    activities: Sequence[AdminActivity],
) -> ft.Container:
    shown = list(activities[:2])
    if not shown:
        shown = [AdminActivity("No recent activity", "New admin activity will appear here.", "")]
    return ft.Container(
        left=27 * scale,
        top=552 * scale,
        width=339 * scale,
        height=194 * scale,
        bgcolor="#D9D9D9",
        border_radius=23 * scale,
        shadow=common.shadow(scale, blur=7, offset_y=5),
        padding=ft.Padding.symmetric(horizontal=12 * scale, vertical=12 * scale),
        content=ft.Column(
            spacing=8 * scale,
            controls=[
                ft.Text(
                    "Recent Activity",
                    size=15 * scale,
                    color="#043108",
                    font_family="Inter",
                    weight=ft.FontWeight.W_500,
                    style=common.text_shadow(scale),
                ),
                *[_activity_card(scale, item) for item in shown],
            ],
        ),
    )


def mobile_screen(
    scale: float,
    *,
    pending_count: int = 3,
    active_offer_count: int = 24,
    activities: Sequence[AdminActivity] = (),
    on_settings: Callable[[ft.ControlEvent], None] | None = None,
    on_review_offers: Callable[[ft.ControlEvent], None] | None = None,
    on_dashboard: Callable[[ft.ControlEvent], None] | None = None,
    on_buyers: Callable[[ft.ControlEvent], None] | None = None,
    on_offers: Callable[[ft.ControlEvent], None] | None = None,
    on_view_all_buyers: Callable[[ft.ControlEvent], None] | None = None,
    on_view_all_offers: Callable[[ft.ControlEvent], None] | None = None,
) -> ft.Stack:
    return ft.Stack(
        width=FRAME_WIDTH * scale,
        height=FRAME_HEIGHT * scale,
        clip_behavior=ft.ClipBehavior.HARD_EDGE,
        controls=[
            *common.mobile_brand(scale),
            _mobile_panel(
                scale,
                pending_count=pending_count,
                active_offer_count=active_offer_count,
                activities=activities,
                on_settings=on_settings,
                on_review_offers=on_review_offers,
                on_view_all_buyers=on_view_all_buyers,
                on_view_all_offers=on_view_all_offers,
            ),
            _recent_activity_mobile(scale, activities),
            ft.Container(
                left=(FRAME_WIDTH - 297) / 2 * scale,
                top=768 * scale,
                content=common.mobile_navigation(
                    scale,
                    active="Dashboard",
                    on_dashboard=on_dashboard,
                    on_buyers=on_buyers,
                    on_offers=on_offers,
                ),
            ),
        ],
    )


def _desktop_stat(
    scale: float,
    label: str,
    value: int,
    *,
    on_view_all: Callable[[ft.ControlEvent], None] | None = None,
) -> ft.Container:
    return ft.Container(
        expand=True,
        height=118 * scale,
        content=_stat_card(scale, label, value, on_view_all=on_view_all),
    )


def desktop_screen(
    width: float,
    height: float,
    *,
    pending_count: int = 3,
    active_offer_count: int = 24,
    activities: Sequence[AdminActivity] = (),
    on_settings: Callable[[ft.ControlEvent], None] | None = None,
    on_review_offers: Callable[[ft.ControlEvent], None] | None = None,
    on_dashboard: Callable[[ft.ControlEvent], None] | None = None,
    on_buyers: Callable[[ft.ControlEvent], None] | None = None,
    on_offers: Callable[[ft.ControlEvent], None] | None = None,
    on_view_all_buyers: Callable[[ft.ControlEvent], None] | None = None,
    on_view_all_offers: Callable[[ft.ControlEvent], None] | None = None,
) -> ft.Stack:
    scale = common.clamp(min(width / 1366, height / 900), 0.78, 1.15)
    side = common.clamp(width * 0.05, 30, 84)
    content_width = width - 2 * side
    header = common.desktop_header(
        scale,
        active="Dashboard",
        on_dashboard=on_dashboard,
        on_buyers=on_buyers,
        on_offers=on_offers,
        width=content_width,
    )
    top = 116 * scale
    panel_width = min(content_width, 1120 * scale)
    panel_height = min(height - top - 24 * scale, 620 * scale)
    panel_left = (width - panel_width) / 2
    stat_row = ft.Row(
        spacing=14 * scale,
        controls=[
            _desktop_stat(
                scale,
                "Registered Buyers",
                28,
                on_view_all=on_view_all_buyers,
            ),
            _desktop_stat(scale, "Pending Verification", pending_count),
            _desktop_stat(
                scale,
                "Active Verified Offers",
                active_offer_count,
                on_view_all=on_view_all_offers,
            ),
            _desktop_stat(scale, "Inactive Buyers", 1),
        ],
    )
    activity_controls = [_activity_card(scale, item) for item in activities[:2]]
    if not activity_controls:
        activity_controls = [
            _activity_card(
                scale,
                AdminActivity("No recent activity", "New admin activity will appear here.", ""),
            )
        ]
    body = ft.Container(
        left=panel_left,
        top=top,
        width=panel_width,
        height=panel_height,
        bgcolor="#4D0A0C07",
        border=ft.Border.all(scale, ft.Colors.with_opacity(0.15, "#FFFFFF")),
        border_radius=40 * scale,
        blur=ft.Blur(13 * scale, 13 * scale),
        shadow=common.shadow(scale, blur=10, offset_y=7),
        padding=24 * scale,
        content=ft.Column(
            scroll=ft.ScrollMode.AUTO,
            horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
            spacing=22 * scale,
            controls=[
                ft.Row(
                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    controls=[
                        _admin_heading(scale),
                        ft.Container(
                            width=46 * scale,
                            height=42 * scale,
                            bgcolor="#D9D9D9",
                            border_radius=22 * scale,
                            alignment=ft.Alignment.CENTER,
                            on_click=on_settings,
                            content=ft.Icon(ft.Icons.SETTINGS, color="#173D12", size=25 * scale),
                        ),
                    ],
                ),
                stat_row,
                ft.Column(
                    spacing=12 * scale,
                    controls=[
                        ft.Text(
                            "Quick Actions",
                            size=20 * scale,
                            color="#FFFFFF",
                            font_family="Inter",
                            weight=ft.FontWeight.W_600,
                            style=common.text_shadow(scale),
                        ),
                        ft.Row(
                            spacing=12 * scale,
                            controls=[
                                ft.Container(
                                    expand=True,
                                    content=_action_button(
                                        scale,
                                        "Review Pending Offers",
                                        ft.Icons.SEARCH,
                                        on_review_offers,
                                    ),
                                ),
                            ],
                        ),
                    ],
                ),
                ft.Container(
                    bgcolor="#D9D9D9",
                    border_radius=22 * scale,
                    padding=14 * scale,
                    content=ft.Column(
                        spacing=10 * scale,
                        controls=[
                            ft.Text(
                                "Recent Activity",
                                size=18 * scale,
                                color="#043108",
                                font_family="Inter",
                                weight=ft.FontWeight.W_600,
                                style=common.text_shadow(scale),
                            ),
                            *activity_controls,
                        ],
                    ),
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
                left=side,
                top=17 * scale,
                width=content_width,
                content=header,
            ),
            body,
        ],
    )

from __future__ import annotations

from collections.abc import Callable, Sequence

import flet as ft

from views.admin_portal import common
from data.admin_portal.data import AdminActivity, AdminBuyer
from views.admin_portal.dashboard_summary import DashboardSummary, compute_dashboard_summary, format_price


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
            common.add_click_feedback(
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
                ),
            )
        )
    return ft.Container(
        expand=True if compact else None,
        height=76 * scale if compact else None,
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
    return common.add_click_feedback(
        ft.Container(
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
        ),
        hover_color="#367026" if primary else "#E1E9D4",
        accent_color="#B7F05B",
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


def _summary_table_mobile(
    scale: float,
    summary: DashboardSummary,
) -> ft.Container:
    rows = [
        ("Registered Buyers", str(summary.total_buyers)),
        ("Active Buyers", str(summary.active_buyers)),
        ("Inactive Buyers", str(summary.inactive_buyers)),
        ("Buyers With Offers", str(summary.buyers_with_offers)),
        ("Buyers Without Offers", str(summary.buyers_without_offers)),
        ("Min Buying Price", format_price(summary.min_buying_price)),
        ("Max Buying Price", format_price(summary.max_buying_price)),
    ]
    business_type_rows = [
        (f"Business Type: {bt}", str(count))
        for bt, count in sorted(summary.count_per_business_type.items())
    ]
    all_rows = rows + business_type_rows
    return ft.Container(
        bgcolor="#D9D9D9",
        border_radius=23 * scale,
        shadow=common.shadow(scale, blur=7, offset_y=5),
        padding=ft.Padding.symmetric(horizontal=12 * scale, vertical=12 * scale),
        content=ft.Column(
            spacing=4 * scale,
            controls=[
                ft.Text(
                    "Summary",
                    size=15 * scale,
                    color="#043108",
                    font_family="Inter",
                    weight=ft.FontWeight.W_500,
                    style=common.text_shadow(scale),
                ),
                ft.Container(
                    expand=True,
                    content=ft.Column(
                        spacing=3 * scale,
                        scroll=ft.ScrollMode.AUTO,
                        controls=[
                            ft.Row(
                                spacing=8 * scale,
                                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                                controls=[
                                    ft.Text(
                                        label,
                                        size=11 * scale,
                                        color="#043108",
                                        font_family="Inter",
                                        weight=ft.FontWeight.W_600,
                                        overflow=ft.TextOverflow.ELLIPSIS,
                                        expand=True,
                                    ),
                                    ft.Text(
                                        value,
                                        size=11 * scale,
                                        color="#043108",
                                        font_family="Inter",
                                        weight=ft.FontWeight.W_700,
                                    ),
                                ],
                            )
                            for label, value in all_rows
                        ],
                    ),
                ),
            ],
        ),
    )


def _summary_table_desktop(
    scale: float,
    summary: DashboardSummary,
) -> ft.Container:
    rows: list[ft.DataRow] = []
    rows.append(
        ft.DataRow(
            cells=[
                ft.DataCell(ft.Text("Registered Buyers", size=12 * scale, color="#043108", font_family="Inter", weight=ft.FontWeight.W_600)),
                ft.DataCell(ft.Text(str(summary.total_buyers), size=12 * scale, color="#043108", font_family="Inter")),
            ],
        )
    )
    rows.append(
        ft.DataRow(
            cells=[
                ft.DataCell(ft.Text("Active Buyers", size=12 * scale, color="#043108", font_family="Inter", weight=ft.FontWeight.W_600)),
                ft.DataCell(ft.Text(str(summary.active_buyers), size=12 * scale, color="#043108", font_family="Inter")),
            ],
        )
    )
    rows.append(
        ft.DataRow(
            cells=[
                ft.DataCell(ft.Text("Inactive Buyers", size=12 * scale, color="#043108", font_family="Inter", weight=ft.FontWeight.W_600)),
                ft.DataCell(ft.Text(str(summary.inactive_buyers), size=12 * scale, color="#043108", font_family="Inter")),
            ],
        )
    )
    rows.append(
        ft.DataRow(
            cells=[
                ft.DataCell(ft.Text("Buyers With Offers", size=12 * scale, color="#043108", font_family="Inter", weight=ft.FontWeight.W_600)),
                ft.DataCell(ft.Text(str(summary.buyers_with_offers), size=12 * scale, color="#043108", font_family="Inter")),
            ],
        )
    )
    rows.append(
        ft.DataRow(
            cells=[
                ft.DataCell(ft.Text("Buyers Without Offers", size=12 * scale, color="#043108", font_family="Inter", weight=ft.FontWeight.W_600)),
                ft.DataCell(ft.Text(str(summary.buyers_without_offers), size=12 * scale, color="#043108", font_family="Inter")),
            ],
        )
    )
    rows.append(
        ft.DataRow(
            cells=[
                ft.DataCell(ft.Text("Min Buying Price", size=12 * scale, color="#043108", font_family="Inter", weight=ft.FontWeight.W_600)),
                ft.DataCell(ft.Text(format_price(summary.min_buying_price), size=12 * scale, color="#043108", font_family="Inter")),
            ],
        )
    )
    rows.append(
        ft.DataRow(
            cells=[
                ft.DataCell(ft.Text("Max Buying Price", size=12 * scale, color="#043108", font_family="Inter", weight=ft.FontWeight.W_600)),
                ft.DataCell(ft.Text(format_price(summary.max_buying_price), size=12 * scale, color="#043108", font_family="Inter")),
            ],
        )
    )
    for bt, count in sorted(summary.count_per_business_type.items()):
        rows.append(
            ft.DataRow(
                cells=[
                    ft.DataCell(ft.Text(f"Business Type: {bt}", size=12 * scale, color="#043108", font_family="Inter", weight=ft.FontWeight.W_600)),
                    ft.DataCell(ft.Text(str(count), size=12 * scale, color="#043108", font_family="Inter")),
                ],
            )
        )

    return ft.Container(
        expand=True,
        bgcolor="#D9D9D9",
        border_radius=22 * scale,
        padding=14 * scale,
        content=ft.Column(
            spacing=10 * scale,
            controls=[
                ft.Text(
                    "Buyer Summary",
                    size=18 * scale,
                    color="#043108",
                    font_family="Inter",
                    weight=ft.FontWeight.W_600,
                    style=common.text_shadow(scale),
                ),
                ft.Container(
                    expand=True,
                    content=ft.DataTable(
                        columns=[
                            ft.DataColumn(
                                ft.Text(
                                    "Metric",
                                    size=12 * scale,
                                    color="#043108",
                                    weight=ft.FontWeight.W_600,
                                )
                            ),
                            ft.DataColumn(
                                ft.Text(
                                    "Value",
                                    size=12 * scale,
                                    color="#043108",
                                    weight=ft.FontWeight.W_600,
                                )
                            ),
                        ],
                        rows=rows,
                        column_spacing=20 * scale,
                        expand=True,
                    ),
                ),
            ],
        ),
    )


def mobile_screen(
    scale: float,
    *,
    buyers: Sequence[AdminBuyer] = (),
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
    on_manage_users: Callable[[ft.ControlEvent], None] | None = None,
    show_manage_users: bool = False,
) -> ft.Stack:
    summary = compute_dashboard_summary(buyers)
    verified_buyers = sum(
        b.buyer_verification_status.casefold() == "verified" for b in buyers
    )

    # Stat cards in a 2x2 grid
    stat_row_1 = ft.Row(
        spacing=10 * scale,
        controls=[
            _stat_card(
                scale,
                "Verified Buyers",
                verified_buyers,
                compact=True,
                on_view_all=on_view_all_buyers,
            ),
            _stat_card(scale, "Pending Verification", pending_count, compact=True),
        ],
    )
    stat_row_2 = ft.Row(
        spacing=10 * scale,
        controls=[
            _stat_card(
                scale,
                "Active Verified Offers",
                active_offer_count,
                compact=True,
                on_view_all=on_view_all_offers,
            ),
            _stat_card(scale, "Inactive Buyers", summary.inactive_buyers, compact=True),
        ],
    )

    summary_section = _summary_table_mobile(scale, summary)

    shown = list(activities[:2])
    if not shown:
        shown = [AdminActivity("No recent activity", "New admin activity will appear here.", "")]
    activity_controls = [_activity_card(scale, item) for item in shown]

    # Main scrollable content inside one glass panel
    main_content = ft.Column(
        scroll=ft.ScrollMode.AUTO,
        spacing=16 * scale,
        controls=[
            ft.Row(
                spacing=10 * scale,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                controls=[
                    ft.Container(
                        content=_admin_heading(scale, compact=True),
                        expand=True,
                        alignment=ft.Alignment.CENTER_LEFT,
                        padding=ft.Padding.symmetric(horizontal=4 * scale),
                    ),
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
            stat_row_1,
            stat_row_2,
            summary_section,
            ft.Container(
                content=ft.Column(
                    spacing=12 * scale,
                    controls=[
                        ft.Text(
                            "Quick Actions",
                            size=15 * scale,
                            color="#FFFFFF",
                            font_family="Inter",
                            weight=ft.FontWeight.W_500,
                            style=common.text_shadow(scale),
                        ),
                        ft.Column(
                            spacing=8 * scale,
                            controls=[
                                _action_button(
                                    scale,
                                    "Review Pending Offers",
                                    ft.Icons.SEARCH,
                                    on_review_offers,
                                    width=FRAME_WIDTH * scale - 60 * scale,
                                ),
                                *(
                                    [
                                        _action_button(
                                            scale,
                                            "Manage Users",
                                            ft.Icons.PEOPLE,
                                            on_manage_users,
                                            width=FRAME_WIDTH * scale - 60 * scale,
                                        )
                                    ]
                                    if show_manage_users
                                    else []
                                ),
                            ],
                        ),
                    ],
                ),
            ),
            ft.Container(
                bgcolor="#F1F1EC",
                border_radius=22 * scale,
                padding=14 * scale,
                content=ft.Column(
                    spacing=10 * scale,
                    horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
                    controls=[
                        ft.Text(
                            "Recent Activity",
                            size=15 * scale,
                            color="#043108",
                            font_family="Inter",
                            weight=ft.FontWeight.W_500,
                            style=common.text_shadow(scale),
                        ),
                        *activity_controls,
                    ],
                ),
            ),
        ],
    )

    glass_panel = ft.Container(
        bgcolor="#4D0A0C07",
        border=ft.Border.all(scale, ft.Colors.with_opacity(0.15, "#FFFFFF")),
        border_radius=40 * scale,
        blur=ft.Blur(13 * scale, 13 * scale),
        shadow=common.shadow(scale, blur=10, offset_y=7),
        padding=ft.Padding.symmetric(horizontal=15 * scale, vertical=12 * scale),
        content=main_content,
    )

    return ft.Stack(
        width=FRAME_WIDTH * scale,
        height=FRAME_HEIGHT * scale,
        clip_behavior=ft.ClipBehavior.HARD_EDGE,
        controls=[
            *common.mobile_brand(scale),
            ft.Container(
                left=0,
                top=200 * scale,
                width=FRAME_WIDTH * scale,
                height=FRAME_HEIGHT * scale - 200 * scale - 100 * scale,
                content=glass_panel,
            ),
            ft.Container(
                left=(FRAME_WIDTH - 297) / 2 * scale,
                top=FRAME_HEIGHT * scale - 90 * scale,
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
    buyers: Sequence[AdminBuyer] = (),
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
    on_manage_users: Callable[[ft.ControlEvent], None] | None = None,
    show_manage_users: bool = False,
) -> ft.Stack:
    summary = compute_dashboard_summary(buyers)
    compact_landscape = width >= common.MOBILE_BREAKPOINT and height < 600
    minimum_scale = 0.55 if compact_landscape else 0.78
    scale = common.clamp(
        min(width / 1366, height / 900),
        minimum_scale,
        1.15,
    )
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
    top = (72 if compact_landscape else 116) * scale
    panel_width = min(content_width, 1120 * scale)
    panel_height = min(
        height - top - (12 if compact_landscape else 24) * scale,
        620 * scale,
    )
    panel_left = (width - panel_width) / 2
    stat_row = ft.Row(
        spacing=14 * scale,
        controls=[
            _desktop_stat(
                scale,
                "Registered Buyers",
                summary.total_buyers,
                on_view_all=on_view_all_buyers,
            ),
            _desktop_stat(scale, "Pending Verification", pending_count),
            _desktop_stat(
                scale,
                "Active Verified Offers",
                active_offer_count,
                on_view_all=on_view_all_offers,
            ),
            _desktop_stat(scale, "Inactive Buyers", summary.inactive_buyers),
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
    summary_table = _summary_table_desktop(scale, summary)

    # Right column: Quick Actions + Recent Activity
    right_column = ft.Column(
        spacing=(10 if compact_landscape else 22) * scale,
        controls=[
            ft.Column(
                spacing=(6 if compact_landscape else 12) * scale,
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
                        spacing=10 * scale,
                        controls=[
                            _action_button(
                                scale,
                                "Review Pending Offers",
                                ft.Icons.SEARCH,
                                on_review_offers,
                                width=250 * scale,
                            ),
                            *(
                                [
                                    _action_button(
                                        scale,
                                        "Manage Users",
                                        ft.Icons.PEOPLE,
                                        on_manage_users,
                                        width=250 * scale,
                                    )
                                ]
                                if show_manage_users
                                else []
                            ),
                        ],
                    ),
                ],
            ),
            ft.Container(
                bgcolor="#D9D9D9",
                border_radius=22 * scale,
                padding=(7 if compact_landscape else 14) * scale,
                content=ft.Column(
                    spacing=(5 if compact_landscape else 10) * scale,
                    horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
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
        expand=True,
    )

    # Two-column content: DataTable on left, Quick Actions + Recent Activity on right
    content_row = ft.Row(
        spacing=22 * scale,
        controls=[
            summary_table,
            right_column,
        ],
        expand=True,
        vertical_alignment=ft.CrossAxisAlignment.START,
    )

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
        padding=(12 if compact_landscape else 24) * scale,
        content=ft.Column(
            scroll=ft.ScrollMode.AUTO,
            horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
            spacing=(10 if compact_landscape else 22) * scale,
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
                content_row,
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

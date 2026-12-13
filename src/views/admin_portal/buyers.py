from __future__ import annotations

from collections.abc import Callable, Sequence

import flet as ft

from views.admin_portal import common
from data.admin_portal.data import AdminBuyer, search_buyers

FRAME_WIDTH = common.FRAME_WIDTH
FRAME_HEIGHT = common.FRAME_HEIGHT


def _heading(scale: float, *, compact: bool = False) -> ft.Row:
    return ft.Row(
        spacing=12 * scale,
        vertical_alignment=ft.CrossAxisAlignment.CENTER,
        controls=[
            ft.Icon(
                ft.Icons.GROUPS_OUTLINED,
                size=(36 if compact else 42) * scale,
                color="#FFFFFF",
            ),
            ft.Column(
                expand=True,
                spacing=1 * scale,
                controls=[
                    ft.Text(
                        "Buyer Management",
                        size=(22 if compact else 28) * scale,
                        color="#FFFFFF",
                        font_family="Inter",
                        weight=ft.FontWeight.W_800,
                        no_wrap=True,
                        style=common.text_shadow(scale),
                    ),
                    ft.Text(
                        "View and manage registered buyers.",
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


def _search_field(
    scale: float,
    *,
    width: float,
    value: str,
    on_change: Callable[[ft.ControlEvent], None] | None,
) -> ft.Container:
    return ft.Container(
        width=width,
        height=50 * scale,
        bgcolor="#F7F7EF",
        border=ft.Border.all(1.2 * scale, "#347500"),
        border_radius=30 * scale,
        shadow=common.shadow(scale, blur=4, offset_y=3),
        content=ft.Row(
            spacing=13 * scale,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            controls=[
                ft.Container(width=5 * scale),
                ft.Icon(ft.Icons.SEARCH, size=28 * scale, color="#347500"),
                ft.TextField(
                    value=value,
                    expand=True,
                    height=60 * scale,
                    hint_text="Search buyer by business name...",
                    hint_style=ft.TextStyle(
                        size=14 * scale,
                        color="#888888",
                        font_family="Inter",
                    ),
                    text_style=ft.TextStyle(
                        size=14 * scale,
                        color="#173D12",
                        font_family="Inter",
                    ),
                    text_vertical_align=ft.VerticalAlignment.CENTER,
                    offset=ft.Offset(0, 0.12),
                    border=ft.InputBorder.NONE,
                    content_padding=0,
                    filled=False,
                    dense=True,
                    on_change=on_change,
                ),
                ft.Container(width=10 * scale),
            ],
        ),
    )


def _status_style(buyer: AdminBuyer) -> tuple[str, str, ft.Icons, str]:
    status = buyer.offer_status.strip().lower()
    if status == "verified":
        return "#347500", "#173D12", ft.Icons.VERIFIED_USER, "Verified"
    if status == "pending":
        return "#FF8A00", "#FF8A00", ft.Icons.HOURGLASS_TOP, "Pending"
    if status == "no offer":
        return "#555555", "#434543", ft.Icons.BLOCK, "No Offer"
    return "#555555", "#434543", ft.Icons.BLOCK, "Inactive"


def _buyer_card(
    scale: float,
    buyer: AdminBuyer,
    on_details: Callable[[AdminBuyer], Callable[[ft.ControlEvent], None]] | None,
    *,
    compact: bool = False,
) -> ft.Container:
    icon_color, offer_color, offer_icon, offer_label = _status_style(buyer)
    active_bg = "#A2E66C" if buyer.active else "#C7C7C7"
    active_fg = "#173D12" if buyer.active else "#434543"
    verification_status = buyer.buyer_verification_status
    subtitle = buyer.business_type
    if verification_status.casefold() != "verified":
        subtitle += f" • {verification_status}"
    return ft.Container(
        height=(104 if compact else 96) * scale,
        bgcolor="#D9D9D9",
        border_radius=22 * scale,
        shadow=common.shadow(scale, blur=5, offset_y=4),
        padding=ft.Padding.symmetric(horizontal=10 * scale, vertical=7 * scale),
        content=ft.Column(
            spacing=5 * scale,
            controls=[
                ft.Row(
                    spacing=9 * scale,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    controls=[
                        ft.Container(
                            width=48 * scale,
                            height=40 * scale,
                            alignment=ft.Alignment.CENTER,
                            content=ft.Icon(
                                ft.Icons.STORE,
                                size=34 * scale,
                                color="#347500",
                            ),
                        ),
                        ft.Column(
                            expand=True,
                            spacing=1 * scale,
                            controls=[
                                ft.Text(
                                    buyer.business_name,
                                    size=14 * scale,
                                    color="#043108",
                                    font_family="Inter",
                                    weight=ft.FontWeight.W_800,
                                    no_wrap=True,
                                    overflow=ft.TextOverflow.ELLIPSIS,
                                    style=common.text_shadow(scale),
                                ),
                                ft.Text(
                                    subtitle,
                                    size=11 * scale if verification_status.casefold() != "verified" else 13 * scale,
                                    color="#A35A00" if verification_status.casefold() in {"pending", "pending verification"} else "#B00000" if verification_status.casefold() == "rejected" else "#888888",
                                    font_family="Inter",
                                    max_lines=2 if compact else 1,
                                    no_wrap=not compact,
                                    overflow=ft.TextOverflow.ELLIPSIS,
                                ),
                            ],
                        ),
                        ft.Container(
                            bgcolor=active_bg,
                            border_radius=18 * scale,
                            padding=ft.Padding.symmetric(
                                horizontal=9 * scale,
                                vertical=4 * scale,
                            ),
                            shadow=common.shadow(scale, blur=3, offset_y=2),
                            content=ft.Row(
                                tight=True,
                                spacing=5 * scale,
                                controls=[
                                    ft.Icon(
                                        ft.Icons.CIRCLE,
                                        size=9 * scale,
                                        color=active_fg,
                                    ),
                                    ft.Text(
                                        "Active" if buyer.active else "Inactive",
                                        size=12 * scale,
                                        color=active_fg,
                                        font_family="Inter",
                                        weight=ft.FontWeight.W_800,
                                        no_wrap=True,
                                    ),
                                ],
                            ),
                        ),
                    ],
                ),
                ft.Container(height=1 * scale, bgcolor="#B7AAA7"),
                ft.Row(
                    spacing=6 * scale,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    controls=[
                        ft.Icon(offer_icon, size=20 * scale, color=icon_color),
                        ft.Text(
                            f"Offer: {offer_label}",
                            expand=True,
                            size=12 * scale,
                            color=offer_color,
                            font_family="Inter",
                            weight=ft.FontWeight.W_500,
                            no_wrap=True,
                            style=common.text_shadow(scale),
                        ),
                        common.add_click_feedback(
                            ft.Container(
                                on_click=on_details(buyer) if on_details else None,
                                content=ft.Row(
                                    spacing=3 * scale,
                                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                                    controls=[
                                        ft.Text(
                                            "View Details",
                                            size=12 * scale,
                                            color="#043108",
                                            font_family="Inter",
                                            weight=ft.FontWeight.W_700,
                                            no_wrap=True,
                                            style=common.text_shadow(scale),
                                        ),
                                        ft.Icon(
                                            ft.Icons.CHEVRON_RIGHT,
                                            size=20 * scale,
                                            color="#043108",
                                        ),
                                    ],
                                ),
                            ),
                            hover_color="#C9DDB8",
                            accent_color="#347500",
                        ),
                    ],
                ),
            ],
        ),
    )


def _buyer_cards(
    scale: float,
    buyers: Sequence[AdminBuyer],
    query: str,
    on_details: Callable[[AdminBuyer], Callable[[ft.ControlEvent], None]] | None,
    *,
    compact: bool,
) -> list[ft.Control]:
    shown = search_buyers(buyers, query)
    if shown:
        return [
            _buyer_card(scale, buyer, on_details, compact=compact)
            for buyer in shown
        ]
    return [
        ft.Container(
            alignment=ft.Alignment.CENTER,
            padding=ft.Padding.symmetric(vertical=18 * scale),
            content=ft.Text(
                "No buyers match your search.",
                size=13 * scale if compact else 15 * scale,
                color="#FFFFFF",
                font_family="Inter",
                style=common.text_shadow(scale),
            ),
        )
    ]


def _view_all_button(
    scale: float,
    on_view_all: Callable[[ft.ControlEvent], None] | None,
    *,
    compact: bool,
) -> ft.Container:
    return ft.Container(
        visible=on_view_all is not None,
        on_click=on_view_all,
        border_radius=14 * scale,
        padding=ft.Padding.symmetric(horizontal=6 * scale, vertical=4 * scale),
        content=ft.Row(
            tight=True,
            spacing=2 * scale,
            controls=[
                ft.Text(
                    "View All",
                    size=(10 if compact else 12) * scale,
                    color="#FFFFFF",
                    font_family="Inter",
                    weight=ft.FontWeight.W_700,
                    no_wrap=True,
                    style=common.text_shadow(scale),
                ),
                ft.Icon(
                    ft.Icons.CHEVRON_RIGHT,
                    size=(15 if compact else 18) * scale,
                    color="#FFFFFF",
                ),
            ],
        ),
    )


def mobile_screen(
    scale: float,
    buyers: Sequence[AdminBuyer],
    *,
    total_count: int,
    query: str = "",
    on_search: Callable[[ft.ControlEvent], None] | None = None,
    on_details: Callable[[AdminBuyer], Callable[[ft.ControlEvent], None]] | None = None,
    on_view_all: Callable[[ft.ControlEvent], None] | None = None,
    on_dashboard: Callable[[ft.ControlEvent], None] | None = None,
    on_buyers: Callable[[ft.ControlEvent], None] | None = None,
    on_offers: Callable[[ft.ControlEvent], None] | None = None,
) -> ft.Stack:
    buyer_results = ft.Column(
        expand=True,
        spacing=10 * scale,
        scroll=ft.ScrollMode.AUTO,
        controls=_buyer_cards(scale, buyers, query, on_details, compact=True),
    )

    def update_buyer_results(event: ft.ControlEvent) -> None:
        if on_search is not None:
            on_search(event)
        buyer_results.controls = _buyer_cards(
            scale,
            buyers,
            event.control.value or "",
            on_details,
            compact=True,
        )
        buyer_results.update()

    return ft.Stack(
        width=FRAME_WIDTH * scale,
        height=FRAME_HEIGHT * scale,
        clip_behavior=ft.ClipBehavior.HARD_EDGE,
        controls=[
            *common.mobile_brand(scale),
            ft.Container(
                left=15 * scale,
                top=160 * scale,
                width=363 * scale,
                height=182 * scale,
                bgcolor="#4D0A0C07",
                border=ft.Border.all(scale, ft.Colors.with_opacity(0.15, "#FFFFFF")),
                border_radius=40 * scale,
                blur=ft.Blur(13 * scale, 13 * scale),
                shadow=common.shadow(scale, blur=10, offset_y=7),
                content=ft.Stack(
                    width=363 * scale,
                    height=126 * scale,
                    controls=[
                        ft.Container(
                            left=22 * scale,
                            top=14 * scale,
                            width=320 * scale,
                            height=50 * scale,
                            content=_heading(scale, compact=True),
                        ),
                        ft.Container(
                            left=20 * scale,
                            top=74 * scale,
                            content=_search_field(
                                scale,
                                width=323 * scale,
                                value=query,
                                on_change=update_buyer_results,
                            ),
                        ),
                    ],
                ),
            ),
            ft.Container(
                left=15 * scale,
                top=353 * scale,
                width=363 * scale,
                height=379 * scale,
                bgcolor="#4D0A0C07",
                border=ft.Border.all(scale, ft.Colors.with_opacity(0.15, "#FFFFFF")),
                border_radius=40 * scale,
                blur=ft.Blur(13 * scale, 13 * scale),
                shadow=common.shadow(scale, blur=10, offset_y=7),
                content=ft.Column(
                    expand=True,
                    spacing=8 * scale,
                    controls=[
                        ft.Container(
                            padding=ft.Padding.only(
                                left=22 * scale,
                                right=20 * scale,
                                top=12 * scale,
                            ),
                            content=ft.Row(
                                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                                controls=[
                                    ft.Text(
                                        "Registered Buyers",
                                        size=18 * scale,
                                        color="#FFFFFF",
                                        font_family="Inter",
                                        weight=ft.FontWeight.W_800,
                                        style=common.text_shadow(scale),
                                    ),
                                    _view_all_button(
                                        scale,
                                        on_view_all,
                                        compact=True,
                                    ),
                                    ft.Container(
                                        width=62 * scale,
                                        height=18 * scale,
                                        bgcolor="#D9D9D9",
                                        border_radius=20 * scale,
                                        alignment=ft.Alignment.CENTER,
                                        shadow=common.shadow(scale, blur=3, offset_y=3),
                                        content=ft.Text(
                                            f"Total: {total_count}",
                                            size=10 * scale,
                                            color="#043108",
                                            font_family="Inter",
                                            weight=ft.FontWeight.W_800,
                                            no_wrap=True,
                                            style=common.text_shadow(scale),
                                        ),
                                    ),
                                ],
                            ),
                        ),
                        ft.Container(
                            expand=True,
                            padding=ft.Padding.symmetric(horizontal=21 * scale),
                            content=buyer_results,
                        ),
                    ],
                ),
            ),
            ft.Container(
                left=(FRAME_WIDTH - 297) / 2 * scale,
                top=768 * scale,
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
    buyers: Sequence[AdminBuyer],
    *,
    total_count: int,
    query: str = "",
    on_search: Callable[[ft.ControlEvent], None] | None = None,
    on_details: Callable[[AdminBuyer], Callable[[ft.ControlEvent], None]] | None = None,
    on_view_all: Callable[[ft.ControlEvent], None] | None = None,
    on_dashboard: Callable[[ft.ControlEvent], None] | None = None,
    on_buyers: Callable[[ft.ControlEvent], None] | None = None,
    on_offers: Callable[[ft.ControlEvent], None] | None = None,
) -> ft.Stack:
    scale = common.clamp(min(width / 1366, height / 900), 0.78, 1.15)
    side = common.clamp(width * 0.05, 30, 84)
    content_width = width - 2 * side
    header = common.desktop_header(
        scale,
        active="Buyers",
        on_dashboard=on_dashboard,
        on_buyers=on_buyers,
        on_offers=on_offers,
        width=content_width,
    )
    panel_width = min(content_width, 1120 * scale)
    shown = search_buyers(buyers, query)
    buyer_results = ft.Column(
        spacing=12 * scale,
        controls=_buyer_cards(scale, buyers, query, on_details, compact=False),
    )

    def update_buyer_results(event: ft.ControlEvent) -> None:
        if on_search is not None:
            on_search(event)
        buyer_results.controls = _buyer_cards(
            scale,
            buyers,
            event.control.value or "",
            on_details,
            compact=False,
        )
        buyer_results.update()

    natural_panel_height = max(260, 180 + len(shown) * 108) * scale
    panel_height = min(height - 135 * scale, natural_panel_height)
    panel_left = (width - panel_width) / 2
    search_width = max(220 * scale, panel_width - 44 * scale)
    panel_content: list[ft.Control] = [
        ft.Row(
                spacing=14 * scale,
            controls=[
                ft.Container(
                    expand=True,
                    content=_search_field(
                        scale,
                        width=search_width,
                        value=query,
                        on_change=update_buyer_results,
                    ),
                ),
            ],
        ),
        ft.Row(
            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
            controls=[
                ft.Text(
                    "Registered Buyers",
                    size=21 * scale,
                    color="#FFFFFF",
                    font_family="Inter",
                    weight=ft.FontWeight.W_800,
                    style=common.text_shadow(scale),
                ),
                _view_all_button(
                    scale,
                    on_view_all,
                    compact=False,
                ),
                ft.Container(
                    bgcolor="#D9D9D9",
                    border_radius=18 * scale,
                    padding=ft.Padding.symmetric(horizontal=12 * scale, vertical=5 * scale),
                    content=ft.Text(
                        f"Total: {total_count}",
                        size=13 * scale,
                        color="#043108",
                        font_family="Inter",
                        weight=ft.FontWeight.W_800,
                    ),
                ),
            ],
        ),
    ]
    panel_content.append(buyer_results)
    panel = ft.Container(
        left=panel_left,
        top=122 * scale,
        width=panel_width,
        height=panel_height,
        bgcolor="#4D0A0C07",
        border=ft.Border.all(scale, ft.Colors.with_opacity(0.15, "#FFFFFF")),
        border_radius=40 * scale,
        blur=ft.Blur(13 * scale, 13 * scale),
        shadow=common.shadow(scale, blur=10, offset_y=7),
        padding=22 * scale,
        content=ft.Column(
            expand=True,
            scroll=ft.ScrollMode.AUTO,
            horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
            spacing=12 * scale,
            controls=[
                _heading(scale),
                *panel_content,
            ],
        ),
    )
    return ft.Stack(
        width=width,
        height=height,
        clip_behavior=ft.ClipBehavior.NONE,
        controls=[
            ft.Container(left=side, top=17 * scale, width=content_width, content=header),
            panel,
        ],
    )

from __future__ import annotations

from collections.abc import Callable, Sequence

import flet as ft

from views.admin_portal import common
from data.admin_portal.data import PendingOffer


FRAME_WIDTH = common.FRAME_WIDTH
FRAME_HEIGHT = common.FRAME_HEIGHT


def _back_button(
    scale: float,
    on_back: Callable[[ft.ControlEvent], None] | None,
    *,
    left: float,
    top: float,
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


def _pending_badge(scale: float) -> ft.Container:
    return ft.Container(
        bgcolor="#F4D58C",
        border_radius=20 * scale,
        padding=ft.Padding.symmetric(horizontal=10 * scale, vertical=5 * scale),
        content=ft.Row(
            tight=True,
            spacing=5 * scale,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            controls=[
                ft.Icon(ft.Icons.ACCESS_TIME, size=14 * scale, color="#805400"),
                ft.Text(
                    "Pending",
                    size=11 * scale,
                    color="#553900",
                    font_family="Inter",
                    weight=ft.FontWeight.W_700,
                    no_wrap=True,
                ),
            ],
        ),
    )


def _submission_card(
    scale: float,
    offer: PendingOffer,
    on_select: Callable[[PendingOffer], Callable[[ft.ControlEvent], None]] | None,
    *,
    compact: bool,
) -> ft.Container:
    return ft.Container(
        bgcolor="#F1F1EC",
        border_radius=20 * scale,
        padding=12 * scale,
        on_click=on_select(offer) if on_select else None,
        content=ft.Row(
            spacing=10 * scale,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            controls=[
                ft.Container(
                    width=(48 if compact else 54) * scale,
                    height=(48 if compact else 54) * scale,
                    bgcolor="#E1EDD6",
                    border_radius=30 * scale,
                    alignment=ft.Alignment.CENTER,
                    content=ft.Icon(
                        ft.Icons.STORE,
                        size=27 * scale,
                        color="#265304",
                    ),
                ),
                ft.Column(
                    expand=True,
                    spacing=3 * scale,
                    controls=[
                        ft.Text(
                            offer.buyer_name,
                            size=(15 if compact else 17) * scale,
                            color="#152314",
                            font_family="Inter",
                            weight=ft.FontWeight.W_700,
                            max_lines=1,
                            overflow=ft.TextOverflow.ELLIPSIS,
                        ),
                        ft.Text(
                            f"{offer.business_type}  •  Submitted {offer.submitted_at}",
                            size=(11 if compact else 13) * scale,
                            color="#434543",
                            font_family="Inter",
                            max_lines=1,
                            overflow=ft.TextOverflow.ELLIPSIS,
                        ),
                    ],
                ),
                _pending_badge(scale),
                ft.Icon(ft.Icons.CHEVRON_RIGHT, size=22 * scale, color="#434543"),
            ],
        ),
    )


def _title(scale: float, *, compact: bool) -> ft.Column:
    return ft.Column(
        spacing=3 * scale,
        controls=[
            ft.Text(
                "Pending Offer Submissions",
                size=(22 if compact else 29) * scale,
                color="#FFFFFF",
                font_family="Inter",
                weight=ft.FontWeight.W_900,
                no_wrap=True,
                style=common.text_shadow(scale),
            ),
            ft.Text(
                "Review all buyer purchasing offers awaiting verification.",
                size=(12 if compact else 15) * scale,
                color="#FFFFFF",
                font_family="Inter",
                weight=ft.FontWeight.W_600,
                no_wrap=True,
                style=common.text_shadow(scale),
            ),
        ],
    )


def mobile_screen(
    scale: float,
    pending_offers: Sequence[PendingOffer],
    *,
    on_back: Callable[[ft.ControlEvent], None] | None = None,
    on_select: Callable[[PendingOffer], Callable[[ft.ControlEvent], None]] | None = None,
    on_dashboard: Callable[[ft.ControlEvent], None] | None = None,
    on_buyers: Callable[[ft.ControlEvent], None] | None = None,
    on_offers: Callable[[ft.ControlEvent], None] | None = None,
) -> ft.Stack:
    items: list[ft.Control] = [
        _submission_card(scale, offer, on_select, compact=True)
        for offer in pending_offers
    ]
    if not items:
        items = [
            ft.Container(
                padding=16 * scale,
                bgcolor="#F1F1EC",
                border_radius=20 * scale,
                content=ft.Text(
                    "There are no pending offer submissions.",
                    size=13 * scale,
                    color="#434543",
                    font_family="Inter",
                ),
            )
        ]

    return ft.Stack(
        width=FRAME_WIDTH * scale,
        height=FRAME_HEIGHT * scale,
        clip_behavior=ft.ClipBehavior.HARD_EDGE,
        controls=[
            *common.mobile_brand(scale),
            _back_button(scale, on_back, left=14, top=62),
            ft.Container(
                left=15 * scale,
                top=160 * scale,
                width=363 * scale,
                height=min(
                    FRAME_HEIGHT * scale - 160 * scale - 84 * scale,
                    (28 + 54 + 34 + 24 + max(1, len(items)) * 78 + max(0, len(items) - 1) * 9) * scale,
                ),
                bgcolor="#4D0A0C07",
                border=ft.Border.all(scale, ft.Colors.with_opacity(0.15, "#FFFFFF")),
                border_radius=36 * scale,
                blur=ft.Blur(13 * scale, 13 * scale),
                shadow=common.shadow(scale, blur=10, offset_y=7),
                padding=14 * scale,
                content=ft.Column(
                    expand=True,
                    spacing=12 * scale,
                    horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
                    controls=[
                        _title(scale, compact=True),
                        ft.Container(
                            bgcolor="#E7F0DD",
                            border_radius=18 * scale,
                            padding=ft.Padding.symmetric(horizontal=12 * scale, vertical=8 * scale),
                            content=ft.Row(
                                spacing=8 * scale,
                                controls=[
                                    ft.Icon(ft.Icons.DOWNLOAD, size=20 * scale, color="#265304"),
                                    ft.Text(
                                        f"{len(pending_offers)} pending submissions",
                                        size=12 * scale,
                                        color="#152314",
                                        font_family="Inter",
                                        weight=ft.FontWeight.W_700,
                                    ),
                                ],
                            ),
                        ),
                        ft.Column(
                            expand=True,
                            spacing=9 * scale,
                            scroll=ft.ScrollMode.AUTO,
                            controls=items,
                        ),
                    ],
                ),
            ),
            ft.Container(
                left=(FRAME_WIDTH - 297) / 2 * scale,
                top=782 * scale,
                content=common.mobile_navigation(
                    scale,
                    active="Offers",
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
    pending_offers: Sequence[PendingOffer],
    *,
    on_back: Callable[[ft.ControlEvent], None] | None = None,
    on_select: Callable[[PendingOffer], Callable[[ft.ControlEvent], None]] | None = None,
    on_dashboard: Callable[[ft.ControlEvent], None] | None = None,
    on_buyers: Callable[[ft.ControlEvent], None] | None = None,
    on_offers: Callable[[ft.ControlEvent], None] | None = None,
) -> ft.Stack:
    scale = common.clamp(min(width / 1366, height / 900), 0.78, 1.15)
    side = common.clamp(width * 0.05, 30, 84)
    content_width = width - 2 * side
    header = common.desktop_header(
        scale,
        active="Offers",
        on_dashboard=on_dashboard,
        on_buyers=on_buyers,
        on_offers=on_offers,
        width=content_width,
    )
    panel_width = min(content_width, 980 * scale)
    item_count = max(1, len(pending_offers))
    natural_height = (54 + 75 + 42 + 28 + item_count * 78 + (item_count - 1) * 14 + 44) * scale
    panel_height = min(height - 112 * scale - 40 * scale, natural_height)
    panel = ft.Container(
        left=(width - panel_width) / 2,
        top=112 * scale,
        width=panel_width,
        height=panel_height,
        bgcolor="#4D0A0C07",
        border=ft.Border.all(scale, ft.Colors.with_opacity(0.15, "#FFFFFF")),
        border_radius=36 * scale,
        blur=ft.Blur(13 * scale, 13 * scale),
        shadow=common.shadow(scale, blur=10, offset_y=7),
        padding=22 * scale,
        content=ft.Column(
            expand=True,
            spacing=14 * scale,
            horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
            controls=[
                _title(scale, compact=False),
                ft.Container(
                    bgcolor="#E7F0DD",
                    border_radius=18 * scale,
                    padding=ft.Padding.symmetric(horizontal=14 * scale, vertical=9 * scale),
                    content=ft.Row(
                        spacing=9 * scale,
                        controls=[
                            ft.Icon(ft.Icons.DOWNLOAD, size=22 * scale, color="#265304"),
                            ft.Text(
                                f"{len(pending_offers)} pending submissions",
                                size=14 * scale,
                                color="#152314",
                                font_family="Inter",
                                weight=ft.FontWeight.W_700,
                            ),
                        ],
                    ),
                ),
                ft.Column(
                    expand=True,
                    spacing=12 * scale,
                    scroll=ft.ScrollMode.AUTO,
                    controls=[
                        _submission_card(scale, offer, on_select, compact=False)
                        for offer in pending_offers
                    ] or [
                        ft.Container(
                            bgcolor="#F1F1EC",
                            border_radius=20 * scale,
                            padding=16 * scale,
                            content=ft.Text(
                                "There are no pending offer submissions.",
                                size=14 * scale,
                                color="#434543",
                                font_family="Inter",
                            ),
                        )
                    ],
                ),
            ],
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

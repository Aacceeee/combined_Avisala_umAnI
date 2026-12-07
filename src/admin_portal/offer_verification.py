from __future__ import annotations

from collections.abc import Callable, Sequence
from math import ceil

import flet as ft

from admin_portal import common
from admin_portal.data import PendingOffer


FRAME_WIDTH = common.FRAME_WIDTH
FRAME_HEIGHT = common.FRAME_HEIGHT


def _back_button(
    scale: float,
    on_back: Callable[[ft.ControlEvent], None] | None,
) -> ft.Container:
    return ft.Container(
        left=14 * scale,
        top=50 * scale,
        width=38 * scale,
        height=36 * scale,
        bgcolor="#FFFFFF",
        border_radius=22 * scale,
        alignment=ft.Alignment.CENTER,
        shadow=common.shadow(scale, blur=4, offset_y=3),
        on_click=on_back,
        content=ft.Icon(ft.Icons.ARROW_BACK, size=22 * scale, color="#53632B"),
    )


def _screen_heading(scale: float, *, compact: bool = False) -> ft.Column:
    return ft.Column(
        spacing=2 * scale,
        controls=[
            ft.Text(
                "Offer Verification",
                size=(23 if compact else 28) * scale,
                color="#FFFFFF",
                font_family="Inter",
                weight=ft.FontWeight.W_800,
                style=common.text_shadow(scale),
            ),
            ft.Text(
                "Review buyer purchasing offers before approval.",
                size=(12 if compact else 15) * scale,
                color="#FFFFFF",
                font_family="Inter",
                max_lines=2,
                style=common.text_shadow(scale),
            ),
        ],
    )


def _section_title(scale: float, icon: ft.Icons, label: str) -> ft.Row:
    return ft.Row(
        spacing=8 * scale,
        vertical_alignment=ft.CrossAxisAlignment.CENTER,
        controls=[
            ft.Icon(icon, size=18 * scale, color="#347500"),
            ft.Text(
                label,
                size=14 * scale,
                color="#152314",
                font_family="Inter",
                weight=ft.FontWeight.W_700,
                no_wrap=True,
            ),
        ],
    )


def _detail_row(scale: float, label: str, value: str) -> ft.Row:
    return ft.Row(
        spacing=6 * scale,
        vertical_alignment=ft.CrossAxisAlignment.START,
        controls=[
            ft.Text(
                f"{label}:",
                width=136 * scale,
                size=12 * scale,
                color="#252B24",
                font_family="Inter",
                weight=ft.FontWeight.W_500,
            ),
            ft.Text(
                value,
                expand=True,
                size=12 * scale,
                color="#152314",
                font_family="Inter",
                weight=ft.FontWeight.W_500,
            ),
        ],
    )


def _divider(scale: float) -> ft.Container:
    return ft.Container(height=1 * scale, bgcolor="#D0D4CC")


def _status_badge(scale: float, label: str = "Pending Review") -> ft.Container:
    return ft.Container(
        bgcolor="#F2D98A",
        border_radius=18 * scale,
        padding=ft.Padding.symmetric(horizontal=10 * scale, vertical=5 * scale),
        content=ft.Row(
            tight=True,
            spacing=5 * scale,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            controls=[
                ft.Icon(ft.Icons.SCHEDULE, size=14 * scale, color="#593D05"),
                ft.Text(
                    label,
                    size=11 * scale,
                    color="#593D05",
                    font_family="Inter",
                    weight=ft.FontWeight.W_600,
                    no_wrap=True,
                ),
            ],
        ),
    )


def _review_action(
    scale: float,
    label: str,
    icon: ft.Icons,
    on_click: Callable[[ft.ControlEvent], None] | None,
    *,
    primary: bool,
) -> ft.Container:
    return ft.Container(
        expand=True,
        height=38 * scale,
        bgcolor="#265304" if primary else "#F5F5EF",
        border=ft.Border.all(scale, "#265304" if not primary else "#265304"),
        border_radius=23 * scale,
        alignment=ft.Alignment.CENTER,
        on_click=on_click,
        content=ft.Row(
            alignment=ft.MainAxisAlignment.CENTER,
            spacing=5 * scale,
            controls=[
                ft.Icon(
                    icon,
                    size=16 * scale,
                    color="#FFFFFF" if primary else "#265304",
                ),
                ft.Text(
                    label,
                    size=11 * scale,
                    color="#FFFFFF" if primary else "#173D12",
                    font_family="Inter",
                    weight=ft.FontWeight.W_600,
                    no_wrap=True,
                ),
            ],
        ),
    )


def _offer_card(
    scale: float,
    offer: PendingOffer,
    *,
    on_approve: Callable[[ft.ControlEvent], None] | None,
    on_return: Callable[[ft.ControlEvent], None] | None,
    compact: bool = False,
) -> ft.Container:
    side = 12 if compact else 18
    name_size = 19 if compact else 23
    children: list[ft.Control] = [
        ft.Row(
            spacing=10 * scale,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            controls=[
                ft.Container(
                    width=60 * scale,
                    height=60 * scale,
                    bgcolor="#E7F0DD",
                    border_radius=40 * scale,
                    alignment=ft.Alignment.CENTER,
                    content=ft.Icon(
                        ft.Icons.STORE,
                        size=34 * scale,
                        color="#265304",
                    ),
                ),
                ft.Column(
                    expand=True,
                    spacing=3 * scale,
                    controls=[
                        ft.Text(
                            offer.buyer_name,
                            size=name_size * scale,
                            color="#102E0D",
                            font_family="Inter",
                            weight=ft.FontWeight.W_800,
                            max_lines=1,
                            overflow=ft.TextOverflow.ELLIPSIS,
                        ),
                        ft.Text(
                            offer.business_type,
                            size=13 * scale,
                            color="#252B24",
                            font_family="Inter",
                            no_wrap=True,
                        ),
                        _status_badge(scale),
                    ],
                ),
            ],
        ),
        _divider(scale),
        _section_title(scale, ft.Icons.DESCRIPTION, "Offer Details"),
        _detail_row(scale, "Buying Price", offer.buying_price),
        _detail_row(scale, "Accepted Quantity", offer.accepted_quantity),
        _detail_row(scale, "Payment Conditions", offer.payment_conditions),
        _detail_row(scale, "Requirements", offer.requirements or "Not specified"),
        _divider(scale),
        _section_title(scale, ft.Icons.CALENDAR_MONTH, "Submission Information"),
        _detail_row(scale, "Date Submitted", offer.submitted_at),
    ]
    if offer.last_updated:
        children.append(_detail_row(scale, "Last Updated", offer.last_updated))
    children.append(
        ft.Row(
            spacing=8 * scale,
            controls=[
                _review_action(
                    scale,
                    "Return for Correction",
                    ft.Icons.REPLAY,
                    on_return,
                    primary=False,
                ),
                _review_action(
                    scale,
                    "Approve Offer",
                    ft.Icons.CHECK_CIRCLE,
                    on_approve,
                    primary=True,
                ),
            ],
        )
    )
    return ft.Container(
        bgcolor="#F1F1EC",
        border_radius=19 * scale,
        padding=ft.Padding.symmetric(horizontal=side * scale, vertical=11 * scale),
        shadow=common.shadow(scale, blur=5, offset_y=4),
        content=ft.Column(
            spacing=7 * scale,
            horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
            controls=children,
        ),
    )


def _pending_summary(scale: float, count: int) -> ft.Container:
    return ft.Container(
        height=44 * scale,
        bgcolor="#F3F3EC",
        border_radius=19 * scale,
        padding=ft.Padding.symmetric(horizontal=16 * scale),
        content=ft.Row(
            spacing=9 * scale,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            controls=[
                ft.Icon(ft.Icons.DOWNLOAD_FOR_OFFLINE, size=22 * scale, color="#265304"),
                ft.Text(
                    "Pending Submissions",
                    expand=True,
                    size=14 * scale,
                    color="#172117",
                    font_family="Inter",
                    weight=ft.FontWeight.W_600,
                    no_wrap=True,
                ),
                ft.Container(width=1 * scale, height=30 * scale, bgcolor="#BEC5B9"),
                ft.Text(
                    str(count),
                    width=36 * scale,
                    text_align=ft.TextAlign.CENTER,
                    size=25 * scale,
                    color="#265304",
                    font_family="Inter",
                    weight=ft.FontWeight.W_800,
                ),
            ],
        ),
    )


def _empty_state(scale: float) -> ft.Container:
    return ft.Container(
        height=112 * scale,
        bgcolor="#F1F1EC",
        border_radius=19 * scale,
        padding=14 * scale,
        content=ft.Row(
            alignment=ft.MainAxisAlignment.CENTER,
            spacing=12 * scale,
            controls=[
                ft.Icon(
                    ft.Icons.CHECK_CIRCLE,
                    size=34 * scale,
                    color="#347500",
                ),
                ft.Column(
                    alignment=ft.MainAxisAlignment.CENTER,
                    spacing=3 * scale,
                    controls=[
                        ft.Text(
                            "All offers reviewed",
                            size=15 * scale,
                            color="#152314",
                            font_family="Inter",
                            weight=ft.FontWeight.W_700,
                            style=common.text_shadow(scale),
                        ),
                        ft.Text(
                            "There are no pending offers to review.",
                            size=12 * scale,
                            color="#252B24",
                            font_family="Inter",
                            max_lines=2,
                            style=common.text_shadow(scale),
                        ),
                    ],
                ),
            ],
        ),
    )


def _other_pending_offers(
    pending_offers: Sequence[PendingOffer],
    current: PendingOffer | None,
) -> list[PendingOffer]:
    if current is None:
        return list(pending_offers)
    if current.buyer_identifier:
        current_identifier = current.buyer_identifier.strip().casefold()
        return [
            offer
            for offer in pending_offers
            if offer.buyer_identifier is None
            or offer.buyer_identifier.strip().casefold() != current_identifier
        ]
    return [offer for offer in pending_offers if offer is not current]


def _estimated_details_panel_height(
    scale: float,
    current: PendingOffer,
    other_offers: Sequence[PendingOffer],
    *,
    compact: bool,
    detail_value_width: float,
) -> float:
    base_height = 500 if compact else 540
    natural_height = base_height * scale

    if other_offers:
        natural_height += (
            39 + (len(other_offers) - 1) * 53
        ) * scale

    characters_per_line = max(1, int(detail_value_width / (7.2 * scale)))
    detail_values = [
        current.buying_price,
        current.accepted_quantity,
        current.payment_conditions,
        current.requirements or "Not specified",
        current.submitted_at,
    ]
    if current.last_updated:
        detail_values.append(current.last_updated)
        natural_height += 21 * scale

    extra_lines = sum(
        max(0, ceil(len(line) / characters_per_line) - 1)
        for value in detail_values
        for line in value.splitlines() or [""]
    )
    return natural_height + extra_lines * 14 * scale


def _pending_list(
    scale: float,
    offers: Sequence[PendingOffer],
    *,
    on_view_all: Callable[[ft.ControlEvent], None] | None,
    on_select: Callable[[PendingOffer], Callable[[ft.ControlEvent], None]] | None,
) -> ft.Container:
    rows: list[ft.Control] = []
    for offer in offers:
        rows.append(
            ft.Container(
                padding=ft.Padding.symmetric(vertical=7 * scale),
                border=ft.Border.only(bottom=ft.BorderSide(1 * scale, "#D4D9D0")),
                on_click=on_select(offer) if on_select else None,
                content=ft.Row(
                    spacing=8 * scale,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    controls=[
                        ft.Container(
                            width=38 * scale,
                            height=38 * scale,
                            bgcolor="#E7F0DD",
                            border_radius=22 * scale,
                            alignment=ft.Alignment.CENTER,
                            content=ft.Icon(
                                ft.Icons.STORE,
                                size=21 * scale,
                                color="#265304",
                            ),
                        ),
                        ft.Column(
                            expand=True,
                            spacing=1 * scale,
                            controls=[
                                ft.Text(
                                    offer.buyer_name,
                                    size=12 * scale,
                                    color="#172117",
                                    font_family="Inter",
                                    weight=ft.FontWeight.W_700,
                                    max_lines=1,
                                    overflow=ft.TextOverflow.ELLIPSIS,
                                ),
                                ft.Text(
                                    f"{offer.business_type} • Submitted {offer.submitted_at.split(' • ')[0]}",
                                    size=10 * scale,
                                    color="#434543",
                                    font_family="Inter",
                                    max_lines=1,
                                    overflow=ft.TextOverflow.ELLIPSIS,
                                ),
                            ],
                        ),
                        _status_badge(scale, "Pending"),
                        ft.Icon(ft.Icons.CHEVRON_RIGHT, size=20 * scale, color="#434543"),
                    ],
                ),
            )
        )
    if not rows:
        rows.append(
            ft.Text(
                "No other pending offers.",
                size=12 * scale,
                color="#434543",
                font_family="Inter",
            )
        )
    return ft.Container(
        bgcolor="#F1F1EC",
        border_radius=19 * scale,
        clip_behavior=ft.ClipBehavior.HARD_EDGE,
        content=ft.Column(
            spacing=0,
            controls=[
                ft.Container(
                    bgcolor="#E7F0DD",
                    padding=ft.Padding.symmetric(horizontal=13 * scale, vertical=9 * scale),
                    content=ft.Row(
                        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                        controls=[
                            ft.Text(
                                "Other Pending Offers",
                                size=14 * scale,
                                color="#152314",
                                font_family="Inter",
                                weight=ft.FontWeight.W_700,
                                no_wrap=True,
                            ),
                            ft.Container(
                                on_click=on_view_all,
                                border_radius=14 * scale,
                                padding=ft.Padding.symmetric(horizontal=7 * scale, vertical=4 * scale),
                                content=ft.Row(
                                    tight=True,
                                    spacing=2 * scale,
                                    controls=[
                                        ft.Text(
                                            "View All",
                                            size=12 * scale,
                                            color="#152314",
                                            font_family="Inter",
                                            weight=ft.FontWeight.W_600,
                                            no_wrap=True,
                                        ),
                                        ft.Icon(
                                            ft.Icons.CHEVRON_RIGHT,
                                            size=17 * scale,
                                            color="#152314",
                                        ),
                                    ],
                                ),
                            ),
                        ],
                    ),
                ),
                ft.Column(
                    spacing=0,
                    controls=[
                        ft.Container(
                            padding=ft.Padding.symmetric(horizontal=12 * scale),
                            content=row,
                        )
                        for row in rows
                    ],
                ),
            ],
        ),
    )


def mobile_screen(
    scale: float,
    pending_offers: Sequence[PendingOffer],
    *,
    on_back: Callable[[ft.ControlEvent], None] | None = None,
    on_approve: Callable[[ft.ControlEvent], None] | None = None,
    on_return: Callable[[ft.ControlEvent], None] | None = None,
    on_view_all: Callable[[ft.ControlEvent], None] | None = None,
    on_select: Callable[[PendingOffer], Callable[[ft.ControlEvent], None]] | None = None,
    current_offer: PendingOffer | None = None,
) -> ft.Stack:
    current = current_offer or (pending_offers[0] if pending_offers else None)
    other_offers = _other_pending_offers(pending_offers, current)
    panel_content: list[ft.Control] = [
        _screen_heading(scale, compact=True),
        _pending_summary(scale, len(pending_offers)),
    ]
    if current:
        panel_content.append(
            _offer_card(
                scale,
                current,
                on_approve=on_approve,
                on_return=on_return,
                compact=True,
            )
        )
        panel_content.append(
            _pending_list(
                scale,
                other_offers,
                on_view_all=on_view_all,
                on_select=on_select,
            )
        )
    else:
        panel_content.append(_empty_state(scale))

    panel_top = 160 * scale
    if current:
        max_panel_height = FRAME_HEIGHT * scale - panel_top - 18 * scale
        panel_height = min(
            max_panel_height,
            _estimated_details_panel_height(
                scale,
                current,
                other_offers,
                compact=True,
                detail_value_width=179 * scale,
            ),
        )
    else:
        panel_height = min(
            FRAME_HEIGHT * scale - panel_top - 18 * scale,
            320 * scale,
        )

    return ft.Stack(
        width=FRAME_WIDTH * scale,
        height=FRAME_HEIGHT * scale,
        clip_behavior=ft.ClipBehavior.HARD_EDGE,
        controls=[
            *common.mobile_brand(scale),
            _back_button(scale, on_back),
            ft.Container(
                left=14 * scale,
                top=panel_top,
                width=365 * scale,
                height=panel_height,
                bgcolor="#4D0A0C07",
                border=ft.Border.all(scale, ft.Colors.with_opacity(0.14, "#FFFFFF")),
                border_radius=30 * scale,
                blur=ft.Blur(13 * scale, 13 * scale),
                clip_behavior=ft.ClipBehavior.HARD_EDGE,
                shadow=common.shadow(scale, blur=8, offset_y=5),
                padding=10 * scale,
                content=ft.Column(
                    expand=True,
                    scroll=ft.ScrollMode.AUTO,
                    horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
                    spacing=9 * scale,
                    controls=panel_content,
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
    on_approve: Callable[[ft.ControlEvent], None] | None = None,
    on_return: Callable[[ft.ControlEvent], None] | None = None,
    on_view_all: Callable[[ft.ControlEvent], None] | None = None,
    on_select: Callable[[PendingOffer], Callable[[ft.ControlEvent], None]] | None = None,
    current_offer: PendingOffer | None = None,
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
    panel_width = min(content_width, (850 if not pending_offers else 980) * scale)
    panel_top = 119 * scale
    current = current_offer or (pending_offers[0] if pending_offers else None)
    other_offers = _other_pending_offers(pending_offers, current)
    if current:
        max_panel_height = height - panel_top - 40 * scale
        panel_height = min(
            max_panel_height,
            _estimated_details_panel_height(
                scale,
                current,
                other_offers,
                compact=False,
                detail_value_width=panel_width - 218 * scale,
            ),
        )
    else:
        panel_height = min(320 * scale, height - 150 * scale)
        panel_top = max(118 * scale, (height + 100 * scale - panel_height) / 2)
    panel_left = (width - panel_width) / 2
    panel_controls: list[ft.Control] = [
        ft.Row(
            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
            controls=[
                _screen_heading(scale),
                ft.Container(
                    on_click=on_back,
                    padding=8 * scale,
                    content=ft.Icon(ft.Icons.ARROW_BACK, color="#FFFFFF", size=22 * scale),
                ),
            ],
        ),
        _pending_summary(scale, len(pending_offers)),
    ]
    if current:
        panel_controls.extend(
            [
                _offer_card(
                    scale,
                    current,
                    on_approve=on_approve,
                    on_return=on_return,
                ),
                _pending_list(
                    scale,
                    other_offers,
                    on_view_all=on_view_all,
                    on_select=on_select,
                ),
            ]
        )
    else:
        panel_controls.append(_empty_state(scale))
    panel = ft.Container(
        left=panel_left,
        top=panel_top,
        width=panel_width,
        height=panel_height,
        bgcolor="#4D0A0C07",
        border=ft.Border.all(scale, ft.Colors.with_opacity(0.14, "#FFFFFF")),
        border_radius=32 * scale,
        blur=ft.Blur(13 * scale, 13 * scale),
        clip_behavior=ft.ClipBehavior.HARD_EDGE,
        padding=20 * scale,
        content=ft.Column(
            expand=True,
            scroll=ft.ScrollMode.AUTO,
            horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
            spacing=12 * scale,
            controls=panel_controls,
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

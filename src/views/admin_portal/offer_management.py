from __future__ import annotations

from collections.abc import Callable, Sequence

import flet as ft

from views.admin_portal import common
from data.admin_portal.data import ManagedOffer


FRAME_WIDTH = common.FRAME_WIDTH
FRAME_HEIGHT = common.FRAME_HEIGHT
STATUSES = (
    "All",
    "Pending Verification",
    "Verified",
    "Needs Confirmation",
    "Rejected",
    "Inactive",
)
BUSINESS_TYPES = ("All Types", "Rice Mill", "Palay Trader", "Cooperative")


def _back_button(scale: float, on_back: Callable[[ft.ControlEvent], None] | None, *, left: float, top: float) -> ft.Container:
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


def _status_badge(scale: float, status: str) -> ft.Container:
    if status == "Verified":
        bg, fg, icon = "#B7E99B", "#173D12", ft.Icons.CHECK_CIRCLE
        label = "Approved"
    elif status == "Rejected":
        bg, fg, icon = "#FFD1D1", "#8B0000", ft.Icons.CANCEL
        label = status
    elif status == "Needs Confirmation":
        bg, fg, icon = "#F4D58C", "#704900", ft.Icons.ERROR_OUTLINE
        label = status
    elif status in {"Pending Admin Verification", "Pending Verification"}:
        bg, fg, icon = "#F4D58C", "#704900", ft.Icons.ACCESS_TIME
        label = "Pending Verification"
    else:
        bg, fg, icon = "#D9D9D9", "#434543", ft.Icons.BLOCK
        label = status
    return ft.Container(
        bgcolor=bg,
        border_radius=20 * scale,
        padding=ft.Padding.symmetric(horizontal=8 * scale, vertical=5 * scale),
        content=ft.Row(
            tight=True,
            spacing=4 * scale,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            controls=[
                ft.Icon(icon, size=14 * scale, color=fg),
                ft.Text(
                    label,
                    size=10 * scale,
                    color=fg,
                    font_family="Inter",
                    weight=ft.FontWeight.W_700,
                    no_wrap=True,
                ),
            ],
        ),
    )


def _metric(scale: float, label: str, value: str) -> ft.Column:
    return ft.Column(
        expand=True,
        spacing=1 * scale,
        controls=[
            ft.Text(label, size=9.5 * scale, color="#434543", font_family="Inter", weight=ft.FontWeight.W_600, no_wrap=True),
            ft.Text(value, size=12 * scale, color="#172117", font_family="Inter", weight=ft.FontWeight.W_800, no_wrap=True),
        ],
    )


def _offer_card(
    scale: float,
    offer: ManagedOffer,
    *,
    compact: bool,
    on_select: Callable[[ManagedOffer], Callable[[ft.ControlEvent], None]] | None,
) -> ft.Container:
    icon = {
        "Rice Mill": ft.Icons.WAREHOUSE,
        "Palay Trader": ft.Icons.STORE,
        "Cooperative": ft.Icons.GROUPS,
    }.get(offer.business_type, ft.Icons.STORE)
    timestamp_label = "Submitted" if offer.submitted_at is not None else "Last Updated"
    timestamp_value = (
        offer.submitted_at
        if offer.submitted_at is not None
        else offer.last_updated
    )
    card_controls: list[ft.Control] = [
        ft.Row(
            spacing=8 * scale,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            controls=[
                ft.Container(
                    width=42 * scale,
                    height=42 * scale,
                    bgcolor="#E1EDD6",
                    border_radius=25 * scale,
                    alignment=ft.Alignment.CENTER,
                    content=ft.Icon(icon, size=25 * scale, color="#245B15"),
                ),
                ft.Column(
                    expand=True,
                    spacing=1 * scale,
                    controls=[
                        ft.Text(
                            offer.buyer_name,
                            size=(14 if compact else 17) * scale,
                            color="#152314",
                            font_family="Inter",
                            weight=ft.FontWeight.W_800,
                            max_lines=1,
                            overflow=ft.TextOverflow.ELLIPSIS,
                        ),
                        ft.Text(
                            offer.business_type,
                            size=(11 if compact else 13) * scale,
                            color="#434543",
                            font_family="Inter",
                            no_wrap=True,
                        ),
                    ],
                ),
                _status_badge(scale, offer.status),
            ],
        ),
        ft.Divider(height=1 * scale, thickness=1 * scale, color="#C9CCC5"),
        ft.Row(
            spacing=7 * scale,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            controls=[
                _metric(scale, "Buying Price", offer.buying_price),
                ft.Container(width=1 * scale, height=29 * scale, bgcolor="#C9CCC5"),
                _metric(scale, "Accepted Quantity", offer.accepted_quantity),
                ft.Container(width=1 * scale, height=29 * scale, bgcolor="#C9CCC5"),
                _metric(scale, timestamp_label, timestamp_value),
                ft.Icon(ft.Icons.CHEVRON_RIGHT, size=21 * scale, color="#434543"),
            ],
        ),
    ]
    if offer.payment_conditions or offer.requirements:
        card_controls.append(
            ft.Column(
                spacing=2 * scale,
                controls=[
                    ft.Text(
                        f"Payment: {offer.payment_conditions or 'Not specified'}",
                        size=(10 if compact else 12) * scale,
                        color="#434543",
                        font_family="Inter",
                        max_lines=1,
                        overflow=ft.TextOverflow.ELLIPSIS,
                    ),
                    ft.Text(
                        f"Requirements: {offer.requirements or 'Not specified'}",
                        size=(10 if compact else 12) * scale,
                        color="#434543",
                        font_family="Inter",
                        max_lines=2,
                        overflow=ft.TextOverflow.ELLIPSIS,
                    ),
                ],
            )
        )
    return ft.Container(
        bgcolor="#F1F1EC",
        border_radius=20 * scale,
        padding=10 * scale,
        on_click=on_select(offer) if on_select else None,
        tooltip="Open offer details" if on_select else None,
        content=ft.Column(
            spacing=5 * scale,
            controls=card_controls,
        ),
    )


def _filtered_offers(
    offers: Sequence[ManagedOffer],
    *,
    status: str,
    query: str,
    business_type: str,
) -> list[ManagedOffer]:
    needle = query.strip().casefold()
    return [
        offer
        for offer in offers
        if (
            status == "All"
            or offer.status == status
            or (
                status == "Pending Verification"
                and offer.status == "Pending Admin Verification"
            )
        )
        and (not needle or needle in offer.buyer_name.casefold())
        and (business_type == "All Types" or offer.business_type == business_type)
    ]


def _segments(
    scale: float,
    offers: Sequence[ManagedOffer],
    selected: str,
    on_status_change: Callable[[str], None],
    *,
    compact: bool,
    available_width: float,
) -> ft.Container:
    segments: list[ft.Control] = []
    for status in STATUSES:
        active = status == selected
        label = (
            "Pending" if compact and status == "Pending Verification"
            else "Needs Confirm." if compact and status == "Needs Confirmation"
            else "Reject" if compact and status == "Rejected"
            else status
        )
        segment_weight = {
            "All": 2,
            "Pending Verification": 3,
            "Verified": 3,
            "Needs Confirmation": 4,
            "Rejected": 3,
            "Inactive": 3,
        }[status] if compact else 1
        count = (
            len(offers)
            if status == "All"
            else sum(
                offer.status == "Pending Admin Verification"
                for offer in offers
            )
            if status == "Pending Verification"
            else sum(offer.status == status for offer in offers)
        )
        segments.append(
            common.add_click_feedback(
                ft.Container(
                    expand=segment_weight,
                    height=(38 if compact else 46) * scale,
                    bgcolor=common.ADMIN_LIME if active else None,
                    border_radius=20 * scale,
                    alignment=ft.Alignment.CENTER,
                    on_click=lambda _event, value=status: on_status_change(value),
                    content=ft.Row(
                        tight=True,
                        alignment=ft.MainAxisAlignment.CENTER,
                        spacing=(4 if compact else 5) * scale,
                        controls=[
                            ft.Text(
                                label,
                                size=(11 if compact else 14) * scale,
                                color=common.ADMIN_TEXT if active else common.ADMIN_SAGE,
                                font_family="Inter",
                                weight=ft.FontWeight.W_700 if active else ft.FontWeight.W_600,
                                no_wrap=True,
                            ),
                            ft.Container(
                                bgcolor=common.ADMIN_LIME_DARK if active else common.ADMIN_COUNT_BG,
                                border_radius=12 * scale,
                                padding=ft.Padding.symmetric(
                                    horizontal=(3 if compact else 6) * scale,
                                    vertical=3 * scale,
                                ),
                                content=ft.Text(
                                    str(count),
                                    size=(10 if compact else 12) * scale,
                                    color=common.ADMIN_TEXT if active else common.ADMIN_SAGE,
                                    font_family="Inter",
                                    weight=ft.FontWeight.W_700,
                                    no_wrap=True,
                                ),
                            ),
                        ],
                    ),
                ),
                hover_color="#D2F79B" if active else common.ADMIN_PANEL,
                accent_color="#B7F05B",
            )
        )
    return ft.Container(
        width=available_width if compact else available_width * 0.72,
        height=(46 if compact else 56) * scale,
        bgcolor=common.ADMIN_PANEL,
        border=ft.Border.all(scale, common.ADMIN_BORDER),
        border_radius=22 * scale,
        padding=4 * scale,
        content=ft.Row(
            spacing=4 * scale,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            controls=segments,
        ),
    )


def _search_filter_row(
    scale: float,
    *,
    compact: bool,
    query: str,
    status: str,
    offer_count: int,
    business_type: str,
    on_search: Callable[[ft.ControlEvent], None] | None,
    on_business_type: Callable[[ft.ControlEvent], None] | None,
) -> ft.Row:
    if status == "Needs Confirmation":
        hint = (
            f"Search {offer_count} offers..."
            if compact
            else f"Search {offer_count} offers needing confirmation..."
        )
    elif status == "Pending Verification":
        hint = f"Search {offer_count} pending offers..."
    elif status == "Verified":
        hint = f"Search {offer_count} verified offers..."
    elif status == "Inactive":
        hint = f"Search {offer_count} inactive offers..."
    elif status == "Rejected":
        hint = f"Search {offer_count} rejected offers..."
    else:
        hint = f"Search {offer_count} buyer offers..."
    return ft.Row(
        spacing=8 * scale,
        controls=[
            ft.Container(
                expand=True,
                height=(44 if compact else 52) * scale,
                bgcolor=common.ADMIN_CONTROL,
                border=ft.Border.all(scale, common.ADMIN_BORDER),
                border_radius=24 * scale,
                padding=ft.Padding.symmetric(horizontal=14 * scale),
                content=ft.Row(
                    spacing=8 * scale,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    controls=[
                        ft.Icon(ft.Icons.SEARCH, size=20 * scale, color=common.ADMIN_SAGE),
                        ft.TextField(
                            value=query,
                            expand=True,
                            height=(42 if compact else 50) * scale,
                            hint_text=hint,
                            hint_style=ft.TextStyle(size=(12 if compact else 15) * scale, color=common.ADMIN_SAGE_MUTED, font_family="Inter"),
                            text_style=ft.TextStyle(size=(12 if compact else 15) * scale, color=common.ADMIN_LIGHT_SURFACE, font_family="Inter"),
                            text_vertical_align=ft.VerticalAlignment.CENTER,
                            offset=ft.Offset(0, 0.14),
                            border=ft.InputBorder.NONE,
                            content_padding=0,
                            filled=False,
                            dense=True,
                            on_change=on_search,
                        ),
                    ],
                ),
            ),
            ft.Container(
                width=(148 if compact else 190) * scale,
                height=(44 if compact else 52) * scale,
                bgcolor=common.ADMIN_CONTROL_RAISED,
                border=ft.Border.all(scale, common.ADMIN_BORDER),
                border_radius=24 * scale,
                padding=ft.Padding.symmetric(horizontal=12 * scale),
                content=ft.Row(
                    spacing=6 * scale,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    controls=[
                        ft.Icon(ft.Icons.FILTER_LIST, size=18 * scale, color=common.ADMIN_SAGE),
                        ft.Dropdown(
                            expand=True,
                            value=business_type,
                            options=[ft.DropdownOption(key=value, text=value) for value in BUSINESS_TYPES],
                            text_size=(11 if compact else 13) * scale,
                            color=common.ADMIN_LIGHT_SURFACE,
                            border=ft.InputBorder.NONE,
                            content_padding=0,
                            height=(42 if compact else 50) * scale,
                            offset=ft.Offset(0, 0.14),
                            dense=True,
                            on_select=on_business_type,
                        ),
                    ],
                ),
            ),
        ],
    )


def _summary(
    scale: float,
    offers: Sequence[ManagedOffer],
    *,
    compact: bool,
) -> ft.Container:
    values = (
        ("Total" if compact else "Total Offers", len(offers)),
        (
            "Pending",
            sum(
                offer.status in {"Pending Admin Verification", "Pending Verification"}
                for offer in offers
            ),
        ),
        ("Verified", sum(offer.status == "Verified" for offer in offers)),
        (
            "Needs Conf." if compact else "Needs Confirmation",
            sum(offer.status == "Needs Confirmation" for offer in offers),
        ),
        ("Rejected", sum(offer.status == "Rejected" for offer in offers)),
        ("Inactive", sum(offer.status == "Inactive" for offer in offers)),
    )
    return ft.Container(
        bgcolor="#E7F0DD",
        border_radius=24 * scale,
        padding=ft.Padding.symmetric(horizontal=9 * scale, vertical=8 * scale),
        content=ft.Row(
            alignment=ft.MainAxisAlignment.SPACE_AROUND,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            controls=[
                ft.Text(
                    f"{label}: {value}",
                    size=(7.5 if compact else 12) * scale,
                    color="#173D12",
                    font_family="Inter",
                    weight=ft.FontWeight.W_600,
                    no_wrap=True,
                )
                for label, value in values
            ],
        ),
    )


def _view_all_button(
    scale: float,
    on_view_all: Callable[[ft.ControlEvent], None] | None,
    *,
    compact: bool,
) -> ft.Container:
    return common.add_click_feedback(
        ft.Container(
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
                    ),
                    ft.Icon(
                        ft.Icons.CHEVRON_RIGHT,
                        size=(15 if compact else 18) * scale,
                        color="#FFFFFF",
                    ),
                ],
            ),
        ),
        hover_color="#3A5D1A",
        accent_color="#B7F05B",
    )


def _layout_content(
    scale: float,
    offers: Sequence[ManagedOffer],
    *,
    compact: bool,
    status: str,
    query: str,
    business_type: str,
    content_width: float,
    on_status_change: Callable[[str], None],
    on_search: Callable[[ft.ControlEvent], None] | None,
    on_business_type: Callable[[ft.ControlEvent], None] | None,
    on_select: Callable[[ManagedOffer], Callable[[ft.ControlEvent], None]] | None,
    on_refresh: Callable[[ft.ControlEvent], None] | None,
    on_view_all: Callable[[ft.ControlEvent], None] | None,
) -> list[ft.Control]:
    matching_status_count = len(
        _filtered_offers(offers, status=status, query="", business_type=business_type)
    )

    def build_cards(search_query: str) -> list[ft.Control]:
        visible = _filtered_offers(
            offers,
            status=status,
            query=search_query,
            business_type=business_type,
        )
        return [
            _offer_card(
                scale,
                offer,
                compact=compact,
                on_select=on_select,
            )
            for offer in visible
        ] or [
            ft.Container(
                bgcolor="#F1F1EC",
                border_radius=18 * scale,
                padding=14 * scale,
                content=ft.Text(
                    "No offers match your search and filters.",
                    size=12 * scale,
                    color="#434543",
                    font_family="Inter",
                ),
            )
        ]

    offer_list = ft.Column(
        expand=True,
        spacing=7 * scale,
        scroll=ft.ScrollMode.AUTO,
        controls=build_cards(query),
    )

    def update_offer_results(event: ft.ControlEvent) -> None:
        if on_search is not None:
            on_search(event)
        offer_list.controls = build_cards(event.control.value or "")
        offer_list.update()

    return [
        ft.Row(
            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            controls=[
                ft.Column(
                    expand=True,
                    spacing=1 * scale,
                    controls=[
                        ft.Text(
                            "Offer Management",
                            size=(26 if compact else 36) * scale,
                            color="#FFFFFF",
                            font_family="Inter",
                            weight=ft.FontWeight.W_900,
                            no_wrap=True,
                            style=common.text_shadow(scale),
                        ),
                        ft.Text(
                            "Monitor and manage buyer offers.",
                            size=(14 if compact else 18) * scale,
                            color="#FFFFFF",
                            font_family="Inter",
                            weight=ft.FontWeight.W_600,
                            no_wrap=True,
                            style=common.text_shadow(scale),
                        ),
                    ],
                ),
                _view_all_button(
                    scale,
                    on_view_all,
                    compact=compact,
                ),
                ft.IconButton(
                    visible=on_refresh is not None,
                    icon=ft.Icons.REFRESH,
                    tooltip="Reload offers",
                    icon_color="#FFFFFF",
                    on_click=on_refresh,
                ),
            ],
        ),
        _segments(
            scale,
            offers,
            status,
            on_status_change,
            compact=compact,
            available_width=content_width,
        ),
        ft.Container(
            height=1 * scale,
            bgcolor=ft.Colors.with_opacity(0.18, common.ADMIN_LIGHT_SURFACE),
            margin=ft.Margin.symmetric(vertical=3 * scale),
        ),
        _search_filter_row(
            scale,
            compact=compact,
            query=query,
            status=status,
            offer_count=matching_status_count,
            business_type=business_type,
            on_search=update_offer_results,
            on_business_type=on_business_type,
        ),
        offer_list,
        _summary(scale, offers, compact=compact),
    ]


def _estimated_offer_list_height(
    scale: float,
    offers: Sequence[ManagedOffer],
    *,
    compact: bool,
) -> float:
    count = max(1, len(offers))
    card_height = 107 if compact else 112
    card_spacing = 7 if compact else 12
    optional_details_height = 44 if compact else 52
    details_count = sum(
        bool(offer.payment_conditions or offer.requirements)
        for offer in offers
    )
    return (
        count * card_height
        + max(0, count - 1) * card_spacing
        + details_count * optional_details_height
    ) * scale


def mobile_screen(
    scale: float,
    offers: Sequence[ManagedOffer],
    *,
    status: str,
    query: str = "",
    business_type: str = "All Types",
    on_back: Callable[[ft.ControlEvent], None] | None = None,
    on_status_change: Callable[[str], None] | None = None,
    on_search: Callable[[ft.ControlEvent], None] | None = None,
    on_business_type: Callable[[ft.ControlEvent], None] | None = None,
    on_dashboard: Callable[[ft.ControlEvent], None] | None = None,
    on_buyers: Callable[[ft.ControlEvent], None] | None = None,
    on_offers: Callable[[ft.ControlEvent], None] | None = None,
    on_select: Callable[[ManagedOffer], Callable[[ft.ControlEvent], None]] | None = None,
    on_refresh: Callable[[ft.ControlEvent], None] | None = None,
    on_view_all: Callable[[ft.ControlEvent], None] | None = None,
) -> ft.Stack:
    visible_offers = _filtered_offers(
        offers,
        status=status,
        query=query,
        business_type=business_type,
    )
    natural_height = 250 * scale + _estimated_offer_list_height(
        scale,
        visible_offers,
        compact=True,
    )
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
                    (FRAME_HEIGHT - 160 - 84) * scale,
                    natural_height,
                ),
                bgcolor=ft.Colors.with_opacity(0.76, common.ADMIN_PANEL),
                border=ft.Border.all(scale, ft.Colors.with_opacity(0.15, "#FFFFFF")),
                border_radius=36 * scale,
                blur=ft.Blur(13 * scale, 13 * scale),
                shadow=common.shadow(scale, blur=10, offset_y=7),
                padding=12 * scale,
                content=ft.Column(
                    expand=True,
                    spacing=8 * scale,
                    horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
                    controls=_layout_content(
                        scale, offers, compact=True, status=status, query=query,
                        business_type=business_type,
                        content_width=339 * scale,
                        on_status_change=on_status_change or (lambda _value: None),
                        on_search=on_search, on_business_type=on_business_type,
                        on_select=on_select, on_refresh=on_refresh,
                        on_view_all=on_view_all,
                    ),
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
    offers: Sequence[ManagedOffer],
    *,
    status: str,
    query: str = "",
    business_type: str = "All Types",
    on_back: Callable[[ft.ControlEvent], None] | None = None,
    on_status_change: Callable[[str], None] | None = None,
    on_search: Callable[[ft.ControlEvent], None] | None = None,
    on_business_type: Callable[[ft.ControlEvent], None] | None = None,
    on_dashboard: Callable[[ft.ControlEvent], None] | None = None,
    on_buyers: Callable[[ft.ControlEvent], None] | None = None,
    on_offers: Callable[[ft.ControlEvent], None] | None = None,
    on_select: Callable[[ManagedOffer], Callable[[ft.ControlEvent], None]] | None = None,
    on_refresh: Callable[[ft.ControlEvent], None] | None = None,
    on_view_all: Callable[[ft.ControlEvent], None] | None = None,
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
    panel_width = min(content_width, 1120 * scale)
    visible_offers = _filtered_offers(
        offers,
        status=status,
        query=query,
        business_type=business_type,
    )
    natural_height = (
        (76 + 56 + 8 + 52 + 42 + 60 + 44) * scale
        + _estimated_offer_list_height(
            scale,
            visible_offers,
            compact=False,
        )
    )
    panel_height = min(height - 112 * scale - 40 * scale, natural_height)
    panel = ft.Container(
        left=(width - panel_width) / 2,
        top=112 * scale,
        width=panel_width,
        height=panel_height,
        bgcolor=ft.Colors.with_opacity(0.76, common.ADMIN_PANEL),
        border=ft.Border.all(scale, ft.Colors.with_opacity(0.15, "#FFFFFF")),
        border_radius=36 * scale,
        blur=ft.Blur(13 * scale, 13 * scale),
        shadow=common.shadow(scale, blur=10, offset_y=7),
        padding=22 * scale,
        content=ft.Column(
            expand=True,
            spacing=12 * scale,
            horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
            controls=_layout_content(
                scale, offers, compact=False, status=status, query=query,
                business_type=business_type,
                content_width=panel_width - 44 * scale,
                on_status_change=on_status_change or (lambda _value: None),
                on_search=on_search, on_business_type=on_business_type,
                on_select=on_select, on_refresh=on_refresh,
                on_view_all=on_view_all,
            ),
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

from __future__ import annotations

from collections.abc import Callable

import flet as ft

from views.admin_portal import common
from data.admin_portal.data import AdminBuyer


FRAME_WIDTH = common.FRAME_WIDTH
FRAME_HEIGHT = common.FRAME_HEIGHT


def _back_button(scale: float, on_back: Callable[[ft.ControlEvent], None] | None) -> ft.Container:
    return ft.Container(
        left=14 * scale,
        top=62 * scale,
        width=34 * scale,
        height=28 * scale,
        bgcolor="#FFFFFF",
        border_radius=24 * scale,
        alignment=ft.Alignment.CENTER,
        shadow=common.shadow(scale, blur=4, offset_y=3),
        on_click=on_back,
        content=ft.Icon(ft.Icons.ARROW_BACK, size=21 * scale, color="#53632B"),
    )


def _heading(scale: float, *, compact: bool = False) -> ft.Row:
    return ft.Row(
        spacing=10 * scale,
        vertical_alignment=ft.CrossAxisAlignment.CENTER,
        controls=[
            ft.Icon(ft.Icons.GROUPS_OUTLINED, size=38 * scale, color="#FFFFFF"),
            ft.Column(
                expand=True,
                spacing=1 * scale,
                controls=[
                    ft.Text(
                        "Buyer Details",
                        size=(21 if compact else 28) * scale,
                        color="#FFFFFF",
                        font_family="Inter",
                        weight=ft.FontWeight.W_800,
                        no_wrap=True,
                        style=common.text_shadow(scale),
                    ),
                    ft.Text(
                        "View detailed information about the buyer.",
                        size=(12 if compact else 16) * scale,
                        color="#FFFFFF",
                        font_family="Inter",
                        no_wrap=True,
                        style=common.text_shadow(scale),
                    ),
                ],
            ),
        ],
    )


def _status_pill(
    scale: float,
    label: str,
    *,
    verified: bool = False,
    inactive: bool = False,
    pending: bool = False,
    width: float | None = None,
) -> ft.Container:
    bgcolor = "#C7C7C7" if inactive else "#E8C56A" if pending else "#A2E66C"
    color = "#434543" if inactive else "#533A00" if pending else "#173D12"
    icon = ft.Icons.CIRCLE if not verified else ft.Icons.CHECK_CIRCLE
    return ft.Container(
        width=width * scale if width is not None else None,
        height=20 * scale,
        bgcolor=bgcolor,
        border_radius=20 * scale,
        alignment=ft.Alignment.CENTER,
        shadow=common.shadow(scale, blur=3, offset_y=2),
        padding=ft.Padding.symmetric(horizontal=8 * scale),
        content=ft.Row(
            tight=True,
            spacing=4 * scale,
            alignment=ft.MainAxisAlignment.CENTER,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            controls=[
                ft.Icon(icon, size=12 * scale, color=color),
                ft.Text(
                    label,
                    size=11 * scale,
                    color=color,
                    font_family="Inter",
                    weight=ft.FontWeight.W_800,
                    no_wrap=True,
                ),
            ],
        ),
    )


def _buyer_summary(scale: float, buyer: AdminBuyer, *, compact: bool = False) -> ft.Row:
    size = 88 if compact else 110
    return ft.Row(
        spacing=15 * scale,
        vertical_alignment=ft.CrossAxisAlignment.CENTER,
        controls=[
            ft.Container(
                width=size * scale,
                height=(72 if compact else 92) * scale,
                bgcolor="#CBDCCB",
                border_radius=70 * scale,
                alignment=ft.Alignment.CENTER,
                shadow=common.shadow(scale, blur=4, offset_y=3),
                content=ft.Icon(ft.Icons.STORE, size=36 * scale, color="#347500"),
            ),
            ft.Column(
                expand=True,
                spacing=1 * scale,
                controls=[
                    ft.Text(
                        buyer.business_name,
                        size=(21 if compact else 29) * scale,
                        color="#FFFFFF",
                        font_family="Inter",
                        weight=ft.FontWeight.W_800,
                        no_wrap=True,
                        overflow=ft.TextOverflow.ELLIPSIS,
                        style=common.text_shadow(scale),
                    ),
                    ft.Text(
                        buyer.business_type,
                        size=(13 if compact else 18) * scale,
                        color="#FFFFFF",
                        font_family="Inter",
                        no_wrap=True,
                        style=common.text_shadow(scale),
                    ),
                    _status_pill(
                        scale,
                        "Active Account" if buyer.active else "Inactive Account",
                        verified=True,
                        inactive=not buyer.active,
                        width=174 if compact else 210,
                    ),
                ],
            ),
        ],
    )


def _detail_row(
    scale: float,
    label: str,
    value: str | ft.Control,
    *,
    label_width: float,
    value_bold: bool = False,
    value_size: float = 12,
    compact: bool = False,
) -> ft.Row:
    value_control = (
        value
        if isinstance(value, ft.Control)
        else ft.Text(
            value,
            expand=True,
            size=value_size * scale,
            color="#043108",
            font_family="Inter",
            weight=ft.FontWeight.W_800,
            no_wrap=not compact,
            **({} if compact else {"overflow": ft.TextOverflow.ELLIPSIS}),
            style=common.text_shadow(scale),
        )
    )
    return ft.Row(
        spacing=4 * scale,
        vertical_alignment=ft.CrossAxisAlignment.START if compact else ft.CrossAxisAlignment.CENTER,
        controls=[
            ft.Text(
                f"{label}:",
                width=label_width * scale,
                size=12 * scale,
                color="#555555",
                font_family="Inter",
                weight=ft.FontWeight.W_600,
                no_wrap=True,
                style=common.text_shadow(scale),
            ),
            value_control,
        ],
    )


def _info_card(
    scale: float,
    title: str,
    icon: ft.Icons,
    rows: list[ft.Control],
    *,
    height: float,
    label_width: float = 164,
    desktop_columns: tuple[list[ft.Control], list[ft.Control]] | None = None,
) -> ft.Container:
    body: ft.Control
    if desktop_columns is None:
        body = ft.Column(spacing=3 * scale, controls=rows)
    else:
        body = ft.Row(
            expand=True,
            spacing=16 * scale,
            vertical_alignment=ft.CrossAxisAlignment.START,
            controls=[
                ft.Column(expand=True, spacing=4 * scale, controls=desktop_columns[0]),
                ft.Container(
                    width=1 * scale,
                    height=height * scale - 46 * scale,
                    bgcolor=ft.Colors.with_opacity(0.16, "#53632B"),
                ),
                ft.Column(expand=True, spacing=4 * scale, controls=desktop_columns[1]),
            ],
        )
    return ft.Container(
        height=height * scale,
        bgcolor="#D9D9D9",
        border_radius=22 * scale,
        shadow=common.shadow(scale, blur=5, offset_y=4),
        padding=ft.Padding.symmetric(horizontal=12 * scale, vertical=8 * scale),
        content=ft.Column(
            expand=True,
            spacing=3 * scale,
            controls=[
                ft.Row(
                    spacing=8 * scale,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    controls=[
                        ft.Icon(icon, size=20 * scale, color="#347500"),
                        ft.Text(
                            title,
                            size=14 * scale,
                            color="#043108",
                            font_family="Inter",
                            weight=ft.FontWeight.W_800,
                            no_wrap=True,
                            style=common.text_shadow(scale),
                        ),
                    ],
                ),
                body,
            ],
        ),
    )


def _buyer_cards(scale: float, buyer: AdminBuyer, *, compact: bool = False) -> list[ft.Control]:
    label_width = 136 if compact else 176

    def line(label, value, bold=False, size=12):
        return _detail_row(
            scale,
            label,
            value,
            label_width=label_width,
            value_bold=bold,
            value_size=size,
            compact=compact,
        )

    business_rows = [
        line("Business Name", buyer.business_name),
        line("Business Type", buyer.business_type),
        line("Address / Location", buyer.address),
        line("Contact Number", buyer.contact_number),
        line("Email Address", buyer.email),
    ]
    account_rows = [
        line("Account Status", _status_pill(
            scale,
            "Active" if buyer.active else "Inactive",
            inactive=not buyer.active,
            width=86,
        )),
        line("Buyer Verification", _status_pill(
            scale,
            buyer.buyer_verification_status,
            verified=buyer.buyer_verification_status.casefold() == "verified",
            pending=buyer.buyer_verification_status.casefold()
            in {"pending", "pending verification"},
            inactive=buyer.buyer_verification_status.casefold() == "rejected",
        )),
        line(
            "Geocoding Status",
            buyer.geocoding_status.replace("_", " ").title(),
        ),
    ]
    has_submitted_offer = _has_submitted_offer(buyer)
    if has_submitted_offer:
        offer_rows = [
            line("Current Offer Price", buyer.offer_price or "", True, 16),
            line("Accepted Quantity", buyer.accepted_quantity or ""),
            line("Payment Conditions", buyer.payment_conditions or ""),
            line("Requirements", buyer.offer_requirements or "Not specified"),
            line("Offer Verification", _status_pill(
                scale,
                buyer.offer_status,
                verified=buyer.offer_status.casefold() == "verified",
                inactive=buyer.offer_status.casefold() == "inactive",
                pending=buyer.offer_status.casefold()
                in {"pending", "needs confirmation"},
                width=132,
            )),
        ]
        if buyer.last_confirmation:
            offer_rows.append(line("Last Confirmation", buyer.last_confirmation))
        offer_columns = (offer_rows[:3], offer_rows[3:]) if not compact else None
    else:
        offer_rows = [
            ft.Container(
                padding=ft.Padding.symmetric(vertical=5 * scale),
                content=ft.Column(
                    spacing=4 * scale,
                    controls=[
                        ft.Text(
                            "No purchasing information submitted yet.",
                            size=13 * scale,
                            color="#173D12",
                            font_family="Inter",
                            weight=ft.FontWeight.W_700,
                        ),
                        ft.Text(
                            "The buyer must log in and submit a purchasing offer before details appear here.",
                            size=11 * scale,
                            color="#555555",
                            font_family="Inter",
                        ),
                    ],
                ),
            )
        ]
        offer_columns = None
    return [
        _info_card(
            scale,
            "Business Information",
            ft.Icons.BUSINESS_CENTER,
            business_rows,
            height=148 if compact else 112,
            label_width=label_width,
            desktop_columns=(business_rows[:3], business_rows[3:]) if not compact else None,
        ),
        _info_card(
            scale,
            "Account Information",
            ft.Icons.VERIFIED_USER,
            account_rows,
            height=98 if compact else 80,
            label_width=label_width,
            desktop_columns=(account_rows[:1], account_rows[1:]) if not compact else None,
        ),
        _info_card(
            scale,
            "Purchasing Offers",
            ft.Icons.SHOPPING_CART,
            offer_rows,
            height=(180 if has_submitted_offer else 112) if compact else 112,
            label_width=label_width,
            desktop_columns=offer_columns,
        ),
    ]


def _action_button(
    scale: float,
    label: str,
    icon: ft.Icons,
    *,
    color: str,
    foreground: str,
    on_click: Callable[[ft.ControlEvent], None] | None,
) -> ft.Container:
    return ft.Container(
        expand=True,
        height=34 * scale,
        bgcolor=color,
        border_radius=25 * scale,
        alignment=ft.Alignment.CENTER,
        shadow=common.shadow(scale, blur=4, offset_y=3),
        on_click=on_click,
        content=ft.Row(
            tight=True,
            alignment=ft.MainAxisAlignment.CENTER,
            spacing=7 * scale,
            controls=[
                ft.Icon(icon, size=21 * scale, color=foreground),
                ft.Text(
                    label,
                    size=13 * scale,
                    color=foreground,
                    font_family="Inter",
                    weight=ft.FontWeight.W_700,
                    no_wrap=True,
                ),
            ],
        ),
    )


def _actions(
    scale: float,
    buyer: AdminBuyer,
    on_edit: Callable[[ft.ControlEvent], None] | None,
    on_deactivate: Callable[[ft.ControlEvent], None] | None,
    on_approve_verification: Callable[[ft.ControlEvent], None] | None,
    on_reject_verification: Callable[[ft.ControlEvent], None] | None,
    on_retry_geocoding: Callable[[ft.ControlEvent], None] | None = None,
) -> ft.Column:
    rows: list[ft.Control] = []
    if buyer.buyer_verification_status.casefold() in {"pending", "pending verification"}:
        rows.append(ft.Row(
            spacing=7 * scale,
            controls=[
                _action_button(scale, "Approve Buyer", ft.Icons.VERIFIED_USER,
                               color="#B7E99B", foreground="#173D12", on_click=on_approve_verification),
                _action_button(scale, "Reject Buyer", ft.Icons.CANCEL,
                               color="#FFD1D1", foreground="#B00000", on_click=on_reject_verification),
            ],
        ))
    if buyer.geocoding_status.casefold() != "success":
        rows.append(
            ft.Row(
                controls=[
                    _action_button(
                        scale,
                        "Retry Geocoding",
                        ft.Icons.REFRESH,
                        color="#B7E99B",
                        foreground="#173D12",
                        on_click=on_retry_geocoding,
                    )
                ]
            )
        )
    rows.append(ft.Row(
        spacing=7 * scale,
        controls=[
            _action_button(
                scale,
                "Edit Details",
                ft.Icons.EDIT,
                color="#D9D9D9",
                foreground="#173D12",
                on_click=on_edit,
            ),
            _action_button(
                scale,
                "Deactivate" if buyer.active else "Reactivate",
                ft.Icons.DO_NOT_DISTURB_ON if buyer.active else ft.Icons.CHECK_CIRCLE,
                color="#FFD1D1" if buyer.active else "#B7E99B",
                foreground="#B00000" if buyer.active else "#173D12",
                on_click=on_deactivate,
            ),
        ],
    ))
    return ft.Column(spacing=6 * scale, controls=rows)


def _has_submitted_offer(buyer: AdminBuyer) -> bool:
    return buyer.offer_submitted


def mobile_screen(
    scale: float,
    buyer: AdminBuyer,
    *,
    on_back: Callable[[ft.ControlEvent], None] | None = None,
    on_edit: Callable[[ft.ControlEvent], None] | None = None,
    on_deactivate: Callable[[ft.ControlEvent], None] | None = None,
    on_approve_verification: Callable[[ft.ControlEvent], None] | None = None,
    on_reject_verification: Callable[[ft.ControlEvent], None] | None = None,
    on_retry_geocoding: Callable[[ft.ControlEvent], None] | None = None,
    on_dashboard: Callable[[ft.ControlEvent], None] | None = None,
    on_buyers: Callable[[ft.ControlEvent], None] | None = None,
    on_offers: Callable[[ft.ControlEvent], None] | None = None,
) -> ft.Stack:
    cards = _buyer_cards(scale, buyer, compact=True)
    offer_card_height = 180 if _has_submitted_offer(buyer) else 112
    actions_top = 418 + offer_card_height + 9
    action_row_count = (
        1
        + int(
            buyer.buyer_verification_status.casefold()
            in {"pending", "pending verification"}
        )
        + int(buyer.geocoding_status.casefold() != "success")
    )
    content_height = max(
        618,
        actions_top + action_row_count * 34 + (action_row_count - 1) * 6 + 12,
    )
    return ft.Stack(
        width=FRAME_WIDTH * scale,
        height=FRAME_HEIGHT * scale,
        clip_behavior=ft.ClipBehavior.HARD_EDGE,
        controls=[
            *common.mobile_brand(scale),
            _back_button(scale, on_back),
            ft.Container(
                left=15 * scale,
                top=160 * scale,
                width=363 * scale,
                height=618 * scale,
                bgcolor="#4D0A0C07",
                border=ft.Border.all(scale, ft.Colors.with_opacity(0.15, "#FFFFFF")),
                border_radius=40 * scale,
                blur=ft.Blur(13 * scale, 13 * scale),
                shadow=common.shadow(scale, blur=10, offset_y=7),
                content=ft.Column(
                    expand=True,
                    scroll=ft.ScrollMode.AUTO,
                    controls=[
                        ft.Container(
                            width=363 * scale,
                            height=content_height * scale,
                            content=ft.Stack(
                                width=363 * scale,
                                height=content_height * scale,
                                controls=[
                                    ft.Container(
                                        left=16 * scale,
                                        top=9 * scale,
                                        width=331 * scale,
                                        height=48 * scale,
                                        content=_heading(scale, compact=True),
                                    ),
                                    ft.Container(
                                        left=33 * scale,
                                        top=64 * scale,
                                        width=297 * scale,
                                        height=80 * scale,
                                        content=_buyer_summary(scale, buyer, compact=True),
                                    ),
                                    ft.Container(left=16 * scale, top=154 * scale, width=331 * scale, content=cards[0]),
                                    ft.Container(left=16 * scale, top=313 * scale, width=331 * scale, content=cards[1]),
                                    ft.Container(left=16 * scale, top=418 * scale, width=331 * scale, content=cards[2]),
                                    ft.Container(
                                        left=24 * scale,
                                        top=actions_top * scale,
                                        width=315 * scale,
                                        content=_actions(
                                            scale,
                                            buyer,
                                            on_edit,
                                            on_deactivate,
                                            on_approve_verification,
                                            on_reject_verification,
                                            on_retry_geocoding,
                                        ),
                                    ),
                                ],
                            ),
                        )
                    ],
                ),
            ),
            ft.Container(
                left=(FRAME_WIDTH - 297) / 2 * scale,
                top=782 * scale,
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
    buyer: AdminBuyer,
    *,
    on_back: Callable[[ft.ControlEvent], None] | None = None,
    on_edit: Callable[[ft.ControlEvent], None] | None = None,
    on_deactivate: Callable[[ft.ControlEvent], None] | None = None,
    on_approve_verification: Callable[[ft.ControlEvent], None] | None = None,
    on_reject_verification: Callable[[ft.ControlEvent], None] | None = None,
    on_retry_geocoding: Callable[[ft.ControlEvent], None] | None = None,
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
    panel_width = min(content_width - 40 * scale, 1050 * scale)
    panel_height = min(height - 145 * scale, 610 * scale)
    panel = ft.Container(
        left=(width - panel_width) / 2,
        top=116 * scale,
        width=panel_width,
        height=panel_height,
        bgcolor="#4D0A0C07",
        border=ft.Border.all(scale, ft.Colors.with_opacity(0.15, "#FFFFFF")),
        border_radius=40 * scale,
        blur=ft.Blur(13 * scale, 13 * scale),
        shadow=common.shadow(scale, blur=10, offset_y=7),
        padding=20 * scale,
        content=ft.Column(
            expand=True,
            scroll=ft.ScrollMode.AUTO,
            horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
            spacing=10 * scale,
            controls=[
                _heading(scale),
                _buyer_summary(scale, buyer),
                *_buyer_cards(scale, buyer),
                _actions(scale, buyer, on_edit, on_deactivate,
                         on_approve_verification, on_reject_verification,
                         on_retry_geocoding),
            ],
        ),
    )
    return ft.Stack(
        width=width,
        height=height,
        clip_behavior=ft.ClipBehavior.NONE,
        controls=[
            ft.Container(left=side, top=17 * scale, width=content_width, content=header),
            _back_button(scale, on_back),
            panel,
        ],
    )

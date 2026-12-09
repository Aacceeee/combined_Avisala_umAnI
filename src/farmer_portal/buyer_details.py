from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path

import flet as ft
from . import ai_assistant as assistant
from . import buyer_screen_common as screen_common


MOBILE_BREAKPOINT = 720
PALAY_IMAGE = "harvest_details/palay_thumbnail.png"


@dataclass(frozen=True)
class Buyer:
    name: str
    location: str
    distance: str
    payment: str
    price: str
    accepted_quantity: str
    payment_description: str
    description: str
    status: str
    last_confirmed: str
    phone_number: str
    verified: bool = True
    buyer_profile_id: str | None = None
    offer_id: str | None = None
    business_type: str = ""
    requirements: str = ""
    buyer_verification_status: str | None = None
    is_active: bool | None = None
    offer_verification_status: str | None = None
    is_current: bool | None = None
    is_sample: bool = True
    latitude: float | None = None
    longitude: float | None = None
    geocoding_status: str | None = None
    distance_km: float | None = None
    price_per_kg: Decimal | float | int | None = None
    comparison_rank: int | None = None
    comparison_score: float | None = None


BUYERS = (
    Buyer(
        name="ABC Traders",
        location="Pili, Camarines Sur",
        distance="2.4 km",
        payment="Cash upon weighing",
        price="₱23.50 / kg",
        accepted_quantity="Up to 2,000 kg",
        payment_description=(
            "Payment is made after the palay has been weighed and the "
            "accepted quantity is confirmed."
        ),
        description=(
            "A sample profile for a local rice buyer. Business details and "
            "verification status are illustrative."
        ),
        status="Active",
        last_confirmed="Nov 10, 2026",
        phone_number="09123456789",
    ),
    Buyer(
        name="DEF Traders",
        location="Nabua, Camarines Sur",
        distance="10 km",
        payment="Bank Transfer",
        price="₱22.80 / kg",
        accepted_quantity="Up to 1,500 kg",
        payment_description=(
            "Example payment details. Confirm the final terms directly "
            "before completing a transaction."
        ),
        description=(
            "A sample buyer profile shown to demonstrate the details layout."
        ),
        status="Active",
        last_confirmed="Nov 08, 2026",
        phone_number="09123456780",
    ),
    Buyer(
        name="GHI Traders",
        location="Iriga City, Camarines Sur",
        distance="12 km",
        payment="Cash after delivery",
        price="₱22.25 / kg",
        accepted_quantity="Up to 1,200 kg",
        payment_description=(
            "Example payment details. Confirm timing and accepted quantity "
            "before arranging delivery."
        ),
        description=(
            "A sample local buyer profile for the comparison screen preview."
        ),
        status="Active",
        last_confirmed="Nov 05, 2026",
        phone_number="09123456781",
    ),
)


def _sample_badge(scale: float) -> ft.Container:
    return ft.Container(
        bgcolor="#E7EFDF",
        border_radius=14 * scale,
        padding=ft.Padding.symmetric(
            horizontal=8 * scale,
            vertical=4 * scale,
        ),
        content=ft.Text(
            "SAMPLE DATA",
            size=9 * scale,
            color="#265304",
            font_family="Inter",
            weight=ft.FontWeight.W_800,
            no_wrap=True,
        ),
    )


def _detail_heading(
    scale: float,
    title: str,
    icon: ft.Icons,
    *,
    compact: bool = False,
) -> ft.Row:
    return ft.Row(
        spacing=9 * scale,
        vertical_alignment=ft.CrossAxisAlignment.CENTER,
        controls=[
            ft.Icon(icon, size=(20 if compact else 22) * scale, color="#347500"),
            ft.Text(
                title,
                size=(15 if compact else 17) * scale,
                color="#043108",
                font_family="Inter",
                weight=ft.FontWeight.W_800,
            ),
        ],
    )


def _buyer_profile_card(
    scale: float,
    buyer: Buyer,
    *,
    desktop: bool,
    allow_wrapping: bool = False,
) -> ft.Container:
    image_size = (108 if desktop else 70) * scale
    supplemental_content: list[ft.Control] = []
    if buyer.is_sample:
        supplemental_content.append(
            ft.Text(
                (
                    buyer.description
                    if desktop
                    else "Sample profile · verification illustrative."
                ),
                size=(13 if desktop else 10) * scale,
                color="#545954",
                font_family="Inter",
                text_align=ft.TextAlign.CENTER,
                max_lines=(
                    None
                    if allow_wrapping
                    else (2 if desktop else 1)
                ),
            )
        )
    elif buyer.business_type:
        supplemental_content.append(
            ft.Row(
                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                controls=[
                    ft.Text(
                        "Business type",
                        size=(13 if desktop else 10) * scale,
                        color="#545954",
                        font_family="Inter",
                    ),
                    ft.Text(
                        buyer.business_type,
                        size=(13 if desktop else 11) * scale,
                        color="#043108",
                        font_family="Inter",
                        weight=ft.FontWeight.W_700,
                        text_align=ft.TextAlign.RIGHT,
                        expand=allow_wrapping,
                        no_wrap=not allow_wrapping,
                    ),
                ],
            )
        )
    return ft.Container(
        bgcolor="#D9D9D9",
        border_radius=16 * scale,
        padding=(16 if desktop else 12) * scale,
        shadow=assistant.shadow(scale),
        content=ft.Column(
            spacing=(8 if desktop else 6) * scale,
            controls=[
                ft.Row(
                    spacing=16 * scale,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    controls=[
                        ft.Image(
                            src=PALAY_IMAGE,
                            width=image_size,
                            height=image_size,
                            fit=ft.BoxFit.COVER,
                            border_radius=14 * scale,
                        ),
                        ft.Column(
                            expand=True,
                            spacing=6 * scale,
                            controls=[
                                ft.Text(
                                    buyer.name,
                                    size=(24 if desktop else 17) * scale,
                                    color="#043108",
                                    font_family="Inter",
                                    weight=ft.FontWeight.W_800,
                                    max_lines=None if allow_wrapping else 1,
                                    overflow=(
                                        None
                                        if allow_wrapping
                                        else ft.TextOverflow.ELLIPSIS
                                    ),
                                ),
                                ft.Container(
                                    bgcolor="#A2E66C",
                                    border_radius=14 * scale,
                                    padding=ft.Padding.symmetric(
                                        horizontal=10 * scale,
                                        vertical=5 * scale,
                                    ),
                                    content=ft.Row(
                                        spacing=6 * scale,
                                        controls=[
                                            ft.Icon(
                                                ft.Icons.VERIFIED,
                                                size=16 * scale,
                                                color="#265304",
                                            ),
                                            ft.Text(
                                                (
                                                    "Verified Buyer · sample"
                                                    if buyer.is_sample
                                                    else "Verified Buyer"
                                                ),
                                                size=11 * scale,
                                                color="#043108",
                                                font_family="Inter",
                                                weight=ft.FontWeight.W_700,
                                                no_wrap=True,
                                            ),
                                        ],
                                    ),
                                ),
                                ft.Row(
                                    spacing=7 * scale,
                                    controls=[
                                        ft.Icon(
                                            ft.Icons.LOCATION_ON,
                                            size=19 * scale,
                                            color="#347500",
                                        ),
                                        ft.Text(
                                            buyer.location,
                                            size=(14 if desktop else 12) * scale,
                                            color="#31562C",
                                            font_family="Inter",
                                            expand=allow_wrapping,
                                            max_lines=(
                                                None if allow_wrapping else 2
                                            ),
                                        ),
                                    ],
                                ),
                            ],
                        ),
                    ],
                ),
                *supplemental_content,
            ],
        ),
    )


def _offer_card(
    scale: float,
    buyer: Buyer,
    *,
    compact: bool = False,
    allow_wrapping: bool = False,
) -> ft.Container:
    return ft.Container(
        bgcolor="#D9D9D9",
        border_radius=16 * scale,
        padding=(10 if compact else 14) * scale,
        shadow=assistant.shadow(scale),
        content=ft.Column(
            spacing=(4 if compact else 8) * scale,
            controls=[
                _detail_heading(
                    scale,
                    "Offer Details",
                    ft.Icons.RECEIPT_LONG,
                    compact=compact,
                ),
                ft.Row(
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    controls=[
                        ft.Column(
                            expand=True,
                            spacing=4 * scale,
                            controls=[
                                ft.Text(
                                    "Offered Price",
                                    size=(11 if compact else 12) * scale,
                                    color="#31562C",
                                    font_family="Inter",
                                ),
                                ft.Text(
                                    buyer.price,
                                    size=(
                                        18 if compact else 21
                                    ) * scale,
                                    color="#043108",
                                    font_family="Inter",
                                    weight=ft.FontWeight.W_800,
                                    max_lines=None if allow_wrapping else 1,
                                ),
                            ],
                        ),
                        ft.Container(
                            width=1 * scale,
                            height=44 * scale,
                            bgcolor="#92A68A",
                        ),
                        ft.Column(
                            expand=True,
                            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                            spacing=4 * scale,
                            controls=[
                                ft.Text(
                                    "Accepted Quantity",
                                    size=(11 if compact else 12) * scale,
                                    color="#31562C",
                                    font_family="Inter",
                                    text_align=ft.TextAlign.CENTER,
                                ),
                                ft.Text(
                                    buyer.accepted_quantity,
                                    size=(
                                        16 if compact else 18
                                    ) * scale,
                                    color="#043108",
                                    font_family="Inter",
                                    weight=ft.FontWeight.W_800,
                                    text_align=ft.TextAlign.CENTER,
                                    max_lines=None if allow_wrapping else 1,
                                ),
                            ],
                        ),
                    ],
                ),
            ],
        ),
    )


def _payment_requirements_card(
    scale: float,
    buyer: Buyer,
    *,
    compact: bool = False,
    allow_wrapping: bool = False,
) -> ft.Container:
    sections: list[ft.Control] = [
        _detail_heading(
            scale,
            "Payment Conditions",
            ft.Icons.PAYMENT,
            compact=compact,
        ),
        ft.Text(
            buyer.payment,
            size=(16 if compact else 19) * scale,
            color="#043108",
            font_family="Inter",
            weight=ft.FontWeight.W_800,
        ),
    ]
    if buyer.is_sample or buyer.payment_description:
        sections.append(
            ft.Text(
                (
                    "Sample terms; confirm details before trading."
                    if compact and buyer.is_sample
                    else buyer.payment_description
                ),
                size=(10 if compact else 12) * scale,
                color="#545954",
                font_family="Inter",
                max_lines=(
                    1 if compact else (None if allow_wrapping else 3)
                ),
            )
        )
    if buyer.requirements:
        sections.extend(
            [
                ft.Container(
                    height=1 * scale,
                    bgcolor="#B8C9B0",
                    margin=ft.Margin.symmetric(vertical=4 * scale),
                ),
                _detail_heading(
                    scale,
                    "Quality Requirements",
                    ft.Icons.INFO,
                    compact=compact,
                ),
                ft.Text(
                    buyer.requirements,
                    size=(11 if compact else 13) * scale,
                    color="#545954",
                    font_family="Inter",
                ),
            ]
        )

    return ft.Container(
        bgcolor="#D9D9D9",
        border_radius=16 * scale,
        padding=(10 if compact else 14) * scale,
        shadow=assistant.shadow(scale),
        content=ft.Column(
            spacing=(6 if compact else 10) * scale,
            controls=[
                *sections,
            ],
        ),
    )


def _distance_card(
    scale: float,
    buyer: Buyer,
    *,
    compact: bool = False,
) -> ft.Container:
    return ft.Container(
        bgcolor="#D9D9D9",
        border_radius=16 * scale,
        padding=(8 if compact else 14) * scale,
        shadow=assistant.shadow(scale),
        content=ft.Row(
            spacing=10 * scale,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            controls=[
                ft.Column(
                    expand=True,
                    spacing=(1 if compact else 4) * scale,
                    controls=[
                        ft.Row(
                            spacing=6 * scale,
                            vertical_alignment=ft.CrossAxisAlignment.CENTER,
                            controls=[
                                ft.Icon(
                                    ft.Icons.LOCATION_ON,
                                    size=(20 if compact else 23) * scale,
                                    color="#347500",
                                ),
                                ft.Text(
                                    "Distance",
                                    size=(12 if compact else 15) * scale,
                                    color="#043108",
                                    font_family="Inter",
                                    weight=ft.FontWeight.W_800,
                                ),
                            ],
                        ),
                        ft.Text(
                            buyer.distance,
                            size=(18 if compact else 23) * scale,
                            color="#043108",
                            font_family="Inter",
                            weight=ft.FontWeight.W_800,
                            style=ft.TextStyle(shadow=assistant.shadow(scale)),
                        ),
                        ft.Text(
                            "from your location",
                            size=(10 if compact else 12) * scale,
                            color="#545954",
                            font_family="Inter",
                            style=ft.TextStyle(shadow=assistant.shadow(scale)),
                        ),
                    ],
                ),
                ft.Container(
                    width=(100 if compact else 128) * scale,
                    height=(40 if compact else 46) * scale,
                    content=ft.Stack(
                        width=(100 if compact else 128) * scale,
                        height=(40 if compact else 46) * scale,
                        controls=[
                            ft.Icon(
                                ft.Icons.HOME,
                                left=0,
                                top=(17 if compact else 23) * scale,
                                size=19 * scale,
                                color="#347500",
                            ),
                            *[
                                ft.Container(
                                    left=(27 + index * 12) * scale,
                                    top=(31 - index * 4) * scale,
                                    width=7 * scale,
                                    height=2 * scale,
                                    bgcolor="#265304",
                                    border_radius=1 * scale,
                                )
                                for index in range(5)
                            ],
                            ft.Icon(
                                ft.Icons.LOCATION_ON,
                                left=(78 if compact else 106) * scale,
                                top=0,
                                size=24 * scale,
                                color="#347500",
                            ),
                        ],
                    ),
                ),
            ],
        ),
    )


def _status_card(
    scale: float,
    buyer: Buyer,
    *,
    compact: bool = False,
    allow_wrapping: bool = False,
) -> ft.Container:
    return ft.Container(
        bgcolor="#D9D9D9",
        border_radius=16 * scale,
        padding=(8 if compact else 14) * scale,
        shadow=assistant.shadow(scale),
        content=ft.Row(
            spacing=(8 if compact else 10) * scale,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            controls=[
                ft.Icon(
                    ft.Icons.VERIFIED_USER,
                    size=(23 if compact else 26) * scale,
                    color="#347500",
                ),
                ft.Column(
                    expand=True,
                    spacing=(2 if compact else 4) * scale,
                    controls=[
                        ft.Text(
                            "Offer Status",
                            size=(12 if compact else 15) * scale,
                            color="#043108",
                            font_family="Inter",
                            weight=ft.FontWeight.W_800,
                        ),
                        ft.Row(
                            spacing=(7 if compact else 9) * scale,
                            vertical_alignment=ft.CrossAxisAlignment.CENTER,
                            controls=[
                                ft.Container(
                                    bgcolor="#A2E66C",
                                    border_radius=18 * scale,
                                    padding=ft.Padding.symmetric(
                                        horizontal=10 * scale,
                                        vertical=(3 if compact else 4) * scale,
                                    ),
                                    content=ft.Row(
                                        spacing=5 * scale,
                                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                                        controls=[
                                            ft.Container(
                                                width=7 * scale,
                                                height=7 * scale,
                                                bgcolor="#347500",
                                                border_radius=3.5 * scale,
                                            ),
                                            ft.Text(
                                                buyer.status,
                                                size=(10 if compact else 13)
                                                * scale,
                                                color="#265304",
                                                font_family="Inter",
                                                weight=ft.FontWeight.W_700,
                                                no_wrap=not allow_wrapping,
                                            ),
                                        ],
                                    ),
                                ),
                                *(
                                    [
                                        ft.Container(
                                            width=1 * scale,
                                            height=(18 if compact else 22)
                                            * scale,
                                            bgcolor="#9A9A94",
                                        ),
                                        ft.Text(
                                            f"For ex: Last Confirmed: "
                                            f"{buyer.last_confirmed}",
                                            expand=True,
                                            size=(9 if compact else 11)
                                            * scale,
                                            color="#545954",
                                            font_family="Inter",
                                            no_wrap=not allow_wrapping,
                                            overflow=(
                                                None
                                                if allow_wrapping
                                                else ft.TextOverflow.ELLIPSIS
                                            ),
                                        ),
                                    ]
                                    if buyer.last_confirmed
                                    else []
                                ),
                            ],
                        ),
                    ],
                ),
            ],
        ),
    )


def _contact_button(
    scale: float,
    on_contact: Callable[[ft.ControlEvent], None],
    *,
    width: float,
) -> ft.Container:
    return ft.Container(
        width=width,
        height=50 * scale,
        bgcolor="#265304",
        border=ft.Border.all(scale, "#FFFFFF"),
        border_radius=16 * scale,
        alignment=ft.Alignment.CENTER,
        shadow=assistant.shadow(scale, blur=8, offset_y=4),
        on_click=on_contact,
        content=ft.Row(
            alignment=ft.MainAxisAlignment.CENTER,
            spacing=10 * scale,
            controls=[
                ft.Icon(
                    ft.Icons.PHONE,
                    size=21 * scale,
                    color="#FFFFFF",
                ),
                ft.Text(
                    "Contact Buyer",
                    size=17 * scale,
                    color="#FFFFFF",
                    font_family="Inter",
                    weight=ft.FontWeight.W_700,
                    no_wrap=True,
                ),
            ],
        ),
    )


def mobile_screen(
    scale: float,
    buyer: Buyer,
    on_back: Callable[[ft.ControlEvent], None],
    on_contact: Callable[[ft.ControlEvent], None],
    on_settings: Callable[[ft.ControlEvent], None] | None = None,
    on_home: Callable[[ft.ControlEvent], None] | None = None,
) -> ft.Stack:
    panel_width = 363 * scale
    panel_height = 590 * scale
    return ft.Stack(
        width=screen_common.FRAME_WIDTH * scale,
        height=screen_common.FRAME_HEIGHT * scale,
        clip_behavior=ft.ClipBehavior.HARD_EDGE,
        controls=[
            ft.Container(
                left=12 * scale,
                top=62 * scale,
                width=42 * scale,
                height=36 * scale,
                on_click=on_back,
                content=ft.Image(
                    src=assistant.BACK_ASSET,
                    fit=ft.BoxFit.CONTAIN,
                ),
            ),
            *assistant.mobile_brand(scale),
            ft.Container(
                left=15 * scale,
                top=166 * scale,
                width=panel_width,
                height=panel_height,
                bgcolor="#4D0A0C07",
                border=ft.Border.all(scale, "#1CFFFFFF"),
                border_radius=40 * scale,
                blur=ft.Blur(12.5 * scale, 12.5 * scale),
                shadow=assistant.shadow(scale),
                padding=10 * scale,
                content=ft.Column(
                    expand=True,
                    spacing=4 * scale,
                    controls=[
                        ft.Column(
                            expand=True,
                            spacing=4 * scale,
                            scroll=ft.ScrollMode.AUTO,
                            controls=[
                                ft.Row(
                                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                                    controls=[
                                        ft.Text(
                                            "Buyer Details",
                                            size=20 * scale,
                                            color="#FFFFFF",
                                            font_family="Inter",
                                            weight=ft.FontWeight.W_800,
                                            no_wrap=True,
                                        ),
                                        *(
                                            [_sample_badge(scale)]
                                            if buyer.is_sample
                                            else []
                                        ),
                                    ],
                                ),
                                ft.Text(
                                    (
                                        "Example buyer profile and offer information."
                                        if buyer.is_sample
                                        else "Verified business profile and current offer."
                                    ),
                                    size=11 * scale,
                                    color="#FFFFFF",
                                    font_family="Inter",
                                    max_lines=2,
                                ),
                                _buyer_profile_card(scale, buyer, desktop=False),
                                _offer_card(scale, buyer, compact=True),
                                _payment_requirements_card(
                                    scale,
                                    buyer,
                                    compact=True,
                                ),
                                *(
                                    [
                                        _distance_card(
                                            scale,
                                            buyer,
                                            compact=True,
                                        )
                                    ]
                                    if buyer.distance
                                    else []
                                ),
                                _status_card(scale, buyer, compact=True),
                            ],
                        ),
                        ft.Container(
                            alignment=ft.Alignment.CENTER,
                            padding=ft.Padding.only(top=2 * scale),
                            content=_contact_button(
                                scale,
                                on_contact,
                                width=(panel_width - 30 * scale),
                            ),
                        ),
                    ],
                ),
            ),
            ft.Container(
                left=31.5 * scale,
                top=774 * scale,
                content=assistant.bottom_navigation(
                    scale,
                    active="Home",
                    on_home=on_home,
                    on_settings=on_settings,
                ),
            ),
        ],
    )


def desktop_screen(
    width: float,
    height: float,
    buyer: Buyer,
    on_back: Callable[[ft.ControlEvent], None],
    on_contact: Callable[[ft.ControlEvent], None],
    on_settings: Callable[[ft.ControlEvent], None] | None = None,
    on_home: Callable[[ft.ControlEvent], None] | None = None,
) -> ft.Stack:
    raw_scale = min(width / 1366, height / 900)
    scale = assistant.clamp(
        raw_scale,
        0.45 if width > height else 0.72,
        1.12,
    )
    compact_landscape = width > height and width < 1000
    landscape = width > height
    side_margin = assistant.clamp(width * 0.05, 28, 84)
    content_width = width - 2 * side_margin
    header = assistant.desktop_header(
        scale,
        on_back,
        on_home=on_home,
        on_settings=on_settings,
        width=1000 if compact_landscape else width,
    )
    header_height = (138 if width < 1000 and not compact_landscape else 78) * scale
    panel_top_min = 20 * scale + header_height + 20 * scale
    available_height = max(260 * scale, height - panel_top_min - 16 * scale)
    panel_width = screen_common.desktop_panel_width(
        width,
        height,
        content_width,
        scale,
    )
    panel_height_scale = (
        700
        if width >= 1000 and width > height and height < 800
        else 620
    )
    panel_height = min(panel_height_scale * scale, available_height)
    panel_top = max((height - panel_height) / 2, panel_top_min)
    panel_top = min(
        panel_top,
        max(panel_top_min, height - panel_height - 16 * scale),
    )
    details_width = panel_width - 56 * scale
    detail_column_width = (details_width - 12 * scale) / 2
    detail_sections = [
        ft.Container(
            width=details_width,
            content=ft.Row(
                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                controls=[
                    *(
                        [
                            ft.Icon(
                                ft.Icons.GROUPS,
                                size=20 * scale,
                                color="#FFFFFF",
                            )
                        ]
                        if compact_landscape
                        else []
                    ),
                    ft.Column(
                        spacing=3 * scale,
                        controls=[
                            ft.Text(
                                "Buyer Details",
                                size=28 * scale,
                                color="#FFFFFF",
                                font_family="Inter",
                                weight=ft.FontWeight.W_800,
                            ),
                            ft.Text(
                                (
                                    "Example buyer profile and offer information."
                                    if buyer.is_sample
                                    else "Verified business profile and current offer."
                                ),
                                size=14 * scale,
                                color="#FFFFFF",
                                font_family="Inter",
                            ),
                        ],
                    ),
                    *(
                        [_sample_badge(scale)]
                        if buyer.is_sample
                        else []
                    ),
                ],
            ),
        ),
        ft.Container(
            width=details_width,
            content=_buyer_profile_card(
                scale,
                buyer,
                desktop=True,
                allow_wrapping=landscape,
            ),
        ),
        ft.Container(
            width=details_width,
            content=ft.Row(
                width=details_width,
                spacing=12 * scale,
                controls=[
                    ft.Container(
                        width=detail_column_width,
                        content=_offer_card(
                            scale,
                            buyer,
                            allow_wrapping=landscape,
                        ),
                    ),
                    ft.Container(
                        width=detail_column_width,
                        content=_payment_requirements_card(
                            scale,
                            buyer,
                            allow_wrapping=landscape,
                        ),
                    ),
                ],
            ),
        ),
        ft.Container(
            width=details_width,
            content=ft.Row(
                width=details_width,
                spacing=12 * scale,
                controls=[
                    *(
                        [
                            ft.Container(
                                width=detail_column_width,
                                content=_distance_card(scale, buyer),
                            )
                        ]
                        if buyer.distance
                        else [
                            ft.Container(
                                width=details_width,
                                content=_status_card(
                                    scale,
                                    buyer,
                                    allow_wrapping=landscape,
                                ),
                            )
                        ]
                    ),
                    *(
                        [
                            ft.Container(
                                width=detail_column_width,
                                content=_status_card(
                                    scale,
                                    buyer,
                                    allow_wrapping=landscape,
                                ),
                            )
                        ]
                        if buyer.distance
                        else []
                    ),
                ],
            ),
        ),
    ]
    content = ft.Column(
        expand=True,
        spacing=8 * scale,
        controls=[
            ft.Column(
                expand=True,
                spacing=8 * scale,
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                scroll=ft.ScrollMode.AUTO,
                controls=detail_sections,
            ),
            ft.Container(
                alignment=ft.Alignment.CENTER,
                content=_contact_button(
                    scale,
                    on_contact,
                    width=270 * scale,
                ),
            ),
        ],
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
            ft.Container(
                left=(width - panel_width) / 2,
                top=panel_top,
                width=panel_width,
                height=panel_height,
                bgcolor="#4D0A0C07",
                border=ft.Border.all(
                    scale,
                    ft.Colors.with_opacity(0.14, "#FFFFFF"),
                ),
                border_radius=40 * scale,
                blur=ft.Blur(18 * scale, 18 * scale),
                clip_behavior=ft.ClipBehavior.HARD_EDGE,
                shadow=assistant.shadow(scale, blur=18, offset_y=8),
                padding=28 * scale,
                content=content,
            ),
        ],
    )


def main(page: ft.Page) -> None:
    from . import app_settings
    from . import buyer_contact

    screen_common.configure_page(page)
    buyer = BUYERS[0]
    state = {"view": "details"}

    def on_back(_event: ft.ControlEvent) -> None:
        screen_common.show_feedback(
            page,
            "Back navigation is available when this screen is opened "
            "from the buyer results.",
        )

    def show_details(_event: ft.ControlEvent | None = None) -> None:
        state["view"] = "details"
        render()

    def show_contact(_event: ft.ControlEvent | None = None) -> None:
        state["view"] = "contact"
        render()

    def show_settings(_event: ft.ControlEvent | None = None) -> None:
        state["view"] = "settings"
        render()

    def on_contact(_event: ft.ControlEvent) -> None:
        show_contact()

    def on_call(_event: ft.ControlEvent) -> None:
        screen_common.show_feedback(page, "This sample number can't place calls.")

    def on_settings_action(label: str) -> Callable[[ft.ControlEvent], None]:
        def show_preview(_event: ft.ControlEvent) -> None:
            screen_common.show_feedback(
                page,
                f"{label} is a frontend preview and isn't connected yet.",
            )

        return show_preview

    root = ft.Container(expand=True, padding=0)
    page.add(root)

    def render(_event: ft.ControlEvent | None = None) -> None:
        width = page.width or screen_common.FRAME_WIDTH
        height = page.height or screen_common.FRAME_HEIGHT
        if width < MOBILE_BREAKPOINT and height >= width:
            scale = min(
                width / screen_common.FRAME_WIDTH,
                height / screen_common.FRAME_HEIGHT,
                1.15,
            )
            if state["view"] == "contact":
                screen = buyer_contact.mobile_screen(
                    scale,
                    buyer,
                    show_details,
                    on_call,
                    show_settings,
                    show_details,
                )
            elif state["view"] == "settings":
                screen = app_settings.mobile_screen(
                    scale,
                    on_settings_action,
                    show_details,
                )
            else:
                screen = mobile_screen(
                    scale,
                    buyer,
                    on_back,
                    on_contact,
                    show_settings,
                    show_details,
                )
            layout = screen_common.mobile_background(
                width,
                height,
                scale,
                screen,
            )
        else:
            if state["view"] == "contact":
                screen = buyer_contact.desktop_screen(
                    width,
                    height,
                    buyer,
                    show_details,
                    on_call,
                    show_settings,
                    show_details,
                )
            elif state["view"] == "settings":
                screen = app_settings.desktop_screen(
                    width,
                    height,
                    on_settings_action,
                    show_details,
                )
            else:
                screen = desktop_screen(
                    width,
                    height,
                    buyer,
                    on_back,
                    on_contact,
                    show_settings,
                    show_details,
                )
            layout = screen_common.desktop_background(width, height, screen)
        root.content = layout
        page.update()

    page.on_resize = render
    render()


if __name__ == "__main__":
    ft.run(main, assets_dir=str(Path(__file__).resolve().parent / "assets"))

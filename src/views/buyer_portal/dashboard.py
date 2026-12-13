from __future__ import annotations

"""
views.buyer_portal.dashboard
----------------------
Buyer Dashboard screen matching the Buyer Dashboard Figma design:
  - umAnI brand header + 'Buyer Portal - Palay Purchasing' pill
  - Dark frosted glass container with 'Buyer Dashboard' heading
  - Business Overview card (thumbnail/placeholder, ABC Traders, Verified Buyer,
    Rice Mill - Pili, Camarines Sur, View Profile >)
  - Offer Submission Status card ('Pending Admin Verification' pill + last updated)
  - Current Purchasing Offer card (price, accepted quantity, payment, requirements)
  - 'Manage / Update Offer' CTA button
  - 3-tab Buyer bottom navigation ('Dashboard', 'Offers', 'Profile')
"""

import sys
from collections.abc import Callable
from dataclasses import dataclass, replace
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import flet as ft
from views.buyer_portal import common


FRAME_WIDTH = common.FRAME_WIDTH
FRAME_HEIGHT = common.FRAME_HEIGHT
MOBILE_BREAKPOINT = common.MOBILE_BREAKPOINT


@dataclass(frozen=True)
class PurchasingOffer:
    buying_price: str
    accepted_quantity: str
    payment_method: str
    requirements: str
    status: str
    status_note: str
    last_updated: str


@dataclass(frozen=True)
class BuyerAccount:
    business_name: str
    business_type: str
    location: str
    verification_status: str
    offer: PurchasingOffer
    thumbnail_asset: str | None = None
    contact_number: str = ""
    email: str = ""
    verification_reason: str = ""
    account_identifier: str = ""


SAMPLE_PENDING_BUYER = BuyerAccount(
    business_name="ABC Traders",
    business_type="Rice Mill",
    location="Pili, Camarines Sur",
    verification_status="Verified",
    offer=PurchasingOffer(
        buying_price="₱23.50 / kg",
        accepted_quantity="Up to 2,000 kg",
        payment_method="Cash upon weighing",
        requirements="Clean & dry palay",
        status="Pending Admin Verification",
        status_note="Visible to farmers once verified.",
        last_updated="Nov 20, 2026",
    ),
)

SAMPLE_APPROVED_BUYER = replace(
    SAMPLE_PENDING_BUYER,
    offer=replace(
        SAMPLE_PENDING_BUYER.offer,
        status="Offer Approved",
        status_note="Approved and visible to farmers.",
    ),
)

# Change this key to "approved" to preview the approved status in the app.
SAMPLE_STATUS_PREVIEW = "pending"
SAMPLE_BUYER_PREVIEWS = {
    "pending": SAMPLE_PENDING_BUYER,
    "approved": SAMPLE_APPROVED_BUYER,
}
SAMPLE_BUYER = SAMPLE_BUYER_PREVIEWS[SAMPLE_STATUS_PREVIEW]


# ---------------------------------------------------------------------------
# Cards & Controls
# ---------------------------------------------------------------------------

def _business_thumbnail(scale: float, asset: str | None, *, size: float) -> ft.Control:
    if asset:
        return ft.Image(
            src=asset,
            width=size,
            height=size,
            fit=ft.BoxFit.COVER,
            border_radius=16 * scale,
        )
    return ft.Container(
        width=size,
        height=size,
        bgcolor="#4B4E4B",
        border_radius=16 * scale,
        alignment=ft.Alignment.CENTER,
        content=ft.Icon(
            ft.Icons.IMAGE,
            size=size * 0.62,
            color="#D9D9D9",
        ),
    )


def _verification_badge(
    scale: float,
    status: str,
    *,
    compact: bool = False,
) -> ft.Container:
    if status == "Verified":
        label, bgcolor, foreground, icon = (
            "Verified", "#A2E66C", "#043108", ft.Icons.VERIFIED
        )
    elif status == "Rejected":
        label, bgcolor, foreground, icon = (
            "Rejected", "#FFD1D1", "#B00000", ft.Icons.CANCEL
        )
    else:
        label, bgcolor, foreground, icon = (
            "Pending Verification", "#F2D27B", "#4B3600", ft.Icons.HOURGLASS_TOP
        )
    return ft.Container(
        bgcolor=bgcolor,
        border_radius=16 * scale,
        padding=ft.Padding.symmetric(
            horizontal=(8 if compact else 10) * scale,
            vertical=(3 if compact else 4) * scale,
        ),
        shadow=common.shadow(scale, blur=3, offset_y=2),
        content=ft.Row(
            tight=True,
            spacing=4 * scale,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            controls=[
                ft.Icon(
                    icon,
                    size=(12 if compact else 14) * scale,
                    color=foreground,
                ),
                ft.Text(
                    label,
                    size=(9 if compact else 11) * scale,
                    color=foreground,
                    font_family="Inter",
                    weight=ft.FontWeight.W_700,
                    no_wrap=True,
                ),
            ],
        ),
    )


def _business_overview_card(
    scale: float,
    buyer: BuyerAccount,
    on_view_profile: Callable[[ft.ControlEvent], None] | None,
    *,
    compact: bool = False,
) -> ft.Container:
    thumb_size = (68 if compact else 82) * scale
    return ft.Container(
        bgcolor="#D9D9D9",
        border_radius=24 * scale,
        padding=ft.Padding.symmetric(
            horizontal=(11 if compact else 16) * scale,
            vertical=(10 if compact else 14) * scale,
        ),
        shadow=common.shadow(scale, blur=6),
        content=ft.Row(
            spacing=(11 if compact else 14) * scale,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            controls=[
                _business_thumbnail(scale, buyer.thumbnail_asset, size=thumb_size),
                ft.Column(
                    expand=True,
                    spacing=(3 if compact else 5) * scale,
                    controls=[
                        ft.Text(
                            "Business Overview",
                            size=(12 if compact else 14) * scale,
                            color="#043108",
                            font_family="Inter",
                            weight=ft.FontWeight.W_500,
                            no_wrap=True,
                        ),
                        ft.Row(
                            spacing=6 * scale,
                            vertical_alignment=ft.CrossAxisAlignment.CENTER,
                            wrap=True,
                            controls=[
                                ft.Text(
                                    buyer.business_name,
                                    size=(15 if compact else 19) * scale,
                                    color="#043108",
                                    font_family="Inter",
                                    weight=ft.FontWeight.W_800,
                                    no_wrap=True,
                                ),
                                _verification_badge(
                                    scale, buyer.verification_status, compact=compact
                                ),
                            ],
                        ),
                        ft.Text(
                            f"{buyer.business_type} – {buyer.location}",
                            size=(11 if compact else 13) * scale,
                            color="#31562C",
                            font_family="Inter",
                            no_wrap=True,
                            overflow=ft.TextOverflow.ELLIPSIS,
                        ),
                        common.add_click_feedback(
                            ft.Container(
                                alignment=ft.Alignment.CENTER_RIGHT,
                                on_click=on_view_profile,
                                content=ft.Row(
                                    alignment=ft.MainAxisAlignment.END,
                                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                                    spacing=2 * scale,
                                    controls=[
                                        ft.Text(
                                            "View Profile",
                                            size=(11 if compact else 13) * scale,
                                            color="#043108",
                                            font_family="Inter",
                                            weight=ft.FontWeight.W_600,
                                            no_wrap=True,
                                        ),
                                        ft.Icon(
                                            ft.Icons.CHEVRON_RIGHT,
                                            size=(15 if compact else 17) * scale,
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


def _offer_status_card(
    scale: float,
    offer: PurchasingOffer,
    *,
    compact: bool = False,
) -> ft.Container:
    status_key = offer.status.strip().lower()
    if status_key in {"pending", "pending admin verification"}:
        status_label = "Pending Admin Verification"
        pill_bg = "#E2C167"
        pill_fg = "#2F2202"
        default_message = (
            "Awaiting admin verification. Farmers can view the offer once approved."
        )
    elif status_key in {"approved", "offer approved", "verified"}:
        status_label = "Offer Approved"
        pill_bg = "#A2E66C"
        pill_fg = "#043108"
        default_message = "Approved and visible to farmers."
    elif status_key == "needs confirmation":
        status_label = "Needs Confirmation"
        pill_bg = "#F4D58C"
        pill_fg = "#704900"
        default_message = offer.status_note.strip()
    elif status_key == "not submitted":
        status_label = "Not Submitted"
        pill_bg = "#D9D9D9"
        pill_fg = "#434543"
        default_message = "Submit a purchasing offer to begin admin verification."
    else:
        status_label = offer.status.strip() or "Status unavailable"
        pill_bg = "#D9D9D9"
        pill_fg = "#31562C"
        default_message = "Status details are not available."

    status_message = (
        default_message
        if status_key in {
            "pending",
            "pending admin verification",
            "approved",
            "offer approved",
            "verified",
        }
        else offer.status_note.strip() or default_message
    )
    return ft.Container(
        bgcolor="#D9D9D9",
        border_radius=24 * scale,
        padding=ft.Padding.symmetric(
            horizontal=(13 if compact else 16) * scale,
            vertical=(10 if compact else 14) * scale,
        ),
        shadow=common.shadow(scale, blur=6),
        content=ft.Column(
            spacing=(5 if compact else 8) * scale,
            horizontal_alignment=ft.CrossAxisAlignment.START,
            controls=[
                ft.Text(
                    "Offer Submission Status",
                    size=(14 if compact else 17) * scale,
                    color="#043108",
                    font_family="Inter",
                    weight=ft.FontWeight.W_500,
                    no_wrap=True,
                ),
                ft.Container(
                    bgcolor=pill_bg,
                    border_radius=16 * scale,
                    padding=ft.Padding.symmetric(
                        horizontal=(10 if compact else 12) * scale,
                        vertical=(3 if compact else 5) * scale,
                    ),
                    shadow=common.shadow(scale, blur=3, offset_y=2),
                    content=ft.Text(
                        status_label,
                        size=(10 if compact else 12) * scale,
                        color=pill_fg,
                        font_family="Inter",
                        weight=ft.FontWeight.W_700,
                        no_wrap=True,
                    ),
                ),
                ft.Text(
                    f"Last Updated: {offer.last_updated} – {status_message}",
                    size=(10 if compact else 12) * scale,
                    color="#31562C",
                    font_family="Inter",
                    max_lines=2,
                ),
            ],
        ),
    )


def _offer_row(
    scale: float,
    label: str,
    value: str,
    *,
    compact: bool = False,
    bold_value: bool = False,
) -> ft.Row:
    text_size = (12 if compact else 15) * scale
    return ft.Row(
        spacing=4 * scale,
        vertical_alignment=ft.CrossAxisAlignment.CENTER,
        controls=[
            ft.Text(
                f"{label}: ",
                size=text_size,
                color="#043108",
                font_family="Inter",
                weight=ft.FontWeight.W_500,
                no_wrap=True,
            ),
            ft.Text(
                value,
                expand=True,
                size=text_size,
                color="#043108",
                font_family="Inter",
                weight=ft.FontWeight.W_800 if bold_value else ft.FontWeight.W_500,
                no_wrap=True,
                overflow=ft.TextOverflow.ELLIPSIS,
            ),
        ],
    )


def _current_offer_card(
    scale: float,
    offer: PurchasingOffer,
    *,
    compact: bool = False,
) -> ft.Container:
    return ft.Container(
        bgcolor="#D9D9D9",
        border_radius=24 * scale,
        padding=ft.Padding.symmetric(
            horizontal=(13 if compact else 16) * scale,
            vertical=(10 if compact else 16) * scale,
        ),
        shadow=common.shadow(scale, blur=6),
        content=ft.Column(
            spacing=(3 if compact else 8) * scale,
            controls=[
                ft.Text(
                    "Current Purchasing Offer",
                    size=(14 if compact else 17) * scale,
                    color="#043108",
                    font_family="Inter",
                    weight=ft.FontWeight.W_500,
                    no_wrap=True,
                ),
                _offer_row(
                    scale,
                    "Buying Price",
                    offer.buying_price,
                    compact=compact,
                    bold_value=True,
                ),
                _offer_row(
                    scale,
                    "Accepted Quantity",
                    offer.accepted_quantity,
                    compact=compact,
                ),
                _offer_row(
                    scale,
                    "Payment Method",
                    offer.payment_method,
                    compact=compact,
                ),
                _offer_row(
                    scale,
                    "Requirements",
                    offer.requirements,
                    compact=compact,
                ),
            ],
        ),
    )


def _manage_offer_button(
    scale: float,
    on_click: Callable[[ft.ControlEvent], None] | None,
    *,
    width: float,
) -> ft.Container:
    return common.add_click_feedback(
        ft.Container(
            width=width,
            height=44 * scale,
            bgcolor="#265304",
            border=ft.Border.all(scale, "#FFFFFF"),
            border_radius=24 * scale,
            alignment=ft.Alignment.CENTER,
            shadow=common.shadow(scale, blur=8, offset_y=4),
            on_click=on_click,
            content=ft.Row(
                alignment=ft.MainAxisAlignment.CENTER,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                spacing=8 * scale,
                controls=[
                    ft.Text(
                        "Manage / Update Offer",
                        size=14 * scale,
                        color="#FFFFFF",
                        font_family="Inter",
                        weight=ft.FontWeight.W_700,
                        no_wrap=True,
                    ),
                    ft.Icon(
                        ft.Icons.EDIT,
                        size=17 * scale,
                        color="#FFFFFF",
                    ),
                ],
            ),
        ),
        hover_color="#367026",
        accent_color="#B7F05B",
    )


def _dashboard_heading(scale: float, *, compact: bool = False) -> ft.Row:
    return ft.Row(
        spacing=10 * scale,
        vertical_alignment=ft.CrossAxisAlignment.CENTER,
        controls=[
            ft.Icon(
                ft.Icons.GROUPS,
                size=(28 if compact else 32) * scale,
                color="#FFFFFF",
            ),
            ft.Column(
                expand=True,
                spacing=1 * scale,
                controls=[
                    ft.Text(
                        "Buyer Dashboard",
                        size=(19 if compact else 26) * scale,
                        color="#FFFFFF",
                        font_family="Inter",
                        weight=ft.FontWeight.W_800,
                        no_wrap=True,
                    ),
                    ft.Text(
                        "Manage your purchasing offers and business profile.",
                        size=(10 if compact else 14) * scale,
                        color="#FFFFFF",
                        font_family="Inter",
                        max_lines=2,
                    ),
                ],
            ),
        ],
    )


def _pending_verification_panel(scale: float, buyer: BuyerAccount, on_logout, on_dashboard=None) -> ft.Container:
    rejected = buyer.verification_status == "Rejected"
    title = "Buyer Account Rejected" if rejected else "Buyer Verification Pending"
    message = (
        buyer.verification_reason
        or "Your account was rejected by an administrator. Contact umAnI support for assistance."
        if rejected
        else "Your account is awaiting administrator review. You can view your dashboard now; offer submissions and farmer comparison eligibility become available after approval."
    )
    return ft.Container(
        width=363 * scale,
        padding=20 * scale,
        bgcolor="#4D0A0C07",
        border=ft.Border.all(scale, "#1CFFFFFF"),
        border_radius=36 * scale,
        blur=ft.Blur(12.5 * scale, 12.5 * scale),
        shadow=common.shadow(scale),
        content=ft.Column(
            tight=True,
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            spacing=12 * scale,
            controls=[
                ft.Icon(
                    ft.Icons.CANCEL if rejected else ft.Icons.HOURGLASS_TOP,
                    size=38 * scale,
                    color="#FFD1D1" if rejected else "#F2C75C",
                ),
                ft.Text(title, size=22 * scale, color="#FFFFFF",
                        font_family="Inter", weight=ft.FontWeight.W_800, text_align=ft.TextAlign.CENTER),
                ft.Text(buyer.business_name, size=16 * scale, color="#FFFFFF", font_family="Inter",
                        weight=ft.FontWeight.W_700, text_align=ft.TextAlign.CENTER),
                ft.Text(message,
                        size=13 * scale, color="#FFFFFF", font_family="Inter", text_align=ft.TextAlign.CENTER),
                ft.Container(width=180 * scale, height=40 * scale, bgcolor="#EEEFE1",
                             border_radius=24 * scale, alignment=ft.Alignment.CENTER,
                             on_click=on_dashboard,
                             content=ft.Text("Back to Dashboard", size=14 * scale, color="#173D12",
                                             font_family="Inter", weight=ft.FontWeight.W_700)),
                ft.TextButton("Log Out", on_click=on_logout,
                              style=ft.ButtonStyle(color="#FFFFFF")),
            ],
        ),
    )


def pending_verification_mobile(scale: float, buyer: BuyerAccount, *, on_logout=None, on_dashboard=None) -> ft.Stack:
    panel = _pending_verification_panel(scale, buyer, on_logout, on_dashboard)
    return ft.Stack(
        width=FRAME_WIDTH * scale, height=FRAME_HEIGHT * scale,
        clip_behavior=ft.ClipBehavior.HARD_EDGE,
        controls=[
            *common.mobile_brand(scale),
            ft.Container(left=(FRAME_WIDTH - 363) / 2 * scale, top=240 * scale, content=panel),
        ],
    )


def pending_verification_desktop(width: float, height: float, buyer: BuyerAccount, *, on_logout=None, on_dashboard=None) -> ft.Stack:
    scale = common.clamp(min(width / 1366, height / 900), 0.78, 1.15)
    side = common.clamp(width * 0.05, 30, 84)
    content_width = width - 2 * side
    panel = _pending_verification_panel(scale, buyer, on_logout, on_dashboard)
    return ft.Stack(
        width=width, height=height, clip_behavior=ft.ClipBehavior.NONE,
        controls=[
            ft.Container(left=side, top=17 * scale, width=content_width,
                         content=common.buyer_desktop_header(scale, active="Dashboard", width=content_width)),
            ft.Container(left=(width - min(content_width, 660 * scale)) / 2,
                         top=max(120 * scale, (height - 270 * scale) / 2),
                         width=min(content_width, 660 * scale), content=panel),
        ],
    )


# ---------------------------------------------------------------------------
# Mobile & Desktop layouts
# ---------------------------------------------------------------------------

def mobile_screen(
    scale: float,
    buyer: BuyerAccount,
    *,
    on_view_profile: Callable[[ft.ControlEvent], None] | None = None,
    on_manage_offer: Callable[[ft.ControlEvent], None] | None = None,
    on_dashboard: Callable[[ft.ControlEvent], None] | None = None,
    on_offers: Callable[[ft.ControlEvent], None] | None = None,
    on_profile: Callable[[ft.ControlEvent], None] | None = None,
    on_settings: Callable[[ft.ControlEvent], None] | None = None,
) -> ft.Stack:
    panel_width = 363 * scale
    panel_height = 500 * scale

    return ft.Stack(
        width=FRAME_WIDTH * scale,
        height=FRAME_HEIGHT * scale,
        clip_behavior=ft.ClipBehavior.HARD_EDGE,
        controls=[
            *common.mobile_brand(scale),
            ft.Container(
                left=0,
                top=174 * scale,
                width=FRAME_WIDTH * scale,
                alignment=ft.Alignment.CENTER,
                content=common.portal_badge(scale, compact=True),
            ),
            ft.Container(
                left=15 * scale,
                top=216 * scale,
                width=panel_width,
                height=panel_height,
                bgcolor="#4D0A0C07",
                border=ft.Border.all(scale, "#1CFFFFFF"),
                border_radius=36 * scale,
                blur=ft.Blur(12.5 * scale, 12.5 * scale),
                clip_behavior=ft.ClipBehavior.HARD_EDGE,
                shadow=common.shadow(scale),
                padding=ft.Padding.symmetric(
                    horizontal=14 * scale,
                    vertical=12 * scale,
                ),
                content=ft.Column(
                    expand=True,
                    spacing=8 * scale,
                    scroll=ft.ScrollMode.AUTO,
                    horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
                    controls=[
                        ft.Column(
                            spacing=10 * scale,
                            horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
                            controls=[
                                _dashboard_heading(scale, compact=True),
                                _business_overview_card(
                                    scale,
                                    buyer,
                                    on_view_profile,
                                    compact=True,
                                ),
                                _offer_status_card(
                                    scale,
                                    buyer.offer,
                                    compact=True,
                                ),
                                _current_offer_card(
                                    scale,
                                    buyer.offer,
                                    compact=True,
                                ),
                            ],
                        ),
                        ft.Container(
                            alignment=ft.Alignment.CENTER,
                            padding=ft.Padding.only(top=2 * scale),
                            content=_manage_offer_button(
                                scale,
                                on_manage_offer,
                                width=240 * scale,
                            ),
                        ),
                    ],
                ),
            ),
            ft.Container(
                left=21.5 * scale,
                top=763 * scale,
                content=common.buyer_bottom_navigation(
                    scale,
                    active="Dashboard",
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
    buyer: BuyerAccount,
    *,
    on_view_profile: Callable[[ft.ControlEvent], None] | None = None,
    on_manage_offer: Callable[[ft.ControlEvent], None] | None = None,
    on_dashboard: Callable[[ft.ControlEvent], None] | None = None,
    on_offers: Callable[[ft.ControlEvent], None] | None = None,
    on_profile: Callable[[ft.ControlEvent], None] | None = None,
    on_settings: Callable[[ft.ControlEvent], None] | None = None,
) -> ft.Stack:
    scale = common.clamp(min(width / 1366, height / 900), 0.72, 1.12)
    side_margin = common.clamp(width * 0.05, 28, 84)
    content_width = width - 2 * side_margin
    header = common.buyer_desktop_header(
        scale,
        active="Dashboard",
        on_dashboard=on_dashboard,
        on_offers=on_offers,
        on_profile=on_profile,
        on_settings=on_settings,
        width=width,
    )
    header_height = (138 if width < 1000 else 78) * scale
    panel_top_min = 20 * scale + header_height + 20 * scale
    available_height = max(260 * scale, height - panel_top_min - 20 * scale)
    panel_width = min(content_width, 1020 * scale)
    natural_height = (430 if width >= 960 else 580) * scale
    constrained_height = (
        available_height if natural_height > available_height else None
    )
    rendered_height = min(natural_height, available_height)
    panel_top = max((height - rendered_height) / 2, panel_top_min)
    panel_top = min(
        panel_top,
        max(panel_top_min, height - rendered_height - 20 * scale),
    )

    body: ft.Control
    if width >= 960:
        right_col_width = (panel_width - 56 * scale - 20 * scale) / 2
        body = ft.Row(
            spacing=20 * scale,
            vertical_alignment=ft.CrossAxisAlignment.START,
            controls=[
                ft.Column(
                    expand=True,
                    spacing=14 * scale,
                    horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
                    controls=[
                        _business_overview_card(scale, buyer, on_view_profile),
                        _offer_status_card(scale, buyer.offer),
                    ],
                ),
                ft.Column(
                    expand=True,
                    spacing=16 * scale,
                    horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
                    controls=[
                        _current_offer_card(scale, buyer.offer),
                        _manage_offer_button(
                            scale,
                            on_manage_offer,
                            width=right_col_width,
                        ),
                    ],
                ),
            ],
        )
    else:
        body = ft.Column(
            spacing=12 * scale,
            horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
            controls=[
                _business_overview_card(scale, buyer, on_view_profile),
                _offer_status_card(scale, buyer.offer),
                _current_offer_card(scale, buyer.offer),
                ft.Container(
                    alignment=ft.Alignment.CENTER,
                    content=_manage_offer_button(
                        scale,
                        on_manage_offer,
                        width=280 * scale,
                    ),
                ),
            ],
        )

    panel_content = ft.Column(
        spacing=18 * scale,
        scroll=ft.ScrollMode.AUTO,
        controls=[
            _dashboard_heading(scale),
            body,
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
                height=constrained_height,
                bgcolor="#4D0A0C07",
                border=ft.Border.all(
                    scale,
                    ft.Colors.with_opacity(0.14, "#FFFFFF"),
                ),
                border_radius=38 * scale,
                blur=ft.Blur(18 * scale, 18 * scale),
                clip_behavior=ft.ClipBehavior.HARD_EDGE,
                shadow=common.shadow(scale, blur=18, offset_y=8),
                padding=28 * scale,
                content=panel_content,
            ),
        ],
    )


# ---------------------------------------------------------------------------
# Standalone main
# ---------------------------------------------------------------------------

def main(page: ft.Page) -> None:
    common.configure_page(page, title="umAnI – Buyer Dashboard")
    buyer = SAMPLE_BUYER

    def on_view_profile(_event: ft.ControlEvent) -> None:
        common.show_feedback(
            page,
            "Buyer Profile screen will be added when the Figma design is ready.",
        )

    def on_manage_offer(_event: ft.ControlEvent) -> None:
        common.show_feedback(
            page,
            "Manage / Update Offer is a frontend preview.",
        )

    def on_offers(_event: ft.ControlEvent) -> None:
        common.show_feedback(
            page,
            "Buyer Offers screen will be added when the Figma design is ready.",
        )

    def on_profile(_event: ft.ControlEvent) -> None:
        common.show_feedback(
            page,
            "Buyer Profile screen will be added when the Figma design is ready.",
        )

    def on_settings(_event: ft.ControlEvent) -> None:
        common.show_feedback(page, "Settings is a frontend preview.")

    root = ft.Container(expand=True, padding=0)
    page.add(root)

    def render(_event: ft.ControlEvent | None = None) -> None:
        width = page.width or FRAME_WIDTH
        height = page.height or FRAME_HEIGHT
        if width < MOBILE_BREAKPOINT:
            scale = min(width / FRAME_WIDTH, height / FRAME_HEIGHT, common.MAX_SCALE)
            screen = mobile_screen(
                scale,
                buyer,
                on_view_profile=on_view_profile,
                on_manage_offer=on_manage_offer,
                on_offers=on_offers,
                on_profile=on_profile,
                on_settings=on_settings,
            )
            layout = common.mobile_background(width, height, scale, screen)
        else:
            screen = desktop_screen(
                width,
                height,
                buyer,
                on_view_profile=on_view_profile,
                on_manage_offer=on_manage_offer,
                on_offers=on_offers,
                on_profile=on_profile,
                on_settings=on_settings,
            )
            layout = common.desktop_background(width, height, screen)
        root.content = layout
        page.update()

    page.on_resize = render
    render()


if __name__ == "__main__":
    ft.run(main, assets_dir=str(common.ASSETS_DIR))

from __future__ import annotations

"""
views.buyer_portal.login
------------------
Buyer Login screen matching the Buyer Login Figma design:
  - Wavy-top frosted glass card with overlapping brand mark
  - 'Welcome Back!' + 'Log in to continue your umAnI account.'
  - 'Email or Username' pill input
  - 'Password' pill input with show/hide toggle
  - 'Forgot Password?' link
  - 'Sign In ->' primary action button
  - No Google sign-in and no farmer self-registration block
"""

import re
import sys
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import flet as ft
from supabase_functions.errors import FunctionsHttpError
from security.audit_logging import record_permission_denial, require_permission
from views.buyer_portal import common
from services.buyer_portal import resource_service
from services.encryption_client import (
    EncryptionServiceUnavailable,
    submit_buyer_offer_with_contact,
)
import services.validation
import services.error_handling as error_handling


FRAME_WIDTH = common.FRAME_WIDTH
FRAME_HEIGHT = common.FRAME_HEIGHT
MOBILE_BREAKPOINT = common.MOBILE_BREAKPOINT


def _parse_price_display(value: str) -> str:
    """Extract raw numeric price from display string like '₱55.00 / kg'."""
    if not isinstance(value, str):
        return "23.50"
    match = re.search(r"([\d,]+\.?\d*)", value.replace(",", ""))
    if match:
        return match.group(1)
    return "23.50"


def _parse_quantity_display(value: str) -> str:
    """Extract raw numeric quantity from display string like 'Up to 2,050 kg'."""
    if not isinstance(value, str):
        return "2000"
    match = re.search(r"([\d,]+)", value.replace(",", ""))
    if match:
        return match.group(1)
    return "2000"


@dataclass
class BuyerLoginState:
    identifier: str = ""
    password: str = ""
    password_visible: bool = False
    error_message: str = ""


# ---------------------------------------------------------------------------
# Form components
# ---------------------------------------------------------------------------

def _pill_field(
    scale: float,
    *,
    width: float,
    height: float,
    icon_asset: str,
    icon_width: float,
    icon_height: float,
    placeholder: str,
    value: str,
    on_change: Callable[[ft.ControlEvent], None],
    on_submit: Callable[[ft.ControlEvent], None],
    is_password: bool = False,
    password_visible: bool = False,
    on_toggle_password: Callable[[ft.ControlEvent], None] | None = None,
) -> ft.Container:
    field = ft.TextField(
        value=value,
        expand=True,
        height=max(32 * scale, height - 2 * scale),
        hint_text=placeholder,
        hint_style=ft.TextStyle(
            size=14 * scale,
            color=ft.Colors.with_opacity(0.45, "#022400"),
            font_family="Inter",
            weight=ft.FontWeight.W_500,
        ),
        text_style=ft.TextStyle(
            size=14 * scale,
            color="#022400",
            font_family="Inter",
            weight=ft.FontWeight.W_500,
        ),
        text_vertical_align=ft.VerticalAlignment.CENTER,
        offset=ft.Offset(0, 0.14),
        cursor_color="#336A09",
        border=ft.InputBorder.NONE,
        content_padding=0,
        filled=False,
        dense=True,
        password=is_password and not password_visible,
        can_reveal_password=False,
        autocorrect=False,
        enable_suggestions=False,
        on_change=on_change,
        on_submit=on_submit,
    )

    row_controls: list[ft.Control] = [
        ft.Container(width=18 * scale),
        ft.Image(
            src=icon_asset,
            width=icon_width * scale,
            height=icon_height * scale,
            fit=ft.BoxFit.CONTAIN,
        ),
        ft.Container(width=16 * scale),
        ft.Container(
            width=1 * scale,
            height=28 * scale,
            bgcolor=ft.Colors.with_opacity(0.35, ft.Colors.BLACK),
        ),
        ft.Container(width=13 * scale),
        field,
    ]
    if is_password:
        row_controls.extend(
            [
                ft.Container(width=6 * scale),
                ft.Container(
                    padding=4 * scale,
                    on_click=on_toggle_password,
                    content=ft.Icon(
                        ft.Icons.VISIBILITY
                        if password_visible
                        else ft.Icons.VISIBILITY_OFF,
                        size=20 * scale,
                        color="#1B2A16",
                    )
                    if password_visible
                    else ft.Image(
                        src=common.EYE_ASSET,
                        width=20 * scale,
                        height=20 * scale,
                        fit=ft.BoxFit.CONTAIN,
                    ),
                ),
                ft.Container(width=10 * scale),
            ]
        )
    else:
        row_controls.append(ft.Container(width=14 * scale))

    return ft.Container(
        width=width,
        height=height,
        bgcolor="#D9D9D9",
        border=ft.Border.all(scale, "#336A09"),
        border_radius=999 * scale,
        shadow=common.shadow(scale),
        padding=0,
        content=ft.Row(
            spacing=0,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            controls=row_controls,
        ),
    )


def _sign_in_button(
    scale: float,
    *,
    width: float,
    height: float,
    on_click: Callable[[ft.ControlEvent], None],
) -> ft.Container:
    return ft.Container(
        width=width,
        height=height,
        bgcolor="#265304",
        border=ft.Border.all(scale, "#FFFFFF"),
        border_radius=999 * scale,
        alignment=ft.Alignment.CENTER,
        shadow=common.shadow(scale, blur=6, offset_y=4),
        on_click=on_click,
        content=ft.Row(
            alignment=ft.MainAxisAlignment.CENTER,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            spacing=12 * scale,
            controls=[
                ft.Text(
                    "Sign In",
                    size=16 * scale,
                    color="#FFFFFF",
                    font_family="Inter",
                    weight=ft.FontWeight.W_800,
                    no_wrap=True,
                ),
                ft.Image(
                    src=common.ARROW_ASSET,
                    width=22 * scale,
                    height=15 * scale,
                    fit=ft.BoxFit.CONTAIN,
                ),
            ],
        ),
    )


def _login_card(
    scale: float,
    state: BuyerLoginState,
    on_identifier_change: Callable[[ft.ControlEvent], None],
    on_password_change: Callable[[ft.ControlEvent], None],
    on_toggle_password: Callable[[ft.ControlEvent], None],
    on_forgot_password: Callable[[ft.ControlEvent], None],
    on_sign_in: Callable[[ft.ControlEvent], None],
    *,
    card_width: float,
) -> ft.Stack:
    """
    Wavy-top frosted glass card with overlapping brand mark.
    Clips the SVG panel at bottom rounded corners so the top wave stays
    undistorted even though this card is shorter than the farmer login card.
    """
    field_width = min(281 * scale, card_width - 48 * scale)
    field_height = 50 * scale
    mark_width = 104 * scale
    mark_height = 90 * scale
    mark_top_overflow = 38 * scale

    form_controls: list[ft.Control] = [
        ft.Text(
            "Welcome Back!",
            size=26 * scale,
            color="#FFFFFF",
            font_family="Inter",
            weight=ft.FontWeight.W_800,
            text_align=ft.TextAlign.CENTER,
            no_wrap=True,
            style=common.text_shadow(scale),
        ),
        ft.Text(
            "Log in to continue your umAnI account.",
            size=14 * scale,
            color="#FFFFFF",
            font_family="Inter",
            weight=ft.FontWeight.W_500,
            text_align=ft.TextAlign.CENTER,
            max_lines=2,
            style=common.text_shadow(scale),
        ),
        ft.Container(height=6 * scale),
        _pill_field(
            scale,
            width=field_width,
            height=field_height,
            icon_asset=common.USER_ASSET,
            icon_width=19,
            icon_height=20,
            placeholder="Email or Username",
            value=state.identifier,
            on_change=on_identifier_change,
            on_submit=on_sign_in,
        ),
        ft.Container(height=4 * scale),
        _pill_field(
            scale,
            width=field_width,
            height=field_height,
            icon_asset=common.PASSWORD_ASSET,
            icon_width=21,
            icon_height=23,
            placeholder="Password",
            value=state.password,
            on_change=on_password_change,
            on_submit=on_sign_in,
            is_password=True,
            password_visible=state.password_visible,
            on_toggle_password=on_toggle_password,
        ),
        ft.Container(
            width=field_width,
            alignment=ft.Alignment.CENTER_RIGHT,
            padding=ft.Padding.only(top=2 * scale, right=4 * scale),
            on_click=on_forgot_password,
            content=ft.Text(
                "Forgot Password?",
                size=13 * scale,
                color="#FFFFFF",
                font_family="Inter",
                weight=ft.FontWeight.W_500,
                no_wrap=True,
                style=ft.TextStyle(
                    shadow=common.shadow(scale),
                    decoration=ft.TextDecoration.UNDERLINE,
                ),
            ),
        ),
    ]

    if state.error_message:
        form_controls.append(
            ft.Container(
                width=field_width,
                bgcolor=ft.Colors.with_opacity(0.24, "#FFFFFF"),
                border=ft.Border.all(
                    scale,
                    ft.Colors.with_opacity(0.45, "#FFD2D2"),
                ),
                border_radius=14 * scale,
                padding=ft.Padding.symmetric(
                    horizontal=12 * scale,
                    vertical=6 * scale,
                ),
                content=ft.Text(
                    state.error_message,
                    size=11 * scale,
                    color="#FFEAEA",
                    font_family="Inter",
                    weight=ft.FontWeight.W_600,
                    text_align=ft.TextAlign.CENTER,
                ),
            )
        )

    form_controls.extend(
        [
            ft.Container(height=6 * scale),
            _sign_in_button(
                scale,
                width=field_width,
                height=field_height,
                on_click=on_sign_in,
            ),
        ]
    )

    body_height = (424 if not state.error_message else 472) * scale
    svg_scale_w = card_width + 8 * scale
    svg_full_height = svg_scale_w * (611 / 340)

    panel_backdrop = ft.Container(
        left=0,
        top=mark_top_overflow,
        width=card_width,
        height=body_height,
        border_radius=ft.BorderRadius.only(
            top_left=38 * scale,
            top_right=38 * scale,
            bottom_left=46 * scale,
            bottom_right=46 * scale,
        ),
        clip_behavior=ft.ClipBehavior.HARD_EDGE,
        blur=ft.Blur(12.5 * scale, 12.5 * scale),
        shadow=common.shadow(scale, blur=12, offset_y=6),
        content=ft.Stack(
            width=card_width,
            height=body_height,
            clip_behavior=ft.ClipBehavior.HARD_EDGE,
            controls=[
                ft.Image(
                    src=common.PANEL_ASSET,
                    left=-4 * scale,
                    top=0,
                    width=svg_scale_w,
                    height=svg_full_height,
                    fit=ft.BoxFit.FILL,
                ),
                ft.Container(
                    left=0,
                    top=0,
                    width=card_width,
                    height=body_height,
                    padding=ft.Padding.only(
                        left=24 * scale,
                        right=24 * scale,
                        top=68 * scale,
                        bottom=28 * scale,
                    ),
                    content=ft.Column(
                        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                        spacing=8 * scale,
                        controls=form_controls,
                    ),
                ),
            ],
        ),
    )

    brand_mark = ft.Container(
        left=(card_width - mark_width) / 2,
        top=0,
        width=mark_width,
        height=mark_height,
        border_radius=44 * scale,
        shadow=[common.shadow(scale)],
        content=ft.Image(
            src=common.BRAND_MARK_ASSET,
            fit=ft.BoxFit.CONTAIN,
            filter_quality=ft.FilterQuality.HIGH,
        ),
    )

    return ft.Stack(
        width=card_width,
        height=mark_top_overflow + body_height,
        clip_behavior=ft.ClipBehavior.NONE,
        controls=[panel_backdrop, brand_mark],
    )


# ---------------------------------------------------------------------------
# Mobile & Desktop layouts
# ---------------------------------------------------------------------------

def mobile_screen(
    scale: float,
    state: BuyerLoginState,
    on_identifier_change: Callable[[ft.ControlEvent], None],
    on_password_change: Callable[[ft.ControlEvent], None],
    on_toggle_password: Callable[[ft.ControlEvent], None],
    on_forgot_password: Callable[[ft.ControlEvent], None],
    on_sign_in: Callable[[ft.ControlEvent], None],
) -> ft.Stack:
    card_width = 332 * scale
    card = _login_card(
        scale,
        state,
        on_identifier_change,
        on_password_change,
        on_toggle_password,
        on_forgot_password,
        on_sign_in,
        card_width=card_width,
    )
    card_top = (FRAME_HEIGHT * scale - card.height) / 2 - 20 * scale
    return ft.Stack(
        width=FRAME_WIDTH * scale,
        height=FRAME_HEIGHT * scale,
        clip_behavior=ft.ClipBehavior.HARD_EDGE,
        controls=[
            ft.Container(
                left=(FRAME_WIDTH * scale - card_width) / 2,
                top=max(90 * scale, card_top),
                content=card,
            )
        ],
    )


def desktop_screen(
    width: float,
    height: float,
    state: BuyerLoginState,
    on_identifier_change: Callable[[ft.ControlEvent], None],
    on_password_change: Callable[[ft.ControlEvent], None],
    on_toggle_password: Callable[[ft.ControlEvent], None],
    on_forgot_password: Callable[[ft.ControlEvent], None],
    on_sign_in: Callable[[ft.ControlEvent], None],
) -> ft.Control:
    scale = common.clamp(min(width / 1366, height / 900), 0.72, 1.12)
    card_width = min(400 * scale, width - 48)
    card = _login_card(
        scale,
        state,
        on_identifier_change,
        on_password_change,
        on_toggle_password,
        on_forgot_password,
        on_sign_in,
        card_width=card_width,
    )

    intro = ft.Column(
        spacing=12 * scale,
        horizontal_alignment=(
            ft.CrossAxisAlignment.START
            if width >= 980
            else ft.CrossAxisAlignment.CENTER
        ),
        controls=[
            common.desktop_brand(scale),
            ft.Container(height=2 * scale),
            common.portal_badge(scale),
            ft.Text(
                "Manage palay purchasing offers, track verification status, "
                "and connect with local farmers.",
                width=min(380 * scale, width - 64),
                size=15 * scale,
                color="#EBF4E5",
                font_family="Inter",
                weight=ft.FontWeight.W_400,
                text_align=(
                    ft.TextAlign.LEFT
                    if width >= 980
                    else ft.TextAlign.CENTER
                ),
                style=common.text_shadow(scale),
            ),
        ],
    )

    body: ft.Control
    if width >= 980:
        body = ft.Row(
            alignment=ft.MainAxisAlignment.CENTER,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            spacing=clamp_gap(width),
            controls=[intro, card],
        )
    else:
        body = ft.Column(
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            alignment=ft.MainAxisAlignment.CENTER,
            spacing=22 * scale,
            controls=[intro, card],
        )

    return ft.Container(
        width=width,
        height=height,
        padding=ft.Padding.symmetric(horizontal=24 * scale, vertical=20 * scale),
        alignment=ft.Alignment.CENTER,
        content=ft.Column(
            alignment=ft.MainAxisAlignment.CENTER,
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            scroll=ft.ScrollMode.AUTO,
            controls=[body],
        ),
    )


def clamp_gap(width: float) -> float:
    return common.clamp(width * 0.07, 36, 96)


# ---------------------------------------------------------------------------
# Standalone preview entry; sign-in is handled by the shared umAnI login.
# ---------------------------------------------------------------------------

def main(
    page: ft.Page,
    *,
    initial_view: str = "login",
    initial_buyer=None,
    on_shared_logout=None,
    supabase=None,
) -> None:
    from dataclasses import replace

    from views.buyer_portal import dashboard as buyer_dashboard
    from views.buyer_portal import manage_offer, profile as buyer_profile
    from views.buyer_portal import settings as buyer_settings
    from views.farmer_portal import offer_preview

    common.configure_page(
        page,
        title="umAnI – Buyer Login",
        bgcolor="#080B06",
    )
    login_state = BuyerLoginState()
    buyer = initial_buyer or buyer_dashboard.SAMPLE_BUYER
    profile_data = buyer_profile.BuyerProfile(
        business_name=buyer.business_name,
        business_type=buyer.business_type,
        location=buyer.location,
        verification_status=buyer.verification_status,
        contact_number=(
            buyer.contact_number
            if supabase is not None
            else buyer.contact_number or "0912 345 6789"
        ),
        email=buyer.email or "abctraders@example.com",
        member_since="November 2026",
        verification_reason=buyer.verification_reason,
    )
    profile_values = {
        "business_name": profile_data.business_name,
        "business_type": profile_data.business_type,
        "location": profile_data.location,
        "contact_number": profile_data.contact_number,
        "email": profile_data.email,
    }
    buyer_identifier = buyer.account_identifier or buyer.email
    shared_offer = (
        offer_preview.get_offer(buyer_identifier)
        if buyer_identifier and supabase is None
        else None
    )
    if shared_offer:
        buying_price_raw = shared_offer.buying_price
        accepted_quantity_raw = shared_offer.accepted_quantity
        payment_method = shared_offer.payment_method
        requirements = shared_offer.requirements
    else:
        buying_price_raw = _parse_price_display(buyer.offer.buying_price)
        accepted_quantity_raw = _parse_quantity_display(buyer.offer.accepted_quantity)
        payment_method = buyer.offer.payment_method
        requirements = buyer.offer.requirements
    if payment_method not in manage_offer.PAYMENT_METHODS:
        payment_method = manage_offer.PAYMENT_METHODS[0]
    if requirements.strip().casefold() == "not submitted":
        requirements = "No additional requirements"
    offer_values = {
        "buying_price": buying_price_raw,
        "accepted_quantity": accepted_quantity_raw,
        "contact_number": buyer.contact_number or "",
        "payment_method": payment_method,
        "requirements": requirements,
    }
    nav_state = {"view": initial_view}
    language_state = {"language": "English"}
    notification_state = {
        "offer_updates": True,
        "account_updates": True,
    }
    password_state = {
        "current": "",
        "new": "",
        "confirm": "",
    }
    operation_state = {"processing": False}

    root = ft.Stack(expand=True, clip_behavior=ft.ClipBehavior.NONE)
    page.add(root)

    def on_identifier_change(event: ft.ControlEvent) -> None:
        login_state.identifier = event.control.value or ""
        if login_state.error_message:
            login_state.error_message = ""
            render()

    def on_password_change(event: ft.ControlEvent) -> None:
        login_state.password = event.control.value or ""
        if login_state.error_message:
            login_state.error_message = ""
            render()

    def on_toggle_password(_event: ft.ControlEvent) -> None:
        login_state.password_visible = not login_state.password_visible
        render()

    def on_forgot_password(_event: ft.ControlEvent) -> None:
        common.show_feedback(
            page,
            "Forgot Password is a frontend preview for buyer accounts.",
        )

    def on_sign_in(_event: ft.ControlEvent) -> None:
        login_state.error_message = (
            "Sign in through the shared umAnI login. This screen does not "
            "authenticate Buyer accounts."
        )
        render()

    def on_offers(_event: ft.ControlEvent) -> None:
        nav_state["view"] = "offer"
        render()

    def on_profile(_event: ft.ControlEvent) -> None:
        nav_state["view"] = "profile"
        render()

    def on_settings(_event: ft.ControlEvent) -> None:
        nav_state["view"] = "settings"
        render()

    def on_about(_event: ft.ControlEvent) -> None:
        nav_state["view"] = "about"
        render()

    def on_about_back(_event: ft.ControlEvent) -> None:
        nav_state["view"] = "settings"
        render()

    def on_settings_detail_back(_event: ft.ControlEvent) -> None:
        nav_state["view"] = "settings"
        render()

    def on_language_select(language: str) -> Callable[[ft.ControlEvent], None]:
        def select(_event: ft.ControlEvent) -> None:
            language_state["language"] = language
            render()

        return select

    def on_notification_change(
        preference: str,
        event: ft.ControlEvent,
    ) -> None:
        notification_state[preference] = bool(event.control.value)
        render()

    def on_password_field_change(
        field: str,
        event: ft.ControlEvent,
    ) -> None:
        password_state[field] = event.control.value or ""

    def on_submit_password_change(_event: ft.ControlEvent) -> None:
        current_password = password_state["current"]
        new_password = password_state["new"]
        confirm_password = password_state["confirm"]
        if not current_password:
            common.show_feedback(page, "Enter your current password.")
            return
        ok, error = services.validation.password(new_password, "New password")
        if not ok:
            common.show_feedback(page, error or "Enter a valid new password.")
            return
        ok, error = services.validation.confirm_password(new_password, confirm_password)
        if not ok:
            common.show_feedback(page, error or "Confirm your new password.")
            return
        if new_password == current_password:
            common.show_feedback(
                page,
                "Your new password must be different from your current password.",
            )
            return
        if operation_state["processing"]:
            return

        operation_state["processing"] = True
        if supabase is not None:
            try:
                auth_user_response = supabase.auth.get_user()
                auth_user = getattr(auth_user_response, "user", None)
                user_id = getattr(auth_user, "id", None)
                email = getattr(auth_user, "email", None)
                if (
                    not isinstance(user_id, str)
                    or not user_id
                    or (buyer_identifier and user_id != buyer_identifier)
                ):
                    raise RuntimeError("The authenticated buyer could not be verified.")
                if not isinstance(email, str) or not email:
                    raise RuntimeError("The authenticated buyer has no email address.")

                verified_response = supabase.auth.sign_in_with_password(
                    {"email": email, "password": current_password}
                )
                verified_user = getattr(verified_response, "user", None)
                if getattr(verified_user, "id", None) != user_id:
                    operation_state["processing"] = False
                    common.show_feedback(page, "Your current password is incorrect.")
                    return
                update_response = supabase.auth.update_user(
                    {"password": new_password}
                )
                updated_user = getattr(update_response, "user", None)
                if getattr(updated_user, "id", None) != user_id:
                    raise RuntimeError("The password update was not confirmed.")
            except Exception as error:
                operation_state["processing"] = False
                error_code = getattr(error, "code", None)
                error_message = str(getattr(error, "message", error)).casefold()
                if (
                    error_code in ("invalid_credentials", "invalid_login_credentials")
                    or "invalid login credentials" in error_message
                ):
                    common.show_feedback(page, "Your current password is incorrect.")
                else:
                    error_handling.handle_unexpected_error(
                        error,
                        "changing buyer password",
                        page=page,
                        user_message=(
                            "We couldn't verify or update your password. Check your "
                            "connection and try again."
                        ),
                    )
                return
        else:
            operation_state["processing"] = False
            common.show_feedback(
                page,
                "Password changes are unavailable for preview accounts.",
            )
            return

        operation_state["processing"] = False
        password_state.update({"current": "", "new": "", "confirm": ""})
        nav_state["view"] = "settings"
        render()
        common.show_feedback(page, "Your password was updated.")

    def on_settings_preview(label: str) -> Callable[[ft.ControlEvent], None]:
        if label == "About umAnI":
            return on_about
        if label == "Language":

            def open_language(_event: ft.ControlEvent) -> None:
                nav_state["view"] = "language"
                render()

            return open_language
        if label == "Notifications":

            def open_notifications(_event: ft.ControlEvent) -> None:
                nav_state["view"] = "notifications"
                render()

            return open_notifications
        if label == "Change Password":

            def open_change_password(_event: ft.ControlEvent) -> None:
                nav_state["view"] = "change_password"
                render()

            return open_change_password
        if label == "Help & Support":

            def open_help(_event: ft.ControlEvent) -> None:
                nav_state["view"] = "help"
                render()

            return open_help

        def show_preview(_event: ft.ControlEvent) -> None:
            common.show_feedback(
                page,
                f"{label} is a frontend preview and isn't connected yet.",
            )

        return show_preview

    def on_edit_profile(_event: ft.ControlEvent) -> None:
        nav_state["view"] = "profile_edit"
        render()

    def on_manage_offer(_event: ft.ControlEvent) -> None:
        nav_state["view"] = "offer"
        render()

    def on_offer_change(key: str, event: ft.ControlEvent) -> None:
        offer_values[key] = event.control.value or ""

    def on_submit_offer(_event: ft.ControlEvent) -> None:
        nonlocal buyer, profile_data
        if operation_state["processing"]:
            return
        price_ok, price_error = services.validation.finite_number(
            str(offer_values.get("buying_price", "")).replace(",", "").strip(),
            "Buying price",
            min_value=0.01,
            max_value=100000,
        )
        quantity_text = str(offer_values.get("accepted_quantity", "")).replace(",", "").strip()
        quantity_ok, quantity_error = services.validation.finite_number(
            quantity_text,
            "Accepted quantity",
            min_value=1,
            max_value=10000000,
        )
        contact_ok, contact_error = services.validation.philippine_mobile(
            offer_values.get("contact_number", ""),
            "Contact number",
        )
        payment_ok, payment_error = services.validation.dropdown_value(
            offer_values.get("payment_method", ""),
            tuple(manage_offer.PAYMENT_METHODS),
            "Payment method",
        )
        requirements_ok, requirements_error = services.validation.text_length(
            offer_values.get("requirements", "") or "",
            "Purchasing requirements",
            min_length=0,
            max_length=500,
        )
        if not price_ok:
            common.show_feedback(page, price_error or "Enter a valid buying price.")
            return
        if not quantity_ok:
            common.show_feedback(page, quantity_error or "Enter a valid accepted quantity.")
            return
        if not contact_ok:
            common.show_feedback(page, contact_error or "Enter a valid contact number.")
            return
        if not payment_ok:
            common.show_feedback(page, payment_error or "Select a valid payment method.")
            return
        if not requirements_ok:
            common.show_feedback(page, requirements_error or "Shorten the purchasing requirements.")
            return
        if supabase is None and not buyer_identifier:
            common.show_feedback(
                page,
                "A buyer account identifier is required to submit an offer.",
            )
            return
        price = float(str(offer_values["buying_price"]).replace(",", "").strip())
        quantity_float = float(quantity_text)
        if not quantity_float.is_integer():
            common.show_feedback(page, "Enter a valid whole-number accepted quantity.")
            return
        quantity = int(quantity_float)
        normalized_contact_number = services.validation.normalize_philippine_mobile(
            offer_values["contact_number"]
        )
        if normalized_contact_number is None:
            common.show_feedback(page, "Enter a valid contact number.")
            return
        operation_state["processing"] = True
        raw_price = offer_values["buying_price"].replace(",", "").strip()
        raw_quantity = str(quantity)
        requirements_value = (
            offer_values.get("requirements", "").strip()
            or "No additional requirements"
        )
        if supabase is not None:
            try:
                offer_permission = (
                    "buyer.offer:create_own"
                    if buyer.offer.status.casefold() == "not submitted"
                    else "buyer.offer:update_own"
                )
                require_permission(
                    supabase,
                    offer_permission,
                    resource_id=buyer_identifier or None,
                )
                submit_buyer_offer_with_contact(
                    supabase,
                    price=price,
                    max_quantity=quantity,
                    payment_method=offer_values["payment_method"],
                    requirements=requirements_value,
                    contact_number=normalized_contact_number,
                )
            except EncryptionServiceUnavailable as error:
                operation_state["processing"] = False
                common.show_feedback(page, str(error))
                return
            except FunctionsHttpError as error:
                operation_state["processing"] = False
                error_handling.handle_network_error(
                    error,
                    "submitting buyer offer",
                    page=page,
                    user_message="Your offer could not be submitted. Check your connection and account eligibility, then try again.",
                )
                return
            except Exception as error:
                operation_state["processing"] = False
                if (
                    getattr(error, "code", None) == "42501"
                    or "42501" in str(error)
                ):
                    record_permission_denial(
                        supabase,
                        offer_permission,
                        "buyer_offers",
                        buyer_identifier or None,
                    )
                error_handling.handle_database_error(
                    error,
                    "submitting buyer offer",
                    page=page,
                    user_message="Your offer could not be submitted. Check your connection and account eligibility, then try again.",
                )
                return

            buyer_offer = replace(
                buyer.offer,
                buying_price=f"₱{price:,.2f} / kg",
                accepted_quantity=f"Up to {quantity:,} kg",
                payment_method=offer_values["payment_method"],
                requirements=requirements_value,
                status="Pending Admin Verification",
                status_note="",
                last_updated="",
            )
            profile_data = replace(
                profile_data,
                contact_number=normalized_contact_number,
            )
            profile_values["contact_number"] = normalized_contact_number
            buyer = replace(
                buyer,
                contact_number=normalized_contact_number,
            )
        else:
            try:
                shared_offer = offer_preview.save_offer(
                    buyer_identifier,
                    buying_price=raw_price,
                    accepted_quantity=raw_quantity,
                    payment_method=offer_values["payment_method"],
                    requirements=requirements_value,
                )
            except ValueError as exc:
                common.show_feedback(page, str(exc))
                return

            buyer_offer = replace(
                buyer.offer,
                buying_price=f"₱{float(shared_offer.buying_price):,.2f} / kg",
                accepted_quantity=(
                    f"Up to {int(shared_offer.accepted_quantity):,} kg"
                ),
                payment_method=shared_offer.payment_method,
                requirements=shared_offer.requirements,
                status=shared_offer.status,
                status_note=shared_offer.status_note,
                last_updated=shared_offer.last_updated,
            )
        buyer = replace(buyer, offer=buyer_offer)
        operation_state["processing"] = False
        nav_state["view"] = "dashboard"
        render()
        if supabase is None:
            common.show_feedback(
                page,
                "Preview offer saved locally; the contact number was not stored.",
            )
        else:
            common.show_feedback(page, "Offer submitted for admin verification.")

    def on_profile_change(key: str, event: ft.ControlEvent) -> None:
        profile_values[key] = event.control.value or ""

    def on_save_profile(_event: ft.ControlEvent) -> None:
        nonlocal buyer, profile_data
        if operation_state["processing"]:
            return
        contact_editable = (
            supabase is None or resource_service.contact_number_storage_available()
        )
        field_results = [
            ("business_name", services.validation.business_name(profile_values.get("business_name", ""), "Business name")),
            ("business_type", services.validation.dropdown_value(
                profile_values.get("business_type", "").strip(),
                ("Palay Trader", "Rice Trader", "Rice Mill", "Cooperative", "Other"),
                "Business type",
            )),
            ("location", services.validation.address(profile_values.get("location", ""), "Address / location")),
            ("email", services.validation.email(profile_values.get("email", "").strip().lower(), "Email address")),
        ]
        if contact_editable:
            field_results.append(
                (
                    "contact_number",
                    services.validation.philippine_mobile(
                        profile_values.get("contact_number", ""),
                        "Contact number",
                    ),
                )
            )
        first_error = next(
            (error for _key, (ok, error) in field_results if not ok),
            None,
        )
        if first_error:
            common.show_result_dialog(
                page,
                title="Profile not saved",
                message=f"{first_error} Nothing was saved.",
                outcome="failure",
            )
            return
        new_values = {
            "business_name": profile_values["business_name"].strip(),
            "business_type": profile_values["business_type"].strip(),
            "location": profile_values["location"].strip(),
            "contact_number": (
                services.validation.normalize_philippine_mobile(
                    profile_values["contact_number"]
                )
                if contact_editable
                else ""
            ),
            "email": profile_values["email"].strip().lower(),
        }
        address_changed = new_values["location"] != profile_data.location.strip()
        operation_state["processing"] = True

        if supabase is not None:
            try:
                auth_response = supabase.auth.get_user()
                authenticated_user = getattr(auth_response, "user", None)
                user_id = getattr(authenticated_user, "id", None)
                if not isinstance(user_id, str) or not user_id:
                    raise RuntimeError("No authenticated buyer is available.")

                resource_service.update_own_profile(
                    supabase,
                    user_id,
                    business_name=new_values["business_name"],
                    business_type=new_values["business_type"],
                    address=new_values["location"],
                    contact_number=new_values["contact_number"],
                )
            except Exception as error:
                operation_state["processing"] = False
                error_handling.handle_database_error(
                    error,
                    "updating buyer profile",
                    page=page,
                    title="Profile not saved",
                    user_message=(
                        "Your profile could not be saved. Check your connection and "
                        "account permissions, then try again. Nothing was saved."
                    ),
                )
                return

        saved_email = (
            profile_data.email
            if supabase is not None
            else new_values["email"]
        )
        profile_data = replace(
            profile_data,
            business_name=new_values["business_name"],
            business_type=new_values["business_type"],
            location=new_values["location"],
            contact_number=new_values["contact_number"],
            email=saved_email,
        )
        buyer = replace(
            buyer,
            business_name=profile_data.business_name,
            business_type=profile_data.business_type,
            location=profile_data.location,
        )
        profile_values.update(
            {
                "business_name": profile_data.business_name,
                "business_type": profile_data.business_type,
                "location": profile_data.location,
                "contact_number": profile_data.contact_number,
                "email": profile_data.email,
            }
        )
        operation_state["processing"] = False
        nav_state["view"] = "profile"
        render()

        if supabase is None:
            common.show_result_dialog(
                page,
                title="Profile saved",
                message="Profile changes were saved in this preview.",
                outcome="success",
            )
            return

        if not address_changed:
            common.show_result_dialog(
                page,
                title="Profile saved",
                message=(
                    "Your profile changes were saved. The address is unchanged, "
                    "so geocoding was not needed."
                    + (
                        " Email remains linked to your sign-in account."
                        if new_values["email"] != profile_data.email
                        else ""
                    )
                ),
                outcome="success",
            )
            return

        dialog_title = "Profile saved"
        try:
            result = supabase.functions.invoke(
                "geocode-buyer-address",
                {"body": {}, "responseType": "json"},
            )
            status = result.get("status") if isinstance(result, dict) else None
            if status == "success":
                message = "Profile changes saved and the business address was verified."
                outcome = "success"
            elif status == "needs_review":
                dialog_title = "Address needs review"
                message = (
                    "Profile changes saved, but the location could not yet be verified. "
                    "The address match needs manual review."
                )
                outcome = "warning"
            else:
                message = (
                    "Profile changes saved, but the location could not yet be verified."
                )
                outcome = "warning"
        except FunctionsHttpError as error:
            if error.status == 409:
                message = (
                    "Profile changes saved, but the address changed before verification. "
                    "Save the current address again to retry."
                )
            else:
                message = (
                    "Profile changes saved, but the location could not yet be verified."
                )
            outcome = "warning"
        except Exception:
            message = (
                "Profile changes saved, but the location could not yet be verified."
            )
            outcome = "warning"
        if new_values["email"] != profile_data.email:
            message += " Email remains linked to your sign-in account."
        common.show_result_dialog(
            page,
            title=dialog_title,
            message=message,
            outcome=outcome,
        )

    def on_logout(_event: ft.ControlEvent) -> None:
        if on_shared_logout is not None:
            on_shared_logout()
            return
        nav_state["view"] = "login"
        render()

    def on_dashboard(_event: ft.ControlEvent) -> None:
        nav_state["view"] = "dashboard"
        render()

    def render(_event: ft.ControlEvent | None = None) -> None:
        width = page.width or FRAME_WIDTH
        height = page.height or FRAME_HEIGHT

        if nav_state["view"] != "change_password":
            password_state.update({"current": "", "new": "", "confirm": ""})

        if nav_state["view"] != "login":
            page.bgcolor = "#337302"
            allowed_pending_views = {
                "dashboard",
                "profile",
                "profile_edit",
                "settings",
                "about",
                "language",
                "notifications",
                "change_password",
                "help",
            }
            if width < MOBILE_BREAKPOINT:
                scale = min(width / FRAME_WIDTH, height / FRAME_HEIGHT, common.MAX_SCALE)
                if (
                    buyer.verification_status != "Verified"
                    and nav_state["view"] not in allowed_pending_views
                ):
                    screen = buyer_dashboard.pending_verification_mobile(
                        scale, buyer, on_logout=on_logout, on_dashboard=on_dashboard,
                    )
                elif nav_state["view"] == "offer":
                    screen = manage_offer.mobile_screen(
                        scale,
                        buyer,
                        offer_values,
                        on_change=on_offer_change,
                        on_submit=on_submit_offer,
                        on_back=on_dashboard,
                        on_dashboard=on_dashboard,
                        on_offers=on_offers,
                        on_profile=on_profile,
                        on_settings=on_settings,
                    )
                elif nav_state["view"] == "profile_edit":
                    screen = buyer_profile.edit_mobile_screen(
                        scale,
                        profile_data,
                        profile_values,
                        on_change=on_profile_change,
                        on_save=on_save_profile,
                        on_dashboard=on_dashboard,
                        on_offers=on_offers,
                        on_profile=on_profile,
                        on_settings=on_settings,
                        contact_editable=(
                            supabase is None
                            or resource_service.contact_number_storage_available()
                        ),
                    )
                elif nav_state["view"] == "profile":
                    screen = buyer_profile.mobile_screen(
                        scale,
                        profile_data,
                        on_edit=on_edit_profile,
                        on_dashboard=on_dashboard,
                        on_offers=on_offers,
                        on_profile=on_profile,
                        on_settings=on_settings,
                    )
                elif nav_state["view"] == "settings":
                    screen = buyer_settings.mobile_screen(
                        scale,
                        on_dashboard=on_dashboard,
                        on_offers=on_offers,
                        on_profile=on_profile,
                        on_settings=on_settings,
                        on_logout=on_logout,
                        on_preview=on_settings_preview,
                        language=language_state["language"],
                    )
                elif nav_state["view"] == "about":
                    screen = buyer_settings.about_mobile_screen(
                        scale,
                        on_back=on_about_back,
                        on_dashboard=on_dashboard,
                        on_offers=on_offers,
                        on_profile=on_profile,
                        on_settings=on_settings,
                    )
                elif nav_state["view"] == "language":
                    screen = buyer_settings.language_screen(
                        width,
                        height,
                        language=language_state["language"],
                        on_select=on_language_select,
                        on_back=on_settings_detail_back,
                        on_dashboard=on_dashboard,
                        on_offers=on_offers,
                        on_profile=on_profile,
                        on_settings=on_settings,
                    )
                elif nav_state["view"] == "notifications":
                    screen = buyer_settings.notifications_screen(
                        width,
                        height,
                        offer_updates=notification_state["offer_updates"],
                        account_updates=notification_state["account_updates"],
                        on_offer_updates=lambda event: on_notification_change(
                            "offer_updates", event
                        ),
                        on_account_updates=lambda event: on_notification_change(
                            "account_updates", event
                        ),
                        on_back=on_settings_detail_back,
                        on_dashboard=on_dashboard,
                        on_offers=on_offers,
                        on_profile=on_profile,
                        on_settings=on_settings,
                    )
                elif nav_state["view"] == "change_password":
                    screen = buyer_settings.change_password_screen(
                        width,
                        height,
                        current_password=password_state["current"],
                        new_password=password_state["new"],
                        confirm_password=password_state["confirm"],
                        on_current_change=lambda event: on_password_field_change(
                            "current", event
                        ),
                        on_new_change=lambda event: on_password_field_change(
                            "new", event
                        ),
                        on_confirm_change=lambda event: on_password_field_change(
                            "confirm", event
                        ),
                        on_submit=on_submit_password_change,
                        on_back=on_settings_detail_back,
                        on_dashboard=on_dashboard,
                        on_offers=on_offers,
                        on_profile=on_profile,
                        on_settings=on_settings,
                    )
                elif nav_state["view"] == "help":
                    screen = buyer_settings.help_screen(
                        width,
                        height,
                        on_back=on_settings_detail_back,
                        on_dashboard=on_dashboard,
                        on_offers=on_offers,
                        on_profile=on_profile,
                        on_settings=on_settings,
                    )
                else:
                    screen = buyer_dashboard.mobile_screen(
                        scale,
                        buyer,
                        on_view_profile=on_profile,
                        on_manage_offer=on_manage_offer,
                        on_offers=on_offers,
                        on_profile=on_profile,
                        on_settings=on_settings,
                    )
                layout = common.mobile_background(width, height, scale, screen)
            else:
                if (
                    buyer.verification_status != "Verified"
                    and nav_state["view"] not in allowed_pending_views
                ):
                    screen = buyer_dashboard.pending_verification_desktop(
                        width, height, buyer, on_logout=on_logout, on_dashboard=on_dashboard,
                    )
                elif nav_state["view"] == "offer":
                    screen = manage_offer.desktop_screen(
                        width,
                        height,
                        buyer,
                        offer_values,
                        on_change=on_offer_change,
                        on_submit=on_submit_offer,
                        on_back=on_dashboard,
                        on_dashboard=on_dashboard,
                        on_offers=on_offers,
                        on_profile=on_profile,
                        on_settings=on_settings,
                    )
                elif nav_state["view"] == "profile_edit":
                    screen = buyer_profile.edit_desktop_screen(
                        width,
                        height,
                        profile_data,
                        profile_values,
                        on_change=on_profile_change,
                        on_save=on_save_profile,
                        on_dashboard=on_dashboard,
                        on_offers=on_offers,
                        on_profile=on_profile,
                        on_settings=on_settings,
                    )
                elif nav_state["view"] == "profile":
                    screen = buyer_profile.desktop_screen(
                        width,
                        height,
                        profile_data,
                        on_edit=on_edit_profile,
                        on_dashboard=on_dashboard,
                        on_offers=on_offers,
                        on_profile=on_profile,
                        on_settings=on_settings,
                    )
                elif nav_state["view"] == "settings":
                    screen = buyer_settings.desktop_screen(
                        width,
                        height,
                        on_dashboard=on_dashboard,
                        on_offers=on_offers,
                        on_profile=on_profile,
                        on_settings=on_settings,
                        on_logout=on_logout,
                        on_preview=on_settings_preview,
                        language=language_state["language"],
                    )
                elif nav_state["view"] == "about":
                    screen = buyer_settings.about_desktop_screen(
                        width,
                        height,
                        on_back=on_about_back,
                        on_dashboard=on_dashboard,
                        on_offers=on_offers,
                        on_profile=on_profile,
                        on_settings=on_settings,
                    )
                elif nav_state["view"] == "language":
                    screen = buyer_settings.language_screen(
                        width,
                        height,
                        language=language_state["language"],
                        on_select=on_language_select,
                        on_back=on_settings_detail_back,
                        on_dashboard=on_dashboard,
                        on_offers=on_offers,
                        on_profile=on_profile,
                        on_settings=on_settings,
                    )
                elif nav_state["view"] == "notifications":
                    screen = buyer_settings.notifications_screen(
                        width,
                        height,
                        offer_updates=notification_state["offer_updates"],
                        account_updates=notification_state["account_updates"],
                        on_offer_updates=lambda event: on_notification_change(
                            "offer_updates", event
                        ),
                        on_account_updates=lambda event: on_notification_change(
                            "account_updates", event
                        ),
                        on_back=on_settings_detail_back,
                        on_dashboard=on_dashboard,
                        on_offers=on_offers,
                        on_profile=on_profile,
                        on_settings=on_settings,
                    )
                elif nav_state["view"] == "change_password":
                    screen = buyer_settings.change_password_screen(
                        width,
                        height,
                        current_password=password_state["current"],
                        new_password=password_state["new"],
                        confirm_password=password_state["confirm"],
                        on_current_change=lambda event: on_password_field_change(
                            "current", event
                        ),
                        on_new_change=lambda event: on_password_field_change(
                            "new", event
                        ),
                        on_confirm_change=lambda event: on_password_field_change(
                            "confirm", event
                        ),
                        on_submit=on_submit_password_change,
                        on_back=on_settings_detail_back,
                        on_dashboard=on_dashboard,
                        on_offers=on_offers,
                        on_profile=on_profile,
                        on_settings=on_settings,
                    )
                elif nav_state["view"] == "help":
                    screen = buyer_settings.help_screen(
                        width,
                        height,
                        on_back=on_settings_detail_back,
                        on_dashboard=on_dashboard,
                        on_offers=on_offers,
                        on_profile=on_profile,
                        on_settings=on_settings,
                    )
                else:
                    screen = buyer_dashboard.desktop_screen(
                        width,
                        height,
                        buyer,
                        on_view_profile=on_profile,
                        on_manage_offer=on_manage_offer,
                        on_offers=on_offers,
                        on_profile=on_profile,
                        on_settings=on_settings,
                    )
                layout = common.desktop_background(width, height, screen)
        else:
            page.bgcolor = "#080B06"
            if width < MOBILE_BREAKPOINT:
                scale = min(width / FRAME_WIDTH, height / FRAME_HEIGHT, common.MAX_SCALE)
                screen = mobile_screen(
                    scale,
                    login_state,
                    on_identifier_change,
                    on_password_change,
                    on_toggle_password,
                    on_forgot_password,
                    on_sign_in,
                )
                layout = common.mobile_background(
                    width,
                    height,
                    scale,
                    screen,
                    show_gradient=False,
                    show_wash=False,
                )
            else:
                screen = desktop_screen(
                    width,
                    height,
                    login_state,
                    on_identifier_change,
                    on_password_change,
                    on_toggle_password,
                    on_forgot_password,
                    on_sign_in,
                )
                layout = common.desktop_background(
                    width,
                    height,
                    screen,
                    show_gradient=False,
                )

        root.controls = [layout]
        page.update()

    page.on_resize = render
    render()


if __name__ == "__main__":
    ft.run(main, assets_dir=str(common.ASSETS_DIR))

from __future__ import annotations

import sys
import asyncio
import logging
from collections.abc import Callable, Mapping
from dataclasses import dataclass, replace
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import flet as ft

from supabase import FunctionsHttpError

from views.admin_portal import common
from data.admin_portal.buyer_repository import BuyerRepository, UserAccessLoadError
from services.encryption_client import encryption_service_configured

import services.validation
import services.error_handling as error_handling


FRAME_WIDTH = common.FRAME_WIDTH
FRAME_HEIGHT = common.FRAME_HEIGHT
MOBILE_BREAKPOINT = common.MOBILE_BREAKPOINT
logger = logging.getLogger(__name__)


@dataclass
class AdminLoginState:
    identifier: str = ""
    password: str = ""
    password_visible: bool = False


def _login_field(
    scale: float,
    *,
    width: float,
    value: str,
    hint: str,
    icon_asset: str,
    icon_width: float,
    icon_height: float,
    on_change: Callable[[ft.ControlEvent], None],
    password: bool = False,
    visible: bool = False,
    on_toggle: Callable[[ft.ControlEvent], None] | None = None,
    on_submit: Callable[[ft.ControlEvent], None] | None = None,
) -> ft.Container:
    field = ft.TextField(
        value=value,
        expand=True,
        height=46 * scale,
        hint_text=hint,
        hint_style=ft.TextStyle(
            size=15 * scale,
            color=ft.Colors.with_opacity(0.42, "#173D12"),
            font_family="Inter",
        ),
        text_style=ft.TextStyle(
            size=15 * scale,
            color="#173D12",
            font_family="Inter",
        ),
        text_vertical_align=ft.VerticalAlignment.CENTER,
        offset=ft.Offset(0, 0.14),
        border=ft.InputBorder.NONE,
        content_padding=0,
        filled=False,
        dense=True,
        password=password and not visible,
        can_reveal_password=False,
        autocorrect=False,
        enable_suggestions=False,
        on_change=on_change,
        on_submit=on_submit,
    )
    children: list[ft.Control] = [
        ft.Container(width=20 * scale),
        ft.Image(
            src=icon_asset,
            width=icon_width * scale,
            height=icon_height * scale,
            fit=ft.BoxFit.CONTAIN,
        ),
        ft.Container(width=17 * scale),
        ft.Container(
            width=1 * scale,
            height=29 * scale,
            bgcolor=ft.Colors.with_opacity(0.38, "#434543"),
        ),
        ft.Container(width=12 * scale),
        field,
    ]
    if password:
        children.extend(
            [
                ft.Container(
                    padding=4 * scale,
                    on_click=on_toggle,
                    content=(
                        ft.Icon(
                            ft.Icons.VISIBILITY,
                            size=21 * scale,
                            color="#111111",
                        )
                        if visible
                        else ft.Image(
                            src=common.EYE_OFF_ASSET,
                            width=20 * scale,
                            height=20 * scale,
                            fit=ft.BoxFit.CONTAIN,
                        )
                    ),
                ),
                ft.Container(width=8 * scale),
            ]
        )
    return ft.Container(
        width=width,
        height=50 * scale,
        bgcolor="#D9D9D9",
        border=ft.Border.all(1 * scale, "#347500"),
        border_radius=999 * scale,
        shadow=common.shadow(scale, blur=5, offset_y=4),
        content=ft.Row(
            spacing=0,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            controls=children,
        ),
    )


def _sign_in_button(
    scale: float,
    *,
    width: float,
    on_click: Callable[[ft.ControlEvent], None],
) -> ft.Container:
    return ft.Container(
        width=width,
        height=50 * scale,
        bgcolor="#265304",
        border=ft.Border.all(1 * scale, "#FFFFFF"),
        border_radius=30 * scale,
        alignment=ft.Alignment.CENTER,
        shadow=common.shadow(scale, blur=6, offset_y=4),
        on_click=on_click,
        content=ft.Row(
            alignment=ft.MainAxisAlignment.CENTER,
            spacing=14 * scale,
            controls=[
                ft.Text(
                    "Sign In",
                    size=18 * scale,
                    color="#FFFFFF",
                    font_family="Inter",
                    weight=ft.FontWeight.W_800,
                    style=common.text_shadow(scale),
                ),
                ft.Icon(ft.Icons.ARROW_FORWARD, size=25 * scale, color="#FFFFFF"),
            ],
        ),
    )


def _mobile_panel(
    scale: float,
    state: AdminLoginState,
    on_identifier_change: Callable[[ft.ControlEvent], None],
    on_password_change: Callable[[ft.ControlEvent], None],
    on_toggle_password: Callable[[ft.ControlEvent], None],
    on_sign_in: Callable[[ft.ControlEvent], None],
) -> ft.Container:
    panel_width = 329 * scale
    panel_height = 445 * scale
    field_width = 281 * scale
    return ft.Container(
        left=(FRAME_WIDTH - 329) / 2 * scale,
        top=176 * scale,
        width=panel_width,
        height=panel_height,
        bgcolor="#4D182006",
        border=ft.Border.all(scale, ft.Colors.with_opacity(0.11, "#FFFFFF")),
        border_radius=52 * scale,
        blur=ft.Blur(16 * scale, 16 * scale),
        clip_behavior=ft.ClipBehavior.HARD_EDGE,
        shadow=common.shadow(scale, blur=12, offset_y=8),
        content=ft.Stack(
            width=panel_width,
            height=panel_height,
            controls=[
                ft.Container(
                    left=0,
                    top=106 * scale,
                    width=panel_width,
                    alignment=ft.Alignment.CENTER,
                    content=ft.Text(
                        "Admin Portal",
                        size=27 * scale,
                        color="#FFFFFF",
                        font_family="Inter",
                        weight=ft.FontWeight.W_800,
                        style=common.text_shadow(scale),
                    ),
                ),
                ft.Container(
                    left=0,
                    top=145 * scale,
                    width=panel_width,
                    alignment=ft.Alignment.CENTER,
                    content=ft.Text(
                        "Restricted Administrator Access",
                        size=15 * scale,
                        color="#FFFFFF",
                        font_family="Inter",
                        weight=ft.FontWeight.W_500,
                        no_wrap=True,
                        style=common.text_shadow(scale),
                    ),
                ),
                ft.Container(
                    left=(329 - 281) / 2 * scale,
                    top=194 * scale,
                    content=_login_field(
                        scale,
                        width=field_width,
                        value=state.identifier,
                        hint="Admin Email or Username",
                        icon_asset=common.USER_ICON_ASSET,
                        icon_width=19,
                        icon_height=20,
                        on_change=on_identifier_change,
                        on_submit=on_sign_in,
                    ),
                ),
                ft.Container(
                    left=(329 - 281) / 2 * scale,
                    top=267 * scale,
                    content=_login_field(
                        scale,
                        width=field_width,
                        value=state.password,
                        hint="Password",
                        icon_asset=common.PASSWORD_ICON_ASSET,
                        icon_width=21,
                        icon_height=23,
                        on_change=on_password_change,
                        password=True,
                        visible=state.password_visible,
                        on_toggle=on_toggle_password,
                        on_submit=on_sign_in,
                    ),
                ),
                ft.Container(
                    left=(329 - 281) / 2 * scale,
                    top=334 * scale,
                    content=_sign_in_button(
                        scale,
                        width=field_width,
                        on_click=on_sign_in,
                    ),
                ),
            ],
        ),
    )


def mobile_screen(
    scale: float,
    state: AdminLoginState,
    on_identifier_change: Callable[[ft.ControlEvent], None],
    on_password_change: Callable[[ft.ControlEvent], None],
    on_toggle_password: Callable[[ft.ControlEvent], None],
    on_sign_in: Callable[[ft.ControlEvent], None],
) -> ft.Stack:
    return ft.Stack(
        width=FRAME_WIDTH * scale,
        height=FRAME_HEIGHT * scale,
        clip_behavior=ft.ClipBehavior.HARD_EDGE,
        controls=[
            _mobile_panel(
                scale,
                state,
                on_identifier_change,
                on_password_change,
                on_toggle_password,
                on_sign_in,
            ),
            *common.mobile_brand(scale, mark_only=True),
        ],
    )


def desktop_screen(
    width: float,
    height: float,
    state: AdminLoginState,
    on_identifier_change: Callable[[ft.ControlEvent], None],
    on_password_change: Callable[[ft.ControlEvent], None],
    on_toggle_password: Callable[[ft.ControlEvent], None],
    on_sign_in: Callable[[ft.ControlEvent], None],
) -> ft.Stack:
    scale = common.clamp(min(width / 1366, height / 900), 0.78, 1.2)
    panel_width = min(500 * scale, width - 48 * scale)
    panel_height = 490 * scale
    left = (width - panel_width) / 2
    top = max((height - panel_height) / 2 + 32 * scale, 30 * scale)
    field_width = min(380 * scale, panel_width - 56 * scale)
    panel = ft.Container(
        left=left,
        top=top,
        width=panel_width,
        height=panel_height,
        bgcolor="#4D182006",
        border=ft.Border.all(scale, ft.Colors.with_opacity(0.11, "#FFFFFF")),
        border_radius=52 * scale,
        blur=ft.Blur(16 * scale, 16 * scale),
        shadow=common.shadow(scale, blur=12, offset_y=8),
        padding=28 * scale,
        content=ft.Column(
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            alignment=ft.MainAxisAlignment.CENTER,
            spacing=16 * scale,
            controls=[
                ft.Text(
                    "Admin Portal",
                    size=31 * scale,
                    color="#FFFFFF",
                    font_family="Inter",
                    weight=ft.FontWeight.W_800,
                    style=common.text_shadow(scale),
                ),
                ft.Text(
                    "Restricted Administrator Access",
                    size=17 * scale,
                    color="#FFFFFF",
                    font_family="Inter",
                    style=common.text_shadow(scale),
                ),
                ft.Container(height=4 * scale),
                _login_field(
                    scale,
                    width=field_width,
                    value=state.identifier,
                    hint="Admin Email or Username",
                    icon_asset=common.USER_ICON_ASSET,
                    icon_width=19,
                    icon_height=20,
                    on_change=on_identifier_change,
                    on_submit=on_sign_in,
                ),
                _login_field(
                    scale,
                    width=field_width,
                    value=state.password,
                    hint="Password",
                    icon_asset=common.PASSWORD_ICON_ASSET,
                    icon_width=21,
                    icon_height=23,
                    on_change=on_password_change,
                    password=True,
                    visible=state.password_visible,
                    on_toggle=on_toggle_password,
                    on_submit=on_sign_in,
                ),
                _sign_in_button(scale, width=field_width, on_click=on_sign_in),
            ],
        ),
    )
    mark_size = 104 * scale
    return ft.Stack(
        width=width,
        height=height,
        clip_behavior=ft.ClipBehavior.NONE,
        controls=[
            panel,
            ft.Image(
                src=common.MARK_ASSET,
                left=(width - mark_size) / 2,
                top=top - 48 * scale,
                width=mark_size,
                height=91 * scale,
                fit=ft.BoxFit.CONTAIN,
            ),
        ],
    )


def main(
    page: ft.Page,
    *,
    initial_view: str = "login",
    additional_buyers=None,
    on_shared_logout=None,
    repository: BuyerRepository | None = None,
) -> None:
    from views.admin_portal import (
        buyer_details as buyer_details_screen,
        buyers as buyers_screen,
        dashboard,
        edit_buyer as edit_buyer_screen,
        offer_verification,
        offer_management,
        pending_offer_submissions,
        settings as settings_screen,
        user_management as user_management_screen,
    )
    from security.admin_portal import reauthentication
    from views.admin_portal.register_buyer import BuyerRegistrationState
    from data.admin_portal.buyer_repository import (
        InMemoryBuyerRepository,
        SupabaseBuyerRepository,
    )
    from viewmodels.admin_portal.buyer_viewmodel import BuyerRecordsViewModel
    from data.admin_portal.data import (
        AdminActivity,
        AdminBuyer,
        ManagedOffer,
        PendingOffer,
        SAMPLE_MANAGED_OFFERS,
        SAMPLE_ACTIVITIES,
        SAMPLE_BUYERS,
        SAMPLE_PENDING_OFFERS,
        count_active_verified_offers,
    )
    from views.farmer_portal import account_preview, offer_preview

    common.configure_page(page, "umAnI – Admin Login")
    state = AdminLoginState()
    sample_pending_offers = list(SAMPLE_PENDING_OFFERS)
    live_buyer_mode = repository is not None
    buyer_repository = (
        repository
        if repository is not None
        else InMemoryBuyerRepository(
            [*SAMPLE_BUYERS, *(additional_buyers or ())]
        )
    )

    def require_sensitive_admin_auth(
        on_verified: Callable[[], None],
        *,
        purpose: str = "this sensitive action",
    ) -> None:
        if not live_buyer_mode:
            on_verified()
            return
        if not isinstance(buyer_repository, SupabaseBuyerRepository):
            common.show_feedback(
                page,
                "Sensitive actions require the authenticated Admin session.",
            )
            return
        reauthentication.require_recent_authentication(
            page,
            buyer_repository.supabase,
            on_verified,
            lambda message: common.show_feedback(page, message),
            purpose=purpose,
        )

    buyer_viewmodel = BuyerRecordsViewModel(buyer_repository)
    buyer_load_failed = False
    try:
        buyers = buyer_repository.list_buyers()
    except Exception:
        if not live_buyer_mode:
            raise
        logger.exception("Could not load Admin buyer records.")
        buyers = []
        buyer_load_failed = True
    buyer_total = {
        "value": len(buyers)
        if live_buyer_mode
        else 28 + len(additional_buyers or ())
    }
    edit_buyer_state = {"value": BuyerRegistrationState()}
    edit_field_errors = {"value": {}}
    settings_page = {"value": "main"}
    password_change_state = {"current": "", "new": "", "confirm": ""}
    selected_pending_offer = {"value": None}
    pending_return_view = {"name": "offers"}
    offer_management_state = {"status": "All", "query": "", "business_type": "All Types"}
    offer_detail_return_view = {"name": "pending_submissions"}
    live_offers: list[PendingOffer] = []
    live_offers_loaded = False
    live_offers_loading = False
    live_offers_error = False
    current_buyer = {"value": buyers[0] if buyers else None}
    activities = list(SAMPLE_ACTIVITIES)
    def active_verified_offer_count() -> int:
        if live_buyer_mode:
            return count_active_verified_offers(buyers)
        return sum(
            offer.status.casefold() == "verified"
            for offer in managed_offers()
        )

    current_view = {"name": initial_view}
    user_access_records: list[Mapping[str, object]] = []
    user_access_error = {"value": ""}
    root = ft.Container(expand=True, padding=0)
    page.add(root)

    def refresh_buyers() -> None:
        nonlocal buyer_load_failed
        try:
            refreshed_buyers = buyer_repository.list_buyers()
        except Exception:
            buyer_load_failed = True
            raise
        buyers[:] = refreshed_buyers
        buyer_load_failed = False
        if live_buyer_mode:
            buyer_total["value"] = len(buyers)

    def buyer_for_identifier(identifier: str) -> AdminBuyer | None:
        key = identifier.strip().casefold()
        return next(
            (
                buyer
                for buyer in buyers
                if key
                and key
                in {
                    buyer.account_identifier.strip().casefold(),
                    buyer.email.strip().casefold(),
                }
            ),
            None,
        )

    def offer_business_details(identifier: str) -> tuple[str, str]:
        buyer = buyer_for_identifier(identifier)
        if buyer is not None:
            return buyer.business_name, buyer.business_type
        account = account_preview.find_account(identifier)
        if account is not None:
            return account.business_name or account.username, account.business_type or "Other"
        return identifier, "Other"

    def format_offer_price(value: str) -> str:
        return f"₱{float(value):,.2f} / kg"

    def format_offer_quantity(value: str) -> str:
        return f"{int(value):,} kg"

    async def load_live_offers() -> None:
        nonlocal live_offers, live_offers_loaded, live_offers_loading
        nonlocal live_offers_error
        if not isinstance(buyer_repository, SupabaseBuyerRepository):
            live_offers_loading = False
            live_offers_error = True
            render()
            return
        try:
            refreshed_offers = await asyncio.to_thread(
                buyer_repository.list_offers
            )
        except Exception as error:
            error_handling.handle_database_error(
                error,
                "loading offer records",
                page=page,
                user_message="Offer records could not be loaded. Please try again.",
            )
            live_offers_loaded = False
            live_offers_error = True
        else:
            live_offers = refreshed_offers
            live_offers_loaded = True
            live_offers_error = False
        finally:
            live_offers_loading = False
        render()

    def pending_offers() -> list[PendingOffer]:
        if live_buyer_mode:
            if not live_offers_loaded:
                return []
            return [
                offer
                for offer in live_offers
                if offer.status == "Pending Admin Verification"
            ]

        shared = []
        for record in offer_preview.all_offers():
            if record.status != offer_preview.PENDING_ADMIN_VERIFICATION:
                continue
            buyer_name, business_type = offer_business_details(
                record.buyer_identifier
            )
            shared.append(
                PendingOffer(
                    buyer_name=buyer_name,
                    business_type=business_type,
                    buying_price=format_offer_price(record.buying_price),
                    accepted_quantity=format_offer_quantity(
                        record.accepted_quantity
                    ),
                    payment_conditions=record.payment_method,
                    submitted_at=record.submitted_at,
                    last_updated=record.last_updated,
                    buyer_identifier=record.buyer_identifier,
                    requirements=record.requirements,
                    status_note=record.status_note,
                )
            )
        return [*sample_pending_offers, *shared]

    def managed_offers() -> list[ManagedOffer]:
        if live_buyer_mode:
            if not live_offers_loaded:
                return []
            return [
                ManagedOffer(
                    buyer_name=offer.buyer_name,
                    business_type=offer.business_type,
                    status=offer.status,
                    buying_price=offer.buying_price,
                    accepted_quantity=offer.accepted_quantity,
                    last_updated="",
                    payment_conditions=offer.payment_conditions,
                    requirements=offer.requirements,
                    offer_id=offer.offer_id,
                    buyer_profile_id=offer.buyer_profile_id,
                    submitted_at=offer.submitted_at,
                    status_note=offer.status_note,
                )
                for offer in live_offers
            ]
        shared = []
        for record in offer_preview.all_offers():
            buyer_name, business_type = offer_business_details(
                record.buyer_identifier
            )
            shared.append(
                offer_management.ManagedOffer(
                    buyer_name=buyer_name,
                    business_type=business_type,
                    status=record.status,
                    buying_price=format_offer_price(record.buying_price),
                    accepted_quantity=format_offer_quantity(
                        record.accepted_quantity
                    ),
                    last_updated=record.last_updated,
                    payment_conditions=record.payment_method,
                    requirements=record.requirements,
                    status_note=record.status_note,
                    buyer_identifier=record.buyer_identifier,
                )
            )
        return [*SAMPLE_MANAGED_OFFERS, *shared]

    def all_offer_details() -> list[PendingOffer]:
        offers = [
            PendingOffer(
                buyer_name=offer.buyer_name,
                business_type=offer.business_type,
                buying_price=offer.buying_price,
                accepted_quantity=offer.accepted_quantity,
                payment_conditions=offer.payment_conditions,
                submitted_at=offer.submitted_at or offer.last_updated,
                last_updated=offer.last_updated,
                requirements=offer.requirements,
                offer_id=offer.offer_id,
                buyer_profile_id=offer.buyer_profile_id,
                status=offer.status,
                status_note=offer.status_note,
                buyer_identifier=offer.buyer_identifier,
            )
            for offer in managed_offers()
        ]
        known_offer_ids = {
            offer.offer_id for offer in offers if offer.offer_id is not None
        }
        known_preview_records = {
            (
                offer.buyer_name,
                offer.status,
                offer.buying_price,
                offer.accepted_quantity,
            )
            for offer in offers
        }
        for offer in pending_offers():
            if (
                (offer.offer_id is not None and offer.offer_id in known_offer_ids)
                or (
                    offer.offer_id is None
                    and (
                        offer.buyer_name,
                        offer.status,
                        offer.buying_price,
                        offer.accepted_quantity,
                    )
                    in known_preview_records
                )
            ):
                continue
            offers.append(offer)
        return offers

    def sync_buyer_offer_view(record) -> None:
        key = record.buyer_identifier.strip().casefold()
        for index, buyer in enumerate(buyers):
            identifiers = {
                buyer.account_identifier.strip().casefold(),
                buyer.email.strip().casefold(),
            }
            if not key or key not in identifiers:
                continue
            offer_status = (
                "Verified"
                if record.status == offer_preview.VERIFIED
                else "Needs Confirmation"
                if record.status == offer_preview.NEEDS_CONFIRMATION
                else "Rejected"
                if record.status == offer_preview.REJECTED
                else "Pending"
            )
            updated = replace(
                buyer,
                offer_status=offer_status,
                offer_price=format_offer_price(record.buying_price),
                accepted_quantity=format_offer_quantity(
                    record.accepted_quantity
                ),
                payment_conditions=record.payment_method,
                last_confirmation=record.last_updated,
                offer_submitted=True,
                offer_requirements=record.requirements,
            )
            buyers[index] = updated
            if current_buyer["value"] is buyer:
                current_buyer["value"] = updated
            return

    def on_identifier_change(event: ft.ControlEvent) -> None:
        state.identifier = event.control.value or ""

    def on_password_change(event: ft.ControlEvent) -> None:
        state.password = event.control.value or ""

    def on_toggle_password(_event: ft.ControlEvent) -> None:
        state.password_visible = not state.password_visible
        render()

    def on_sign_in(_event: ft.ControlEvent) -> None:
        common.show_feedback(
            page,
            "Sign in through the shared umAnI login. This screen does not "
            "authenticate Admin accounts.",
        )

    def on_dashboard(_event: ft.ControlEvent) -> None:
        current_view["name"] = "dashboard"
        render()

    def load_user_access() -> None:
        if not isinstance(buyer_repository, SupabaseBuyerRepository):
            raise RuntimeError("User access management requires the authenticated portal.")
        user_access_records[:] = buyer_repository.list_user_access()
        user_access_error["value"] = ""

    def on_open_user_management(
        _event: ft.ControlEvent | None = None,
    ) -> None:
        current_view["name"] = "user_management"
        try:
            load_user_access()
        except UserAccessLoadError as error:
            user_access_error["value"] = str(error)
        except Exception as error:
            logger.warning("User access load failed (%s).", type(error).__name__)
            user_access_error["value"] = (
                "The account list could not be loaded. Check the Admin service and "
                "connection, then refresh."
            )
        render()

    def on_refresh_user_access(_event: ft.ControlEvent | None = None) -> None:
        try:
            load_user_access()
        except UserAccessLoadError as error:
            user_access_error["value"] = str(error)
        except Exception as error:
            logger.warning("User access refresh failed (%s).", type(error).__name__)
            user_access_error["value"] = (
                "The account list could not be loaded. Check the Admin service and "
                "connection, then refresh."
            )
        render()

    def run_user_access_action(action: str, **values: object) -> None:
        require_sensitive_admin_auth(
            lambda: perform_user_access_action(action, **values),
            purpose=(
                "this invitation"
                if action == "create"
                else "this user-management action"
            ),
        )

    def perform_user_access_action(action: str, **values: object) -> None:
        if not isinstance(buyer_repository, SupabaseBuyerRepository):
            user_access_error["value"] = (
                "User access management is available only in the authenticated portal."
            )
            render()
            return
        try:
            if action == "reset_password":
                user_id = values.get("user_id")
                if not isinstance(user_id, str):
                    raise ValueError("A user ID is required for password reset.")
                buyer_repository.reset_user_password(user_id)
            else:
                buyer_repository.manage_user_access(action, **values)
        except Exception:
            user_access_error["value"] = (
                "The password reset email could not be sent."
                if action == "reset_password"
                else (
                    "The invitation request failed. Check the recipient address and "
                    "Supabase Auth email configuration before retrying."
                )
                if action == "create"
                else "The user-access change was rejected or could not be saved."
            )
            render()
            return

        if action != "reset_password":
            try:
                load_user_access()
            except UserAccessLoadError as error:
                user_access_error["value"] = str(error)
                common.show_feedback(
                    page,
                    "The user-access change succeeded, but the account list could not be refreshed.",
                )
                render()
                return
            except Exception as error:
                logger.warning(
                    "User access refresh after a change failed (%s).",
                    type(error).__name__,
                )
                user_access_error["value"] = (
                    "The account list could not be refreshed. The user-access change "
                    "was submitted successfully."
                )
                common.show_feedback(
                    page,
                    "The user-access change succeeded, but the account list could not be refreshed.",
                )
                render()
                return

        user_access_error["value"] = ""
        message = (
            "The password reset email was sent."
            if action == "reset_password"
            else (
                "Supabase Auth accepted the invitation request. Email delivery is not "
                "confirmed; the recipient must use the setup link before signing in."
            )
            if action == "create"
            else "User access was updated."
        )
        common.show_feedback(page, message)
        render()

    def on_create_user(values: dict[str, str]) -> None:
        run_user_access_action("create", **values)

    def on_set_user_active(user_id: str, is_active: bool) -> None:
        run_user_access_action(
            "set_active",
            user_id=user_id,
            is_active=is_active,
        )

    def on_assign_user_role(user_id: str, role_key: str) -> None:
        run_user_access_action("assign_role", user_id=user_id, role=role_key)

    def on_revoke_user_role(user_id: str, role_key: str) -> None:
        run_user_access_action("revoke_role", user_id=user_id, role=role_key)

    def on_reset_user_password(user_id: str) -> None:
        run_user_access_action("reset_password", user_id=user_id)

    def on_approve_auditor_request(user_id: str) -> None:
        run_user_access_action("approve_auditor", user_id=user_id)

    def on_retry_admin_data(_event: ft.ControlEvent) -> None:
        try:
            refresh_buyers()
        except Exception:
            logger.exception("Could not refresh Admin buyer records.")
            common.show_feedback(
                page,
                "Buyer records could not be loaded. Please try again.",
            )
        render()

    def on_open_settings(_event: ft.ControlEvent | None = None) -> None:
        settings_page["value"] = "main"
        current_view["name"] = "settings"
        render()

    def on_settings_subpage(name: str) -> None:
        settings_page["value"] = name
        render()

    def on_settings_detail_back(_event: ft.ControlEvent | None = None) -> None:
        settings_page["value"] = "main"
        render()

    def on_settings_password_change(key: str, event: ft.ControlEvent) -> None:
        password_change_state[key] = event.control.value or ""

    def on_submit_password_change(_event: ft.ControlEvent) -> None:
        current_password = password_change_state["current"]
        new_password = password_change_state["new"]
        confirm_password = password_change_state["confirm"]
        if not current_password:
            common.show_feedback(page, "Enter your current password.")
            return
        ok, error = services.validation.password(new_password, "New password")
        if not ok:
            common.show_feedback(page, error)
            return
        ok, error = services.validation.confirm_password(new_password, confirm_password)
        if not ok:
            common.show_feedback(page, error)
            return
        common.show_feedback(page, "Password changes are unavailable until authentication is connected.")

    def on_logout(_event: ft.ControlEvent) -> None:
        if on_shared_logout is not None:
            on_shared_logout()
            return
        state.identifier = ""
        state.password = ""  # nosec B105
        state.password_visible = False
        current_view["name"] = "login"
        render()

    def on_buyers(_event: ft.ControlEvent | None = None) -> None:
        current_view["name"] = "buyers"
        render()

    def on_view_all_buyers(_event: ft.ControlEvent | None = None) -> None:
        buyer_viewmodel.set_search_query("")
        current_view["name"] = "buyers"
        render()

    def on_search_buyers(event: ft.ControlEvent) -> None:
        buyer_viewmodel.set_search_query(event.control.value or "")

    def show_buyer_details(buyer) -> None:
        current_buyer["value"] = buyer
        current_view["name"] = "buyer_details"
        render()

    def on_buyer_details(buyer):
        return lambda _event: show_buyer_details(buyer)

    def on_edit_buyer(_event: ft.ControlEvent) -> None:
        buyer = current_buyer["value"]
        if buyer is None:
            common.show_feedback(
                page,
                "Select a buyer before editing details.",
            )
            return
        edit_buyer_state["value"] = BuyerRegistrationState(
            business_name=buyer.business_name,
            business_type=buyer.business_type,
            address=buyer.address,
            contact_number=buyer.contact_number,
            email=buyer.email,
            account_active=buyer.active,
            buyer_verification_status=buyer.buyer_verification_status,
        )
        current_view["name"] = "edit_buyer"
        render()

    def on_edit_buyer_field_change(key: str, event: ft.ControlEvent) -> None:
        setattr(edit_buyer_state["value"], key, event.control.value or "")
        edit_field_errors["value"].pop(key, None)
        render()

    def on_edit_buyer_type_change(event: ft.ControlEvent) -> None:
        edit_buyer_state["value"].business_type = event.control.value or ""

    def on_edit_buyer_setting(key: str, value: bool | str) -> None:
        setattr(edit_buyer_state["value"], key, value)
        render()

    def on_cancel_edit_buyer(_event: ft.ControlEvent | None = None) -> None:
        current_view["name"] = "buyer_details"
        render()

    def on_save_edit_buyer(_event: ft.ControlEvent) -> None:
        require_sensitive_admin_auth(
            lambda: perform_save_edit_buyer(None)
        )

    def perform_save_edit_buyer(_event: ft.ControlEvent | None) -> None:
        buyer = current_buyer["value"]
        if buyer is None:
            common.show_feedback(page, "No buyer is selected.")
            return
        form = edit_buyer_state["value"]
        checks = [
            ("business_name", services.validation.business_name(form.business_name, "Business name")),
            ("business_type", services.validation.dropdown_value(
                form.business_type,
                ("Palay Trader", "Rice Trader", "Rice Mill", "Cooperative", "Other"),
                "Business type",
            )),
            ("address", services.validation.address(form.address, "Address / location")),
            ("email", services.validation.email(form.email.strip().lower(), "Email address")),
        ]
        contact_editable = encryption_service_configured()
        if contact_editable:
            checks.append(
                (
                    "contact_number",
                    services.validation.philippine_mobile(
                        form.contact_number,
                        "Contact number",
                    ),
                )
            )
        field_errors = {key: error for key, (ok, error) in checks if not ok}
        if field_errors:
            edit_field_errors["value"] = field_errors
            render()
            common.show_feedback(page, "Please correct the highlighted buyer fields.")
            return
        edit_field_errors["value"] = {}
        updated = replace(
            buyer,
            business_name=form.business_name.strip(),
            business_type=form.business_type,
            address=form.address.strip(),
            contact_number=(
                services.validation.normalize_philippine_mobile(form.contact_number)
                or form.contact_number.strip()
                if contact_editable
                else ""
            ),
            email=form.email.strip().lower(),
            active=form.account_active,
            buyer_verification_status=form.buyer_verification_status,
            buyer_verification_reason=(
                buyer.buyer_verification_reason
                if form.buyer_verification_status == "Rejected"
                else ""
            ),
        )
        try:
            buyer_viewmodel.update_buyer(buyer, updated)
        except ValueError as error:
            common.show_feedback(page, str(error))
            return
        except Exception:
            common.show_feedback(
                page,
                "Buyer details could not be updated. Please try again.",
            )
            return
        try:
            refresh_buyers()
        except Exception:
            current_buyer["value"] = updated
            current_view["name"] = "buyer_details"
            render()
            common.show_feedback(
                page,
                "Buyer details were saved, but the buyer list could not be refreshed.",
            )
            return
        if live_buyer_mode:
            current_buyer["value"] = next(
                (
                    item
                    for item in buyers
                    if item.buyer_profile_id == buyer.buyer_profile_id
                ),
                updated,
            )
        else:
            current_buyer["value"] = updated
            account_preview.set_buyer_verification(
                buyer.email,
                updated.buyer_verification_status,
                updated.buyer_verification_reason,
            )
        current_view["name"] = "buyer_details"
        render()
        message = (
            f"{current_buyer['value'].business_name} details updated."
            if live_buyer_mode
            else f"{updated.business_name} details updated in this preview."
        )
        common.show_feedback(page, message)

    def on_deactivate_buyer(_event: ft.ControlEvent) -> None:
        require_sensitive_admin_auth(
            lambda: perform_deactivate_buyer(None)
        )

    def perform_deactivate_buyer(_event: ft.ControlEvent | None) -> None:
        buyer = current_buyer["value"]
        if buyer is None:
            common.show_feedback(page, "No buyer is selected.")
            return

        active = not buyer.active
        if live_buyer_mode:
            if not buyer.buyer_profile_id:
                common.show_feedback(
                    page,
                    "The buyer profile ID is missing, so account status cannot be changed.",
                )
                return
            try:
                buyer_repository.set_buyer_active(buyer.buyer_profile_id, active)
            except Exception as error:
                error_handling.handle_database_error(
                    error,
                    "changing buyer account status",
                    page=page,
                    user_message="The buyer account status could not be changed. Please try again.",
                )
                return

            try:
                refreshed_buyers = buyer_repository.list_buyers()
            except Exception as error:
                error_handling.handle_database_error(
                    error,
                    "refreshing buyer list after activation",
                    page=page,
                    user_message="The account status was changed, but buyer records could not be refreshed.",
                )
                return

            buyers[:] = refreshed_buyers
            buyer_total["value"] = len(buyers)
            updated_buyer = next(
                (
                    item
                    for item in buyers
                    if item.buyer_profile_id == buyer.buyer_profile_id
                ),
                None,
            )
            if updated_buyer is None:
                current_buyer["value"] = None
                current_view["name"] = "buyers"
                render()
                common.show_feedback(
                    page,
                    "The account status was changed, but the buyer was not in the refreshed list.",
                )
                return

            current_buyer["value"] = updated_buyer
            render()
            action = "activated" if active else "deactivated"
            common.show_feedback(
                page,
                f"{updated_buyer.business_name} was {action}.",
            )
            return

        account_identifier = buyer.account_identifier or buyer.email
        account_updated = account_preview.set_buyer_active(
            account_identifier, active
        )
        if buyer.account_identifier and not account_updated:
            common.show_feedback(
                page,
                "The buyer account could not be found in this preview.",
            )
            return
        updated = replace(buyer, active=active)
        buyer_viewmodel.update_buyer(buyer, updated)
        refresh_buyers()
        current_buyer["value"] = updated
        render()
        action = "activated" if active else "deactivated"
        common.show_feedback(
            page,
            f"{buyer.business_name} was {action} in this preview.",
        )

    def update_buyer_verification(status: str, reason: str = "") -> None:
        require_sensitive_admin_auth(
            lambda: perform_buyer_verification_update(status, reason)
        )

    def perform_buyer_verification_update(status: str, reason: str = "") -> None:
        buyer = current_buyer["value"]
        if status not in {"Verified", "Rejected"}:
            common.show_feedback(page, "Select a valid verification status.")
            return
        if status == "Rejected":
            ok, error = services.validation.text_length(reason, "Rejection reason", min_length=3, max_length=500)
            if not ok:
                common.show_feedback(page, error)
                return
        if live_buyer_mode:
            if not isinstance(buyer_repository, SupabaseBuyerRepository):
                common.show_feedback(
                    page,
                    "Buyer verification is not supported by this repository.",
                )
                return
            if buyer is None or not buyer.buyer_profile_id:
                common.show_feedback(
                    page,
                    "The buyer profile ID is missing, so verification cannot be updated.",
                )
                return
            try:
                buyer_repository.review_buyer(
                    buyer.buyer_profile_id,
                    status,
                    reason,
                )
            except Exception as error:
                error_handling.handle_database_error(
                    error,
                    "updating buyer verification",
                    page=page,
                    user_message="Buyer verification could not be updated. Please try again.",
                )
                return

            try:
                refreshed_buyers = buyer_repository.list_buyers()
            except Exception as error:
                error_handling.handle_database_error(
                    error,
                    "refreshing buyer list",
                    page=page,
                    user_message="The review was saved, but the buyer list could not be refreshed.",
                )
                return

            buyers[:] = refreshed_buyers
            buyer_total["value"] = len(buyers)
            updated_buyer = next(
                (
                    item
                    for item in buyers
                    if item.buyer_profile_id == buyer.buyer_profile_id
                ),
                None,
            )
            if updated_buyer is None:
                current_buyer["value"] = None
                current_view["name"] = "buyers"
                render()
                common.show_feedback(
                    page,
                    "The review was saved, but the buyer was not in the refreshed list.",
                )
                return
            current_buyer["value"] = updated_buyer
            render()
            common.show_feedback(
                page,
                f"{updated_buyer.business_name} verification set to {status}.",
            )
            return

        updated = replace(
            buyer,
            buyer_verification_status=status,
            buyer_verification_reason=reason,
        )
        buyer_viewmodel.update_buyer(buyer, updated)
        refresh_buyers()
        current_buyer["value"] = updated
        account_preview.set_buyer_verification(buyer.email, status, reason)
        render()
        common.show_feedback(page, f"{buyer.business_name} verification set to {status} in this preview.")

    def on_approve_buyer_verification(_event: ft.ControlEvent) -> None:
        update_buyer_verification("Verified")

    def on_reject_buyer_verification(_event: ft.ControlEvent) -> None:
        if live_buyer_mode and (
            current_buyer["value"] is None
            or not current_buyer["value"].buyer_profile_id
        ):
            common.show_feedback(
                page,
                "The buyer profile ID is missing, so verification cannot be updated.",
            )
            return

        reason_field = ft.TextField(
            label="Reason for rejection",
            multiline=True,
            min_lines=2,
            max_lines=4,
            autofocus=True,
        )

        def close_dialog(_event: ft.ControlEvent) -> None:
            page.pop_dialog()

        def confirm_rejection(_event: ft.ControlEvent) -> None:
            reason = (reason_field.value or "").strip()
            ok, error = services.validation.text_length(reason, "Rejection reason", min_length=3, max_length=500)
            if not ok:
                common.show_feedback(page, error)
                return
            close_dialog(_event)
            update_buyer_verification("Rejected", reason)

        page.show_dialog(
            ft.AlertDialog(
                modal=True,
                title=ft.Text("Reject buyer"),
                content=reason_field,
                actions=[
                    ft.TextButton("Cancel", on_click=close_dialog),
                    ft.TextButton("Reject", on_click=confirm_rejection),
                ],
                actions_alignment=ft.MainAxisAlignment.END,
            )
        )

    def on_retry_buyer_geocoding(_event: ft.ControlEvent) -> None:
        require_sensitive_admin_auth(
            lambda: perform_retry_buyer_geocoding(None)
        )

    def perform_retry_buyer_geocoding(
        _event: ft.ControlEvent | None,
    ) -> None:
        buyer = current_buyer["value"]
        if buyer is None:
            common.show_feedback(page, "No buyer is selected.")
            return
        if not buyer.buyer_profile_id:
            common.show_feedback(
                page,
                "The buyer profile ID is missing, so geocoding cannot be retried.",
            )
            return
        if live_buyer_mode:
            if not isinstance(buyer_repository, SupabaseBuyerRepository):
                common.show_feedback(page, "Supabase client not available.")
                return
            supabase = buyer_repository.supabase
            try:
                session = supabase.auth.get_session()
                access_token = getattr(session, "access_token", None)
                if not isinstance(access_token, str) or not access_token.strip():
                    common.show_feedback(
                        page,
                        "Your Admin session has expired. Sign in again and retry.",
                    )
                    return
                result = supabase.functions.invoke(
                    "admin-retry-buyer-geocoding",
                    {
                        "body": {"buyer_profile_id": buyer.buyer_profile_id},
                        "headers": {
                            "Authorization": f"Bearer {access_token}",
                        },
                        "responseType": "json",
                    },
                )
                status = result.get("status") if isinstance(result, dict) else None
                message = result.get("message") if isinstance(result, dict) else "Unknown response"
                if status == "success":
                    try:
                        refreshed_buyers = buyer_repository.list_buyers()
                        buyers[:] = refreshed_buyers
                        buyer_total["value"] = len(buyers)
                        updated_buyer = next(
                            (
                                item
                                for item in buyers
                                if item.buyer_profile_id == buyer.buyer_profile_id
                            ),
                            None,
                        )
                        if updated_buyer:
                            current_buyer["value"] = updated_buyer
                    except Exception as error:
                        error_handling.handle_database_error(
                            error,
                            "refreshing buyer records after geocoding",
                            page=page,
                            user_message=(
                                "Geocoding completed, but buyer records could not be "
                                "refreshed. Please reload the buyer list."
                            ),
                        )
                        render()
                        return
                    render()
                    common.show_feedback(
                        page,
                        f"Geocoding successful for {buyer.business_name}: {message}",
                    )
                elif status == "needs_review":
                    # Refresh to show updated status
                    try:
                        refreshed_buyers = buyer_repository.list_buyers()
                        buyers[:] = refreshed_buyers
                        buyer_total["value"] = len(buyers)
                        updated_buyer = next(
                            (
                                item
                                for item in buyers
                                if item.buyer_profile_id == buyer.buyer_profile_id
                            ),
                            None,
                        )
                        if updated_buyer:
                            current_buyer["value"] = updated_buyer
                    except Exception as error:
                        error_handling.handle_database_error(
                            error,
                            "refreshing buyer records after geocoding",
                            page=page,
                            user_message=(
                                "Geocoding was processed, but buyer records could not be refreshed. "
                                "Please reload the buyer list."
                            ),
                        )
                    render()
                    common.show_feedback(
                        page,
                        f"Geocoding needs review for {buyer.business_name}: {message}",
                    )
                else:
                    common.show_feedback(
                        page,
                        f"Geocoding failed for {buyer.business_name}: {message}",
                    )
            except FunctionsHttpError as error:
                if error.status == 403:
                    common.show_feedback(page, "You are not authorized to retry geocoding.")
                elif error.status == 404:
                    common.show_feedback(page, "The buyer profile was not found.")
                else:
                    detail = error.message.strip()
                    if (
                        not detail
                        or len(detail) > 240
                        or "\n" in detail
                        or "://" in detail
                    ):
                        detail = (
                            "Geocoding failed in staging. Check the Edge Function "
                            "logs for the failure reason."
                        )
                    error_handling.handle_network_error(
                        error,
                        "geocoding request",
                        page=page,
                        user_message=detail,
                    )
            except Exception as error:
                error_handling.handle_unexpected_error(
                    error,
                    "geocoding retry",
                    page=page,
                    user_message="Geocoding retry failed. Please try again.",
                )
            return
        # Preview mode: just show feedback
        common.show_feedback(
            page,
            f"Geocoding retry triggered for {buyer.business_name} in preview mode.",
        )

    def on_review_offers(_event: ft.ControlEvent | None = None) -> None:
        selected_pending_offer["value"] = None
        current_view["name"] = "offers"
        render()

    def on_offers_navigation(_event: ft.ControlEvent | None = None) -> None:
        selected_pending_offer["value"] = None
        offer_management_state.update(
            status="All",
            query="",
            business_type="All Types",
        )
        current_view["name"] = "offer_management"
        render()

    def on_pending_submissions(_event: ft.ControlEvent | None = None) -> None:
        pending_return_view["name"] = "offers"
        current_view["name"] = "pending_submissions"
        render()

    def on_pending_back(_event: ft.ControlEvent | None = None) -> None:
        current_view["name"] = pending_return_view["name"]
        render()

    def on_offer_status_change(status: str) -> None:
        offer_management_state["status"] = status
        render()

    def on_offer_search(event: ft.ControlEvent) -> None:
        offer_management_state["query"] = event.control.value or ""

    def on_offer_business_type(event: ft.ControlEvent) -> None:
        offer_management_state["business_type"] = event.control.value or "All Types"
        render()

    def on_refresh_offers(_event: ft.ControlEvent | None = None) -> None:
        nonlocal live_offers_loaded, live_offers_error
        if live_buyer_mode:
            live_offers_loaded = False
            live_offers_error = False
        render()
        if not live_buyer_mode:
            common.show_feedback(page, "Preview offers reloaded.")

    def on_open_managed_offer(offer: ManagedOffer):
        selected_pending_offer["value"] = PendingOffer(
            buyer_name=offer.buyer_name,
            business_type=offer.business_type,
            buying_price=offer.buying_price,
            accepted_quantity=offer.accepted_quantity,
            payment_conditions=offer.payment_conditions,
            submitted_at=offer.submitted_at or offer.last_updated,
            last_updated=offer.last_updated,
            buyer_identifier=offer.buyer_identifier,
            requirements=offer.requirements,
            offer_id=offer.offer_id,
            buyer_profile_id=offer.buyer_profile_id,
            status=offer.status,
            status_note=offer.status_note,
        )
        offer_detail_return_view["name"] = "offer_management"
        current_view["name"] = "offers"
        render()

    def on_open_pending_offer(offer):
        selected_pending_offer["value"] = offer
        offer_detail_return_view["name"] = "pending_submissions"
        current_view["name"] = "offers"
        render()

    def pending_detail_back(_event: ft.ControlEvent | None = None) -> None:
        if selected_pending_offer["value"] is not None:
            current_view["name"] = offer_detail_return_view["name"]
            selected_pending_offer["value"] = None
            render()
        else:
            on_dashboard(_event)

    def active_pending_offer():
        selected = selected_pending_offer["value"]
        available = pending_offers()
        if selected is not None:
            if selected.offer_id:
                return next(
                    (
                        offer
                        for offer in available
                        if offer.offer_id == selected.offer_id
                    ),
                    None,
                )
            if selected.buyer_identifier:
                return next(
                    (
                        offer
                        for offer in available
                        if offer.buyer_identifier == selected.buyer_identifier
                    ),
                    None,
                )
            if selected in available:
                return selected
        return available[0] if available else None

    def review_live_offer(
        offer: PendingOffer,
        status: str,
        note: str | None = None,
    ) -> bool:
        nonlocal live_offers_loaded, live_offers_error
        if status not in {"Verified", "Needs Confirmation", "Rejected"}:
            common.show_feedback(page, "Select a valid offer review status.")
            return False
        if not isinstance(buyer_repository, SupabaseBuyerRepository):
            common.show_feedback(
                page,
                "Offer review is not supported by this repository.",
            )
            return False
        if not offer.offer_id:
            common.show_feedback(
                page,
                "The offer ID is missing, so this offer cannot be reviewed.",
            )
            return False
        try:
            buyer_repository.review_offer(offer.offer_id, status, note)
        except Exception as error:
            error_handling.handle_database_error(
                error,
                "reviewing buyer offer",
                page=page,
                user_message="The offer review could not be completed. Please try again.",
            )
            return False
        live_offers_loaded = False
        live_offers_error = False
        try:
            refresh_buyers()
        except Exception as error:
            error_handling.handle_database_error(
                error,
                "refreshing the dashboard after offer review",
                page=page,
                user_message=(
                    "The offer review was saved, but dashboard totals could not "
                    "be refreshed."
                ),
            )
            return False
        return True

    def on_approve(_event: ft.ControlEvent) -> None:
        require_sensitive_admin_auth(
            lambda: perform_approve(None)
        )

    def perform_approve(_event: ft.ControlEvent | None) -> None:
        if live_buyer_mode:
            if not pending_offers():
                return
            reviewed = active_pending_offer()
            if reviewed is None or not review_live_offer(reviewed, "Verified"):
                return
            return_view = (
                offer_detail_return_view["name"]
                if selected_pending_offer["value"] is not None
                else None
            )
            selected_pending_offer["value"] = None
            if return_view is not None:
                current_view["name"] = return_view
            render()
            common.show_feedback(page, "Offer approved.")
            return
        if not pending_offers():
            return
        reviewed = active_pending_offer()
        if reviewed is None:
            return
        return_view = (
            offer_detail_return_view["name"]
            if selected_pending_offer["value"] is not None
            else None
        )
        if reviewed.buyer_identifier:
            record = offer_preview.set_offer_status(
                reviewed.buyer_identifier, offer_preview.VERIFIED
            )
            sync_buyer_offer_view(record)
        else:
            sample_pending_offers.remove(reviewed)
        selected_pending_offer["value"] = None
        if return_view is not None:
            current_view["name"] = return_view
        activities.insert(
            0,
            AdminActivity(
                "Offer verified",
                f"{reviewed.buyer_name}'s palay offer was approved by the administrator.",
                "Just now",
            ),
        )
        render()
        common.show_feedback(page, "Offer approved in this frontend preview.")

    def on_return(_event: ft.ControlEvent) -> None:
        require_sensitive_admin_auth(
            lambda: perform_return(None)
        )

    def perform_return(_event: ft.ControlEvent | None) -> None:
        if live_buyer_mode:
            if not pending_offers():
                return
            returned = active_pending_offer()
            if returned is None or not review_live_offer(
                returned, "Needs Confirmation"
            ):
                return
            return_view = (
                offer_detail_return_view["name"]
                if selected_pending_offer["value"] is not None
                else None
            )
            selected_pending_offer["value"] = None
            if return_view is not None:
                current_view["name"] = return_view
            render()
            common.show_feedback(page, "Offer returned for correction.")
            return
        if not pending_offers():
            return
        returned = active_pending_offer()
        if returned is None:
            return
        return_view = (
            offer_detail_return_view["name"]
            if selected_pending_offer["value"] is not None
            else None
        )
        if returned.buyer_identifier:
            record = offer_preview.set_offer_status(
                returned.buyer_identifier, offer_preview.NEEDS_CONFIRMATION
            )
            sync_buyer_offer_view(record)
        else:
            sample_pending_offers.remove(returned)
        selected_pending_offer["value"] = None
        if return_view is not None:
            current_view["name"] = return_view
        activities.insert(
            0,
            AdminActivity(
                "Offer returned for correction",
                f"{returned.buyer_name}'s offer was returned to the buyer.",
                "Just now",
            ),
        )
        render()
        common.show_feedback(page, "Offer returned in this frontend preview.")

    def on_reject(_event: ft.ControlEvent) -> None:
        rejected_offer = active_pending_offer()
        if rejected_offer is None:
            common.show_feedback(page, "No pending offer is selected.")
            return

        reason_field = ft.TextField(
            label="Reason for rejection",
            multiline=True,
            min_lines=2,
            max_lines=4,
            autofocus=True,
        )

        def close_dialog(_dialog_event: ft.ControlEvent) -> None:
            page.pop_dialog()

        def confirm_rejection(_dialog_event: ft.ControlEvent) -> None:
            reason = (reason_field.value or "").strip()
            if not reason:
                common.show_feedback(page, "Enter a reason before rejecting this offer.")
                return
            close_dialog(_dialog_event)

            def reject_after_authentication() -> None:
                if live_buyer_mode:
                    if not review_live_offer(rejected_offer, "Rejected", reason):
                        return
                elif rejected_offer.buyer_identifier:
                    record = offer_preview.set_offer_status(
                        rejected_offer.buyer_identifier,
                        offer_preview.REJECTED,
                        reason,
                    )
                    sync_buyer_offer_view(record)
                else:
                    sample_pending_offers.remove(rejected_offer)

                return_view = (
                    offer_detail_return_view["name"]
                    if selected_pending_offer["value"] is not None
                    else None
                )
                selected_pending_offer["value"] = None
                if return_view is not None:
                    current_view["name"] = return_view
                activities.insert(
                    0,
                    AdminActivity(
                        "Offer rejected",
                        f"{rejected_offer.buyer_name}'s offer was rejected.",
                        "Just now",
                    ),
                )
                render()
                common.show_feedback(page, "Offer rejected.")

            require_sensitive_admin_auth(reject_after_authentication)

        page.show_dialog(
            ft.AlertDialog(
                modal=True,
                title=ft.Text("Reject offer"),
                content=reason_field,
                actions=[
                    ft.TextButton("Cancel", on_click=close_dialog),
                    ft.TextButton("Reject", on_click=confirm_rejection),
                ],
                actions_alignment=ft.MainAxisAlignment.END,
            )
        )
    def render(_event: ft.ControlEvent | None = None) -> None:
        nonlocal live_offers_loading
        width = page.width or FRAME_WIDTH
        height = page.height or FRAME_HEIGHT
        view = current_view["name"]
        if buyer_load_failed:
            root.content = ft.Container(
                expand=True,
                alignment=ft.Alignment.CENTER,
                content=ft.Column(
                    horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                    alignment=ft.MainAxisAlignment.CENTER,
                    controls=[
                        ft.Text(
                            "Admin buyer data could not be loaded.",
                            size=20,
                            weight=ft.FontWeight.W_600,
                        ),
                        ft.Text(
                            "The dashboard is unavailable until the query succeeds. "
                            "Your records have not been treated as an empty result."
                        ),
                        ft.Button(
                            "Retry",
                            on_click=on_retry_admin_data,
                        ),
                    ],
                ),
            )
            page.update()
            return
        if (
            live_buyer_mode
            and view in {"offer_management", "pending_submissions", "offers"}
            and not live_offers_loaded
        ):
            if not live_offers_loading and not live_offers_error:
                live_offers_loading = True
                page.run_task(load_live_offers)
            if live_offers_error:
                status_controls: list[ft.Control] = [
                    ft.Text(
                        "Admin offer data could not be loaded.",
                        size=20,
                        weight=ft.FontWeight.W_600,
                    ),
                    ft.Text(
                        "The offer query failed; no empty offer list is being shown."
                    ),
                    ft.Button("Retry", on_click=on_refresh_offers),
                    ft.TextButton("Back to dashboard", on_click=on_dashboard),
                ]
            else:
                status_controls = [
                    ft.ProgressRing(),
                    ft.Text("Loading offer records..."),
                ]
            root.content = ft.Container(
                expand=True,
                alignment=ft.Alignment.CENTER,
                content=ft.Column(
                    horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                    alignment=ft.MainAxisAlignment.CENTER,
                    controls=status_controls,
                ),
            )
            page.update()
            return
        if view == "login":
            if width < MOBILE_BREAKPOINT:
                scale = min(
                    width / FRAME_WIDTH,
                    height / FRAME_HEIGHT,
                    common.MAX_SCALE,
                )
                screen = mobile_screen(
                    scale,
                    state,
                    on_identifier_change,
                    on_password_change,
                    on_toggle_password,
                    on_sign_in,
                )
                layout = common.mobile_background(width, height, scale, screen)
            else:
                screen = desktop_screen(
                    width,
                    height,
                    state,
                    on_identifier_change,
                    on_password_change,
                    on_toggle_password,
                    on_sign_in,
                )
                layout = common.desktop_background(width, height, screen)
        elif view == "user_management":
            screen = user_management_screen.screen(
                width,
                height,
                users=user_access_records,
                error=user_access_error["value"],
                on_back=on_dashboard,
                on_refresh=on_refresh_user_access,
                on_create=on_create_user,
                on_set_active=on_set_user_active,
                on_assign_role=on_assign_user_role,
                on_revoke_role=on_revoke_user_role,
                on_reset_password=on_reset_user_password,
                on_approve_auditor=on_approve_auditor_request,
                page=page,
            )
            layout = (
                common.mobile_background(
                    width,
                    height,
                    min(width / FRAME_WIDTH, height / FRAME_HEIGHT, common.MAX_SCALE),
                    screen,
                )
                if width < MOBILE_BREAKPOINT
                else common.desktop_background(width, height, screen)
            )
        elif view == "offer_management":
            if width < MOBILE_BREAKPOINT:
                scale = min(width / FRAME_WIDTH, height / FRAME_HEIGHT, common.MAX_SCALE)
                screen = offer_management.mobile_screen(
                    scale,
                    managed_offers(),
                    status=offer_management_state["status"],
                    query=offer_management_state["query"],
                    business_type=offer_management_state["business_type"],
                    on_back=on_dashboard,
                    on_status_change=on_offer_status_change,
                    on_search=on_offer_search,
                    on_business_type=on_offer_business_type,
                    on_select=lambda offer: lambda _event: on_open_managed_offer(offer),
                    on_refresh=on_refresh_offers,
                    on_view_all=on_offers_navigation,
                    on_dashboard=on_dashboard,
                    on_buyers=on_buyers,
                    on_offers=on_offers_navigation,
                )
                layout = common.mobile_background(
                    width, height, scale, screen
                )
            else:
                screen = offer_management.desktop_screen(
                    width,
                    height,
                    managed_offers(),
                    status=offer_management_state["status"],
                    query=offer_management_state["query"],
                    business_type=offer_management_state["business_type"],
                    on_back=on_dashboard,
                    on_status_change=on_offer_status_change,
                    on_search=on_offer_search,
                    on_business_type=on_offer_business_type,
                    on_select=lambda offer: lambda _event: on_open_managed_offer(offer),
                    on_refresh=on_refresh_offers,
                    on_view_all=on_offers_navigation,
                    on_dashboard=on_dashboard,
                    on_buyers=on_buyers,
                    on_offers=on_offers_navigation,
                )
                layout = common.desktop_background(width, height, screen)
        elif view == "pending_submissions":
            if width < MOBILE_BREAKPOINT:
                scale = min(width / FRAME_WIDTH, height / FRAME_HEIGHT, common.MAX_SCALE)
                screen = pending_offer_submissions.mobile_screen(
                    scale,
                    pending_offers(),
                    on_back=on_pending_back,
                    on_select=lambda offer: lambda _event: on_open_pending_offer(offer),
                    on_dashboard=on_dashboard,
                    on_buyers=on_buyers,
                    on_offers=on_offers_navigation,
                )
                layout = common.mobile_background(width, height, scale, screen)
            else:
                screen = pending_offer_submissions.desktop_screen(
                    width,
                    height,
                    pending_offers(),
                    on_back=on_pending_back,
                    on_select=lambda offer: lambda _event: on_open_pending_offer(offer),
                    on_dashboard=on_dashboard,
                    on_buyers=on_buyers,
                    on_offers=on_offers_navigation,
                )
                layout = common.desktop_background(width, height, screen)
        elif view == "offers":
            detail_offers = (
                all_offer_details()
                if selected_pending_offer["value"] is not None
                else pending_offers()
            )
            if width < MOBILE_BREAKPOINT:
                scale = min(width / FRAME_WIDTH, height / FRAME_HEIGHT, common.MAX_SCALE)
                screen = offer_verification.mobile_screen(
                    scale,
                    detail_offers,
                    on_back=pending_detail_back,
                    on_approve=on_approve,
                    on_return=on_return,
                    on_reject=on_reject,
                    on_view_all=on_pending_submissions,
                    on_select=lambda offer: lambda _event: on_open_pending_offer(offer),
                    current_offer=selected_pending_offer["value"],
                    on_dashboard=on_dashboard,
                    on_buyers=on_buyers,
                    on_offers=on_offers_navigation,
                )
                layout = common.mobile_background(width, height, scale, screen)
            else:
                screen = offer_verification.desktop_screen(
                    width,
                    height,
                    detail_offers,
                    on_back=pending_detail_back,
                    on_approve=on_approve,
                    on_return=on_return,
                    on_reject=on_reject,
                    on_view_all=on_pending_submissions,
                    on_select=lambda offer: lambda _event: on_open_pending_offer(offer),
                    current_offer=selected_pending_offer["value"],
                    on_dashboard=on_dashboard,
                    on_buyers=on_buyers,
                    on_offers=on_offers_navigation,
                )
                layout = common.desktop_background(width, height, screen)
        elif view == "buyers":
            if buyer_load_failed:
                try:
                    refresh_buyers()
                except Exception:
                    common.show_feedback(
                        page,
                        "Buyer records could not be loaded. Please try again.",
                    )
            visible_buyers = list(buyers)
            if width < MOBILE_BREAKPOINT:
                scale = min(width / FRAME_WIDTH, height / FRAME_HEIGHT, common.MAX_SCALE)
                screen = buyers_screen.mobile_screen(
                    scale,
                    visible_buyers,
                    total_count=buyer_total["value"],
                    query=buyer_viewmodel.search_query,
                    on_search=on_search_buyers,
                    on_details=on_buyer_details,
                    on_view_all=on_view_all_buyers,
                    on_dashboard=on_dashboard,
                    on_buyers=on_buyers,
                    on_offers=on_offers_navigation,
                )
                layout = common.mobile_background(width, height, scale, screen)
            else:
                screen = buyers_screen.desktop_screen(
                    width,
                    height,
                    visible_buyers,
                    total_count=buyer_total["value"],
                    query=buyer_viewmodel.search_query,
                    on_search=on_search_buyers,
                    on_details=on_buyer_details,
                    on_view_all=on_view_all_buyers,
                    on_dashboard=on_dashboard,
                    on_buyers=on_buyers,
                    on_offers=on_offers_navigation,
                )
                layout = common.desktop_background(width, height, screen)
        elif view == "buyer_details":
            buyer = current_buyer["value"]
            if width < MOBILE_BREAKPOINT:
                scale = min(width / FRAME_WIDTH, height / FRAME_HEIGHT, common.MAX_SCALE)
                screen = buyer_details_screen.mobile_screen(
                    scale,
                    buyer,
                    on_back=on_buyers,
                    on_edit=on_edit_buyer,
                    on_deactivate=on_deactivate_buyer,
                    on_approve_verification=on_approve_buyer_verification,
                    on_reject_verification=on_reject_buyer_verification,
                    on_retry_geocoding=on_retry_buyer_geocoding,
                    on_dashboard=on_dashboard,
                    on_buyers=on_buyers,
                    on_offers=on_offers_navigation,
                )
                layout = common.mobile_background(width, height, scale, screen)
            else:
                screen = buyer_details_screen.desktop_screen(
                    width,
                    height,
                    buyer,
                    on_back=on_buyers,
                    on_edit=on_edit_buyer,
                    on_deactivate=on_deactivate_buyer,
                    on_approve_verification=on_approve_buyer_verification,
                    on_reject_verification=on_reject_buyer_verification,
                    on_retry_geocoding=on_retry_buyer_geocoding,
                    on_dashboard=on_dashboard,
                    on_buyers=on_buyers,
                    on_offers=on_offers_navigation,
                )
                layout = common.desktop_background(width, height, screen)
        elif view == "edit_buyer":
            buyer = current_buyer["value"]
            form = edit_buyer_state["value"]
            edit_args = dict(
                on_back=on_cancel_edit_buyer,
                on_field_change=on_edit_buyer_field_change,
                on_type_change=on_edit_buyer_type_change,
                on_setting=on_edit_buyer_setting,
                on_save=on_save_edit_buyer,
                include_settings=not live_buyer_mode,
                contact_editable=encryption_service_configured(),
                on_dashboard=on_dashboard,
                on_buyers=on_buyers,
                on_offers=on_offers_navigation,
            )
            if width < MOBILE_BREAKPOINT:
                scale = min(width / FRAME_WIDTH, height / FRAME_HEIGHT, common.MAX_SCALE)
                screen = edit_buyer_screen.mobile_screen(scale, buyer, form, **edit_args)
                layout = common.mobile_background(width, height, scale, screen)
            else:
                screen = edit_buyer_screen.desktop_screen(width, height, buyer, form, **edit_args)
                layout = common.desktop_background(width, height, screen)
        elif view == "settings":
            settings_page_name = settings_page["value"]
            if settings_page_name == "account_info":
                screen = settings_screen.account_information_screen(
                    width, height, state.identifier, on_back=on_settings_detail_back,
                    on_dashboard=on_dashboard, on_buyers=on_buyers, on_offers=on_offers_navigation,
                )
                layout = screen
            elif settings_page_name == "change_password":
                screen = settings_screen.change_password_screen(
                    width, height,
                    current_password=password_change_state["current"],
                    new_password=password_change_state["new"],
                    confirm_password=password_change_state["confirm"],
                    on_current_change=lambda event: on_settings_password_change("current", event),
                    on_new_change=lambda event: on_settings_password_change("new", event),
                    on_confirm_change=lambda event: on_settings_password_change("confirm", event),
                    on_submit=on_submit_password_change,
                    on_back=on_settings_detail_back, on_dashboard=on_dashboard,
                    on_buyers=on_buyers, on_offers=on_offers_navigation,
                )
                layout = screen
            elif settings_page_name == "about":
                screen = settings_screen.about_screen(
                    width, height, on_back=on_settings_detail_back,
                    on_dashboard=on_dashboard, on_buyers=on_buyers, on_offers=on_offers_navigation,
                )
                layout = screen
            else:
                settings_args = dict(
                    on_back=on_dashboard,
                    on_account_info=lambda _event: on_settings_subpage("account_info"),
                    on_change_password=lambda _event: on_settings_subpage("change_password"),
                    on_about=lambda _event: on_settings_subpage("about"),
                    on_logout=on_logout,
                    on_dashboard=on_dashboard,
                    on_buyers=on_buyers,
                    on_offers=on_offers_navigation,
                )
                if width < MOBILE_BREAKPOINT:
                    scale = min(width / FRAME_WIDTH, height / FRAME_HEIGHT, common.MAX_SCALE)
                    screen = settings_screen.mobile_screen(scale, **settings_args)
                    layout = common.mobile_background(width, height, scale, screen)
                else:
                    screen = settings_screen.desktop_screen(width, height, **settings_args)
                    layout = common.desktop_background(width, height, screen)
        else:
            activities_to_show = activities[:2]
            if width < MOBILE_BREAKPOINT:
                scale = min(width / FRAME_WIDTH, height / FRAME_HEIGHT, common.MAX_SCALE)
                screen = dashboard.mobile_screen(
                    scale,
                    buyers=buyers,
                    pending_count=sum(
                        b.buyer_verification_status.casefold()
                        in {"pending", "pending verification"}
                        for b in buyers
                    ),
                    active_offer_count=active_verified_offer_count(),
                    activities=activities_to_show,
                    on_settings=on_open_settings,
                    on_review_offers=on_review_offers,
                    on_dashboard=on_dashboard,
                    on_buyers=on_buyers,
                    on_offers=on_offers_navigation,
                    on_view_all_buyers=on_view_all_buyers,
                    on_view_all_offers=on_offers_navigation,
                    on_manage_users=on_open_user_management,
                    show_manage_users=live_buyer_mode,
                )
                layout = common.mobile_background(width, height, scale, screen)
            else:
                screen = dashboard.desktop_screen(
                    width,
                    height,
                    buyers=buyers,
                    pending_count=sum(
                        b.buyer_verification_status.casefold()
                        in {"pending", "pending verification"}
                        for b in buyers
                    ),
                    active_offer_count=active_verified_offer_count(),
                    activities=activities_to_show,
                    on_settings=on_open_settings,
                    on_review_offers=on_review_offers,
                    on_dashboard=on_dashboard,
                    on_buyers=on_buyers,
                    on_offers=on_offers_navigation,
                    on_view_all_buyers=on_view_all_buyers,
                    on_view_all_offers=on_offers_navigation,
                    on_manage_users=on_open_user_management,
                    show_manage_users=live_buyer_mode,
                )
                layout = common.desktop_background(width, height, screen)
        root.content = layout
        page.update()

    page.on_resize = render
    render()
    if buyer_load_failed:
        common.show_feedback(
            page,
            "Buyer records could not be loaded. Please try again.",
        )


if __name__ == "__main__":
    ft.run(main, assets_dir=str(common.ASSETS_DIR))

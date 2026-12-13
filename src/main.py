import asyncio
import logging
import math
import os
from decimal import Decimal
import flet as ft
from logging.handlers import RotatingFileHandler
from pathlib import Path
import sys
from typing import Any, Callable, Literal


def _configure_logging() -> None:
    root = logging.getLogger()
    if getattr(root, "_umani_configured", False):
        return
    log_dir = Path(os.environ.get("APPDATA", Path.home())) / "umAnI" / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    handler = RotatingFileHandler(
        log_dir / "umani.log", maxBytes=5 * 1024 * 1024, backupCount=3, encoding="utf-8"
    )
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
    root.addHandler(handler)
    root.setLevel(logging.WARNING)
    root._umani_configured = True


_configure_logging()


def _excepthook(exc_type, exc_value, exc_tb):
    logging.getLogger(__name__).exception("Unhandled exception", exc_info=(exc_type, exc_value, exc_tb))


sys.excepthook = _excepthook

from supabase_functions.errors import FunctionsHttpError



logger = logging.getLogger(__name__)

FRAME_WIDTH = 393
FRAME_HEIGHT = 852
DESKTOP_BREAKPOINT = 900

BACKGROUND_ASSET = "background.png"
LOGO_ASSET = "logo.png"
PANEL_ASSET = "panel.svg"
CHECK_ASSET = "check.svg"

# The visible content in the original 677 px-wide logo is shifted 7 px right.
LOGO_VISIBLE_OFFSET = 7 / 677
# Bounds of the visible artwork within assets/logo.png, excluding transparent padding.
LOGO_VISIBLE_BOUNDS = (209 / 677, 51 / 369, 482 / 677, 290 / 369)
LOGO_MARK_BOUNDS = (250 / 677, 51 / 369, 440 / 677, 220 / 369)


def _farmer_geocoding_payload(
    location: str | None,
    expected_location: str | None,
) -> dict[str, str | None]:
    if not isinstance(location, str) or not location.strip():
        raise ValueError("A non-empty manual location is required.")
    if expected_location is not None and not isinstance(expected_location, str):
        raise ValueError("The saved location must be text or null.")
    return {
        "location": location.strip(),
        "expected_location": expected_location,
    }


def _parse_farmer_geocoding_response(
    response: object,
) -> tuple[
    Literal["success", "needs_review", "failed"],
    float | None,
    float | None,
    str,
]:
    if not isinstance(response, dict):
        raise ValueError("The geocoding response must be an object.")

    status = response.get("status")
    message = response.get("message")
    if not isinstance(status, str) or not isinstance(message, str) or not message:
        raise ValueError("The geocoding response has an unsupported status.")
    if status in ("needs_review", "failed"):
        if set(response) != {"status", "message"}:
            raise ValueError("The geocoding response body is invalid.")
        return status, None, None, message
    if status != "success":
        raise ValueError("The geocoding response has an unsupported status.")
    if set(response) != {"status", "message", "latitude", "longitude"}:
        raise ValueError("The geocoding response body is invalid.")

    latitude = response.get("latitude")
    longitude = response.get("longitude")
    if (
        isinstance(latitude, bool)
        or not isinstance(latitude, (int, float))
        or isinstance(longitude, bool)
        or not isinstance(longitude, (int, float))
    ):
        raise ValueError("The geocoding coordinates are invalid.")
    try:
        latitude_value = float(latitude)
        longitude_value = float(longitude)
    except (OverflowError, ValueError):
        raise ValueError("The geocoding coordinates are invalid.") from None
    if (
        not math.isfinite(latitude_value)
        or not -90 <= latitude_value <= 90
        or not math.isfinite(longitude_value)
        or not -180 <= longitude_value <= 180
    ):
        raise ValueError("The geocoding coordinates are invalid.")
    return status, latitude_value, longitude_value, message


def _invoke_farmer_geocoding(
    supabase,
    payload: dict[str, str | None],
) -> tuple[
    Literal["success", "needs_review", "failed"],
    float | None,
    float | None,
    str,
]:
    response = supabase.functions.invoke(
        "geocode-farmer-location",
        {"body": payload, "responseType": "json"},
    )
    return _parse_farmer_geocoding_response(response)


def positioned(
    control: ft.Control,
    x: float,
    y: float,
    width: float,
    height: float,
    scale: float = 1.0,
) -> ft.Container:
    return ft.Container(
        left=x * scale,
        top=y * scale,
        width=width * scale,
        height=height * scale,
        padding=0,
        content=control,
    )


def text_shadow(scale: float) -> ft.TextStyle:
    return ft.TextStyle(
        shadow=ft.BoxShadow(
            color=ft.Colors.with_opacity(0.25, ft.Colors.BLACK),
            blur_radius=4 * scale,
            offset=ft.Offset(0, 4 * scale),
        )
    )


def box_shadow(scale: float) -> ft.BoxShadow:
    return ft.BoxShadow(
        color=ft.Colors.with_opacity(0.25, ft.Colors.BLACK),
        blur_radius=4 * scale,
        offset=ft.Offset(0, 4 * scale),
    )


def build_mobile_layout(scale: float, on_get_started=None) -> ft.Stack:
    width = FRAME_WIDTH * scale
    height = FRAME_HEIGHT * scale

    layers: list[ft.Control] = [
        positioned(
            ft.Container(
                blur=ft.Blur(12.5 * scale, 12.5 * scale),
                border_radius=52 * scale,
                clip_behavior=ft.ClipBehavior.HARD_EDGE,
            ),
            26, 79, 342, 621, scale,
        ),
    ]

    panel_width, panel_height = 342, 621
    overflow_x = panel_width * 0.0132
    overflow_bottom = panel_height * 0.0137

    panel = ft.Stack(
        width=panel_width * scale,
        height=panel_height * scale,
        clip_behavior=ft.ClipBehavior.NONE,
        controls=[
            ft.Container(
                left=-overflow_x * scale,
                top=0,
                width=(panel_width + 2 * overflow_x) * scale,
                height=(panel_height + overflow_bottom) * scale,
                content=ft.Image(
                    src=PANEL_ASSET,
                    fit=ft.BoxFit.FILL,
                ),
            )
        ],
    )
    layers.append(positioned(panel, 26, 79, panel_width, panel_height, scale))

    logo_width = 333 * scale
    logo_height = 182 * scale
    logo_left = (
        (width - logo_width) / 2
        - logo_width * LOGO_VISIBLE_OFFSET
    )
    mark_left, mark_top, mark_right, mark_bottom = LOGO_MARK_BOUNDS

    mobile_header = ft.Container(
        left=0,
        top=79 * scale,
        width=width,
        height=182 * scale,
        content=ft.Stack(
            width=width,
            height=182 * scale,
            controls=[
                ft.Container(
                    left=logo_left + logo_width * mark_left,
                    top=logo_height * mark_top,
                    width=logo_width * (mark_right - mark_left),
                    height=logo_height * (mark_bottom - mark_top),
                    border_radius=41 * scale,
                    shadow=[box_shadow(scale)],
                ),
                ft.Container(
                    left=logo_left,
                    top=0,
                    width=logo_width,
                    height=logo_height,
                    content=ft.Image(
                        src=LOGO_ASSET,
                        fit=ft.BoxFit.COVER,
                    ),
                ),
                ft.Container(
                    left=0,
                    top=163 * scale,
                    width=width,
                    height=24 * scale,
                    alignment=ft.Alignment.CENTER,
                    content=ft.Text(
                        "Smarter Choices for Every Palay Harvest.",
                        size=16 * scale,
                        color="#FFFFFF",
                        font_family="Inter",
                        weight=ft.FontWeight.W_300,
                        italic=True,
                        no_wrap=True,
                        text_align=ft.TextAlign.CENTER,
                        style=text_shadow(scale),
                    ),
                ),
            ],
        ),
    )
    layers.append(mobile_header)

    layers.extend(
        [
            positioned(
                ft.Text(
                    "Find and compare\n"
                    "palay buyers based\n"
                    "on what matters\n"
                    "most to you.",
                    size=24 * scale,
                    color="#FFFFFF",
                    font_family="Inter",
                    weight=ft.FontWeight.W_300,
                    text_align=ft.TextAlign.CENTER,
                    style=text_shadow(scale),
                ),
                74, 320, 245, 152, scale,
            ),
            positioned(
                ft.Container(
                    bgcolor="#265304",
                    border=ft.Border.all(width=scale, color="#FFFFFF"),
                    border_radius=24 * scale,
                    shadow=[box_shadow(scale), box_shadow(scale)],
                ),
                72, 773, 250, 50, scale,
            ),
            positioned(
                ft.Text(
                    "Get Started",
                    size=20 * scale,
                    color="#FFFFFF",
                    font_family="Inter",
                    weight=ft.FontWeight.W_600,
                    no_wrap=True,
                    text_align=ft.TextAlign.CENTER,
                    style=text_shadow(scale),
                ),
                141, 786, 113, 24, scale,
            ),
        ]
    )
    layers.append(positioned(ft.Container(bgcolor="#00000000", on_click=on_get_started), 65, 765, 264, 62, scale))

    feature_texts = [
        ("Compare prices", 118, 519, 132),
        ("Check distance", 60, 553, 245),
        ("See payment terms", 74, 584, 245),
        ("Make better decision", 118, 617, 168),
    ]

    for label, x, y, text_width in feature_texts:
        layers.append(
            positioned(
                ft.Text(
                    label,
                    size=15 * scale,
                    color="#FFFFFF",
                    font_family="Inter",
                    weight=ft.FontWeight.W_300,
                    no_wrap=True,
                    text_align=ft.TextAlign.CENTER,
                    style=text_shadow(scale),
                ),
                x, y, text_width, 24, scale,
            )
        )

    for y in (519, 553, 585, 618):
        layers.append(
            positioned(
                ft.Image(src=CHECK_ASSET, fit=ft.BoxFit.CONTAIN),
                107, y, 16, 16, scale,
            )
        )

    return ft.Stack(
        width=width,
        height=height,
        clip_behavior=ft.ClipBehavior.NONE,
        controls=layers,
    )


def build_desktop_layout(width: float, height: float, on_get_started=None) -> ft.Stack:
    card_width = min(width * 0.79, 1500)
    card_height = min(height * 0.8, 900)
    card_left = (width - card_width) / 2

    design_scale = min(card_width / 1140, card_height / 626)
    text_scale = max(0.72, min(design_scale, 1.2))
    button_width = min(card_width * 0.27, 310 * text_scale)
    button_height = 54 * text_scale
    button_gap = 18 * text_scale
    card_top = max((height - card_height - button_gap - button_height) / 2, 0)

    card_layers: list[ft.Control] = [
        ft.Container(
            left=0,
            top=0,
            width=card_width,
            height=card_height,
            blur=ft.Blur(12.5 * text_scale, 12.5 * text_scale),
            border_radius=58 * text_scale,
            clip_behavior=ft.ClipBehavior.HARD_EDGE,
        ),
        ft.Container(
            left=0,
            top=0,
            width=card_width,
            height=card_height,
            content=ft.Image(
                src=PANEL_ASSET,
                width=card_width,
                height=card_height,
                fit=ft.BoxFit.FILL,
            ),
        ),
    ]

    # Shift the transparent image box so its visible artwork is centered.
    logo_width = min(card_width * 0.36, 400 * text_scale)
    logo_height = logo_width * 182 / 333
    logo_left = (
        (card_width - logo_width) / 2
        - logo_width * LOGO_VISIBLE_OFFSET
    )
    logo_top = card_height * 0.02

    mark_left, mark_top, mark_right, mark_bottom = LOGO_MARK_BOUNDS
    card_layers.append(
        ft.Container(
            left=logo_left + logo_width * mark_left,
            top=logo_top + logo_height * mark_top,
            width=logo_width * (mark_right - mark_left),
            height=logo_height * (mark_bottom - mark_top),
            border_radius=50 * text_scale,
            shadow=[box_shadow(text_scale)],
        )
    )
    card_layers.append(
        ft.Container(
            left=logo_left,
            top=logo_top,
            width=logo_width,
            height=logo_height,
            content=ft.Image(
                src=LOGO_ASSET,
                width=logo_width,
                height=logo_height,
                fit=ft.BoxFit.COVER,
            ),
        )
    )

    subtitle_top = logo_top + logo_height * LOGO_VISIBLE_BOUNDS[3] + 12 * text_scale
    card_layers.append(
        ft.Container(
            left=0,
            top=subtitle_top,
            width=card_width,
            height=30 * text_scale,
            alignment=ft.Alignment.CENTER,
            content=ft.Text(
                "Smarter Choices for Every Palay Harvest.",
                size=18 * text_scale,
                color="#FFFFFF",
                font_family="Inter",
                weight=ft.FontWeight.W_300,
                italic=True,
                no_wrap=True,
                text_align=ft.TextAlign.CENTER,
                style=text_shadow(text_scale),
            ),
        )
    )

    description_width = card_width * 0.62
    card_layers.append(
        ft.Container(
            left=(card_width - description_width) / 2,
            top=card_height * 0.46,
            width=description_width,
            height=card_height * 0.24,
            alignment=ft.Alignment.TOP_CENTER,
            content=ft.Text(
                "Find and compare\n"
                "palay buyers based\n"
                "on what matters\n"
                "most to you.",
                size=24 * text_scale,
                color="#FFFFFF",
                font_family="Inter",
                weight=ft.FontWeight.W_300,
                text_align=ft.TextAlign.CENTER,
                style=text_shadow(text_scale),
            ),
        )
    )

    feature_rows = [
        ("Compare prices", 0.70),
        ("Check distance", 0.745),
        ("See payment terms", 0.79),
        ("Make better decision", 0.835),
    ]
    feature_group_width = min(card_width * 0.62, 220 * text_scale)
    feature_left = (card_width - feature_group_width) / 2

    for label, y_fraction in feature_rows:
        card_layers.append(
            ft.Container(
                left=feature_left,
                top=card_height * y_fraction,
                width=feature_group_width,
                height=28 * text_scale,
                alignment=ft.Alignment.CENTER_LEFT,
                content=ft.Row(
                    alignment=ft.MainAxisAlignment.START,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    spacing=10 * text_scale,
                    controls=[
                        ft.Icon(
                            ft.Icons.CHECK,
                            color="#A2E66C",
                            size=20 * text_scale,
                        ),
                        ft.Text(
                            label,
                            size=18 * text_scale,
                            color="#FFFFFF",
                            font_family="Inter",
                            weight=ft.FontWeight.W_300,
                            no_wrap=True,
                            style=text_shadow(text_scale),
                        ),
                    ],
                ),
            )
        )

    button_left = (card_width - button_width) / 2
    button_top = card_top + card_height + button_gap
    get_started_button = ft.Stack(
        width=button_width,
        height=button_height,
        controls=[
            ft.Container(
                width=button_width,
                height=button_height,
                bgcolor="#265304",
                border=ft.Border.all(width=text_scale, color="#FFFFFF"),
                border_radius=24 * text_scale,
                shadow=[box_shadow(text_scale), box_shadow(text_scale)],
            ),
            ft.Container(
                width=button_width,
                height=button_height,
                alignment=ft.Alignment.CENTER,
                content=ft.Text(
                    "Get Started",
                    size=22 * text_scale,
                    color="#FFFFFF",
                    font_family="Inter",
                    weight=ft.FontWeight.W_600,
                    no_wrap=True,
                    text_align=ft.TextAlign.CENTER,
                    style=text_shadow(text_scale),
                ),
            ),
            ft.Container(
                width=button_width,
                height=button_height,
                bgcolor="#00000000",
                on_click=on_get_started,
            ),
        ],
    )

    card = ft.Container(
        width=card_width,
        height=card_height,
        border_radius=58 * text_scale,
        clip_behavior=ft.ClipBehavior.HARD_EDGE,
        content=ft.Stack(
            width=card_width,
            height=card_height,
            clip_behavior=ft.ClipBehavior.NONE,
            controls=card_layers,
        ),
    )

    return ft.Stack(
        expand=True,
        controls=[
            ft.Image(
                src=BACKGROUND_ASSET,
                width=width,
                height=height,
                fit=ft.BoxFit.COVER,
            ),
            ft.Container(
                left=card_left,
                top=card_top,
                width=card_width,
                height=card_height,
                content=card,
            ),
            ft.Container(
                left=card_left + button_left,
                top=button_top,
                width=button_width,
                height=button_height,
                content=get_started_button,
            ),
        ],
    )
def main(
    page: ft.Page,
    *,
    start_view: str = "welcome",
    notice: str = "",
    recovery_callback_factory: Callable[[Callable[[], Any]], Any] | None = None,
) -> None:
    def _on_page_error(e):
        logging.getLogger(__name__).exception("Page error: %s", getattr(e, "data", e))

    page.on_error = _on_page_error
    farmer_portal_dir = str(Path(__file__).resolve().parent / "views" / "farmer_portal")
    if farmer_portal_dir not in sys.path:
        sys.path.insert(0, farmer_portal_dir)


    import services.validation
    from views.admin_portal import login as admin_app
    from data.admin_portal.buyer_repository import SupabaseBuyerRepository
    from views.buyer_portal import login as buyer_app
    from views.buyer_portal import common as buyer_common
    from views.buyer_portal.dashboard import BuyerAccount, PurchasingOffer
    from services.buyer_portal import resource_service as buyer_resource_service
    from views.farmer_portal import login as shared_login
    from views.farmer_portal import register as farmer_register
    from views.buyer_portal import register as buyer_register
    from views.farmer_portal import account_preview
    from security.authentication import (
        ACCOUNT_DEACTIVATED_MESSAGE,
        AccountDeactivatedError,
        AuthenticationError,
        authenticate_user,
        logout_user,
    )
    from services.password_recovery import (
        RECOVERY_CALLBACK_URL,
        start_application_recovery_server,
    )
    from data.supabase_client import get_supabase_client

    mobile_welcome_startup = start_view == "welcome"
    if mobile_welcome_startup:
        page.window.maximized = False
        page.window.width = FRAME_WIDTH
        page.window.height = FRAME_HEIGHT

    page.padding = 0
    page.spacing = 0
    page.bgcolor = "#080B06"
    page.fonts = {"Inter": "fonts/Inter-Variable.ttf"}
    page.theme = ft.Theme(font_family="Inter")
    state = {
        "view": start_view,
        "identifier": "",
        "password": "",  # nosec B105
        "password_visible": False,  # nosec B105
        "login_processing": False,
        "farmer_values": {key: "" for key in ("full_name", "email", "username", "password", "confirm_password")},
        "auditor_values": {key: "" for key in ("full_name", "email", "username", "password", "confirm_password")},
        "buyer_values": {key: "" for key in ("business_name", "business_type", "address", "full_name", "email", "username", "password", "confirm_password")},
        "message": notice,
        "field_errors": {},
        "buyer_processing": False,
        "registration_notice": None,
        "logout_dialog_open": False,
        "farmer_supabase": None,
        "auth_client": None,
        "recovery_callback_available": False,
        "farmer_location": None,
        "harvest_quantity_kg": None,
        "farmer_preference_message": "",
        "criteria_judgments": None,
        "payment_method_judgments": None,
    }
    callback_factory = recovery_callback_factory
    if callback_factory is None and isinstance(page, ft.Page):
        callback_factory = start_application_recovery_server

    def ensure_recovery_callback() -> None:
        factory = callback_factory or start_application_recovery_server
        factory(get_supabase_client)
        state["recovery_callback_available"] = True

    if callback_factory is not None:
        try:
            ensure_recovery_callback()
        except (OSError, RuntimeError) as error:
            logger.error(
                "Could not start the local password-recovery callback (%s).",
                type(error).__name__,
            )
    root = ft.Stack(expand=True, clip_behavior=ft.ClipBehavior.NONE)
    page.add(root)

    def return_to_shared_login() -> None:
        if state["logout_dialog_open"]:
            return
        state["logout_dialog_open"] = True

        def close_logout_dialog(_event: ft.ControlEvent | None = None) -> None:
            state["logout_dialog_open"] = False
            page.pop_dialog()

        def confirm_logout(_event: ft.ControlEvent | None = None) -> None:
            close_logout_dialog()
            finish_logout()

        page.show_dialog(
            ft.AlertDialog(
                modal=True,
                bgcolor="#F4F4EA",
                title=ft.Row(
                    spacing=10,
                    controls=[
                        ft.Icon(ft.Icons.LOGOUT, color="#347500", size=22),
                        ft.Text(
                            "Sign out?",
                            color="#173D12",
                            font_family="Inter",
                            weight=ft.FontWeight.W_700,
                        ),
                    ],
                ),
                content=ft.Text(
                    "You'll return to the shared sign-in screen.",
                    color="#4F6047",
                    font_family="Inter",
                ),
                actions=[
                    ft.TextButton(
                        "Stay",
                        on_click=close_logout_dialog,
                        style=ft.ButtonStyle(color="#31562C"),
                    ),
                    ft.FilledButton(
                        "Sign out",
                        on_click=confirm_logout,
                        style=ft.ButtonStyle(
                            bgcolor="#245B15",
                            color="#FFFFFF",
                        ),
                    ),
                ],
                actions_alignment=ft.MainAxisAlignment.END,
            )
        )

    def finish_logout() -> None:
        notice_text = ""
        auth_client = state.get("auth_client")
        if auth_client is not None:
            try:
                logout_user(auth_client)
            except Exception:
                logger.exception("Could not revoke the Supabase session during logout.")
                notice_text = (
                    "You are signed out on this device, but full server-side "
                    "session revocation could not be confirmed."
                )
            state["auth_client"] = None
        page.clean()
        main(page, start_view="login", notice=notice_text)

    def enter_role(
        account=None,
        *,
        role: str | None = None,
        supabase=None,
    ) -> None:
        if role is None:
            role = account.role
        page.clean()
        if role == "admin":
            if supabase is None:
                raise RuntimeError("Admin portal requires an authenticated session.")
            admin_app.main(
                page,
                initial_view="dashboard",
                repository=SupabaseBuyerRepository(supabase),
                on_shared_logout=return_to_shared_login,
            )
        elif role == "buyer":
            if not isinstance(account, BuyerAccount) or supabase is None:
                raise RuntimeError("Buyer portal requires an authenticated session.")
            buyer_app.main(
                page,
                initial_view="dashboard",
                initial_buyer=account,
                on_shared_logout=return_to_shared_login,
                supabase=supabase,
            )
        elif role == "auditor":
            from views.auditor_portal import dashboard as auditor_app

            if supabase is None:
                raise RuntimeError("Auditor portal requires an authenticated session.")
            auditor_app.main(
                page,
                supabase=supabase,
                on_shared_logout=return_to_shared_login,
            )
        elif role == "farmer":
            state["farmer_supabase"] = supabase
            from views.farmer_portal import farmer_dashboard
            farmer_dashboard.main(
                page,
                supabase=supabase,
                on_start=lambda _e=None: launch_farmer_screen("harvest_details"),
                on_home=lambda _e=None: return_to_farmer_dashboard(),
                on_history=lambda _e=None: launch_farmer_screen("comparison_history"),
                on_profile=lambda _e: launch_farmer_screen("farmer_profile"),
                on_settings=lambda _e: launch_farmer_screen("app_settings"),
                on_view_result=lambda record: launch_farmer_screen(
                    "comparison_history",
                    record.id,
                ),
                on_shared_logout=return_to_shared_login,
            )
        else:
            raise ValueError(f"Unsupported authenticated portal role: {role!r}.")

    def launch_farmer_screen(screen_name: str, record=None) -> None:
        page.clean()
        from views.farmer_portal import ai_assistant
        ai_assistant.set_navigation_callbacks(
            home=lambda _e: return_to_farmer_dashboard(),
            history=lambda _e: launch_farmer_screen("comparison_history"),
            profile=lambda _e: launch_farmer_screen("farmer_profile"),
            settings=lambda _e: launch_farmer_screen("app_settings"),
        )
        if screen_name == "harvest_details":
            from views.farmer_portal import harvest_details

            def continue_with_harvest(quantity: Decimal) -> None:
                state["harvest_quantity_kg"] = quantity
                state["farmer_preference_message"] = ""
                state["criteria_judgments"] = None
                state["payment_method_judgments"] = None
                launch_farmer_screen("location")

            harvest_details.main(
                page,
                on_continue=continue_with_harvest,
                on_back=lambda _event: return_to_farmer_dashboard(),
                on_home=lambda _event: return_to_farmer_dashboard(),
                on_history=lambda _event: launch_farmer_screen(
                    "comparison_history"
                ),
                on_profile=lambda _event: launch_farmer_screen("farmer_profile"),
                on_settings=lambda _event: launch_farmer_screen("app_settings"),
            )
        elif screen_name == "location":
            from views.farmer_portal import location

            def continue_with_location(
                location_result: location.LocationResult,
            ) -> None:
                supabase = state["farmer_supabase"]
                if location_result.source != "manual" or supabase is None:
                    state["farmer_location"] = location_result
                    launch_farmer_screen("ai_assistant")
                    return

                try:
                    saved_location_response = (
                        supabase.table("farmer_profiles")
                        .select("location")
                        .maybe_single()
                        .execute()
                    )
                    saved_profile = getattr(
                        saved_location_response,
                        "data",
                        None,
                    )
                    if (
                        not isinstance(saved_profile, dict)
                        or "location" not in saved_profile
                    ):
                        raise ValueError("The farmer profile was not found.")
                    expected_location = saved_profile["location"]
                    payload = _farmer_geocoding_payload(
                        location_result.location_text,
                        expected_location,
                    )
                except Exception:
                    logging.getLogger(__name__).exception(
                        "Unable to read the farmer's saved location"
                    )
                    buyer_common.show_result_dialog(
                        page,
                        title="Location not submitted",
                        message=(
                            "We couldn't check your saved location, so this "
                            "submission could not be sent. Please try again."
                        ),
                        outcome="failure",
                    )
                    return

                try:
                    (
                        status,
                        latitude,
                        longitude,
                        geocoding_message,
                    ) = _invoke_farmer_geocoding(
                        supabase,
                        payload,
                    )
                except FunctionsHttpError as error:
                    if error.status == 409:
                        buyer_common.show_result_dialog(
                            page,
                            title="Saved location changed",
                            message=(
                                "Your saved location changed before this "
                                "submission could be completed. Please submit "
                                "again using the latest saved information."
                            ),
                            outcome="warning",
                        )
                        return
                    logging.getLogger(__name__).warning(
                        "Farmer location function returned HTTP %s",
                        error.status,
                    )
                    buyer_common.show_result_dialog(
                        page,
                        title="Location could not be verified",
                        message=(
                            "The location service couldn't confirm your "
                            "submission. Please try again."
                        ),
                        outcome="failure",
                    )
                    return
                except ValueError:
                    logging.getLogger(__name__).exception(
                        "Farmer location function returned an invalid response"
                    )
                    buyer_common.show_result_dialog(
                        page,
                        title="Location could not be verified",
                        message=(
                            "The location service returned an invalid "
                            "result. Please try again."
                        ),
                        outcome="failure",
                    )
                    return
                except Exception:
                    logging.getLogger(__name__).exception(
                        "Farmer location function invocation failed"
                    )
                    buyer_common.show_result_dialog(
                        page,
                        title="Location could not be verified",
                        message=(
                            "The location service couldn't confirm your "
                            "submission. Please try again."
                        ),
                        outcome="failure",
                    )
                    return

                state["farmer_location"] = location.LocationResult(
                    location_text=location_result.location_text,
                    latitude=latitude if status == "success" else None,
                    longitude=longitude if status == "success" else None,
                    source="manual",
                )
                launch_farmer_screen("ai_assistant")
                if status == "success":
                    buyer_common.show_result_dialog(
                        page,
                        title="Location verified",
                        message=(
                            "Your location was verified and can be used to "
                            "calculate distances in the comparison."
                        ),
                        outcome="success",
                    )
                elif status == "needs_review":
                    buyer_common.show_result_dialog(
                        page,
                        title="Location needs review",
                        message=(
                            f"{geocoding_message} "
                            "Your location couldn't be verified confidently. "
                            "The comparison will continue, but distance may "
                            "be unavailable."
                        ),
                        outcome="warning",
                    )
                else:
                    buyer_common.show_result_dialog(
                        page,
                        title="Location not verified",
                        message=(
                            f"{geocoding_message} "
                            "Your location couldn't be verified. The "
                            "comparison will continue, but distance may be "
                            "unavailable."
                        ),
                        outcome="failure",
                    )

            location.main(
                page,
                on_continue=continue_with_location,
                on_back=lambda _event: return_to_farmer_dashboard(),
                on_home=lambda _event: return_to_farmer_dashboard(),
                on_history=lambda _event: launch_farmer_screen(
                    "comparison_history"
                ),
                on_profile=lambda _event: launch_farmer_screen("farmer_profile"),
                on_settings=lambda _event: launch_farmer_screen("app_settings"),
            )
        elif screen_name == "ai_assistant":
            from views.farmer_portal import ai_assistant

            def complete_preferences(
                _event,
                confirmed_preferences=None,
            ) -> None:
                if confirmed_preferences is not None:
                    state["farmer_preference_message"] = (
                        confirmed_preferences.preference_message
                    )
                    state["criteria_judgments"] = (
                        confirmed_preferences.criteria_judgments
                    )
                    state["payment_method_judgments"] = (
                        confirmed_preferences.payment_method_judgments
                    )
                launch_farmer_screen("comparison_results")

            ai_assistant.main(
                page,
                on_exit=lambda _event: launch_farmer_screen("location"),
                on_complete=complete_preferences,
                on_home=lambda _e: return_to_farmer_dashboard(),
                on_history=lambda _e: launch_farmer_screen("comparison_history"),
                on_profile=lambda _e: launch_farmer_screen("farmer_profile"),
                on_settings=lambda _e: launch_farmer_screen("app_settings"),
                supabase=state["farmer_supabase"],
            )
        elif screen_name == "comparison_results":
            from views.farmer_portal import comparison_results
            comparison_results.main(
                page,
                supabase=state["farmer_supabase"],
                farmer_location=state["farmer_location"],
                harvest_quantity_kg=state["harvest_quantity_kg"],
                preference_message=state["farmer_preference_message"],
                criteria_judgments=state["criteria_judgments"],
                payment_method_judgments=state["payment_method_judgments"],
                on_back_callback=lambda _event: return_to_farmer_dashboard(),
                on_start_new_comparison=lambda _event: launch_farmer_screen(
                    "harvest_details"
                ),
            )
        elif screen_name == "comparison_history":
            from views.farmer_portal import comparison_history
            comparison_history.main(
                page,
                initial_record_id=record,
                records=None,
                supabase=state["farmer_supabase"],
                on_home=lambda _event: return_to_farmer_dashboard(),
                on_start=lambda _event: launch_farmer_screen("harvest_details"),
            )
        elif screen_name == "farmer_profile":
            from views.farmer_portal import farmer_profile

            def submit_profile_location(location_text, expected_location):
                payload = _farmer_geocoding_payload(
                    location_text,
                    expected_location,
                )
                try:
                    return _invoke_farmer_geocoding(
                        state["farmer_supabase"],
                        payload,
                    )
                except FunctionsHttpError as error:
                    if error.status == 409:
                        return "location_changed", None, None
                    raise

            farmer_profile.main(
                page,
                supabase=state["farmer_supabase"],
                on_location_change=submit_profile_location,
                on_home=lambda: return_to_farmer_dashboard(),
                on_settings=lambda: launch_farmer_screen("app_settings"),
            )
        elif screen_name == "app_settings":
            from views.farmer_portal import app_settings
            app_settings.main(page, on_home=lambda: return_to_farmer_dashboard(),
                              on_logout=return_to_shared_login,
                              on_about=lambda _event: launch_farmer_screen("about_umani"),
                              supabase=state["farmer_supabase"])
        elif screen_name == "about_umani":
            from views.farmer_portal import about_umani
            about_umani.main(
                page,
                on_back=lambda _event: launch_farmer_screen("app_settings"),
                on_home=lambda _event: return_to_farmer_dashboard(),
            )

    def return_to_farmer_dashboard() -> None:
        from views.farmer_portal import farmer_dashboard
        page.clean()
        farmer_dashboard.main(
            page,
            supabase=state["farmer_supabase"],
            on_start=lambda _e=None: launch_farmer_screen("harvest_details"),
            on_home=lambda _e=None: return_to_farmer_dashboard(),
            on_history=lambda _e=None: launch_farmer_screen("comparison_history"),
            on_profile=lambda _e: launch_farmer_screen("farmer_profile"),
            on_settings=lambda _e: launch_farmer_screen("app_settings"),
            on_view_result=lambda record: launch_farmer_screen(
                "comparison_history",
                record.id,
            ),
            on_shared_logout=return_to_shared_login,
        )

    def on_get_started(_event=None) -> None:
        state["view"] = "login"
        render()

    def on_identifier_change(event: ft.ControlEvent) -> None:
        state["identifier"] = event.control.value or ""

    def on_password_change(event: ft.ControlEvent) -> None:
        state["password"] = event.control.value or ""

    def on_toggle_password(_event: ft.ControlEvent) -> None:
        state["password_visible"] = not state["password_visible"]
        render()

    def show_account_deactivated_snackbar() -> None:
        page.show_dialog(
            ft.SnackBar(
                content=ft.Text(
                    ACCOUNT_DEACTIVATED_MESSAGE,
                    color="#173D12",
                    font_family="Inter",
                ),
                bgcolor="#D9D9D9",
                duration=4500,
            )
        )

    def on_sign_in(_event: ft.ControlEvent) -> None:
        if state["login_processing"]:
            return

        identifier = state["identifier"].strip()
        password = state["password"]
        if not identifier:
            state["message"] = "Enter your email address."
            render()
            return
        valid_email, email_error = services.validation.email(identifier)
        if not valid_email:
            state["message"] = email_error or "Enter a valid email address."
            render()
            return
        if not password:
            state["message"] = "Enter your password."
            render()
            return

        state["login_processing"] = True
        state["message"] = "Checking your sign-in..."
        render()
        page.run_task(complete_sign_in, identifier, password)

    async def complete_sign_in(identifier: str, password: str) -> None:
        try:
            from data.supabase_client import get_supabase_client

            supabase = get_supabase_client()
            authenticated = await asyncio.to_thread(
                authenticate_user,
                supabase,
                identifier,
                password,
            )
        except AccountDeactivatedError:
            state["login_processing"] = False
            state["password"] = ""  # nosec B105
            state["message"] = ""
            render()
            show_account_deactivated_snackbar()
            return
        except AuthenticationError as error:
            state["login_processing"] = False
            state["message"] = error.user_message
            render()
            return
        except Exception:
            logger.exception("Unexpected shared sign-in failure.")
            state["login_processing"] = False
            state["message"] = "Unable to sign in right now. Please try again."
            render()
            return

        state["auth_client"] = supabase
        state["password"] = ""  # nosec B105
        role = authenticated.role
        if role == "admin":
            state["login_processing"] = False
            state["message"] = ""
            enter_role(role="admin", supabase=supabase)
            return
        if role == "farmer":
            state["login_processing"] = False
            state["message"] = ""
            enter_role(role="farmer", supabase=supabase)
            return
        if role == "auditor":
            state["login_processing"] = False
            state["message"] = ""
            enter_role(role="auditor", supabase=supabase)
            return

        state["message"] = "Loading your buyer account..."
        render()
        try:
            buyer_profile = await asyncio.to_thread(
                buyer_resource_service.load_own_profile,
                supabase,
                authenticated.user_id,
            )
        except Exception:
            try:
                await asyncio.to_thread(logout_user, supabase)
            except Exception:
                logger.exception(
                    "Could not clear the session after buyer profile lookup failed."
                )
            state["auth_client"] = None
            state["login_processing"] = False
            state["message"] = "Unable to load your buyer profile. Please try again."
            render()
            return

        if buyer_profile is None:
            try:
                await asyncio.to_thread(logout_user, supabase)
            except Exception:
                logger.exception(
                    "Could not clear the session after buyer profile was not found."
                )
            state["auth_client"] = None
            state["login_processing"] = False
            state["message"] = "Your buyer profile was not found. Please contact support."
            render()
            return

        active = buyer_profile.get("is_active")
        if not isinstance(active, bool):
            try:
                await asyncio.to_thread(logout_user, supabase)
            except Exception:
                logger.exception(
                    "Could not clear the session after buyer status validation failed."
                )
            state["auth_client"] = None
            state["login_processing"] = False
            state["message"] = "Unable to verify your buyer account status. Please contact support."
            render()
            return
        if not active:
            try:
                await asyncio.to_thread(logout_user, supabase)
            except Exception:
                logger.exception(
                    "Could not clear the session after inactive buyer login."
                )
            state["auth_client"] = None
            state["login_processing"] = False
            state["password"] = ""  # nosec B105
            state["message"] = ""
            render()
            show_account_deactivated_snackbar()
            return

        verification_status = buyer_profile.get("verification_status")
        if verification_status not in account_preview.BUYER_VERIFICATION_STATUSES:
            try:
                await asyncio.to_thread(logout_user, supabase)
            except Exception:
                logger.exception(
                    "Could not clear the session after buyer verification validation failed."
                )
            state["auth_client"] = None
            state["login_processing"] = False
            state["message"] = "Unable to verify your buyer account status. Please contact support."
            render()
            return

        buyer_profile_id = buyer_profile.get("id")
        if not isinstance(buyer_profile_id, str):
            try:
                await asyncio.to_thread(logout_user, supabase)
            except Exception:
                logger.exception(
                    "Could not clear the session after buyer profile ID validation failed."
                )
            state["auth_client"] = None
            state["login_processing"] = False
            state["message"] = "Unable to identify your buyer profile. Please contact support."
            render()
            return

        # Trigger geocoding for new/pending buyer profiles (login fallback)
        geocoding_status = buyer_profile.get("geocoding_status")
        address = buyer_profile.get("address")
        if (
            supabase is not None
            and geocoding_status == "pending"
            and isinstance(address, str)
            and address.strip()
        ):
            try:
                result = await asyncio.to_thread(
                    supabase.functions.invoke,
                    "geocode-buyer-address",
                    {"body": {}, "responseType": "json"},
                )
                if not isinstance(result, dict):
                    logger.warning(
                        "Unexpected geocoding response type for buyer_profile_id=%s: %s",
                        buyer_profile_id,
                        type(result).__name__,
                    )
                else:
                    status = result.get("status")
                    if status in ("success", "needs_review", "failed"):
                        logger.info(
                            "Buyer login fallback geocoding completed for buyer_profile_id=%s with status=%s",
                            buyer_profile_id,
                            status,
                        )
                    else:
                        logger.warning(
                            "Unexpected geocoding status for buyer_profile_id=%s: %r (full response: %s)",
                            buyer_profile_id,
                            status,
                            result,
                        )
            except FunctionsHttpError as error:
                if error.status == 409:
                    logger.info(
                        "Buyer login fallback geocoding: address changed before verification for buyer_profile_id=%s (409)",
                        buyer_profile_id,
                    )
                else:
                    logger.warning(
                        "Buyer login fallback geocoding FunctionsHttpError for buyer_profile_id=%s: status=%s, message=%s",
                        buyer_profile_id,
                        error.status,
                        error.message,
                    )
            except Exception as e:
                logger.exception(
                    "Buyer login fallback geocoding failed with exception for buyer_profile_id=%s: %s",
                    buyer_profile_id,
                    e,
                )

        offer_data = None
        offer_load_failed = False
        if supabase is not None:
            try:
                offer_data = await asyncio.to_thread(
                    buyer_resource_service.load_current_offer,
                    supabase,
                    buyer_profile_id,
                )
            except Exception:
                logger.exception(
                    "Unable to load current offer for buyer_profile_id=%s",
                    buyer_profile_id,
                )
                offer_data = None
                offer_load_failed = True

        if offer_load_failed:
            offer = PurchasingOffer(
                buying_price="Unavailable",
                accepted_quantity="Unavailable",
                payment_method="Unavailable",
                requirements="Unavailable",
                status="Status unavailable",
                status_note=(
                    "The current offer status could not be loaded. "
                    "Your offer was not changed; please try again later."
                ),
                last_updated="",
            )
        elif offer_data is not None:
            price_val = offer_data.get("buying_price_per_kg")
            qty_val = offer_data.get("max_accepted_quantity_kg")
            payment = offer_data.get("payment_method") or ""
            requirements = offer_data.get("requirements") or ""
            offer_status = offer_data.get("verification_status") or ""
            updated_at = offer_data.get("updated_at") or ""
            price_display = f"₱{float(price_val):,.2f} / kg" if price_val is not None else "Not submitted"
            qty_display = f"Up to {int(qty_val):,} kg" if qty_val is not None else "Not submitted"
            status_display = offer_status if offer_status else "Not Submitted"
            status_note = str(offer_data.get("status_note") or "")
            if offer_status == "Verified":
                status_note = status_note or "Approved and visible to farmers."
            elif offer_status == "Pending Admin Verification":
                status_note = status_note or (
                    "Awaiting admin verification. Farmers can view the offer once approved."
                )
            elif offer_status == "Needs Confirmation":
                status_note = status_note or (
                    "Offer needs confirmation. Please review and resubmit."
                )
            elif offer_status == "Rejected":
                status_note = status_note or (
                    "Offer rejected. Review the reason and update your offer."
                )
            offer = PurchasingOffer(
                buying_price=price_display,
                accepted_quantity=qty_display,
                payment_method=payment,
                requirements=requirements,
                status=status_display,
                status_note=status_note,
                last_updated=updated_at,
            )
        else:
            offer = PurchasingOffer(
                buying_price="Not submitted",
                accepted_quantity="Not submitted",
                payment_method="Not submitted",
                requirements="Not submitted",
                status=(
                    "Not Submitted"
                    if verification_status == account_preview.VERIFIED
                    else "Pending Buyer Verification"
                ),
                status_note="",
                last_updated="",
            )

        buyer_account = BuyerAccount(
            business_name=buyer_profile.get("business_name") or "Buyer Account",
            business_type=buyer_profile.get("business_type") or "Other",
            location=buyer_profile.get("address") or "",
            verification_status=verification_status,
            offer=offer,
            contact_number=buyer_profile.get("contact_number") or "",
            email=state["identifier"].strip(),
            verification_reason=buyer_profile.get("rejection_reason") or "",
            account_identifier=authenticated.user_id,
        )
        state["login_processing"] = False
        state["message"] = ""
        enter_role(buyer_account, role="buyer", supabase=supabase)

    def on_forgot_password(_event: ft.ControlEvent) -> None:
        state["password"] = ""  # nosec B105
        state["password_visible"] = False
        try:
            ensure_recovery_callback()
        except (OSError, RuntimeError) as error:
            state["recovery_callback_available"] = False
            logger.error(
                "Could not start the local password-recovery callback (%s).",
                type(error).__name__,
            )
            state["message"] = (
                "Password recovery is unavailable. Resolve any local callback "
                "port conflict, then restart umAnI."
            )
            render()
            return

        email = state["identifier"].strip().lower()
        valid_email, email_error = services.validation.email(email, "Email address")
        if not valid_email:
            state["message"] = email_error or "Enter a valid account email address."
            render()
            return

        try:
            recovery_client = get_supabase_client(flow_type="implicit")
            recovery_client.auth.reset_password_for_email(
                email,
                options={"redirect_to": RECOVERY_CALLBACK_URL},
            )
        except Exception as error:
            logger.warning(
                "Password-reset email request failed (%s).",
                type(error).__name__,
            )
            state["message"] = (
                "We couldn't send a reset email right now. Please try again later."
            )
        else:
            state["message"] = (
                "If an account exists for that email, a reset link has been sent. "
                "Open it on this Windows device while umAnI is running."
            )
        render()

    def on_google_sign_in(_event: ft.ControlEvent) -> None:
        state["message"] = "Google Sign-In requires a connected authentication provider."
        render()

    def on_create_account(_event: ft.ControlEvent) -> None:
        state["view"] = "registration_choice"
        state["message"] = ""
        render()

    def on_registration_choice(role: str) -> None:
        state["view"] = {
            "farmer": "farmer_registration",
            "buyer": "buyer_registration",
            "auditor": "auditor_registration",
        }[role]
        state["message"] = ""
        render()

    def on_registration_change(target: str, key: str, event: ft.ControlEvent) -> None:
        state[target][key] = event.control.value or ""
        state["field_errors"].pop(key, None)
        state["message"] = ""

    def valid_credentials(
        values: dict[str, str], *, check_preview_duplicates: bool = True
    ) -> str | None:
        checks = (
            services.validation.person_name(values.get("full_name", ""), "Full name"),
            services.validation.email(values.get("email", ""), "Email address"),
            services.validation.username(values.get("username", ""), "Username"),
            services.validation.password(values.get("password", ""), "Password"),
            services.validation.confirm_password(
                values.get("password", ""),
                values.get("confirm_password", ""),
                "Confirm password",
            ),
        )
        for valid, message in checks:
            if not valid:
                return message or "Check the account details."

        if check_preview_duplicates:
            if account_preview.find_account(values.get("username", "")):
                return "That username is already in use."
            if account_preview.find_account(values.get("email", "")):
                return "That email address is already in use."
        return None

    def on_register_farmer(_event: ft.ControlEvent) -> None:
        values = state["farmer_values"]
        error = valid_credentials(values)
        if error:
            state["message"] = error
            render()
            buyer_common.show_feedback(page, error)
            return

        try:
            from data.supabase_client import get_supabase_client

            supabase = get_supabase_client()
            response = supabase.auth.sign_up({
                "email": values["email"].strip(),
                "password": values["password"],
                "options": {
                    "data": {
                        "role": "farmer",
                        "username": values["username"].strip(),
                        "full_name": values["full_name"].strip(),
                    },
                },
            })
        except Exception as error:
            logger.exception("Farmer signup failed during Supabase Auth signup.")
            error_message = str(getattr(error, "message", error)).casefold()
            error_code = getattr(error, "code", None)
            if (
                error_code in ("user_already_exists", "email_exists")
                or "already registered" in error_message
                or (
                    "email" in error_message
                    and ("already exists" in error_message or "already in use" in error_message)
                )
            ):
                message = (
                    "That email address is already in use. Please sign in or use a "
                    "different email address."
                )
            elif (
                error_code == "23505"
                and "username" in error_message
                and ("duplicate" in error_message or "already exists" in error_message)
            ):
                message = "That username is already in use."
            else:
                message = "We couldn't create your account right now. Please try again."
            state["message"] = message
            render()
            buyer_common.show_feedback(page, message)
            return

        if response.user is None or not response.user.identities:
            state["message"] = (
                "We couldn't create an account with that email. If you already registered, "
                "please sign in or use a different email address."
            )
            render()
            buyer_common.show_feedback(page, state["message"])
            return

        state["farmer_values"] = {key: "" for key in state["farmer_values"]}
        state["identifier"] = ""
        state["password"] = ""  # nosec B105
        state["view"] = "login"
        state["message"] = ""
        render()
        show_registration_feedback(
            (
                "Registration started. Check your email and confirm your account, "
                "then sign in."
                if getattr(response, "session", None) is None
                else "Account created. Sign in to continue."
            )
        )

    def on_register_auditor(_event: ft.ControlEvent) -> None:
        values = state["auditor_values"]
        error = valid_credentials(values)
        if error:
            state["message"] = error
            render()
            buyer_common.show_feedback(page, error)
            return

        try:
            supabase = get_supabase_client()
            response = supabase.auth.sign_up({
                "email": values["email"].strip().lower(),
                "password": values["password"],
                "options": {
                    "data": {
                        "role": "auditor_request",
                        "username": values["username"].strip(),
                        "full_name": values["full_name"].strip(),
                    },
                },
            })
        except Exception as error:
            logger.exception("Auditor access request failed during Auth signup.")
            error_message = str(getattr(error, "message", error)).casefold()
            error_code = getattr(error, "code", None)
            if (
                error_code in ("user_already_exists", "email_exists")
                or "already registered" in error_message
                or "already exists" in error_message
            ):
                message = (
                    "That email address is already in use. Please sign in or use a "
                    "different email address."
                )
            elif error_code == "23505" and "username" in error_message:
                message = "That username is already in use."
            else:
                message = (
                    "We couldn't submit your Auditor access request right now. "
                    "Please try again."
                )
            state["message"] = message
            render()
            buyer_common.show_feedback(page, message)
            return

        if response.user is None or not response.user.identities:
            state["message"] = (
                "We couldn't submit a request with that email. If you already "
                "registered, sign in or use a different email address."
            )
            render()
            buyer_common.show_feedback(page, state["message"])
            return

        state["auditor_values"] = {key: "" for key in state["auditor_values"]}
        state["identifier"] = ""
        state["password"] = ""  # nosec B105
        state["view"] = "login"
        state["message"] = ""
        render()
        show_registration_feedback(
            "Request submitted. Confirm your email; Auditor access stays blocked "
            "until an Admin approves your request."
        )

    def on_register_buyer(_event: ft.ControlEvent) -> None:
        values = dict(state["buyer_values"])
        field_errors: dict[str, str] = {}
        if state["buyer_processing"]:
            return

        checks = (
            ("business_name", services.validation.business_name(values.get("business_name", ""))),
            ("business_type", services.validation.dropdown_value(
                values.get("business_type", ""),
                ("Palay Trader", "Rice Trader", "Rice Mill", "Cooperative", "Other"),
                "Business type",
            )),
            ("address", services.validation.address(values.get("address", ""), "Address / location")),
            ("full_name", services.validation.person_name(values.get("full_name", ""), "Full name")),
            ("email", services.validation.email(values.get("email", "").strip().lower(), "Email address")),
            ("username", services.validation.username(values.get("username", ""), "Username")),
            ("password", services.validation.password(values.get("password", ""), "Password")),
            ("confirm_password", services.validation.confirm_password(
                values.get("password", ""),
                values.get("confirm_password", ""),
            )),
        )
        for key, (ok, error) in checks:
            if not ok:
                field_errors[key] = error or "This value is invalid."
        if field_errors:
            state["field_errors"] = field_errors
            state["message"] = "Please correct the highlighted fields."
            render()
            buyer_common.show_feedback(page, state["message"])
            return

        state["field_errors"] = {}
        state["message"] = ""
        state["buyer_processing"] = True
        render()
        page.run_task(complete_buyer_registration, values)

    async def complete_buyer_registration(values: dict[str, str]) -> None:
        try:
            from data.supabase_client import get_supabase_client

            def sign_up():
                client = get_supabase_client()
                auth_response = client.auth.sign_up({
                    "email": values["email"].strip().lower(),
                    "password": values["password"],
                    "options": {
                        "data": {
                            "role": "buyer",
                            "username": values["username"].strip(),
                            "full_name": values["full_name"].strip(),
                            "business_name": values["business_name"].strip(),
                            "business_type": values["business_type"].strip(),
                            "address": values["address"].strip(),
                        },
                    },
                })
                return client, auth_response

            supabase, response = await asyncio.to_thread(sign_up)
        except Exception as error:
            logger.exception("Buyer signup failed during Supabase Auth signup.")
            error_message = str(getattr(error, "message", error)).casefold()
            error_code = getattr(error, "code", None)
            if (
                error_code in ("user_already_exists", "email_exists")
                or "already registered" in error_message
                or "already exists" in error_message
            ):
                message = (
                    "We couldn't create an account with that email. If you already registered, "
                    "please sign in or use a different email address."
                )
                state["field_errors"] = {"email": message}
            else:
                message = "We couldn't create your account right now. Please try again."
            state["buyer_processing"] = False
            state["message"] = message
            render()
            buyer_common.show_feedback(page, message)
            return

        if response.user is None or not response.user.identities:
            state["buyer_processing"] = False
            message = (
                "We couldn't create an account with that email. If you already registered, "
                "please sign in or use a different email address."
            )
            state["message"] = message
            render()
            buyer_common.show_feedback(page, message)
            return

        user_id = response.user.id
        profile_created = False
        polling_errors: list[Exception] = []
        for attempt in range(10):
            try:
                profile_check = (
                    await asyncio.to_thread(
                        lambda: (
                            supabase.table("buyer_profiles")
                            .select("id")
                            .eq("user_id", user_id)
                            .maybe_single()
                            .execute()
                        )
                    )
                )
                if profile_check.data is not None:
                    profile_created = True
                    break
            except Exception as e:
                polling_errors.append(e)
                logger.warning(
                    "Buyer profile polling attempt %d/10 failed for user_id=%s: %s",
                    attempt + 1,
                    user_id,
                    e,
                )
            if not profile_created and attempt < 9:
                await asyncio.sleep(0.5)

        if polling_errors and not profile_created:
            logger.error(
                "Buyer profile creation timed out after 10 attempts for user_id=%s. Errors: %s",
                user_id,
                polling_errors,
            )

        if not profile_created:
            logger.error(
                "Buyer signup succeeded but the Buyer profile could not be confirmed for user_id=%s.",
                user_id,
            )
            state["buyer_processing"] = False
            state["buyer_values"] = {
                key: "" for key in state["buyer_values"]
            }
            state["identifier"] = ""
            state["password"] = ""  # nosec B105
            state["view"] = "login"
            state["message"] = (
                "Your account may have been created, but its Buyer profile could "
                "not be confirmed. Please do not register again; contact support."
            )
            render()
            buyer_common.show_feedback(page, state["message"])
            return

        # If profile exists and we have an authenticated session (email confirmation OFF),
        # attempt geocoding immediately. The same client holds the signup session.
        # Use getattr to safely handle missing session attribute (AuthResponse guarantees it, but be defensive).
        session = getattr(response, "session", None)
        if profile_created and session is not None:
            try:
                result = await asyncio.to_thread(
                    lambda: supabase.functions.invoke(
                        "geocode-buyer-address",
                        {"body": {}, "responseType": "json"},
                    )
                )
                if not isinstance(result, dict):
                    logger.warning(
                        "Unexpected geocoding response type for user_id=%s: %s",
                        user_id,
                        type(result).__name__,
                    )
                else:
                    status = result.get("status")
                    if status in ("success", "needs_review", "failed"):
                        logger.info(
                            "Buyer geocoding completed for user_id=%s with status=%s",
                            user_id,
                            status,
                        )
                    else:
                        logger.warning(
                            "Unexpected geocoding status for user_id=%s: %r (full response: %s)",
                            user_id,
                            status,
                            result,
                        )
            except FunctionsHttpError as error:
                if error.status == 409:
                    logger.info(
                        "Buyer geocoding: address changed before verification for user_id=%s (409)",
                        user_id,
                    )
                else:
                    logger.warning(
                        "Buyer geocoding FunctionsHttpError for user_id=%s: status=%s, message=%s",
                        user_id,
                        error.status,
                        error.message,
                    )
            except Exception as e:
                logger.exception(
                    "Buyer geocoding failed with exception for user_id=%s: %s",
                    user_id,
                    e,
                )

        state["buyer_values"] = {key: "" for key in state["buyer_values"]}
        state["identifier"] = ""
        state["password"] = ""  # nosec B105
        state["buyer_processing"] = False
        state["view"] = "login"
        if session is None:
            message = (
                "Registration started. Check your email and confirm your account, "
                "then sign in. Buyer offers require administrator verification."
            )
        else:
            message = (
                "Account created. Sign in to continue. Buyer offers require "
                "administrator verification."
            )
        state["message"] = ""
        render()
        show_registration_feedback(message)

    def build_registration_choice(width: float, height: float) -> ft.Control:
        compact = width < 720
        scale = min(width / FRAME_WIDTH, height / FRAME_HEIGHT, 1.15) if compact else max(0.72, min(width / 1100, height / 800, 1.1))
        chooser = ft.Container(
            width=(340 if compact else 620) * scale,
            padding=22 * scale,
            bgcolor=ft.Colors.with_opacity(0.76, "#24320D"),
            border=ft.Border.all(scale, ft.Colors.with_opacity(0.22, "#FFFFFF")),
            border_radius=36 * scale,
            blur=ft.Blur(12 * scale, 12 * scale),
            content=ft.Column(
                tight=True, spacing=14 * scale,
                controls=[
                    ft.Text("Create an Account", size=23 * scale, color="#FFFFFF", font_family="Inter", weight=ft.FontWeight.W_800),
                    ft.Text("Choose your account type", size=13 * scale, color="#FFFFFF", font_family="Inter"),
                    ft.Container(height=42 * scale, bgcolor="#245B15", border=ft.Border.all(scale, "#FFFFFF"), border_radius=24 * scale, alignment=ft.Alignment.CENTER, on_click=lambda _e: on_registration_choice("farmer"), content=ft.Text("Register as Farmer", size=14 * scale, color="#FFFFFF", font_family="Inter", weight=ft.FontWeight.W_700)),
                    ft.Container(height=42 * scale, bgcolor="#245B15", border=ft.Border.all(scale, "#FFFFFF"), border_radius=24 * scale, alignment=ft.Alignment.CENTER, on_click=lambda _e: on_registration_choice("buyer"), content=ft.Text("Register as Buyer", size=14 * scale, color="#FFFFFF", font_family="Inter", weight=ft.FontWeight.W_700)),
                    ft.Container(height=42 * scale, bgcolor="#245B15", border=ft.Border.all(scale, "#FFFFFF"), border_radius=24 * scale, alignment=ft.Alignment.CENTER, on_click=lambda _e: on_registration_choice("auditor"), content=ft.Text("Request Auditor Access", size=14 * scale, color="#FFFFFF", font_family="Inter", weight=ft.FontWeight.W_700)),
                    ft.TextButton("Back to Sign In", on_click=lambda _e: set_view("login"), style=ft.ButtonStyle(color="#FFFFFF")),
                ],
            ),
        )
        return chooser

    def set_view(name: str) -> None:
        state["view"] = name
        state["message"] = ""
        render()

    def show_registration_feedback(message: str) -> None:
        previous = state["registration_notice"]
        if previous is not None and previous in page.overlay:
            page.overlay.remove(previous)

        page_width = float(getattr(page, "width", 0) or FRAME_WIDTH)
        notice_width = min(440, max(280, page_width * 0.9))
        notice = ft.Container(
            top=18,
            right=18 if page_width > 720 else (page_width - notice_width) / 2,
            width=notice_width,
            bgcolor="#F4F4EA",
            border=ft.Border.all(1, "#D5E3C9"),
            border_radius=16,
            shadow=ft.BoxShadow(
                blur_radius=16,
                color=ft.Colors.with_opacity(0.2, "#10180D"),
                offset=ft.Offset(0, 5),
            ),
            padding=ft.Padding.symmetric(horizontal=14, vertical=12),
            content=ft.Row(
                spacing=10,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                controls=[
                    ft.Container(
                        width=4,
                        height=38,
                        bgcolor="#347500",
                        border_radius=4,
                    ),
                    ft.Container(
                        width=34,
                        height=34,
                        alignment=ft.Alignment.CENTER,
                        bgcolor="#E3EFD9",
                        border_radius=11,
                        content=ft.Icon(
                            ft.Icons.CHECK_CIRCLE_OUTLINE,
                            color="#347500",
                            size=20,
                        ),
                    ),
                    ft.Column(
                        expand=True,
                        spacing=2,
                        controls=[
                            ft.Text(
                                "Registration complete",
                                size=12,
                                color="#173D12",
                                font_family="Inter",
                                weight=ft.FontWeight.W_700,
                            ),
                            ft.Text(
                                message,
                                size=12,
                                color="#4F6047",
                                font_family="Inter",
                                max_lines=3,
                                overflow=ft.TextOverflow.ELLIPSIS,
                            ),
                        ],
                    ),
                    ft.IconButton(
                        icon=ft.Icons.CLOSE,
                        icon_size=16,
                        icon_color="#65705E",
                        tooltip="Dismiss",
                        on_click=lambda _event: remove_notice(),
                    ),
                ],
            ),
        )
        state["registration_notice"] = notice

        def remove_notice() -> None:
            if state["registration_notice"] is not notice:
                return
            if notice in page.overlay:
                page.overlay.remove(notice)
            state["registration_notice"] = None
            page.update()

        page.overlay.append(notice)
        page.update()

        async def auto_dismiss() -> None:
            await asyncio.sleep(4.5)
            remove_notice()

        page.run_task(auto_dismiss)

    def pending_verification(width: float, height: float) -> ft.Control:
        scale = min(width / FRAME_WIDTH, height / FRAME_HEIGHT, 1.15) if width < 720 else max(0.72, min(width / 1100, height / 800, 1.1))
        rejected = state["message"].startswith("Your buyer account was rejected")
        card = ft.Container(
            width=(340 if width < 720 else 580) * scale,
            padding=22 * scale, bgcolor=ft.Colors.with_opacity(0.80, "#24320D"),
            border=ft.Border.all(scale, ft.Colors.with_opacity(0.22, "#FFFFFF")),
            border_radius=32 * scale, blur=ft.Blur(12 * scale, 12 * scale),
            content=ft.Column(tight=True, horizontal_alignment=ft.CrossAxisAlignment.CENTER, spacing=12 * scale, controls=[
                ft.Icon(ft.Icons.HOURGLASS_TOP, size=36 * scale, color="#F2C75C"),
                ft.Text("Buyer Account Rejected" if rejected else "Buyer Account Pending Verification", size=20 * scale, color="#FFFFFF", font_family="Inter", weight=ft.FontWeight.W_800, text_align=ft.TextAlign.CENTER),
                ft.Text(state["message"] or "Your account is awaiting administrator review.", size=13 * scale, color="#FFFFFF", font_family="Inter", text_align=ft.TextAlign.CENTER),
                ft.TextButton("Back to Sign In", on_click=lambda _e: set_view("login"), style=ft.ButtonStyle(color="#FFFFFF")),
            ]),
        )
        return ft.Stack(expand=True, alignment=ft.Alignment.CENTER, controls=[card])

    def render(_event=None) -> None:
        nonlocal mobile_welcome_startup
        page_width, page_height = page.width, page.height
        width, height = page_width or FRAME_WIDTH, page_height or FRAME_HEIGHT
        page.fonts = {"Inter": "fonts/Inter-Variable.ttf"}
        page.theme = ft.Theme(font_family="Inter")
        if state["view"] == "welcome":
            if mobile_welcome_startup and page_width is not None and page_width < DESKTOP_BREAKPOINT:
                mobile_welcome_startup = False
            force_mobile = mobile_welcome_startup and width >= DESKTOP_BREAKPOINT
            if width < DESKTOP_BREAKPOINT or force_mobile:
                scale = (
                    min(1.0, height / FRAME_HEIGHT)
                    if force_mobile
                    else min(width / FRAME_WIDTH, height / FRAME_HEIGHT, 1.15)
                )
                content = build_mobile_layout(scale, on_get_started)
                root.controls = [
                    ft.Image(src=BACKGROUND_ASSET, width=width, height=height, fit=ft.BoxFit.COVER),
                    ft.Container(
                        left=(width - FRAME_WIDTH * scale) / 2,
                        top=(height - FRAME_HEIGHT * scale) / 2,
                        width=FRAME_WIDTH * scale,
                        height=FRAME_HEIGHT * scale,
                        clip_behavior=ft.ClipBehavior.HARD_EDGE,
                        content=content,
                    ),
                ]
            else:
                root.controls = [build_desktop_layout(width, height, on_get_started)]
        elif state["view"] == "login":
            scale = min(width / FRAME_WIDTH, height / FRAME_HEIGHT, 1.15)
            screen = shared_login.build_login_content(
                scale, use_mobile_background_crop=False,
                on_identifier_change=on_identifier_change, on_password_change=on_password_change,
                on_toggle_password=on_toggle_password,
                on_forgot_password=on_forgot_password, on_sign_in=on_sign_in,
                on_google_sign_in=on_google_sign_in, on_create_account=on_create_account,
                identifier=state["identifier"], password=state["password"],
                password_visible=state["password_visible"],
                processing=state["login_processing"],
            )
            if state["message"]:
                screen.controls.append(
                    ft.Container(
                        left=30 * scale,
                        top=96 * scale,
                        width=333 * scale,
                        height=44 * scale,
                        padding=ft.Padding.symmetric(
                            horizontal=10 * scale,
                            vertical=5 * scale,
                        ),
                        bgcolor=(
                            "#214A1C"
                            if state["login_processing"]
                            else "#4B1E1E"
                        ),
                        border_radius=9 * scale,
                        alignment=ft.Alignment.CENTER,
                        content=ft.Row(
                            spacing=8 * scale,
                            vertical_alignment=ft.CrossAxisAlignment.CENTER,
                            controls=[
                                (
                                    ft.ProgressRing(
                                        width=15 * scale,
                                        height=15 * scale,
                                        color="#FFFFFF",
                                        stroke_width=2,
                                    )
                                    if state["login_processing"]
                                    else ft.Icon(
                                        ft.Icons.INFO_OUTLINE,
                                        size=16 * scale,
                                        color="#FFFFFF",
                                    )
                                ),
                                ft.Text(
                                    state["message"],
                                    size=11 * scale,
                                    color="#FFFFFF",
                                    font_family="Inter",
                                    text_align=ft.TextAlign.LEFT,
                                    expand=True,
                                ),
                            ],
                        ),
                    )
                )
            root.controls = [ft.Image(src=BACKGROUND_ASSET, width=width, height=height, fit=ft.BoxFit.COVER),
                             ft.Container(width=width, height=height, bgcolor=ft.Colors.with_opacity(0.38,"#6F3A3A")),
                             ft.Container(left=(width-FRAME_WIDTH*scale)/2, top=(height-FRAME_HEIGHT*scale)/2, width=FRAME_WIDTH*scale, height=FRAME_HEIGHT*scale, clip_behavior=ft.ClipBehavior.HARD_EDGE, content=screen)]
        elif state["view"] == "registration_choice":
            root.controls = [ft.Image(src=BACKGROUND_ASSET, width=width, height=height, fit=ft.BoxFit.COVER), ft.Container(width=width, height=height, bgcolor=ft.Colors.with_opacity(0.38,"#6F3A3A")), ft.Container(expand=True, alignment=ft.Alignment.CENTER, content=build_registration_choice(width,height))]
        elif state["view"] == "farmer_registration":
            scale = min(width/FRAME_WIDTH,height/FRAME_HEIGHT,1.15)
            screen = farmer_register.build_register_content(scale, use_reference_background=False,
                desktop_factor=1.0 if width >= 720 else 0.0,
                values=state["farmer_values"], on_change=lambda key,event:on_registration_change("farmer_values",key,event),
                on_submit=on_register_farmer, on_sign_in=lambda _e:set_view("login"), on_back=lambda _e:set_view("registration_choice"))
            if state["message"]:
                screen.controls.append(ft.Container(
                    left=20 * scale, top=188 * scale, width=353 * scale, height=40 * scale,
                    bgcolor=ft.Colors.with_opacity(0.48, "#080B06"),
                    border_radius=8 * scale, alignment=ft.Alignment.CENTER,
                    padding=ft.Padding.symmetric(horizontal=6 * scale, vertical=2 * scale),
                    content=ft.Text(state["message"], size=10 * scale, color="#FFFFFF",
                                    font_family="Inter", text_align=ft.TextAlign.CENTER,
                                    style=text_shadow(scale)),
                ))
            root.controls = [ft.Image(src=BACKGROUND_ASSET,width=width,height=height,fit=ft.BoxFit.COVER),ft.Container(width=width,height=height,bgcolor=ft.Colors.with_opacity(0.38,"#6F3A3A")),ft.Container(left=(width-FRAME_WIDTH*scale)/2,top=(height-FRAME_HEIGHT*scale)/2,width=FRAME_WIDTH*scale,height=FRAME_HEIGHT*scale,clip_behavior=ft.ClipBehavior.HARD_EDGE,content=screen)]
            if width >= 720:
                root.controls.append(ft.Container(left=20 * scale, top=20 * scale, width=42 * scale,
                    height=36 * scale, on_click=lambda _e: set_view("registration_choice"),
                    content=ft.Image(src="register/register_back.svg", fit=ft.BoxFit.CONTAIN)))
        elif state["view"] == "auditor_registration":
            scale = min(width/FRAME_WIDTH,height/FRAME_HEIGHT,1.15)
            screen = farmer_register.build_register_content(
                scale,
                use_reference_background=False,
                desktop_factor=1.0 if width >= 720 else 0.0,
                values=state["auditor_values"],
                on_change=lambda key, event: on_registration_change(
                    "auditor_values", key, event
                ),
                on_submit=on_register_auditor,
                on_sign_in=lambda _e: set_view("login"),
                on_back=lambda _e: set_view("registration_choice"),
                title="Request Auditor Access",
                subtitle="Create an account for Admin review.",
                submit_label="Submit Request",
            )
            if state["message"]:
                screen.controls.append(ft.Container(
                    left=20 * scale, top=188 * scale, width=353 * scale, height=40 * scale,
                    bgcolor=ft.Colors.with_opacity(0.48, "#080B06"),
                    border_radius=8 * scale, alignment=ft.Alignment.CENTER,
                    padding=ft.Padding.symmetric(horizontal=6 * scale, vertical=2 * scale),
                    content=ft.Text(state["message"], size=10 * scale, color="#FFFFFF",
                                    font_family="Inter", text_align=ft.TextAlign.CENTER,
                                    style=text_shadow(scale)),
                ))
            root.controls = [ft.Image(src=BACKGROUND_ASSET,width=width,height=height,fit=ft.BoxFit.COVER),ft.Container(width=width,height=height,bgcolor=ft.Colors.with_opacity(0.38,"#6F3A3A")),ft.Container(left=(width-FRAME_WIDTH*scale)/2,top=(height-FRAME_HEIGHT*scale)/2,width=FRAME_WIDTH*scale,height=FRAME_HEIGHT*scale,clip_behavior=ft.ClipBehavior.HARD_EDGE,content=screen)]
            if width >= 720:
                root.controls.append(ft.Container(left=20 * scale, top=20 * scale, width=42 * scale,
                    height=36 * scale, on_click=lambda _e: set_view("registration_choice"),
                    content=ft.Image(src="register/register_back.svg", fit=ft.BoxFit.CONTAIN)))
        elif state["view"] == "buyer_registration":
            root.controls = [buyer_register.build_screen(
                width,
                height,
                state["buyer_values"],
                on_change=lambda key, event: on_registration_change(
                    "buyer_values", key, event
                ),
                on_submit=on_register_buyer,
                on_back=lambda _e: set_view("registration_choice"),
                on_sign_in=lambda _e: set_view("login"),
                field_errors=state["field_errors"],
                processing=state["buyer_processing"],
            )]
        elif state["view"] == "buyer_pending":
            root.controls = [ft.Image(src=BACKGROUND_ASSET,width=width,height=height,fit=ft.BoxFit.COVER),ft.Container(width=width,height=height,bgcolor=ft.Colors.with_opacity(0.38,"#6F3A3A")),pending_verification(width,height)]
        page.update()

    page.on_resize = render
    render()


if __name__ == "__main__":
    ft.run(main, assets_dir=str(Path(__file__).resolve().parent / "assets"))

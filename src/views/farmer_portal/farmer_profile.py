from __future__ import annotations

"""
farmer_profile.py
-----------------
Farmer Profile screen — accessed via the Profile tab in the bottom nav.
Shows: avatar + name, farm location, contact number, member since date,
       preview comparison/crop statistics, and Edit Profile button.
"""

import logging
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path

import flet as ft
import services.validation
from . import ai_assistant as assistant
from . import comparison_history as history
from . import buyer_screen_common as screen_common
from . import comparison_records


FRAME_WIDTH = 393
FRAME_HEIGHT = 852
MOBILE_BREAKPOINT = 720


# ---------------------------------------------------------------------------
# Sample farmer data
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class FarmerProfile:
    name: str
    location: str
    phone: str
    member_since: str
    crop_preference: str | None
    total_comparisons: int | None
    user_id: str | None = None
    full_name_value: str | None = None
    phone_number_value: str | None = None
    saved_location: str | None = None


SAMPLE_FARMER = FarmerProfile(
    name="Mark Santos",
    location="Pili, Camarines Sur",
    phone="09123 456 789",
    member_since="October 2026",
    crop_preference="Palay (Rice)",
    total_comparisons=len(comparison_records.SAMPLE_COMPARISONS),
)

PREVIEW_CROP_PREFERENCE = SAMPLE_FARMER.crop_preference
PREVIEW_TOTAL_COMPARISONS = SAMPLE_FARMER.total_comparisons


def _format_member_since(value: object) -> str:
    if isinstance(value, datetime):
        return value.strftime("%B %Y")
    if isinstance(value, date):
        return value.strftime("%B %Y")
    if isinstance(value, str):
        try:
            return datetime.fromisoformat(
                value.replace("Z", "+00:00")
            ).strftime("%B %Y")
        except ValueError:
            pass
    return "Not available"


def load_farmer_profile(supabase) -> FarmerProfile:
    if supabase is None:
        raise RuntimeError("No authenticated Supabase client is available.")

    auth_response = supabase.auth.get_user()
    user = getattr(auth_response, "user", None)
    user_id = getattr(user, "id", None)
    if not isinstance(user_id, str) or not user_id:
        raise RuntimeError("No authenticated user is available.")

    metadata = getattr(user, "user_metadata", None)
    full_name = None
    if isinstance(metadata, dict):
        for field_name in ("full_name", "name", "preferred_name", "username"):
            field_value = metadata.get(field_name)
            if isinstance(field_value, str) and field_value.strip():
                full_name = field_value.strip()
                break
    if not full_name:
        email = getattr(user, "email", None)
        if isinstance(email, str) and "@" in email:
            full_name = email.split("@", 1)[0].strip()

    profile_response = (
        supabase.table("farmer_profiles")
        .select("phone_number,location,created_at")
        .eq("user_id", user_id)
        .maybe_single()
        .execute()
    )
    profile = getattr(profile_response, "data", None)
    if not isinstance(profile, dict):
        raise RuntimeError("The farmer profile was not found.")

    phone_number = profile.get("phone_number")
    location = profile.get("location")
    if phone_number is not None and not isinstance(phone_number, str):
        raise RuntimeError("The farmer contact number is invalid.")
    if location is not None and not isinstance(location, str):
        raise RuntimeError("The farmer location is invalid.")
    full_name_value = full_name if isinstance(full_name, str) else None
    return FarmerProfile(
        name=full_name_value.strip()
        if full_name_value and full_name_value.strip()
        else "Name not provided",
        location=location.strip()
        if isinstance(location, str) and location.strip()
        else "Not provided",
        phone=phone_number.strip()
        if isinstance(phone_number, str) and phone_number.strip()
        else "Not provided",
        member_since=_format_member_since(profile.get("created_at")),
        crop_preference=None,
        total_comparisons=None,
        user_id=user_id,
        full_name_value=full_name_value,
        phone_number_value=phone_number,
        saved_location=location,
    )


# ---------------------------------------------------------------------------
# Shared helpers
# ---------------------------------------------------------------------------

def _avatar(scale: float, *, size: float = 90) -> ft.Stack:
    """Circular avatar placeholder with initials."""
    sz = size * scale
    return ft.Stack(
        width=sz,
        height=sz,
        controls=[
            ft.Container(
                width=sz,
                height=sz,
                bgcolor="#265304",
                border_radius=sz / 2,
                border=ft.Border.all(3 * scale, "#A2E66C"),
                alignment=ft.Alignment.CENTER,
                content=ft.Icon(
                    ft.Icons.PERSON,
                    size=sz * 0.55,
                    color="#D5E5C9",
                ),
            ),
        ],
    )


def _info_row(
    scale: float,
    icon: ft.Icons,
    label: str,
    value: str,
    *,
    compact: bool = False,
) -> ft.Row:
    """Single labelled info row with icon."""
    return ft.Row(
        spacing=10 * scale,
        vertical_alignment=ft.CrossAxisAlignment.CENTER,
        controls=[
            ft.Container(
                width=38 * scale,
                height=38 * scale,
                bgcolor="#265304",
                border_radius=12 * scale,
                alignment=ft.Alignment.CENTER,
                content=ft.Icon(
                    icon,
                    size=(18 if compact else 20) * scale,
                    color="#A2E66C",
                ),
            ),
            ft.Column(
                expand=True,
                spacing=1 * scale,
                controls=[
                    ft.Text(
                        label,
                        size=(10 if compact else 11) * scale,
                        color="#31562C",
                        font_family="Inter",
                    ),
                    ft.Text(
                        value,
                        size=(13 if compact else 14) * scale,
                        color="#043108",
                        font_family="Inter",
                        weight=ft.FontWeight.W_700,
                        no_wrap=True,
                        overflow=ft.TextOverflow.ELLIPSIS,
                    ),
                ],
            ),
        ],
    )


def _divider(scale: float) -> ft.Container:
    return ft.Container(
        height=1 * scale,
        bgcolor="#B8C9B0",
        margin=ft.Margin(left=0, right=0, top=2 * scale, bottom=2 * scale),
    )


def _stat_chip(
    scale: float,
    value: str,
    label: str,
    icon: ft.Icons,
    *,
    compact: bool = False,
) -> ft.Container:
    return ft.Container(
        expand=True,
        bgcolor="#265304",
        border_radius=20 * scale,
        padding=ft.Padding.symmetric(
            horizontal=8 * scale,
            vertical=(8 if compact else 10) * scale,
        ),
        shadow=history.shadow(scale, blur=4),
        content=ft.Column(
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            spacing=3 * scale,
            controls=[
                ft.Icon(
                    icon,
                    size=(20 if compact else 22) * scale,
                    color="#A2E66C",
                ),
                ft.Text(
                    value,
                    size=(18 if compact else 20) * scale,
                    color="#FFFFFF",
                    font_family="Inter",
                    weight=ft.FontWeight.W_800,
                    text_align=ft.TextAlign.CENTER,
                ),
                ft.Text(
                    label,
                    size=(9 if compact else 10) * scale,
                    color="#D5E5C9",
                    font_family="Inter",
                    text_align=ft.TextAlign.CENTER,
                    max_lines=2,
                ),
            ],
        ),
    )


def _action_button(
    scale: float,
    label: str,
    icon: ft.Icons,
    on_click: Callable[[ft.ControlEvent], None],
    *,
    width: float,
    filled: bool = True,
) -> ft.Container:
    return ft.Container(
        width=width,
        height=48 * scale,
        bgcolor="#265304" if filled else ft.Colors.with_opacity(0.12, "#FFFFFF"),
        border=ft.Border.all(scale, "#FFFFFF" if filled else ft.Colors.with_opacity(0.4, "#FFFFFF")),
        border_radius=26 * scale,
        alignment=ft.Alignment.CENTER,
        shadow=history.shadow(scale, blur=6, offset_y=3),
        on_click=on_click,
        content=ft.Row(
            alignment=ft.MainAxisAlignment.CENTER,
            spacing=9 * scale,
            controls=[
                ft.Icon(
                    icon,
                    size=19 * scale,
                    color="#FFFFFF",
                ),
                ft.Text(
                    label,
                    size=15 * scale,
                    color="#FFFFFF",
                    font_family="Inter",
                    weight=ft.FontWeight.W_700,
                    no_wrap=True,
                ),
            ],
        ),
    )


# ---------------------------------------------------------------------------
# Mobile layout
# ---------------------------------------------------------------------------

def mobile_screen(
    scale: float,
    farmer: FarmerProfile,
    on_edit: Callable[[ft.ControlEvent], None],
    on_home: Callable[[ft.ControlEvent], None] | None = None,
    on_settings: Callable[[ft.ControlEvent], None] | None = None,
) -> ft.Stack:
    panel_width = 363 * scale
    panel_height = 540 * scale

    return ft.Stack(
        width=FRAME_WIDTH * scale,
        height=FRAME_HEIGHT * scale,
        clip_behavior=ft.ClipBehavior.HARD_EDGE,
        controls=[
            # Brand (no back button — profile is a tab, not a pushed screen)
            *history.mobile_brand(scale),
            # Main glass panel
            ft.Container(
                left=15 * scale,
                top=166 * scale,
                width=panel_width,
                height=panel_height,
                bgcolor="#4D0A0C07",
                border=ft.Border.all(scale, "#1CFFFFFF"),
                border_radius=40 * scale,
                blur=ft.Blur(12.5 * scale, 12.5 * scale),
                shadow=history.shadow(scale),
                padding=12 * scale,
                content=ft.Column(
                    expand=True,
                    spacing=4 * scale,
                    controls=[
                        ft.Column(
                            expand=True,
                            spacing=8 * scale,
                            scroll=ft.ScrollMode.AUTO,
                            controls=[
                                # --- Heading ---
                                ft.Row(
                                    spacing=8 * scale,
                                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                                    controls=[
                                        ft.Icon(
                                            ft.Icons.PERSON_PIN,
                                            size=22 * scale,
                                            color="#FFFFFF",
                                        ),
                                        ft.Column(
                                            spacing=1 * scale,
                                            controls=[
                                                ft.Text(
                                                    "My Profile",
                                                    size=19 * scale,
                                                    color="#FFFFFF",
                                                    font_family="Inter",
                                                    weight=ft.FontWeight.W_800,
                                                    no_wrap=True,
                                                ),
                                                ft.Text(
                                                    "Your account and farm information.",
                                                    size=10 * scale,
                                                    color="#FFFFFF",
                                                    font_family="Inter",
                                                ),
                                            ],
                                        ),
                                    ],
                                ),
                                # --- Avatar + name card ---
                                ft.Container(
                                    bgcolor="#D9D9D9",
                                    border_radius=28 * scale,
                                    padding=12 * scale,
                                    shadow=history.shadow(scale, blur=5),
                                    content=ft.Row(
                                        spacing=14 * scale,
                                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                                        controls=[
                                            _avatar(scale, size=72),
                                            ft.Column(
                                                expand=True,
                                                spacing=4 * scale,
                                                controls=[
                                                    ft.Text(
                                                        farmer.name,
                                                        size=18 * scale,
                                                        color="#043108",
                                                        font_family="Inter",
                                                        weight=ft.FontWeight.W_800,
                                                        no_wrap=True,
                                                        overflow=ft.TextOverflow.ELLIPSIS,
                                                    ),
                                                    ft.Container(
                                                        bgcolor="#A2E66C",
                                                        border_radius=16 * scale,
                                                        padding=ft.Padding.symmetric(
                                                            horizontal=10 * scale,
                                                            vertical=4 * scale,
                                                        ),
                                                        content=ft.Row(
                                                            spacing=5 * scale,
                                                            controls=[
                                                                ft.Icon(
                                                                    ft.Icons.VERIFIED,
                                                                    size=13 * scale,
                                                                    color="#265304",
                                                                ),
                                                                ft.Text(
                                                                    "Verified Farmer",
                                                                    size=10 * scale,
                                                                    color="#043108",
                                                                    font_family="Inter",
                                                                    weight=ft.FontWeight.W_700,
                                                                    no_wrap=True,
                                                                ),
                                                            ],
                                                        ),
                                                    ),
                                                    ft.Row(
                                                        spacing=4 * scale,
                                                        controls=[
                                                            ft.Icon(
                                                                ft.Icons.LOCATION_ON,
                                                                size=14 * scale,
                                                                color="#347500",
                                                            ),
                                                            ft.Text(
                                                                farmer.location,
                                                                size=11 * scale,
                                                                color="#31562C",
                                                                font_family="Inter",
                                                                no_wrap=True,
                                                                overflow=ft.TextOverflow.ELLIPSIS,
                                                                expand=True,
                                                            ),
                                                        ],
                                                    ),
                                                ],
                                            ),
                                        ],
                                    ),
                                ),
                                # --- Stats chip row ---
                                ft.Row(
                                    spacing=8 * scale,
                                    controls=[
                                        _stat_chip(
                                            scale,
                                            (
                                                str(farmer.total_comparisons)
                                                if farmer.total_comparisons is not None
                                                else "—"
                                            ),
                                            "Comparisons\nMade",
                                            ft.Icons.BALANCE,
                                            compact=True,
                                        ),
                                        _stat_chip(
                                            scale,
                                            (
                                                farmer.crop_preference.split()[0]
                                                if farmer.crop_preference
                                                else "—"
                                            ),
                                            "Crop\nPreference",
                                            ft.Icons.GRASS,
                                            compact=True,
                                        ),
                                    ],
                                ),
                                # --- Info rows card ---
                                ft.Container(
                                    bgcolor="#D9D9D9",
                                    border_radius=28 * scale,
                                    padding=12 * scale,
                                    shadow=history.shadow(scale, blur=5),
                                    content=ft.Column(
                                        spacing=6 * scale,
                                        controls=[
                                            _info_row(
                                                scale,
                                                ft.Icons.PHONE,
                                                "Contact Number",
                                                farmer.phone,
                                                compact=True,
                                            ),
                                            _divider(scale),
                                            _info_row(
                                                scale,
                                                ft.Icons.CALENDAR_MONTH,
                                                "Member Since",
                                                farmer.member_since,
                                                compact=True,
                                            ),
                                            _divider(scale),
                                            _info_row(
                                                scale,
                                                ft.Icons.GRASS,
                                                "Crop Preference",
                                                farmer.crop_preference or "Not provided",
                                                compact=True,
                                            ),
                                        ],
                                    ),
                                ),
                            ],
                        ),
                        # --- Action buttons pinned at bottom ---
                        ft.Column(
                            spacing=6 * scale,
                            controls=[
                                ft.Row(
                                    alignment=ft.MainAxisAlignment.CENTER,
                                    spacing=10 * scale,
                                    controls=[
                                        _action_button(
                                            scale,
                                            "Edit Profile",
                                            ft.Icons.EDIT,
                                            on_edit,
                                            width=155 * scale,
                                        ),
                                    ],
                                ),
                            ],
                        ),
                    ],
                ),
            ),
            # Bottom navigation — Profile active
            ft.Container(
                left=31.5 * scale,
                top=774 * scale,
                content=assistant.bottom_navigation(
                    scale,
                    active="Profile",
                    on_home=on_home,
                    on_settings=on_settings,
                ),
            ),
        ],
    )


# ---------------------------------------------------------------------------
# Desktop layout
# ---------------------------------------------------------------------------

def desktop_screen(
    width: float,
    height: float,
    farmer: FarmerProfile,
    on_edit: Callable[[ft.ControlEvent], None],
    on_home: Callable[[ft.ControlEvent], None] | None = None,
    on_settings: Callable[[ft.ControlEvent], None] | None = None,
) -> ft.Stack:
    scale = assistant.clamp(min(width / 1366, height / 900), 0.72, 1.12)
    side_margin = assistant.clamp(width * 0.05, 28, 84)
    content_width = width - 2 * side_margin
    header = assistant.desktop_header(
        scale,
        on_home,
        active="Profile",
        on_home=on_home,
        on_settings=on_settings,
        width=width,
    )
    header_height = (138 if width < 1000 else 78) * scale
    panel_top_min = 20 * scale + header_height + 20 * scale
    available_height = max(260 * scale, height - panel_top_min - 16 * scale)
    panel_width = min(content_width, 1160 * scale)
    panel_height = min(570 * scale, available_height)
    panel_top = max((height - panel_height) / 2, panel_top_min)
    panel_top = min(panel_top, max(panel_top_min, height - panel_height - 16 * scale))

    left_col = panel_width * 0.38 - 24 * scale

    content = ft.Column(
        expand=True,
        spacing=16 * scale,
        scroll=ft.ScrollMode.AUTO,
        controls=[
            # Heading row
            ft.Row(
                spacing=10 * scale,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                controls=[
                    ft.Icon(
                        ft.Icons.PERSON_PIN,
                        size=28 * scale,
                        color="#FFFFFF",
                    ),
                    ft.Column(
                        spacing=2 * scale,
                        controls=[
                            ft.Text(
                                "My Profile",
                                size=28 * scale,
                                color="#FFFFFF",
                                font_family="Inter",
                                weight=ft.FontWeight.W_800,
                            ),
                            ft.Text(
                                "Your account and farm information.",
                                size=14 * scale,
                                color="#FFFFFF",
                                font_family="Inter",
                            ),
                        ],
                    ),
                ],
            ),
            # Two-column body
            ft.Row(
                spacing=20 * scale,
                vertical_alignment=ft.CrossAxisAlignment.START,
                controls=[
                    # LEFT — avatar card + stats + action buttons
                    ft.Container(
                        width=left_col,
                        content=ft.Column(
                            spacing=12 * scale,
                            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                            controls=[
                                # Avatar card
                                ft.Container(
                                    bgcolor="#D9D9D9",
                                    border_radius=30 * scale,
                                    padding=18 * scale,
                                    shadow=history.shadow(scale, blur=6),
                                    content=ft.Column(
                                        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                                        spacing=8 * scale,
                                        controls=[
                                            _avatar(scale, size=100),
                                            ft.Text(
                                                farmer.name,
                                                size=20 * scale,
                                                color="#043108",
                                                font_family="Inter",
                                                weight=ft.FontWeight.W_800,
                                                text_align=ft.TextAlign.CENTER,
                                                no_wrap=True,
                                                overflow=ft.TextOverflow.ELLIPSIS,
                                            ),
                                            ft.Container(
                                                bgcolor="#A2E66C",
                                                border_radius=18 * scale,
                                                padding=ft.Padding.symmetric(
                                                    horizontal=12 * scale,
                                                    vertical=5 * scale,
                                                ),
                                                content=ft.Row(
                                                    spacing=5 * scale,
                                                    controls=[
                                                        ft.Icon(
                                                            ft.Icons.VERIFIED,
                                                            size=15 * scale,
                                                            color="#265304",
                                                        ),
                                                        ft.Text(
                                                            "Verified Farmer",
                                                            size=12 * scale,
                                                            color="#043108",
                                                            font_family="Inter",
                                                            weight=ft.FontWeight.W_700,
                                                            no_wrap=True,
                                                        ),
                                                    ],
                                                ),
                                            ),
                                            ft.Row(
                                                spacing=4 * scale,
                                                controls=[
                                                    ft.Icon(
                                                        ft.Icons.LOCATION_ON,
                                                        size=16 * scale,
                                                        color="#347500",
                                                    ),
                                                    ft.Text(
                                                        farmer.location,
                                                        size=13 * scale,
                                                        color="#31562C",
                                                        font_family="Inter",
                                                        no_wrap=True,
                                                        overflow=ft.TextOverflow.ELLIPSIS,
                                                    ),
                                                ],
                                            ),
                                        ],
                                    ),
                                ),
                                # Stats chips
                                ft.Row(
                                    spacing=10 * scale,
                                    controls=[
                                        _stat_chip(
                                            scale,
                                            (
                                                str(farmer.total_comparisons)
                                                if farmer.total_comparisons is not None
                                                else "—"
                                            ),
                                            "Comparisons\nMade",
                                            ft.Icons.BALANCE,
                                        ),
                                        _stat_chip(
                                            scale,
                                            (
                                                farmer.crop_preference.split()[0]
                                                if farmer.crop_preference
                                                else "—"
                                            ),
                                            "Crop\nPreference",
                                            ft.Icons.GRASS,
                                        ),
                                    ],
                                ),
                                # Action buttons
                                _action_button(
                                    scale,
                                    "Edit Profile",
                                    ft.Icons.EDIT,
                                    on_edit,
                                    width=left_col,
                                ),
                            ],
                        ),
                    ),
                    # RIGHT — detailed info
                    ft.Column(
                        expand=True,
                        spacing=10 * scale,
                        controls=[
                            ft.Text(
                                "Account Information",
                                size=16 * scale,
                                color="#FFFFFF",
                                font_family="Inter",
                                weight=ft.FontWeight.W_700,
                            ),
                            ft.Container(
                                bgcolor="#D9D9D9",
                                border_radius=28 * scale,
                                padding=18 * scale,
                                shadow=history.shadow(scale, blur=6),
                                content=ft.Column(
                                    spacing=10 * scale,
                                    controls=[
                                        _info_row(
                                            scale,
                                            ft.Icons.PHONE,
                                            "Contact Number",
                                            farmer.phone,
                                        ),
                                        _divider(scale),
                                        _info_row(
                                            scale,
                                            ft.Icons.CALENDAR_MONTH,
                                            "Member Since",
                                            farmer.member_since,
                                        ),
                                        _divider(scale),
                                        _info_row(
                                            scale,
                                            ft.Icons.GRASS,
                                            "Crop Preference",
                                            farmer.crop_preference or "Not provided",
                                        ),
                                        _divider(scale),
                                        _info_row(
                                            scale,
                                            ft.Icons.BALANCE,
                                            "Total Comparisons",
                                            (
                                                f"{farmer.total_comparisons} comparison"
                                                f"{'s' if farmer.total_comparisons != 1 else ''}"
                                                if farmer.total_comparisons is not None
                                                else "Not available"
                                            ),
                                        ),
                                    ],
                                ),
                            ),
                        ],
                    ),
                ],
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
                shadow=history.shadow(scale, blur=18, offset_y=8),
                padding=28 * scale,
                content=content,
            ),
        ],
    )


# ---------------------------------------------------------------------------
# Standalone main
# ---------------------------------------------------------------------------

def main(
    page: ft.Page,
    *,
    supabase=None,
    on_location_change: Callable[
        [str, str | None],
        tuple[str, float | None, float | None],
    ] | None = None,
    on_home=None,
    on_settings=None,
) -> None:
    screen_common.configure_page(page)
    farmer: FarmerProfile | None = None
    load_error: str | None = None
    home_callback = on_home
    settings_callback = on_settings

    def load_profile() -> None:
        nonlocal farmer, load_error
        try:
            farmer = load_farmer_profile(supabase)
        except Exception as error:
            logging.getLogger(__name__).warning(
                "Farmer profile load failed (%s)",
                type(error).__name__,
            )
            farmer = None
            load_error = (
                "We couldn't load your profile. Check your connection and "
                "try again."
            )
        else:
            load_error = None

    load_profile()

    def show_save_result(
        title: str,
        message: str,
        outcome: str,
    ) -> None:
        page.show_dialog(
            ft.AlertDialog(
                modal=True,
                title=ft.Text(
                    title,
                    color="#043108",
                    font_family="Inter",
                    weight=ft.FontWeight.W_800,
                ),
                content=ft.Text(
                    message,
                    color="#31562C",
                    font_family="Inter",
                ),
                bgcolor="#D9D9D9",
                actions=[
                    ft.TextButton(
                        "OK",
                        on_click=lambda _event: close_result_dialog(),
                        style=ft.ButtonStyle(
                            color=(
                                "#265304"
                                if outcome == "success"
                                else "#8A5A00"
                                if outcome == "warning"
                                else "#8A1F1A"
                            )
                        ),
                    ),
                ],
                actions_alignment=ft.MainAxisAlignment.END,
            )
        )

    def close_result_dialog() -> None:
        page.pop_dialog()

    def on_edit(_e: ft.ControlEvent) -> None:
        current_profile = farmer
        if current_profile is None:
            return

        screen_width = page.width or FRAME_WIDTH
        dialog_content_width = min(420, max(240, screen_width - 96))
        field_style = {
            "width": dialog_content_width,
            "height": 60,
            "filled": True,
            "fill_color": "#FFFFFF",
            "border": ft.InputBorder.OUTLINE,
            "border_color": "#5E6C5F",
            "focused_border_color": "#336A09",
            "border_width": 1,
            "focused_border_width": 2,
            "border_radius": 14,
            "content_padding": ft.Padding.symmetric(
                horizontal=12,
                vertical=10,
            ),
            "dense": True,
            "label_style": ft.TextStyle(
                size=12,
                color="#31562C",
                font_family="Inter",
                weight=ft.FontWeight.W_600,
            ),
            "text_style": ft.TextStyle(
                size=14,
                color="#043108",
                font_family="Inter",
                weight=ft.FontWeight.W_500,
            ),
            "hint_style": ft.TextStyle(
                size=13,
                color="#5E6C5F",
                font_family="Inter",
            ),
            "cursor_color": "#336A09",
        }
        full_name_field = ft.TextField(
            label="Full name",
            value=current_profile.full_name_value or "",
            hint_text="Enter full name",
            autofocus=True,
            **field_style,
        )
        phone_field = ft.TextField(
            label="Contact number (optional)",
            value=current_profile.phone_number_value or "",
            hint_text="Enter contact number",
            keyboard_type=ft.KeyboardType.PHONE,
            **field_style,
        )
        location_field = ft.TextField(
            label="Farm location",
            value=current_profile.saved_location or "",
            hint_text="City, barangay, or address",
            **field_style,
        )
        edit_dialog: ft.AlertDialog

        def close_edit_dialog(_event: ft.ControlEvent) -> None:
            page.pop_dialog()

        def save_profile(_event: ft.ControlEvent) -> None:
            name_value = (full_name_field.value or "").strip()
            ok, error = services.validation.person_name(name_value, "Full name")
            if not ok:
                screen_common.show_feedback(page, error)
                return

            phone_value = (phone_field.value or "").strip() or None
            location_value = (location_field.value or "").strip()
            if phone_value:
                ok, error = services.validation.philippine_mobile(phone_value, "Contact number")
                if not ok:
                    screen_common.show_feedback(page, error)
                    return
                phone_value = services.validation.normalize_philippine_mobile(phone_value)
            saved_fields: list[str] = []
            attention_fields: list[str] = []
            warnings: list[str] = []

            name_changed = name_value != (
                current_profile.full_name_value or ""
            ).strip()
            phone_changed = phone_value != (
                (current_profile.phone_number_value or "").strip() or None
            )
            location_changed = (
                location_value != (current_profile.saved_location or "")
            )

            if name_changed:
                try:
                    update_response = supabase.auth.update_user(
                        {"data": {"full_name": name_value}}
                    )
                    updated_user = getattr(update_response, "user", None)
                    updated_metadata = getattr(
                        updated_user,
                        "user_metadata",
                        None,
                    )
                    if (
                        getattr(updated_user, "id", None)
                        != current_profile.user_id
                        or not isinstance(updated_metadata, dict)
                        or updated_metadata.get("full_name") != name_value
                    ):
                        raise RuntimeError("The full name update was not confirmed.")
                    saved_fields.append("Full name")
                except Exception as error:
                    logging.getLogger(__name__).warning(
                        "Farmer Auth metadata update failed (%s)",
                        type(error).__name__,
                    )
                    attention_fields.append("Full name")

            if phone_changed:
                try:
                    update_response = (
                        supabase.table("farmer_profiles")
                        .update({"phone_number": phone_value})
                        .eq("user_id", current_profile.user_id)
                        .select("user_id,phone_number")
                        .maybe_single()
                        .execute()
                    )
                    updated_profile = getattr(update_response, "data", None)
                    if (
                        not isinstance(updated_profile, dict)
                        or updated_profile.get("user_id")
                        != current_profile.user_id
                        or updated_profile.get("phone_number") != phone_value
                    ):
                        raise RuntimeError(
                            "The contact number update was not confirmed."
                        )
                    saved_fields.append("Contact number")
                except Exception as error:
                    logging.getLogger(__name__).warning(
                        "Farmer contact-number update failed (%s)",
                        type(error).__name__,
                    )
                    attention_fields.append("Contact number")

            if location_changed:
                if not location_value:
                    attention_fields.append(
                        "Farm location (enter a non-empty location)"
                    )
                else:
                    ok, error = services.validation.address(location_value, "Farm location")
                    if not ok:
                        screen_common.show_feedback(page, error)
                        return
                    if on_location_change is None:
                        attention_fields.append(
                            "Farm location (location service unavailable)"
                        )
                    else:
                        try:
                            status, _latitude, _longitude = on_location_change(
                                location_value,
                                current_profile.saved_location,
                            )
                            if status == "location_changed":
                                attention_fields.append(
                                    "Farm location (your saved location changed; "
                                    "reload and retry)"
                                )
                            elif status in ("success", "needs_review", "failed"):
                                saved_fields.append("Farm location")
                                if status == "needs_review":
                                    warnings.append(
                                        "Farm location was saved, but its match "
                                        "needs review."
                                    )
                                elif status == "failed":
                                    warnings.append(
                                        "Farm location was saved, but it could "
                                        "not be geocoded."
                                    )
                            else:
                                raise RuntimeError(
                                    "The location response was not recognized."
                                )
                        except Exception as error:
                            logging.getLogger(__name__).warning(
                                "Farmer location update failed (%s)",
                                type(error).__name__,
                            )
                            attention_fields.append(
                                "Farm location (save could not be confirmed; "
                                "reload before retrying)"
                            )

            if not name_changed and not phone_changed and not location_changed:
                close_edit_dialog(_event)
                screen_common.show_feedback(page, "No profile changes to save.")
                return

            close_edit_dialog(_event)
            refresh_failed = False
            if saved_fields:
                load_profile()
                refresh_failed = farmer is None
                render()

            result_lines = []
            if saved_fields:
                result_lines.append(f"Saved: {', '.join(saved_fields)}.")
            if warnings:
                result_lines.extend(warnings)
            if attention_fields:
                result_lines.append(
                    "Needs attention: " + "; ".join(attention_fields) + "."
                )
            if refresh_failed:
                result_lines.append(
                    "The saved changes could not be reloaded. Try loading "
                    "the profile again."
                )
            if not saved_fields and attention_fields:
                result_lines.append(
                    "No changes were confirmed. Reload the profile before trying again."
                )

            fully_saved = (
                bool(saved_fields)
                and not attention_fields
                and not warnings
                and not refresh_failed
            )
            show_save_result(
                "Profile updated"
                if fully_saved
                else (
                    "Profile update needs attention"
                    if saved_fields
                    else "Profile update not confirmed"
                ),
                "\n".join(result_lines),
                "success"
                if fully_saved
                else "warning"
                if saved_fields
                else "failure",
            )

        edit_dialog = ft.AlertDialog(
            modal=True,
            title=ft.Text(
                "Edit Profile",
                size=20,
                color="#043108",
                font_family="Inter",
                weight=ft.FontWeight.W_800,
            ),
            content=ft.Container(
                width=dialog_content_width,
                content=ft.Column(
                    tight=True,
                    spacing=10,
                    controls=[
                        full_name_field,
                        phone_field,
                        location_field,
                    ],
                ),
            ),
            bgcolor="#D9D9D9",
            shape=ft.RoundedRectangleBorder(radius=28),
            alignment=ft.Alignment.CENTER,
            inset_padding=ft.Padding.symmetric(
                horizontal=16,
                vertical=24,
            ),
            title_padding=ft.Padding.only(
                left=24,
                top=20,
                right=24,
                bottom=4,
            ),
            content_padding=ft.Padding.symmetric(
                horizontal=20,
                vertical=8,
            ),
            actions=[
                ft.TextButton(
                    "Cancel",
                    on_click=close_edit_dialog,
                    style=ft.ButtonStyle(
                        color="#31562C",
                        text_style=ft.TextStyle(
                            size=14,
                            font_family="Inter",
                            weight=ft.FontWeight.W_600,
                        ),
                        padding=ft.Padding.symmetric(
                            horizontal=16,
                            vertical=10,
                        ),
                        shape=ft.RoundedRectangleBorder(radius=18),
                    ),
                ),
                ft.TextButton(
                    "Save",
                    on_click=save_profile,
                    style=ft.ButtonStyle(
                        color="#FFFFFF",
                        bgcolor="#265304",
                        text_style=ft.TextStyle(
                            size=14,
                            font_family="Inter",
                            weight=ft.FontWeight.W_700,
                        ),
                        padding=ft.Padding.symmetric(
                            horizontal=20,
                            vertical=10,
                        ),
                        shape=ft.RoundedRectangleBorder(radius=18),
                    ),
                ),
            ],
            actions_padding=ft.Padding.only(
                left=16,
                top=4,
                right=16,
                bottom=12,
            ),
            actions_alignment=ft.MainAxisAlignment.END,
            scrollable=False,
        )
        page.show_dialog(edit_dialog)

    def on_home(_e: ft.ControlEvent) -> None:
        if home_callback is not None:
            home_callback()
            return
        screen_common.show_feedback(
            page,
            "Home navigation is a frontend preview and isn't connected yet.",
        )

    def on_settings(_e: ft.ControlEvent) -> None:
        if settings_callback is not None:
            settings_callback()
            return
        screen_common.show_feedback(
            page,
            "Settings is a frontend preview and isn't connected yet.",
        )

    root = ft.Container(expand=True, padding=0)
    page.add(root)

    def retry(_e: ft.ControlEvent) -> None:
        load_profile()
        render()

    def profile_error_layout(width: float, height: float) -> ft.Control:
        content = ft.Container(
            width=min(width * 0.86, 520),
            padding=24,
            bgcolor="#D9D9D9",
            border_radius=28,
            content=ft.Column(
                alignment=ft.MainAxisAlignment.CENTER,
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                spacing=12,
                controls=[
                    ft.Icon(
                        ft.Icons.ERROR_OUTLINE,
                        size=42,
                        color="#8A1F1A",
                    ),
                    ft.Text(
                        "Profile unavailable",
                        size=20,
                        color="#043108",
                        font_family="Inter",
                        weight=ft.FontWeight.W_700,
                        text_align=ft.TextAlign.CENTER,
                    ),
                    ft.Text(
                        load_error or "Please try again.",
                        size=14,
                        color="#31562C",
                        font_family="Inter",
                        text_align=ft.TextAlign.CENTER,
                    ),
                    ft.TextButton(
                        "Try again",
                        on_click=retry,
                        style=ft.ButtonStyle(color="#265304"),
                    ),
                    ft.Row(
                        alignment=ft.MainAxisAlignment.CENTER,
                        controls=[
                            ft.TextButton(
                                "Home",
                                on_click=on_home,
                                style=ft.ButtonStyle(color="#31562C"),
                            ),
                            ft.TextButton(
                                "Settings",
                                on_click=on_settings,
                                style=ft.ButtonStyle(color="#31562C"),
                            ),
                        ],
                    ),
                ],
            ),
        )

        if width < MOBILE_BREAKPOINT:
            scale = min(width / FRAME_WIDTH, height / FRAME_HEIGHT, 1.15)
            screen = ft.Container(
                width=FRAME_WIDTH * scale,
                height=FRAME_HEIGHT * scale,
                padding=18 * scale,
                alignment=ft.Alignment.CENTER,
                content=content,
            )
            return screen_common.mobile_background(
                width,
                height,
                scale,
                screen,
            )

        return screen_common.desktop_background(
            width,
            height,
            ft.Container(
                expand=True,
                alignment=ft.Alignment.CENTER,
                content=content,
            ),
        )

    def render(_e: ft.ControlEvent | None = None) -> None:
        width = page.width or FRAME_WIDTH
        height = page.height or FRAME_HEIGHT
        current_farmer = farmer

        if current_farmer is None:
            layout = profile_error_layout(width, height)
        elif width < MOBILE_BREAKPOINT:
            scale = min(width / FRAME_WIDTH, height / FRAME_HEIGHT, 1.15)
            screen = mobile_screen(
                scale,
                current_farmer,
                on_edit,
                on_home=on_home,
                on_settings=on_settings,
            )
            layout = screen_common.mobile_background(width, height, scale, screen)
        else:
            screen = desktop_screen(
                width,
                height,
                current_farmer,
                on_edit,
                on_home=on_home,
                on_settings=on_settings,
            )
            layout = screen_common.desktop_background(width, height, screen)

        root.content = layout
        page.update()

    page.on_resize = render
    render()


if __name__ == "__main__":
    ft.run(main, assets_dir=str(Path(__file__).resolve().parent / "assets"))

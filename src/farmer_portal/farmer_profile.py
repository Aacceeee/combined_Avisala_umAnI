from __future__ import annotations

"""
farmer_profile.py
-----------------
Farmer Profile screen — accessed via the Profile tab in the bottom nav.
Shows: avatar + name, farm location, contact number, member since date,
       total comparisons stat, crop type preference, and Edit Profile button.
"""

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import flet as ft
import ai_assistant as assistant
import comparison_history as history
import buyer_screen_common as screen_common
import comparison_records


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
    crop_preference: str
    total_comparisons: int


SAMPLE_FARMER = FarmerProfile(
    name="Mark Santos",
    location="Pili, Camarines Sur",
    phone="09123 456 789",
    member_since="October 2026",
    crop_preference="Palay (Rice)",
    total_comparisons=len(comparison_records.SAMPLE_COMPARISONS),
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
                                            str(farmer.total_comparisons),
                                            "Comparisons\nMade",
                                            ft.Icons.BALANCE,
                                            compact=True,
                                        ),
                                        _stat_chip(
                                            scale,
                                            farmer.crop_preference.split()[0],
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
                                                farmer.crop_preference,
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
                                            str(farmer.total_comparisons),
                                            "Comparisons\nMade",
                                            ft.Icons.BALANCE,
                                        ),
                                        _stat_chip(
                                            scale,
                                            farmer.crop_preference.split()[0],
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
                                            farmer.crop_preference,
                                        ),
                                        _divider(scale),
                                        _info_row(
                                            scale,
                                            ft.Icons.BALANCE,
                                            "Total Comparisons",
                                            f"{farmer.total_comparisons} comparison{'s' if farmer.total_comparisons != 1 else ''}",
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

def main(page: ft.Page, *, on_home=None, on_settings=None) -> None:
    screen_common.configure_page(page)
    farmer = SAMPLE_FARMER
    home_callback = on_home
    settings_callback = on_settings

    def on_edit(_e: ft.ControlEvent) -> None:
        screen_common.show_feedback(
            page,
            "Edit Profile is a frontend preview and isn't connected yet.",
        )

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

    def render(_e: ft.ControlEvent | None = None) -> None:
        width = page.width or FRAME_WIDTH
        height = page.height or FRAME_HEIGHT

        if width < MOBILE_BREAKPOINT:
            scale = min(width / FRAME_WIDTH, height / FRAME_HEIGHT, 1.15)
            screen = mobile_screen(
                scale,
                farmer,
                on_edit,
                on_home=on_home,
                on_settings=on_settings,
            )
            layout = screen_common.mobile_background(width, height, scale, screen)
        else:
            screen = desktop_screen(
                width,
                height,
                farmer,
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

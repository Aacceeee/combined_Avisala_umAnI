from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import flet as ft
from app_metadata import __version__ as APP_VERSION
from security.authentication import AuthenticationError, reauthenticate_current_user
import services.error_handling as error_handling
import services.validation
from . import ai_assistant as assistant
from . import buyer_screen_common as screen_common


MOBILE_BREAKPOINT = 720


def _section_label(scale: float, title: str) -> ft.Container:
    return ft.Container(
        alignment=ft.Alignment.CENTER_LEFT,
        padding=ft.Padding.only(left=2 * scale, top=3 * scale),
        content=ft.Text(
            title,
            size=16 * scale,
            color="#FFFFFF",
            font_family="Inter",
            weight=ft.FontWeight.W_500,
            no_wrap=True,
        ),
    )


def _settings_row(
    scale: float,
    title: str,
    icon: ft.Icons,
    on_click: Callable[[ft.ControlEvent], None],
    *,
    subtitle: str | None = None,
    trailing: str | None = None,
    height: float = 58,
) -> ft.Container:
    return ft.Container(
        height=height * scale,
        padding=ft.Padding.symmetric(horizontal=12 * scale, vertical=5 * scale),
        on_click=on_click,
        content=ft.Row(
            spacing=10 * scale,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            controls=[
                ft.Icon(
                    icon,
                    size=25 * scale,
                    color="#347500",
                ),
                ft.Column(
                    expand=True,
                    spacing=2 * scale,
                    alignment=ft.MainAxisAlignment.CENTER,
                    controls=[
                        ft.Text(
                            title,
                            size=15 * scale,
                            color="#043108",
                            font_family="Inter",
                            weight=ft.FontWeight.W_600,
                            no_wrap=True,
                            overflow=ft.TextOverflow.ELLIPSIS,
                        ),
                        *(
                            [
                                ft.Text(
                                    subtitle,
                                    size=11 * scale,
                                    color="#31562C",
                                    font_family="Inter",
                                    no_wrap=True,
                                    overflow=ft.TextOverflow.ELLIPSIS,
                                )
                            ]
                            if subtitle
                            else []
                        ),
                    ],
                ),
                *(
                    [
                        ft.Text(
                            trailing,
                            size=13 * scale,
                            color="#043108",
                            font_family="Inter",
                            no_wrap=True,
                        )
                    ]
                    if trailing
                    else []
                ),
                ft.Icon(
                    ft.Icons.CHEVRON_RIGHT,
                    size=22 * scale,
                    color="#043108",
                ),
            ],
        ),
    )


def _settings_group(
    scale: float,
    rows: list[ft.Control],
) -> ft.Container:
    controls: list[ft.Control] = []
    for index, row in enumerate(rows):
        if index:
            controls.append(
                ft.Container(
                    height=1 * scale,
                    margin=ft.Margin.symmetric(horizontal=8 * scale),
                    bgcolor="#AAA9A5",
                )
            )
        controls.append(row)
    return ft.Container(
        bgcolor="#D9D9D9",
        border_radius=28 * scale,
        shadow=assistant.shadow(scale, blur=6, offset_y=4),
        content=ft.Column(spacing=0, controls=controls),
    )


def _logout_button(
    scale: float,
    on_action: Callable[[str], Callable[[ft.ControlEvent], None]],
    *,
    width: float,
    label: str = "Log-Out",
) -> ft.Container:
    return ft.Container(
        width=width,
        height=42 * scale,
        bgcolor="#D9D9D9",
        border_radius=24 * scale,
        alignment=ft.Alignment.CENTER,
        shadow=assistant.shadow(scale),
        on_click=on_action("Log Out"),
        content=ft.Row(
            alignment=ft.MainAxisAlignment.CENTER,
            spacing=8 * scale,
            controls=[
                ft.Icon(
                    ft.Icons.LOGOUT,
                    size=21 * scale,
                    color="#CC1010",
                ),
                ft.Text(
                    label,
                    size=16 * scale,
                    color="#CC1010",
                    font_family="Inter",
                    weight=ft.FontWeight.W_500,
                ),
            ],
        ),
    )


def _settings_content(
    scale: float,
    on_action: Callable[[str], Callable[[ft.ControlEvent], None]],
    *,
    desktop: bool,
    language: str = "English",
    available_width: float | None = None,
) -> ft.Column:
    filipino = language == "Filipino"
    labels = {
        "Settings": "Mga Setting" if filipino else "Settings",
        "Manage your app preferences and account settings.": (
            "Pamahalaan ang mga kagustuhan at setting ng iyong account."
            if filipino
            else "Manage your app preferences and account settings."
        ),
        "App Preferences": "Mga Kagustuhan sa App" if filipino else "App Preferences",
        "Language": "Wika" if filipino else "Language",
        "Choose your preferred language": (
            "Piliin ang iyong gustong wika."
            if filipino
            else "Choose your preferred language"
        ),
        "Notifications": "Mga Abiso" if filipino else "Notifications",
        "Manage app notifications": (
            "Pamahalaan ang mga abiso sa app."
            if filipino
            else "Manage app notifications"
        ),
        "Account": "Account",
        "Change Password": "Palitan ang Password" if filipino else "Change Password",
        "Update your account password": (
            "I-update ang password ng iyong account."
            if filipino
            else "Update your account password"
        ),
        "Support & Information": (
            "Tulong at Impormasyon" if filipino else "Support & Information"
        ),
        "Help & Support": "Tulong at Suporta" if filipino else "Help & Support",
        "About umAnI": "Tungkol sa umAnI" if filipino else "About umAnI",
        "Log-Out": "Mag-Log out" if filipino else "Log-Out",
    }
    content_width = (
        available_width if available_width is not None else 850 * scale
    ) if desktop else 333 * scale
    title_size = (26 if desktop else 22) * scale
    subtitle_size = (15 if desktop else 12) * scale
    icon_size = (33 if desktop else 28) * scale
    row_height = (70 if desktop else 62) * scale
    support_height = (62 if desktop else 56) * scale
    return ft.Column(
        width=content_width,
        expand=True,
        spacing=(10 if desktop else 7) * scale,
        scroll=ft.ScrollMode.AUTO,
        controls=[
            ft.Row(
                spacing=12 * scale,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                controls=[
                    ft.Icon(
                        ft.Icons.SETTINGS,
                        size=icon_size,
                        color="#FFFFFF",
                    ),
                    ft.Column(
                        expand=True,
                        spacing=1 * scale,
                        controls=[
                            ft.Text(
                                labels["Settings"],
                                size=title_size,
                                color="#FFFFFF",
                                font_family="Inter",
                                weight=ft.FontWeight.W_800,
                                no_wrap=True,
                            ),
                            ft.Text(
                                labels[
                                    "Manage your app preferences and account settings."
                                ],
                                size=subtitle_size,
                                color="#FFFFFF",
                                font_family="Inter",
                                max_lines=2,
                            ),
                        ],
                    ),
                ],
            ),
            _section_label(scale, labels["App Preferences"]),
            _settings_group(
                scale,
                [
                    _settings_row(
                        scale,
                        labels["Language"],
                        ft.Icons.LANGUAGE,
                        on_action("Language"),
                        subtitle=labels["Choose your preferred language"],
                        trailing=language,
                        height=row_height / scale,
                    ),
                    _settings_row(
                        scale,
                        labels["Notifications"],
                        ft.Icons.NOTIFICATIONS,
                        on_action("Notifications"),
                        subtitle=labels["Manage app notifications"],
                        height=row_height / scale,
                    ),
                ],
            ),
            _section_label(scale, labels["Account"]),
            _settings_group(
                scale,
                [
                    _settings_row(
                        scale,
                        labels["Change Password"],
                        ft.Icons.PASSWORD,
                        on_action("Change Password"),
                        subtitle=labels["Update your account password"],
                        height=row_height / scale,
                    )
                ],
            ),
            _section_label(scale, labels["Support & Information"]),
            _settings_group(
                scale,
                [
                    _settings_row(
                        scale,
                        labels["Help & Support"],
                        ft.Icons.HELP,
                        on_action("Help & Support"),
                        height=support_height / scale,
                    ),
                    _settings_row(
                        scale,
                        labels["About umAnI"],
                        ft.Icons.INFO,
                        on_action("About umAnI"),
                        height=support_height / scale,
                    ),
                ],
            ),
            ft.Container(
                alignment=ft.Alignment.CENTER,
                padding=ft.Padding.only(top=4 * scale),
                content=_logout_button(
                    scale,
                    on_action,
                    width=(320 if desktop else 196) * scale,
                    label=labels["Log-Out"],
                ),
            ),
            ft.Container(
                width=content_width,
                alignment=ft.Alignment.CENTER,
                content=ft.Text(
                    f"umAnI Version {APP_VERSION}",
                    size=11 * scale,
                    color="#FFFFFF",
                    font_family="Inter",
                    text_align=ft.TextAlign.CENTER,
                ),
            ),
        ],
    )


def mobile_screen(
    scale: float,
    on_action: Callable[[str], Callable[[ft.ControlEvent], None]],
    on_home: Callable[[ft.ControlEvent], None],
    *,
    language: str = "English",
) -> ft.Stack:
    return ft.Stack(
        width=screen_common.FRAME_WIDTH * scale,
        height=screen_common.FRAME_HEIGHT * scale,
        clip_behavior=ft.ClipBehavior.HARD_EDGE,
        controls=[
            *assistant.mobile_brand(scale),
            ft.Container(
                left=15 * scale,
                top=166 * scale,
                width=363 * scale,
                height=590 * scale,
                bgcolor="#4D0A0C07",
                border=ft.Border.all(
                    scale,
                    ft.Colors.with_opacity(0.14, "#FFFFFF"),
                ),
                border_radius=40 * scale,
                blur=ft.Blur(16 * scale, 16 * scale),
                clip_behavior=ft.ClipBehavior.HARD_EDGE,
                shadow=assistant.shadow(scale, blur=18, offset_y=8),
                padding=12 * scale,
                content=_settings_content(
                    scale,
                    on_action,
                    desktop=False,
                    language=language,
                ),
            ),
            ft.Container(
                left=31.5 * scale,
                top=774 * scale,
                content=assistant.bottom_navigation(
                    scale,
                    active="Settings",
                    on_home=on_home,
                ),
            ),
        ],
    )


def desktop_screen(
    width: float,
    height: float,
    on_action: Callable[[str], Callable[[ft.ControlEvent], None]],
    on_home: Callable[[ft.ControlEvent], None],
    *,
    language: str = "English",
) -> ft.Stack:
    scale = assistant.clamp(min(width / 1366, height / 900), 0.72, 1.12)
    side_margin = assistant.clamp(width * 0.05, 28, 84)
    content_width = width - 2 * side_margin
    header = assistant.desktop_header(
        scale,
        on_home,
        active="Settings",
        on_home=on_home,
        width=width,
    )
    header_height = (138 if width < 1000 else 78) * scale
    panel_width = min(content_width, 1040 * scale)
    panel_top_min = 20 * scale + header_height + 20 * scale
    panel_height = min(
        710 * scale,
        max(240 * scale, height - panel_top_min - 16 * scale),
    )
    panel_top = max(
        (height - panel_height) / 2,
        panel_top_min,
    )
    panel_height = min(panel_height, max(240 * scale, height - panel_top - 16 * scale))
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
                border_radius=36 * scale,
                blur=ft.Blur(18 * scale, 18 * scale),
                clip_behavior=ft.ClipBehavior.HARD_EDGE,
                shadow=assistant.shadow(scale, blur=18, offset_y=8),
                padding=24 * scale,
                content=_settings_content(
                    scale,
                    on_action,
                    desktop=True,
                    language=language,
                    available_width=panel_width - 48 * scale,
                ),
            ),
        ],
    )


def _detail_card(scale: float, controls: list[ft.Control]) -> ft.Container:
    return ft.Container(
        padding=16 * scale,
        bgcolor="#E5E5E5",
        border_radius=22 * scale,
        shadow=assistant.shadow(scale, blur=4, offset_y=3),
        content=ft.Column(
            spacing=10 * scale,
            horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
            controls=controls,
        ),
    )


def _detail_back_button(
    scale: float,
    on_back: Callable[[ft.ControlEvent], None],
) -> ft.Container:
    return ft.Container(
        padding=ft.Padding.symmetric(horizontal=8 * scale, vertical=4 * scale),
        on_click=on_back,
        content=ft.Row(
            tight=True,
            spacing=5 * scale,
            controls=[
                ft.Icon(ft.Icons.ARROW_BACK, size=17 * scale, color="#FFFFFF"),
                ft.Text(
                    "Back to Settings",
                    size=12 * scale,
                    color="#FFFFFF",
                    font_family="Inter",
                    weight=ft.FontWeight.W_600,
                ),
            ],
        ),
    )


def _detail_screen(
    width: float,
    height: float,
    *,
    title: str,
    subtitle: str,
    content: list[ft.Control],
    panel_height: float,
    on_back: Callable[[ft.ControlEvent], None],
    on_home: Callable[[ft.ControlEvent], None],
) -> ft.Control:
    compact = width < MOBILE_BREAKPOINT
    scale = (
        min(
            width / screen_common.FRAME_WIDTH,
            height / screen_common.FRAME_HEIGHT,
            1.15,
        )
        if compact
        else assistant.clamp(
            min(width / 1366, height / 900),
            0.72,
            1.12,
        )
    )
    body = ft.Column(
        expand=True,
        spacing=12 * scale,
        scroll=ft.ScrollMode.AUTO,
        horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
        controls=[
            _detail_back_button(scale, on_back),
            ft.Row(
                spacing=10 * scale,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                controls=[
                    ft.Icon(ft.Icons.SETTINGS, size=27 * scale, color="#FFFFFF"),
                    ft.Column(
                        spacing=1 * scale,
                        controls=[
                            ft.Text(
                                title,
                                size=21 * scale,
                                color="#FFFFFF",
                                font_family="Inter",
                                weight=ft.FontWeight.W_800,
                            ),
                            ft.Text(
                                subtitle,
                                size=11 * scale,
                                color="#FFFFFF",
                                font_family="Inter",
                                max_lines=2,
                            ),
                        ],
                    ),
                ],
            ),
            *content,
        ],
    )
    if compact:
        screen = ft.Stack(
            width=screen_common.FRAME_WIDTH * scale,
            height=screen_common.FRAME_HEIGHT * scale,
            clip_behavior=ft.ClipBehavior.HARD_EDGE,
            controls=[
                *assistant.mobile_brand(scale),
                ft.Container(
                    left=15 * scale,
                    top=190 * scale,
                    width=363 * scale,
                    height=panel_height * scale,
                    bgcolor="#4D0A0C07",
                    border=ft.Border.all(scale, "#1CFFFFFF"),
                    border_radius=36 * scale,
                    blur=ft.Blur(12.5 * scale, 12.5 * scale),
                    clip_behavior=ft.ClipBehavior.HARD_EDGE,
                    shadow=assistant.shadow(scale),
                    padding=12 * scale,
                    content=body,
                ),
                ft.Container(
                    left=31.5 * scale,
                    top=763 * scale,
                    content=assistant.bottom_navigation(
                        scale,
                        active="Settings",
                        on_home=on_home,
                    ),
                ),
            ],
        )
        return screen_common.mobile_background(width, height, scale, screen)

    side_margin = assistant.clamp(width * 0.05, 28, 84)
    content_width = width - 2 * side_margin
    header = assistant.desktop_header(
        scale,
        on_home,
        active="Settings",
        on_home=on_home,
        width=width,
    )
    header_height = (138 if width < 1000 else 78) * scale
    panel_top = 20 * scale + header_height + 20 * scale
    panel_width = min(content_width - 40 * scale, 760 * scale)
    actual_panel_height = min(
        panel_height * scale,
        max(0, height - panel_top - 16 * scale),
    )
    return screen_common.desktop_background(
        width,
        height,
        ft.Stack(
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
                    height=actual_panel_height,
                    bgcolor="#4D0A0C07",
                    border=ft.Border.all(scale, "#1CFFFFFF"),
                    border_radius=40 * scale,
                    blur=ft.Blur(13 * scale, 13 * scale),
                    clip_behavior=ft.ClipBehavior.HARD_EDGE,
                    shadow=assistant.shadow(scale, blur=10, offset_y=7),
                    padding=22 * scale,
                    content=body,
                ),
            ],
        ),
    )


def language_screen(
    width: float,
    height: float,
    *,
    language: str,
    on_select: Callable[[str], Callable[[ft.ControlEvent], None]],
    on_back: Callable[[ft.ControlEvent], None],
    on_home: Callable[[ft.ControlEvent], None],
) -> ft.Control:
    compact = width < MOBILE_BREAKPOINT
    scale = (
        min(
            width / screen_common.FRAME_WIDTH,
            height / screen_common.FRAME_HEIGHT,
            1.15,
        )
        if compact
        else assistant.clamp(min(width / 1366, height / 900), 0.72, 1.12)
    )
    choices: list[ft.Control] = []
    for option in ("English", "Filipino"):
        choices.append(
            ft.Container(
                padding=ft.Padding.symmetric(
                    horizontal=12 * scale,
                    vertical=10 * scale,
                ),
                border_radius=14 * scale,
                on_click=on_select(option),
                content=ft.Row(
                    controls=[
                        ft.Text(
                            option,
                            expand=True,
                            size=14 * scale,
                            color="#092F10",
                            font_family="Inter",
                            weight=ft.FontWeight.W_600,
                        ),
                        ft.Icon(
                            ft.Icons.CHECK_CIRCLE
                            if language == option
                            else ft.Icons.RADIO_BUTTON_UNCHECKED,
                            size=20 * scale,
                            color="#347500",
                        ),
                    ],
                ),
            )
        )
    return _detail_screen(
        width,
        height,
        title="Language",
        subtitle="Choose your preferred language.",
        content=[
            _detail_card(
                scale,
                [
                    ft.Text(
                        "Your selection is used in Settings.",
                        size=12 * scale,
                        color="#454545",
                        font_family="Inter",
                    ),
                    *choices,
                ],
            )
        ],
        panel_height=350,
        on_back=on_back,
        on_home=on_home,
    )


def notifications_screen(
    width: float,
    height: float,
    *,
    updates_enabled: bool,
    on_updates_change: Callable[[ft.ControlEvent], None],
    on_back: Callable[[ft.ControlEvent], None],
    on_home: Callable[[ft.ControlEvent], None],
) -> ft.Control:
    compact = width < MOBILE_BREAKPOINT
    scale = (
        min(
            width / screen_common.FRAME_WIDTH,
            height / screen_common.FRAME_HEIGHT,
            1.15,
        )
        if compact
        else assistant.clamp(min(width / 1366, height / 900), 0.72, 1.12)
    )
    return _detail_screen(
        width,
        height,
        title="Notifications",
        subtitle="Choose which app updates you want to receive.",
        content=[
            _detail_card(
                scale,
                [
                    ft.Row(
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                        controls=[
                            ft.Column(
                                expand=True,
                                spacing=3 * scale,
                                controls=[
                                    ft.Text(
                                        "Updates",
                                        size=13 * scale,
                                        color="#092F10",
                                        font_family="Inter",
                                        weight=ft.FontWeight.W_600,
                                    ),
                                    ft.Text(
                                        "Comparison activity and account updates.",
                                        size=11 * scale,
                                        color="#454545",
                                        font_family="Inter",
                                    ),
                                ],
                            ),
                            ft.Switch(
                                value=updates_enabled,
                                on_change=on_updates_change,
                                active_color="#347500",
                            ),
                        ],
                    )
                ],
            ),
            ft.Text(
                "Notification delivery is not configured in this portal yet.",
                size=11 * scale,
                color="#FFFFFF",
                font_family="Inter",
            ),
        ],
        panel_height=360,
        on_back=on_back,
        on_home=on_home,
    )


def help_support_screen(
    width: float,
    height: float,
    *,
    on_back: Callable[[ft.ControlEvent], None],
    on_home: Callable[[ft.ControlEvent], None],
) -> ft.Control:
    compact = width < MOBILE_BREAKPOINT
    scale = (
        min(
            width / screen_common.FRAME_WIDTH,
            height / screen_common.FRAME_HEIGHT,
            1.15,
        )
        if compact
        else assistant.clamp(min(width / 1366, height / 900), 0.72, 1.12)
    )
    support_topics = [
        (
            "Start a comparison",
            "Enter harvest quantity and location, then answer preference questions to run a comparison.",
        ),
        (
            "Understand your results",
            "Rankings reflect your stated preferences. Visit History to review saved comparison results.",
        ),
        (
            "Account and password",
            "Change your sign-in password in Settings. Keep it private; contact an administrator if locked out.",
        ),
        (
            "Location or comparison problems",
            "Allow location access or enter a location manually. Check your connection and retry; contact support if needed.",
        ),
    ]
    cards = [
        _detail_card(
            scale,
            [
                ft.Text(
                    title,
                    size=13 * scale,
                    color="#103B13",
                    font_family="Inter",
                    weight=ft.FontWeight.W_700,
                ),
                ft.Text(
                    description,
                    size=11 * scale,
                    color="#454545",
                    font_family="Inter",
                ),
            ],
        )
        for title, description in support_topics
    ]
    return _detail_screen(
        width,
        height,
        title="Help & Support",
        subtitle="Guidance for using the Farmer Portal.",
        content=cards,
        panel_height=560,
        on_back=on_back,
        on_home=on_home,
    )


def change_password_screen(
    width: float,
    height: float,
    *,
    current_password: str,
    new_password: str,
    confirm_password: str,
    on_current_change: Callable[[ft.ControlEvent], None],
    on_new_change: Callable[[ft.ControlEvent], None],
    on_confirm_change: Callable[[ft.ControlEvent], None],
    on_submit: Callable[[ft.ControlEvent], None],
    on_back: Callable[[ft.ControlEvent], None],
    on_home: Callable[[ft.ControlEvent], None],
) -> ft.Control:
    compact = width < MOBILE_BREAKPOINT
    scale = (
        min(
            width / screen_common.FRAME_WIDTH,
            height / screen_common.FRAME_HEIGHT,
            1.15,
        )
        if compact
        else assistant.clamp(min(width / 1366, height / 900), 0.72, 1.12)
    )
    field_width = (300 if compact else 420) * scale

    def password_field(
        label: str,
        value: str,
        hint: str,
        on_change: Callable[[ft.ControlEvent], None],
    ) -> ft.Column:
        return ft.Column(
            width=field_width,
            spacing=4 * scale,
            controls=[
                ft.Text(
                    label,
                    size=12 * scale,
                    color="#173D12",
                    font_family="Inter",
                    weight=ft.FontWeight.W_600,
                ),
                ft.Container(
                    height=42 * scale,
                    bgcolor="#F7F7EF",
                    border=ft.Border.all(scale, "#347500"),
                    border_radius=24 * scale,
                    padding=ft.Padding.symmetric(horizontal=11 * scale),
                    content=ft.TextField(
                        value=value,
                        hint_text=hint,
                        expand=True,
                        password=True,
                        can_reveal_password=True,
                        text_size=13 * scale,
                        color="#173D12",
                        hint_style=ft.TextStyle(color="#888888"),
                        border=ft.InputBorder.NONE,
                        content_padding=0,
                        dense=True,
                        text_vertical_align=ft.VerticalAlignment.CENTER,
                        on_change=on_change,
                    ),
                ),
            ],
        )

    return _detail_screen(
        width,
        height,
        title="Change Password",
        subtitle="Update your Farmer Portal sign-in password.",
        content=[
            _detail_card(
                scale,
                [
                    password_field(
                        "Current Password",
                        current_password,
                        "Enter current password",
                        on_current_change,
                    ),
                    password_field(
                        "New Password",
                        new_password,
                        "Create a new password",
                        on_new_change,
                    ),
                    password_field(
                        "Confirm New Password",
                        confirm_password,
                        "Re-enter new password",
                        on_confirm_change,
                    ),
                    ft.Container(
                        height=42 * scale,
                        bgcolor="#245B15",
                        border_radius=24 * scale,
                        alignment=ft.Alignment.CENTER,
                        shadow=assistant.shadow(scale),
                        on_click=on_submit,
                        content=ft.Text(
                            "Update Password",
                            size=14 * scale,
                            color="#FFFFFF",
                            font_family="Inter",
                            weight=ft.FontWeight.W_700,
                        ),
                    ),
                ],
            ),
            ft.Text(
                "Password updates require a connected authentication service.",
                size=11 * scale,
                color="#FFFFFF",
                font_family="Inter",
            ),
        ],
        panel_height=460,
        on_back=on_back,
        on_home=on_home,
    )


def main(
    page: ft.Page,
    *,
    on_home=None,
    on_logout=None,
    on_about=None,
    supabase=None,
) -> None:
    screen_common.configure_page(page)
    home_callback = on_home
    logout_callback = on_logout
    about_callback = on_about
    settings_state = {
        "screen": "settings",
        "language": "English",
        "updates_enabled": True,
        "passwords": {"current": "", "new": "", "confirm": ""},
        "password_processing": False,  # nosec B105
    }

    def on_home(_event: ft.ControlEvent) -> None:
        if home_callback is not None:
            home_callback()
            return
        screen_common.show_feedback(page, "Home is not connected in this preview.")

    def on_detail_back(_event: ft.ControlEvent) -> None:
        settings_state["screen"] = "settings"
        render()

    def on_language_select(language: str) -> Callable[[ft.ControlEvent], None]:
        def select(_event: ft.ControlEvent) -> None:
            settings_state["language"] = language
            render()

        return select

    def on_updates_change(event: ft.ControlEvent) -> None:
        settings_state["updates_enabled"] = bool(event.control.value)
        render()

    def on_password_field_change(
        field: str,
        event: ft.ControlEvent,
    ) -> None:
        settings_state["passwords"][field] = event.control.value or ""

    def on_submit_password_change(_event: ft.ControlEvent) -> None:
        passwords = settings_state["passwords"]
        current_password = passwords["current"]
        new_password = passwords["new"]
        confirm_password = passwords["confirm"]

        current_ok, current_error = services.validation.required(
            current_password, "Current password"
        )
        if not current_ok:
            screen_common.show_feedback(page, current_error or "Enter current password.")
            return

        new_ok, new_error = services.validation.password(new_password, "New password")
        if not new_ok:
            screen_common.show_feedback(page, new_error or "Enter a valid new password.")
            return

        confirm_ok, confirm_error = services.validation.confirm_password(
            new_password,
            confirm_password,
            "Confirm new password",
        )
        if not confirm_ok:
            screen_common.show_feedback(
                page,
                confirm_error or "Confirm your new password.",
            )
            return
        if new_password == current_password:
            screen_common.show_feedback(
                page,
                "Your new password must be different from your current password.",
            )
            return
        if settings_state["password_processing"]:
            return
        if supabase is None:
            screen_common.show_feedback(
                page,
                "Password changes require signing in through the full Farmer app.",
            )
            return

        settings_state["password_processing"] = True
        try:
            account = reauthenticate_current_user(supabase, current_password)
            if account.role != "farmer":
                raise AuthenticationError(
                    "This account is not authorized to change a Farmer password."
                )

            response = supabase.auth.update_user({"password": new_password})
            updated_user = getattr(response, "user", None)
            if getattr(updated_user, "id", None) != account.user_id:
                raise RuntimeError(
                    "Supabase did not confirm the updated farmer account."
                )
        except AuthenticationError as error:
            screen_common.show_feedback(page, error.user_message)
            return
        except Exception as error:
            error_handling.handle_unexpected_error(
                error,
                "farmer password update",
                page=page,
            )
            return
        finally:
            settings_state["password_processing"] = False

        settings_state["passwords"] = {"current": "", "new": "", "confirm": ""}
        settings_state["screen"] = "settings"
        render()
        screen_common.show_feedback(page, "Your password was updated.")

    def on_action(label: str) -> Callable[[ft.ControlEvent], None]:
        def show_preview(_event: ft.ControlEvent) -> None:
            if label == "Log Out":
                if logout_callback is not None:
                    logout_callback()
                else:
                    screen_common.show_feedback(
                        page,
                        "To sign out, open the full Farmer app with "
                        "`flet run src/main.py`.",
                    )
                return
            if label == "About umAnI" and about_callback is not None:
                about_callback(_event)
                return
            if label == "Language":
                settings_state["screen"] = "language"
                render()
                return
            if label == "Notifications":
                settings_state["screen"] = "notifications"
                render()
                return
            if label == "Change Password":
                settings_state["screen"] = "change_password"
                render()
                return
            if label == "Help & Support":
                settings_state["screen"] = "help_support"
                render()
                return
            screen_common.show_feedback(page, f"{label} is a frontend preview and isn't connected yet.")

        return show_preview

    root = ft.Container(expand=True, padding=0)
    page.add(root)

    def render(_event: ft.ControlEvent | None = None) -> None:
        width = page.width or screen_common.FRAME_WIDTH
        height = page.height or screen_common.FRAME_HEIGHT
        if settings_state["screen"] == "language":
            layout = language_screen(
                width,
                height,
                language=settings_state["language"],
                on_select=on_language_select,
                on_back=on_detail_back,
                on_home=on_home,
            )
        elif settings_state["screen"] == "notifications":
            layout = notifications_screen(
                width,
                height,
                updates_enabled=settings_state["updates_enabled"],
                on_updates_change=on_updates_change,
                on_back=on_detail_back,
                on_home=on_home,
            )
        elif settings_state["screen"] == "help_support":
            layout = help_support_screen(
                width,
                height,
                on_back=on_detail_back,
                on_home=on_home,
            )
        elif settings_state["screen"] == "change_password":
            layout = change_password_screen(
                width,
                height,
                current_password=settings_state["passwords"]["current"],
                new_password=settings_state["passwords"]["new"],
                confirm_password=settings_state["passwords"]["confirm"],
                on_current_change=lambda event: on_password_field_change(
                    "current", event
                ),
                on_new_change=lambda event: on_password_field_change("new", event),
                on_confirm_change=lambda event: on_password_field_change(
                    "confirm", event
                ),
                on_submit=on_submit_password_change,
                on_back=on_detail_back,
                on_home=on_home,
            )
        elif width < MOBILE_BREAKPOINT:
            scale = min(
                width / screen_common.FRAME_WIDTH,
                height / screen_common.FRAME_HEIGHT,
                1.15,
            )
            screen = mobile_screen(
                scale,
                on_action,
                on_home,
                language=settings_state["language"],
            )
            layout = screen_common.mobile_background(
                width, height, scale, screen
            )
        else:
            screen = desktop_screen(
                width,
                height,
                on_action,
                on_home,
                language=settings_state["language"],
            )
            layout = screen_common.desktop_background(width, height, screen)
        root.content = layout
        page.update()

    page.on_resize = render
    render()


if __name__ == "__main__":
    ft.run(main, assets_dir=str(Path(__file__).resolve().parent / "assets"))

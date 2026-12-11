from __future__ import annotations

from collections.abc import Callable

import flet as ft
from app_metadata import __version__ as APP_VERSION
from buyer_portal import common


TEAM_NAME = "Team umAnI"
TEAM_MEMBERS = (
    ("Member 1", "BS Information Technology", "Section A", "member1@example.com"),
    ("Member 2", "BS Information Technology", "Section A", "member2@example.com"),
    ("Member 3", "BS Information Technology", "Section A", "member3@example.com"),
)


def _row(
    scale: float,
    icon: ft.Icons,
    title: str,
    subtitle: str,
    on_click: Callable[[ft.ControlEvent], None],
    *,
    trailing: str | None = None,
) -> ft.Container:
    return ft.Container(
        padding=ft.Padding.symmetric(horizontal=12 * scale, vertical=10 * scale),
        on_click=on_click,
        content=ft.Row(
            spacing=10 * scale,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            controls=[
                ft.Icon(icon, size=23 * scale, color="#347500"),
                ft.Column(
                    expand=True,
                    spacing=2 * scale,
                    controls=[
                        ft.Text(
                            title,
                            size=14 * scale,
                            color="#043108",
                            font_family="Inter",
                            weight=ft.FontWeight.W_600,
                            no_wrap=True,
                        ),
                        ft.Text(
                            subtitle,
                            size=10 * scale,
                            color="#31562C",
                            font_family="Inter",
                            max_lines=1,
                            overflow=ft.TextOverflow.ELLIPSIS,
                        ),
                    ],
                ),
                *(
                    [
                        ft.Text(
                            trailing,
                            size=12 * scale,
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
                    size=21 * scale,
                    color="#043108",
                ),
            ],
        ),
    )


def _group(scale: float, rows: list[ft.Control]) -> ft.Container:
    children: list[ft.Control] = []
    for index, row in enumerate(rows):
        if index:
            children.append(
                ft.Divider(height=1 * scale, thickness=1 * scale, color="#AAA9A5")
            )
        children.append(row)
    return ft.Container(
        bgcolor="#D9D9D9",
        border_radius=24 * scale,
        shadow=common.shadow(scale, blur=5),
        content=ft.Column(spacing=0, controls=children),
    )


def _content(
    scale: float,
    on_logout: Callable[[ft.ControlEvent], None],
    on_preview: Callable[[str], Callable[[ft.ControlEvent], None]],
    language: str = "English",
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
            "Pamahalaan ang mga abiso sa app." if filipino else "Manage app notifications"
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
        "Get help with your account": (
            "Humingi ng tulong tungkol sa iyong account."
            if filipino
            else "Get help with your account"
        ),
        "About umAnI": "Tungkol sa umAnI" if filipino else "About umAnI",
        "Application information and version": (
            "Impormasyon at bersyon ng application."
            if filipino
            else "Application information and version"
        ),
        "Log-Out": "Mag-Log out" if filipino else "Log-Out",
    }

    return ft.Column(
        expand=True,
        spacing=8 * scale,
        scroll=ft.ScrollMode.AUTO,
        horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
        controls=[
            ft.Row(
                spacing=10 * scale,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                controls=[
                    ft.Icon(
                        ft.Icons.SETTINGS,
                        size=27 * scale,
                        color="#FFFFFF",
                    ),
                    ft.Column(
                        spacing=1 * scale,
                        controls=[
                            ft.Text(
                                labels["Settings"],
                                size=21 * scale,
                                color="#FFFFFF",
                                font_family="Inter",
                                weight=ft.FontWeight.W_800,
                            ),
                            ft.Text(
                                labels["Manage your app preferences and account settings."],
                                size=11 * scale,
                                color="#FFFFFF",
                                font_family="Inter",
                                max_lines=2,
                            ),
                        ],
                    ),
                ],
            ),
            ft.Text(
                labels["App Preferences"],
                size=15 * scale,
                color="#FFFFFF",
                font_family="Inter",
                weight=ft.FontWeight.W_500,
            ),
            _group(
                scale,
                [
                    _row(
                        scale,
                        ft.Icons.LANGUAGE,
                        labels["Language"],
                        labels["Choose your preferred language"],
                        on_preview("Language"),
                        trailing=language,
                    ),
                    _row(
                        scale,
                        ft.Icons.NOTIFICATIONS,
                        labels["Notifications"],
                        labels["Manage app notifications"],
                        on_preview("Notifications"),
                    ),
                ],
            ),
            ft.Text(
                labels["Account"],
                size=15 * scale,
                color="#FFFFFF",
                font_family="Inter",
                weight=ft.FontWeight.W_500,
            ),
            _group(
                scale,
                [
                    _row(
                        scale,
                        ft.Icons.PASSWORD,
                        labels["Change Password"],
                        labels["Update your account password"],
                        on_preview("Change Password"),
                    )
                ],
            ),
            ft.Text(
                labels["Support & Information"],
                size=15 * scale,
                color="#FFFFFF",
                font_family="Inter",
                weight=ft.FontWeight.W_500,
            ),
            _group(
                scale,
                [
                    _row(
                        scale,
                        ft.Icons.HELP,
                        labels["Help & Support"],
                        labels["Get help with your account"],
                        on_preview("Help & Support"),
                    ),
                    _row(
                        scale,
                        ft.Icons.INFO,
                        labels["About umAnI"],
                        labels["Application information and version"],
                        on_preview("About umAnI"),
                    ),
                ],
            ),
            ft.Container(
                alignment=ft.Alignment.CENTER,
                padding=ft.Padding.only(top=3 * scale),
                content=ft.Container(
                    width=196 * scale,
                    height=40 * scale,
                    bgcolor="#D9D9D9",
                    border_radius=24 * scale,
                    alignment=ft.Alignment.CENTER,
                    shadow=common.shadow(scale),
                    on_click=on_logout,
                    content=ft.Row(
                        tight=True,
                        alignment=ft.MainAxisAlignment.CENTER,
                        spacing=7 * scale,
                        controls=[
                            ft.Icon(
                                ft.Icons.LOGOUT,
                                size=19 * scale,
                                color="#CC1010",
                            ),
                            ft.Text(
                                labels["Log-Out"],
                                size=15 * scale,
                                color="#CC1010",
                                font_family="Inter",
                                weight=ft.FontWeight.W_600,
                            ),
                        ],
                    ),
                ),
            ),
            ft.Text(
                f"umAnI Version {APP_VERSION}",
                size=10 * scale,
                color="#FFFFFF",
                font_family="Inter",
                text_align=ft.TextAlign.CENTER,
            ),
        ],
    )


def mobile_screen(
    scale: float,
    *,
    on_dashboard: Callable[[ft.ControlEvent], None],
    on_offers: Callable[[ft.ControlEvent], None],
    on_profile: Callable[[ft.ControlEvent], None],
    on_settings: Callable[[ft.ControlEvent], None],
    on_logout: Callable[[ft.ControlEvent], None],
    on_preview: Callable[[str], Callable[[ft.ControlEvent], None]],
    language: str = "English",
) -> ft.Stack:
    return ft.Stack(
        width=common.FRAME_WIDTH * scale,
        height=common.FRAME_HEIGHT * scale,
        clip_behavior=ft.ClipBehavior.HARD_EDGE,
        controls=[
            *common.mobile_brand(scale),
            ft.Container(
                left=15 * scale,
                top=190 * scale,
                width=363 * scale,
                height=560 * scale,
                bgcolor="#4D0A0C07",
                border=ft.Border.all(scale, "#1CFFFFFF"),
                border_radius=36 * scale,
                blur=ft.Blur(12.5 * scale, 12.5 * scale),
                clip_behavior=ft.ClipBehavior.HARD_EDGE,
                shadow=common.shadow(scale),
                padding=12 * scale,
                content=_content(scale, on_logout, on_preview, language),
            ),
            ft.Container(
                left=21.5 * scale,
                top=763 * scale,
                content=common.buyer_bottom_navigation(
                    scale,
                    active="Settings",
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
    *,
    on_dashboard: Callable[[ft.ControlEvent], None],
    on_offers: Callable[[ft.ControlEvent], None],
    on_profile: Callable[[ft.ControlEvent], None],
    on_settings: Callable[[ft.ControlEvent], None],
    on_logout: Callable[[ft.ControlEvent], None],
    on_preview: Callable[[str], Callable[[ft.ControlEvent], None]],
    language: str = "English",
) -> ft.Stack:
    scale = common.clamp(min(width / 1366, height / 900), 0.72, 1.12)
    side_margin = common.clamp(width * 0.05, 28, 84)
    content_width = width - 2 * side_margin
    header = common.buyer_desktop_header(
        scale,
        active="Settings",
        on_dashboard=on_dashboard,
        on_offers=on_offers,
        on_profile=on_profile,
        on_settings=on_settings,
        width=width,
    )
    panel_width = min(content_width, 850 * scale)
    header_height = (138 if width < 1000 else 102) * scale
    panel_top = 20 * scale + header_height + 18 * scale
    available_height = max(0, height - panel_top - 18 * scale)
    panel_height = min(570 * scale, available_height)
    panel = ft.Container(
        left=(width - panel_width) / 2,
        top=panel_top,
        width=panel_width,
        height=panel_height,
        bgcolor="#4D0A0C07",
        border=ft.Border.all(scale, "#1CFFFFFF"),
        border_radius=36 * scale,
        blur=ft.Blur(12.5 * scale, 12.5 * scale),
        clip_behavior=ft.ClipBehavior.HARD_EDGE,
        shadow=common.shadow(scale),
        padding=20 * scale,
        content=_content(scale, on_logout, on_preview, language),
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
            panel,
        ],
    )


def _about_back_button(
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


def _about_content(
    scale: float,
    on_back: Callable[[ft.ControlEvent], None],
) -> ft.Column:
    team_rows: list[ft.Control] = [
        ft.Text(
            TEAM_NAME,
            size=16 * scale,
            color="#103B13",
            font_family="Inter",
            weight=ft.FontWeight.W_700,
        ),
    ]
    for name, program, section, email in TEAM_MEMBERS:
        team_rows.extend(
            [
                ft.Divider(height=1 * scale, color="#BDBDBD"),
                ft.Column(
                    spacing=3 * scale,
                    controls=[
                        ft.Text(
                            name,
                            size=14 * scale,
                            color="#103B13",
                            font_family="Inter",
                            weight=ft.FontWeight.W_700,
                        ),
                        ft.Text(
                            f"{program} - {section}",
                            size=12 * scale,
                            color="#454545",
                            font_family="Inter",
                        ),
                        ft.Text(
                            email,
                            size=12 * scale,
                            color="#454545",
                            font_family="Inter",
                            selectable=True,
                        ),
                    ],
                ),
            ]
        )

    return ft.Column(
        expand=True,
        spacing=12 * scale,
        scroll=ft.ScrollMode.AUTO,
        controls=[
            _about_back_button(scale, on_back),
            ft.Row(
                spacing=10 * scale,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                controls=[
                    ft.Icon(
                        ft.Icons.INFO,
                        size=27 * scale,
                        color="#FFFFFF",
                    ),
                    ft.Column(
                        spacing=1 * scale,
                        controls=[
                            ft.Text(
                                "About umAnI",
                                size=21 * scale,
                                color="#FFFFFF",
                                font_family="Inter",
                                weight=ft.FontWeight.W_800,
                            ),
                            ft.Text(
                                "Application information and version.",
                                size=11 * scale,
                                color="#FFFFFF",
                                font_family="Inter",
                            ),
                        ],
                    ),
                ],
            ),
            ft.Container(
                padding=14 * scale,
                bgcolor="#D9D9D9",
                border_radius=24 * scale,
                shadow=common.shadow(scale, blur=5),
                content=ft.Column(
                    spacing=8 * scale,
                    controls=[
                        ft.Text(
                            "umAnI Buyer Portal",
                            size=16 * scale,
                            color="#092F10",
                            font_family="Inter",
                            weight=ft.FontWeight.W_700,
                        ),
                        ft.Text(
                            f"Version {APP_VERSION}",
                            size=12 * scale,
                            color="#454545",
                            font_family="Inter",
                        ),
                        ft.Divider(height=1 * scale, color="#BDBDBD"),
                        ft.Text(
                            "Project Team",
                            size=14 * scale,
                            color="#092F10",
                            font_family="Inter",
                            weight=ft.FontWeight.W_700,
                        ),
                        ft.Text(
                            "Team umAnI",
                            size=12 * scale,
                            color="#454545",
                            font_family="Inter",
                        ),
                        ft.Divider(height=1 * scale, color="#BDBDBD"),
                        ft.Text(
                            "Smarter Choices for Every Palay Harvest.",
                            size=12 * scale,
                            color="#173D12",
                            font_family="Inter",
                            italic=True,
                        ),
                    ],
                ),
            ),
            ft.Text(
                "Project Team",
                size=16 * scale,
                color="#FFFFFF",
                font_family="Inter",
                weight=ft.FontWeight.W_600,
            ),
            ft.Container(
                padding=14 * scale,
                bgcolor="#D9D9D9",
                border_radius=24 * scale,
                shadow=common.shadow(scale, blur=5),
                content=ft.Column(spacing=8 * scale, controls=team_rows),
            ),
            ft.Text(
                "Sample team details - replace these placeholders with your team's information.",
                size=10 * scale,
                color="#FFFFFF",
                font_family="Inter",
            ),
        ],
    )


def about_mobile_screen(
    scale: float,
    *,
    on_back: Callable[[ft.ControlEvent], None],
    on_dashboard: Callable[[ft.ControlEvent], None],
    on_offers: Callable[[ft.ControlEvent], None],
    on_profile: Callable[[ft.ControlEvent], None],
    on_settings: Callable[[ft.ControlEvent], None],
) -> ft.Stack:
    return ft.Stack(
        width=common.FRAME_WIDTH * scale,
        height=common.FRAME_HEIGHT * scale,
        clip_behavior=ft.ClipBehavior.HARD_EDGE,
        controls=[
            *common.mobile_brand(scale),
            ft.Container(
                left=15 * scale,
                top=190 * scale,
                width=363 * scale,
                height=560 * scale,
                bgcolor="#4D0A0C07",
                border=ft.Border.all(scale, "#1CFFFFFF"),
                border_radius=36 * scale,
                blur=ft.Blur(12.5 * scale, 12.5 * scale),
                clip_behavior=ft.ClipBehavior.HARD_EDGE,
                shadow=common.shadow(scale),
                padding=12 * scale,
                content=_about_content(scale, on_back),
            ),
            ft.Container(
                left=21.5 * scale,
                top=763 * scale,
                content=common.buyer_bottom_navigation(
                    scale,
                    active="Settings",
                    on_dashboard=on_dashboard,
                    on_offers=on_offers,
                    on_profile=on_profile,
                    on_settings=on_settings,
                ),
            ),
        ],
    )


def about_desktop_screen(
    width: float,
    height: float,
    *,
    on_back: Callable[[ft.ControlEvent], None],
    on_dashboard: Callable[[ft.ControlEvent], None],
    on_offers: Callable[[ft.ControlEvent], None],
    on_profile: Callable[[ft.ControlEvent], None],
    on_settings: Callable[[ft.ControlEvent], None],
) -> ft.Stack:
    scale = common.clamp(min(width / 1366, height / 900), 0.72, 1.12)
    side_margin = common.clamp(width * 0.05, 28, 84)
    content_width = width - 2 * side_margin
    header = common.buyer_desktop_header(
        scale,
        active="Settings",
        on_dashboard=on_dashboard,
        on_offers=on_offers,
        on_profile=on_profile,
        on_settings=on_settings,
        width=width,
    )
    header_height = (138 if width < 1000 else 102) * scale
    panel_top = 20 * scale + header_height + 18 * scale
    panel_width = min(content_width, 850 * scale)
    available_height = max(0, height - panel_top - 18 * scale)
    panel_height = min(600 * scale, available_height)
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
                border=ft.Border.all(scale, "#1CFFFFFF"),
                border_radius=36 * scale,
                blur=ft.Blur(12.5 * scale, 12.5 * scale),
                clip_behavior=ft.ClipBehavior.HARD_EDGE,
                shadow=common.shadow(scale),
                padding=20 * scale,
                content=_about_content(scale, on_back),
            ),
        ],
    )


def _detail_screen(
    width: float,
    height: float,
    *,
    title: str,
    subtitle: str,
    content: list[ft.Control],
    on_back: Callable[[ft.ControlEvent], None],
    on_dashboard: Callable[[ft.ControlEvent], None],
    on_offers: Callable[[ft.ControlEvent], None],
    on_profile: Callable[[ft.ControlEvent], None],
    on_settings: Callable[[ft.ControlEvent], None],
) -> ft.Stack:
    if width < common.MOBILE_BREAKPOINT:
        scale = min(
            width / common.FRAME_WIDTH,
            height / common.FRAME_HEIGHT,
            common.MAX_SCALE,
        )
        panel = ft.Container(
            left=15 * scale,
            top=190 * scale,
            width=363 * scale,
            height=560 * scale,
            bgcolor="#4D0A0C07",
            border=ft.Border.all(scale, "#1CFFFFFF"),
            border_radius=36 * scale,
            blur=ft.Blur(12.5 * scale, 12.5 * scale),
            clip_behavior=ft.ClipBehavior.HARD_EDGE,
            shadow=common.shadow(scale),
            padding=12 * scale,
            content=ft.Column(
                expand=True,
                spacing=12 * scale,
                scroll=ft.ScrollMode.AUTO,
                controls=[
                    _about_back_button(scale, on_back),
                    ft.Row(
                        spacing=10 * scale,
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
            ),
        )
        return ft.Stack(
            width=common.FRAME_WIDTH * scale,
            height=common.FRAME_HEIGHT * scale,
            clip_behavior=ft.ClipBehavior.HARD_EDGE,
            controls=[
                *common.mobile_brand(scale),
                panel,
                ft.Container(
                    left=21.5 * scale,
                    top=763 * scale,
                    content=common.buyer_bottom_navigation(
                        scale,
                        active="Settings",
                        on_dashboard=on_dashboard,
                        on_offers=on_offers,
                        on_profile=on_profile,
                        on_settings=on_settings,
                    ),
                ),
            ],
        )

    scale = common.clamp(min(width / 1366, height / 900), 0.72, 1.12)
    side_margin = common.clamp(width * 0.05, 28, 84)
    content_width = width - 2 * side_margin
    header = common.buyer_desktop_header(
        scale,
        active="Settings",
        on_dashboard=on_dashboard,
        on_offers=on_offers,
        on_profile=on_profile,
        on_settings=on_settings,
        width=width,
    )
    header_height = (138 if width < 1000 else 102) * scale
    panel_top = 20 * scale + header_height + 18 * scale
    panel_width = min(content_width, 850 * scale)
    panel_height = min(570 * scale, max(0, height - panel_top - 18 * scale))
    panel = ft.Container(
        left=(width - panel_width) / 2,
        top=panel_top,
        width=panel_width,
        height=panel_height,
        bgcolor="#4D0A0C07",
        border=ft.Border.all(scale, "#1CFFFFFF"),
        border_radius=36 * scale,
        blur=ft.Blur(12.5 * scale, 12.5 * scale),
        clip_behavior=ft.ClipBehavior.HARD_EDGE,
        shadow=common.shadow(scale),
        padding=20 * scale,
        content=ft.Column(
            expand=True,
            spacing=12 * scale,
            scroll=ft.ScrollMode.AUTO,
            controls=[
                _about_back_button(scale, on_back),
                ft.Row(
                    spacing=10 * scale,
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
        ),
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
            panel,
        ],
    )


def _detail_card(scale: float, content: list[ft.Control]) -> ft.Container:
    return ft.Container(
        padding=14 * scale,
        bgcolor="#D9D9D9",
        border_radius=24 * scale,
        shadow=common.shadow(scale, blur=5),
        content=ft.Column(spacing=8 * scale, controls=content),
    )


def language_screen(
    width: float,
    height: float,
    *,
    language: str,
    on_select: Callable[[str], Callable[[ft.ControlEvent], None]],
    on_back: Callable[[ft.ControlEvent], None],
    on_dashboard: Callable[[ft.ControlEvent], None],
    on_offers: Callable[[ft.ControlEvent], None],
    on_profile: Callable[[ft.ControlEvent], None],
    on_settings: Callable[[ft.ControlEvent], None],
) -> ft.Stack:
    scale = (
        min(width / common.FRAME_WIDTH, height / common.FRAME_HEIGHT, common.MAX_SCALE)
        if width < common.MOBILE_BREAKPOINT
        else common.clamp(min(width / 1366, height / 900), 0.72, 1.12)
    )
    choices: list[ft.Control] = []
    for option in ("English", "Filipino"):
        choices.append(
            ft.Container(
                padding=ft.Padding.symmetric(horizontal=12 * scale, vertical=10 * scale),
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
        on_back=on_back,
        on_dashboard=on_dashboard,
        on_offers=on_offers,
        on_profile=on_profile,
        on_settings=on_settings,
    )


def _notification_row(
    scale: float,
    title: str,
    subtitle: str,
    value: bool,
    on_change: Callable[[ft.ControlEvent], None],
) -> ft.Row:
    return ft.Row(
        vertical_alignment=ft.CrossAxisAlignment.CENTER,
        controls=[
            ft.Column(
                expand=True,
                spacing=3 * scale,
                controls=[
                    ft.Text(
                        title,
                        size=13 * scale,
                        color="#092F10",
                        font_family="Inter",
                        weight=ft.FontWeight.W_600,
                    ),
                    ft.Text(
                        subtitle,
                        size=11 * scale,
                        color="#454545",
                        font_family="Inter",
                    ),
                ],
            ),
            ft.Switch(value=value, on_change=on_change, active_color="#347500"),
        ],
    )


def notifications_screen(
    width: float,
    height: float,
    *,
    offer_updates: bool,
    account_updates: bool,
    on_offer_updates: Callable[[ft.ControlEvent], None],
    on_account_updates: Callable[[ft.ControlEvent], None],
    on_back: Callable[[ft.ControlEvent], None],
    on_dashboard: Callable[[ft.ControlEvent], None],
    on_offers: Callable[[ft.ControlEvent], None],
    on_profile: Callable[[ft.ControlEvent], None],
    on_settings: Callable[[ft.ControlEvent], None],
) -> ft.Stack:
    scale = (
        min(width / common.FRAME_WIDTH, height / common.FRAME_HEIGHT, common.MAX_SCALE)
        if width < common.MOBILE_BREAKPOINT
        else common.clamp(min(width / 1366, height / 900), 0.72, 1.12)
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
                    _notification_row(
                        scale,
                        "Offer updates",
                        "Notifications about offer submissions and status changes.",
                        offer_updates,
                        on_offer_updates,
                    ),
                    ft.Divider(height=1 * scale, thickness=1 * scale, color="#AAA9A5"),
                    _notification_row(
                        scale,
                        "Account updates",
                        "Notifications about verification and account status.",
                        account_updates,
                        on_account_updates,
                    ),
                ],
            ),
            ft.Text(
                "Email and push delivery are not configured in this portal.",
                size=11 * scale,
                color="#FFFFFF",
                font_family="Inter",
            ),
        ],
        on_back=on_back,
        on_dashboard=on_dashboard,
        on_offers=on_offers,
        on_profile=on_profile,
        on_settings=on_settings,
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
    on_dashboard: Callable[[ft.ControlEvent], None],
    on_offers: Callable[[ft.ControlEvent], None],
    on_profile: Callable[[ft.ControlEvent], None],
    on_settings: Callable[[ft.ControlEvent], None],
) -> ft.Stack:
    scale = (
        min(width / common.FRAME_WIDTH, height / common.FRAME_HEIGHT, common.MAX_SCALE)
        if width < common.MOBILE_BREAKPOINT
        else common.clamp(min(width / 1366, height / 900), 0.72, 1.12)
    )

    def field(
        label: str,
        value: str,
        hint: str,
        on_change: Callable[[ft.ControlEvent], None],
    ) -> ft.TextField:
        return ft.TextField(
            label=label,
            value=value,
            hint_text=hint,
            password=True,
            can_reveal_password=True,
            text_size=13 * scale,
            color="#000000",
            label_style=ft.TextStyle(color="#000000"),
            hint_style=ft.TextStyle(color="#000000"),
            border_color="#347500",
            focused_border_color="#245B15",
        )

    fields = [
        field(
            "Current Password",
            current_password,
            "Enter your current password",
            on_current_change,
        ),
        field(
            "New Password",
            new_password,
            "Enter a new password",
            on_new_change,
        ),
        field(
            "Confirm New Password",
            confirm_password,
            "Re-enter your new password",
            on_confirm_change,
        ),
    ]
    fields[0].on_change = on_current_change
    fields[1].on_change = on_new_change
    fields[2].on_change = on_confirm_change
    return _detail_screen(
        width,
        height,
        title="Change Password",
        subtitle="Update your Buyer Portal sign-in password.",
        content=[
            _detail_card(
                scale,
                [
                    *fields,
                    ft.Container(
                        alignment=ft.Alignment.CENTER,
                        padding=ft.Padding.symmetric(vertical=4 * scale),
                        content=ft.Container(
                            width=210 * scale,
                            height=42 * scale,
                            bgcolor="#245B15",
                            border_radius=24 * scale,
                            alignment=ft.Alignment.CENTER,
                            shadow=common.shadow(scale),
                            on_click=on_submit,
                            content=ft.Text(
                                "Update Password",
                                size=14 * scale,
                                color="#FFFFFF",
                                font_family="Inter",
                                weight=ft.FontWeight.W_700,
                            ),
                        ),
                    ),
                ],
            )
        ],
        on_back=on_back,
        on_dashboard=on_dashboard,
        on_offers=on_offers,
        on_profile=on_profile,
        on_settings=on_settings,
    )


def help_screen(
    width: float,
    height: float,
    *,
    on_back: Callable[[ft.ControlEvent], None],
    on_dashboard: Callable[[ft.ControlEvent], None],
    on_offers: Callable[[ft.ControlEvent], None],
    on_profile: Callable[[ft.ControlEvent], None],
    on_settings: Callable[[ft.ControlEvent], None],
) -> ft.Stack:
    scale = (
        min(width / common.FRAME_WIDTH, height / common.FRAME_HEIGHT, common.MAX_SCALE)
        if width < common.MOBILE_BREAKPOINT
        else common.clamp(min(width / 1366, height / 900), 0.72, 1.12)
    )
    help_items = [
        (
            "Account verification",
            "Check your Dashboard for the current verification status. Contact the app administrator if the status needs review.",
        ),
        (
            "Offers",
            "Open Offers to review or update your palay purchasing offer and its status.",
        ),
        (
            "Profile",
            "Open Profile to review your business details. Use Edit Profile to update supported information.",
        ),
        (
            "Password",
            "Use Change Password while signed in. Your current password is required.",
        ),
    ]
    return _detail_screen(
        width,
        height,
        title="Help & Support",
        subtitle="Quick guidance for using the Buyer Portal.",
        content=[
            _detail_card(
                scale,
                [
                    control
                    for index, (question, answer) in enumerate(help_items)
                    for control in (
                        (
                            ft.Divider(
                                height=1 * scale,
                                thickness=1 * scale,
                                color="#AAA9A5",
                            ),
                        )
                        if index
                        else ()
                    )
                    + (
                        ft.Text(
                            question,
                            size=13 * scale,
                            color="#092F10",
                            font_family="Inter",
                            weight=ft.FontWeight.W_700,
                        ),
                        ft.Text(
                            answer,
                            size=11 * scale,
                            color="#454545",
                            font_family="Inter",
                        ),
                    )
                ],
            ),
            ft.Text(
                "No support email or phone number is configured in this app.",
                size=11 * scale,
                color="#FFFFFF",
                font_family="Inter",
            ),
        ],
        on_back=on_back,
        on_dashboard=on_dashboard,
        on_offers=on_offers,
        on_profile=on_profile,
        on_settings=on_settings,
    )

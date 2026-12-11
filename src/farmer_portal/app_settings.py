from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import flet as ft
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
                    "Log-Out",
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
) -> ft.Column:
    content_width = 850 * scale if desktop else 333 * scale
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
                                "Settings",
                                size=title_size,
                                color="#FFFFFF",
                                font_family="Inter",
                                weight=ft.FontWeight.W_800,
                                no_wrap=True,
                            ),
                            ft.Text(
                                "Manage your app preferences and account settings.",
                                size=subtitle_size,
                                color="#FFFFFF",
                                font_family="Inter",
                                max_lines=2,
                            ),
                        ],
                    ),
                ],
            ),
            _section_label(scale, "App Preferences"),
            _settings_group(
                scale,
                [
                    _settings_row(
                        scale,
                        "Language",
                        ft.Icons.LANGUAGE,
                        on_action("Language"),
                        subtitle="Choose your preferred language",
                        trailing="English",
                        height=row_height / scale,
                    ),
                    _settings_row(
                        scale,
                        "Notifications",
                        ft.Icons.NOTIFICATIONS,
                        on_action("Notifications"),
                        subtitle="Manage app notifications",
                        height=row_height / scale,
                    ),
                ],
            ),
            _section_label(scale, "Account"),
            _settings_group(
                scale,
                [
                    _settings_row(
                        scale,
                        "Change Password",
                        ft.Icons.PASSWORD,
                        on_action("Change Password"),
                        subtitle="Update your account password",
                        height=row_height / scale,
                    )
                ],
            ),
            _section_label(scale, "Support & Information"),
            _settings_group(
                scale,
                [
                    _settings_row(
                        scale,
                        "Help & Support",
                        ft.Icons.HELP,
                        on_action("Help & Support"),
                        height=support_height / scale,
                    ),
                    _settings_row(
                        scale,
                        "About umAnI",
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
                ),
            ),
            ft.Container(
                width=content_width,
                alignment=ft.Alignment.CENTER,
                content=ft.Text(
                    "umAnI Version 1.0.0",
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
                content=_settings_content(scale, on_action, desktop=False),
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
                content=_settings_content(scale, on_action, desktop=True),
            ),
        ],
    )


def main(page: ft.Page, *, on_home=None, on_logout=None, on_about=None) -> None:
    screen_common.configure_page(page)
    home_callback = on_home
    logout_callback = on_logout
    about_callback = on_about

    def on_home(_event: ft.ControlEvent) -> None:
        if home_callback is not None:
            home_callback()
            return
        screen_common.show_feedback(page, "Home is not connected in this preview.")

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
            screen_common.show_feedback(page, f"{label} is a frontend preview and isn't connected yet.")

        return show_preview

    root = ft.Container(expand=True, padding=0)
    page.add(root)

    def render(_event: ft.ControlEvent | None = None) -> None:
        width = page.width or screen_common.FRAME_WIDTH
        height = page.height or screen_common.FRAME_HEIGHT
        if width < MOBILE_BREAKPOINT:
            scale = min(
                width / screen_common.FRAME_WIDTH,
                height / screen_common.FRAME_HEIGHT,
                1.15,
            )
            screen = mobile_screen(scale, on_action, on_home)
            layout = screen_common.mobile_background(
                width, height, scale, screen
            )
        else:
            screen = desktop_screen(width, height, on_action, on_home)
            layout = screen_common.desktop_background(width, height, screen)
        root.content = layout
        page.update()

    page.on_resize = render
    render()


if __name__ == "__main__":
    ft.run(main, assets_dir=str(Path(__file__).resolve().parent / "assets"))

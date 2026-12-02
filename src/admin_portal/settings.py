from __future__ import annotations

from collections.abc import Callable

import flet as ft

from admin_portal import common


FRAME_WIDTH = common.FRAME_WIDTH
FRAME_HEIGHT = common.FRAME_HEIGHT

TEAM_NAME = "Team umAnI"
TEAM_MEMBERS = (
    ("Member 1", "BS Information Technology", "Section A", "member1@example.com"),
    ("Member 2", "BS Information Technology", "Section A", "member2@example.com"),
    ("Member 3", "BS Information Technology", "Section A", "member3@example.com"),
)


def _back_button(scale: float, handler) -> ft.Container:
    return ft.Container(
        left=14 * scale,
        top=62 * scale,
        width=36 * scale,
        height=30 * scale,
        bgcolor="#FFFFFF",
        border_radius=24 * scale,
        alignment=ft.Alignment.CENTER,
        shadow=common.shadow(scale, blur=4, offset_y=3),
        on_click=handler,
        content=ft.Icon(ft.Icons.ARROW_BACK, size=22 * scale, color="#53632B"),
    )


def _heading(scale: float) -> ft.Row:
    return ft.Row(
        spacing=12 * scale,
        vertical_alignment=ft.CrossAxisAlignment.CENTER,
        controls=[
            ft.Icon(ft.Icons.SETTINGS, size=34 * scale, color="#FFFFFF"),
            ft.Column(
                spacing=0,
                controls=[
                    ft.Text("Settings", size=25 * scale, color="#FFFFFF", font_family="Inter",
                            weight=ft.FontWeight.W_800, style=common.text_shadow(scale)),
                    ft.Text("Manage your administrator account.", size=13 * scale, color="#FFFFFF",
                            font_family="Inter", style=common.text_shadow(scale)),
                ],
            ),
        ],
    )


def _section_label(scale: float, text: str) -> ft.Text:
    return ft.Text(text, size=17 * scale, color="#FFFFFF", font_family="Inter",
                   weight=ft.FontWeight.W_500, style=common.text_shadow(scale))


def _settings_row(scale: float, icon: ft.Icons, title: str, subtitle: str,
                  on_click: Callable[[ft.ControlEvent], None] | None) -> ft.Container:
    return ft.Container(
        padding=ft.Padding.symmetric(horizontal=14 * scale, vertical=12 * scale),
        on_click=on_click,
        content=ft.Row(
            spacing=12 * scale,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            controls=[
                ft.Icon(icon, size=27 * scale, color="#347500"),
                ft.Column(
                    expand=True,
                    spacing=1 * scale,
                    controls=[
                        ft.Text(title, size=16 * scale, color="#092F10", font_family="Inter",
                                weight=ft.FontWeight.W_600),
                        ft.Text(subtitle, size=12 * scale, color="#343934", font_family="Inter"),
                    ],
                ),
                ft.Icon(ft.Icons.CHEVRON_RIGHT, size=23 * scale, color="#173D12"),
            ],
        ),
    )


def _card(scale: float, controls: list[ft.Control]) -> ft.Container:
    return ft.Container(
        bgcolor="#E5E5E5",
        border_radius=24 * scale,
        shadow=common.shadow(scale, blur=4, offset_y=3),
        content=ft.Column(spacing=0, controls=controls),
    )


def _body(scale: float, on_account_info, on_change_password, on_about, on_logout) -> ft.Column:
    account = _card(
        scale,
        [
            _settings_row(scale, ft.Icons.PERSON, "System Administrator", "Administrator account", on_account_info),
        ],
    )
    account_actions = _card(
        scale,
        [
            _settings_row(scale, ft.Icons.PERSON, "Account Information", "View administrator details", on_account_info),
            ft.Divider(height=1 * scale, thickness=1 * scale, color="#BDBDBD"),
            _settings_row(scale, ft.Icons.PASSWORD, "Change Password", "Update account password", on_change_password),
        ],
    )
    support = _card(
        scale,
        [_settings_row(scale, ft.Icons.INFO, "About umAnI", "Application information and version", on_about)],
    )
    logout = ft.Container(
        width=205 * scale,
        height=42 * scale,
        bgcolor="#E5E5E5",
        border_radius=26 * scale,
        alignment=ft.Alignment.CENTER,
        shadow=common.shadow(scale, blur=4, offset_y=3),
        on_click=on_logout,
        content=ft.Row(
            tight=True,
            spacing=7 * scale,
            alignment=ft.MainAxisAlignment.CENTER,
            controls=[
                ft.Icon(ft.Icons.LOGOUT, size=21 * scale, color="#B00000"),
                ft.Text("Log-Out", size=17 * scale, color="#A00000", font_family="Inter",
                        weight=ft.FontWeight.W_600),
            ],
        ),
    )
    return ft.Column(
        spacing=12 * scale,
        horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
        controls=[
            _heading(scale),
            _section_label(scale, "Account Info"),
            account,
            _section_label(scale, "Account"),
            account_actions,
            _section_label(scale, "Support & Information"),
            support,
            ft.Container(alignment=ft.Alignment.CENTER, padding=ft.Padding.only(top=3 * scale), content=logout),
            ft.Text("umAnI Version 1.0.0", size=11 * scale, color="#FFFFFF", font_family="Inter",
                    text_align=ft.TextAlign.CENTER, style=common.text_shadow(scale)),
        ],
    )


def mobile_screen(
    scale: float,
    *,
    on_back: Callable[[ft.ControlEvent], None] | None = None,
    on_account_info: Callable[[ft.ControlEvent], None] | None = None,
    on_change_password: Callable[[ft.ControlEvent], None] | None = None,
    on_about: Callable[[ft.ControlEvent], None] | None = None,
    on_logout: Callable[[ft.ControlEvent], None] | None = None,
    on_dashboard: Callable[[ft.ControlEvent], None] | None = None,
    on_buyers: Callable[[ft.ControlEvent], None] | None = None,
    on_offers: Callable[[ft.ControlEvent], None] | None = None,
) -> ft.Stack:
    return ft.Stack(
        width=FRAME_WIDTH * scale,
        height=FRAME_HEIGHT * scale,
        clip_behavior=ft.ClipBehavior.HARD_EDGE,
        controls=[
            *common.mobile_brand(scale),
            _back_button(scale, on_back),
            ft.Container(
                left=15 * scale, top=160 * scale, width=363 * scale, height=600 * scale,
                bgcolor="#4D0A0C07", border=ft.Border.all(scale, ft.Colors.with_opacity(0.15, "#FFFFFF")),
                border_radius=40 * scale, blur=ft.Blur(13 * scale, 13 * scale),
                shadow=common.shadow(scale, blur=10, offset_y=7), padding=18 * scale,
                content=ft.Column(
                    expand=True, scroll=ft.ScrollMode.AUTO,
                    horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
                    controls=[_body(scale, on_account_info, on_change_password, on_about, on_logout)],
                ),
            ),
            ft.Container(
                left=(FRAME_WIDTH - 297) / 2 * scale, top=782 * scale,
                content=common.mobile_navigation(scale, active="", on_dashboard=on_dashboard,
                                                 on_buyers=on_buyers, on_offers=on_offers),
            ),
        ],
    )


def desktop_screen(
    width: float,
    height: float,
    *,
    on_back: Callable[[ft.ControlEvent], None] | None = None,
    on_account_info: Callable[[ft.ControlEvent], None] | None = None,
    on_change_password: Callable[[ft.ControlEvent], None] | None = None,
    on_about: Callable[[ft.ControlEvent], None] | None = None,
    on_logout: Callable[[ft.ControlEvent], None] | None = None,
    on_dashboard: Callable[[ft.ControlEvent], None] | None = None,
    on_buyers: Callable[[ft.ControlEvent], None] | None = None,
    on_offers: Callable[[ft.ControlEvent], None] | None = None,
) -> ft.Stack:
    scale = common.clamp(min(width / 1366, height / 900), 0.78, 1.15)
    side = common.clamp(width * 0.05, 30, 84)
    content_width = width - 2 * side
    panel_width = min(content_width - 40 * scale, 760 * scale)
    header = common.desktop_header(scale, active="", on_dashboard=on_dashboard,
                                   on_buyers=on_buyers, on_offers=on_offers, width=content_width)
    panel = ft.Container(
        left=(width - panel_width) / 2, top=112 * scale, width=panel_width,
        bgcolor="#4D0A0C07", border=ft.Border.all(scale, ft.Colors.with_opacity(0.15, "#FFFFFF")),
        border_radius=40 * scale, blur=ft.Blur(13 * scale, 13 * scale),
        shadow=common.shadow(scale, blur=10, offset_y=7), padding=22 * scale,
        content=ft.Column(
            scroll=ft.ScrollMode.AUTO,
            horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
            controls=[_body(scale, on_account_info, on_change_password, on_about, on_logout)],
        ),
    )
    return ft.Stack(
        width=width, height=height, clip_behavior=ft.ClipBehavior.NONE,
        controls=[
            ft.Container(left=side, top=17 * scale, width=content_width, content=header),
            _back_button(scale, on_back), panel,
        ],
    )


def _detail_frame(width: float, height: float, title: str, subtitle: str,
                  content: list[ft.Control], *, panel_height: float = 340,
                  on_back, on_dashboard, on_buyers, on_offers) -> ft.Stack:
    compact = width < common.MOBILE_BREAKPOINT
    scale = common.clamp(
        min(width / FRAME_WIDTH, height / FRAME_HEIGHT) if compact else min(width / 1366, height / 900),
        0.72,
        1.15,
    )
    body = ft.Column(
        scroll=ft.ScrollMode.AUTO,
        horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
        spacing=12 * scale,
        controls=[
            ft.Row(
                spacing=12 * scale,
                controls=[
                    ft.Icon(ft.Icons.SETTINGS, size=32 * scale, color="#FFFFFF"),
                    ft.Column(
                        spacing=0,
                        controls=[
                            ft.Text(title, size=23 * scale, color="#FFFFFF", font_family="Inter",
                                    weight=ft.FontWeight.W_800, style=common.text_shadow(scale)),
                            ft.Text(subtitle, size=12 * scale, color="#FFFFFF", font_family="Inter",
                                    style=common.text_shadow(scale)),
                        ],
                    ),
                ],
            ),
            *content,
        ],
    )
    if compact:
        screen = ft.Stack(
            width=FRAME_WIDTH * scale,
            height=FRAME_HEIGHT * scale,
            clip_behavior=ft.ClipBehavior.HARD_EDGE,
            controls=[
                *common.mobile_brand(scale),
                _back_button(scale, on_back),
                ft.Container(
                    left=15 * scale, top=160 * scale, width=363 * scale,
                    height=min(panel_height * scale, (FRAME_HEIGHT - 184) * scale),
                    bgcolor="#4D0A0C07", border=ft.Border.all(scale, ft.Colors.with_opacity(0.15, "#FFFFFF")),
                    border_radius=40 * scale, blur=ft.Blur(13 * scale, 13 * scale),
                    shadow=common.shadow(scale, blur=10, offset_y=7), padding=18 * scale,
                    content=ft.Container(expand=True, content=body),
                ),
                ft.Container(
                    left=(FRAME_WIDTH - 297) / 2 * scale, top=782 * scale,
                    content=common.mobile_navigation(scale, active="", on_dashboard=on_dashboard,
                                                     on_buyers=on_buyers, on_offers=on_offers),
                ),
            ],
        )
        return common.mobile_background(width, height, scale, screen)

    side = common.clamp(width * 0.05, 30, 84)
    content_width = width - 2 * side
    panel_width = min(content_width - 40 * scale, 760 * scale)
    panel = ft.Container(
        left=(width - panel_width) / 2, top=112 * scale, width=panel_width,
        bgcolor="#4D0A0C07", border=ft.Border.all(scale, ft.Colors.with_opacity(0.15, "#FFFFFF")),
        border_radius=40 * scale, blur=ft.Blur(13 * scale, 13 * scale),
        shadow=common.shadow(scale, blur=10, offset_y=7), padding=22 * scale,
        content=ft.Container(expand=True, content=body),
    )
    screen = ft.Stack(
        width=width, height=height, clip_behavior=ft.ClipBehavior.NONE,
        controls=[
            ft.Container(left=side, top=17 * scale, width=content_width,
                         content=common.desktop_header(scale, active="", on_dashboard=on_dashboard,
                                                       on_buyers=on_buyers, on_offers=on_offers,
                                                       width=content_width)),
            _back_button(scale, on_back), panel,
        ],
    )
    return common.desktop_background(width, height, screen)


def _detail_card(scale: float, controls: list[ft.Control]) -> ft.Container:
    return ft.Container(
        bgcolor="#E5E5E5", border_radius=22 * scale,
        shadow=common.shadow(scale, blur=4, offset_y=3), padding=16 * scale,
        content=ft.Column(spacing=10 * scale, controls=controls),
    )


def _label_value(scale: float, label: str, value: str) -> ft.Row:
    return ft.Row(
        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
        controls=[
            ft.Text(label, size=13 * scale, color="#4A4A4A", font_family="Inter"),
            ft.Text(value, size=13 * scale, color="#103B13", font_family="Inter",
                    weight=ft.FontWeight.W_600, text_align=ft.TextAlign.RIGHT),
        ],
    )


def account_information_screen(width: float, height: float, identifier: str, *,
                               on_back, on_dashboard, on_buyers, on_offers) -> ft.Stack:
    scale = common.clamp(
        min(width / FRAME_WIDTH, height / FRAME_HEIGHT) if width < common.MOBILE_BREAKPOINT
        else min(width / 1366, height / 900), 0.72, 1.15,
    )
    return _detail_frame(
        width, height, "Account Information", "Administrator account details",
        [
            _detail_card(scale, [
                ft.Row(spacing=10 * scale, controls=[
                    ft.Icon(ft.Icons.ADMIN_PANEL_SETTINGS, size=28 * scale, color="#347500"),
                    ft.Text("System Administrator", size=17 * scale, color="#103B13",
                            font_family="Inter", weight=ft.FontWeight.W_700),
                ]),
                ft.Divider(height=1 * scale, color="#BDBDBD"),
                _label_value(scale, "Role", "Administrator"),
                _label_value(scale, "Sign-in ID", identifier or "Not available"),
            ]),
            ft.Text("Account profile details are shown from the current frontend session.",
                    size=11 * scale, color="#FFFFFF", font_family="Inter",
                    style=common.text_shadow(scale)),
        ],
        panel_height=360,
        on_back=on_back, on_dashboard=on_dashboard, on_buyers=on_buyers, on_offers=on_offers,
    )


def change_password_screen(width: float, height: float, *, current_password: str,
                           new_password: str, confirm_password: str,
                           on_current_change, on_new_change, on_confirm_change, on_submit,
                           on_back, on_dashboard, on_buyers, on_offers) -> ft.Stack:
    scale = common.clamp(
        min(width / FRAME_WIDTH, height / FRAME_HEIGHT) if width < common.MOBILE_BREAKPOINT
        else min(width / 1366, height / 900), 0.72, 1.15,
    )

    def password_field(label: str, value: str, hint: str, handler) -> ft.Column:
        return ft.Column(
            spacing=4 * scale,
            controls=[
                ft.Text(label, size=12 * scale, color="#173D12", font_family="Inter",
                        weight=ft.FontWeight.W_600),
                ft.Container(
                    height=42 * scale, bgcolor="#F7F7EF",
                    border=ft.Border.all(1 * scale, "#347500"), border_radius=24 * scale,
                    padding=ft.Padding.symmetric(horizontal=11 * scale),
                    content=ft.TextField(
                        value=value, hint_text=hint, password=True, can_reveal_password=True,
                        text_size=13 * scale, color="#173D12", hint_style=ft.TextStyle(color="#888888"),
                        border=ft.InputBorder.NONE, content_padding=0, dense=True,
                        text_vertical_align=ft.VerticalAlignment.CENTER, on_change=handler,
                    ),
                ),
            ],
        )

    submit = ft.Container(
        height=42 * scale, bgcolor="#245B15", border_radius=24 * scale,
        alignment=ft.Alignment.CENTER, shadow=common.shadow(scale), on_click=on_submit,
        content=ft.Text("Update Password", size=14 * scale, color="#FFFFFF", font_family="Inter",
                        weight=ft.FontWeight.W_700),
    )
    return _detail_frame(
        width, height, "Change Password", "Update your administrator account password",
        [
            _detail_card(scale, [
                password_field("Current Password", current_password, "Enter current password", on_current_change),
                password_field("New Password", new_password, "Create a new password", on_new_change),
                password_field("Confirm New Password", confirm_password, "Re-enter new password", on_confirm_change),
                submit,
            ]),
            ft.Text("Password updates require a connected authentication service.",
                    size=11 * scale, color="#FFFFFF", font_family="Inter",
                    style=common.text_shadow(scale)),
        ],
        panel_height=460,
        on_back=on_back, on_dashboard=on_dashboard, on_buyers=on_buyers, on_offers=on_offers,
    )


def about_screen(width: float, height: float, *, on_back, on_dashboard, on_buyers, on_offers) -> ft.Stack:
    scale = common.clamp(
        min(width / FRAME_WIDTH, height / FRAME_HEIGHT) if width < common.MOBILE_BREAKPOINT
        else min(width / 1366, height / 900), 0.72, 1.15,
    )
    team_rows: list[ft.Control] = [
        ft.Text(TEAM_NAME, size=16 * scale, color="#103B13",
                font_family="Inter", weight=ft.FontWeight.W_700),
    ]
    for name, program, section, email in TEAM_MEMBERS:
        team_rows.extend([
            ft.Divider(height=1 * scale, color="#BDBDBD"),
            ft.Column(
                spacing=3 * scale,
                controls=[
                    ft.Text(name, size=14 * scale, color="#103B13",
                            font_family="Inter", weight=ft.FontWeight.W_700),
                    ft.Text(f"{program} - {section}", size=12 * scale,
                            color="#454545", font_family="Inter"),
                    ft.Text(email, size=12 * scale, color="#454545",
                            font_family="Inter", selectable=True),
                ],
            ),
        ])

    return _detail_frame(
        width, height, "About umAnI", "Application information and version",
        [
            _detail_card(scale, [
                ft.Row(spacing=12 * scale, controls=[
                    ft.Icon(ft.Icons.INFO, size=32 * scale, color="#347500"),
                    ft.Column(spacing=2 * scale, controls=[
                        ft.Text("umAnI Admin Portal", size=17 * scale, color="#103B13",
                                font_family="Inter", weight=ft.FontWeight.W_700),
                        ft.Text("Version 1.0.0", size=13 * scale, color="#454545", font_family="Inter"),
                    ]),
                ]),
                ft.Divider(height=1 * scale, color="#BDBDBD"),
                ft.Text("Smarter Choices for Every Palay Harvest.", size=13 * scale,
                        color="#173D12", font_family="Inter", italic=True),
            ]),
            ft.Text("Project Team", size=16 * scale, color="#FFFFFF",
                    font_family="Inter", weight=ft.FontWeight.W_600,
                    style=common.text_shadow(scale)),
            _detail_card(scale, team_rows),
            ft.Text("Sample team details - replace these placeholders with your team's information.",
                    size=10 * scale, color="#FFFFFF", font_family="Inter",
                    style=common.text_shadow(scale)),
        ],
        panel_height=600,
        on_back=on_back, on_dashboard=on_dashboard, on_buyers=on_buyers, on_offers=on_offers,
    )

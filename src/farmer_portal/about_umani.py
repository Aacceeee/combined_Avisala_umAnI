from __future__ import annotations

from collections.abc import Callable

import flet as ft
from . import ai_assistant as assistant
from . import buyer_screen_common as screen_common


TEAM_NAME = "Team umAnI"
TEAM_MEMBERS = (
    ("Member 1", "BS Information Technology", "Section A", "member1@example.com"),
    ("Member 2", "BS Information Technology", "Section A", "member2@example.com"),
    ("Member 3", "BS Information Technology", "Section A", "member3@example.com"),
)


def _about_content(scale: float) -> ft.Column:
    members: list[ft.Control] = [
        ft.Text(
            TEAM_NAME,
            size=16 * scale,
            color="#092F10",
            font_family="Inter",
            weight=ft.FontWeight.W_700,
        )
    ]
    for name, program, section, email in TEAM_MEMBERS:
        members.extend(
            [
                ft.Divider(height=1 * scale, color="#BDBDBD"),
                ft.Column(
                    spacing=3 * scale,
                    controls=[
                        ft.Text(
                            name,
                            size=14 * scale,
                            color="#092F10",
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
        spacing=10 * scale,
        scroll=ft.ScrollMode.AUTO,
        controls=[
            ft.Row(
                spacing=12 * scale,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                controls=[
                    ft.Icon(
                        ft.Icons.INFO,
                        size=28 * scale,
                        color="#FFFFFF",
                    ),
                    ft.Column(
                        spacing=1 * scale,
                        controls=[
                            ft.Text(
                                "About umAnI",
                                size=22 * scale,
                                color="#FFFFFF",
                                font_family="Inter",
                                weight=ft.FontWeight.W_800,
                            ),
                            ft.Text(
                                "Application information and version",
                                size=12 * scale,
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
                shadow=assistant.shadow(scale, blur=4, offset_y=3),
                content=ft.Column(
                    spacing=8 * scale,
                    controls=[
                        ft.Text(
                            "umAnI Farmer Portal",
                            size=16 * scale,
                            color="#092F10",
                            font_family="Inter",
                            weight=ft.FontWeight.W_700,
                        ),
                        ft.Text(
                            "Version 1.0.0",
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
                shadow=assistant.shadow(scale, blur=4, offset_y=3),
                content=ft.Column(spacing=8 * scale, controls=members),
            ),
            ft.Text(
                "Sample team details - replace these placeholders with your team's information.",
                size=10 * scale,
                color="#FFFFFF",
                font_family="Inter",
                italic=True,
            ),
        ],
    )


def _back_button(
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


def mobile_screen(
    scale: float,
    on_back: Callable[[ft.ControlEvent], None],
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
                content=ft.Column(
                    expand=True,
                    spacing=8 * scale,
                    controls=[
                        _back_button(scale, on_back),
                        _about_content(scale),
                    ],
                ),
            ),
            ft.Container(
                left=31.5 * scale,
                top=774 * scale,
                content=assistant.bottom_navigation(
                    scale,
                    active="Settings",
                    on_home=on_home,
                    on_settings=on_back,
                ),
            ),
        ],
    )


def desktop_screen(
    width: float,
    height: float,
    on_back: Callable[[ft.ControlEvent], None],
    on_home: Callable[[ft.ControlEvent], None],
) -> ft.Stack:
    scale = assistant.clamp(min(width / 1366, height / 900), 0.72, 1.12)
    side_margin = assistant.clamp(width * 0.05, 28, 84)
    content_width = width - 2 * side_margin
    header = assistant.desktop_header(
        scale,
        on_back,
        active="Settings",
        on_home=on_home,
        on_settings=on_back,
        width=width,
    )
    header_height = (138 if width < 1000 else 78) * scale
    panel_width = min(content_width, 1040 * scale)
    panel_top = 20 * scale + header_height + 20 * scale
    panel_height = min(
        680 * scale,
        max(240 * scale, height - panel_top - 16 * scale),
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
                border_radius=36 * scale,
                blur=ft.Blur(18 * scale, 18 * scale),
                clip_behavior=ft.ClipBehavior.HARD_EDGE,
                shadow=assistant.shadow(scale, blur=18, offset_y=8),
                padding=24 * scale,
                content=_about_content(scale),
            ),
        ],
    )


def main(
    page: ft.Page,
    *,
    on_back: Callable[[ft.ControlEvent], None],
    on_home: Callable[[ft.ControlEvent], None],
) -> None:
    screen_common.configure_page(page)
    page.title = "About umAnI"
    root = ft.Container(expand=True, padding=0)
    page.add(root)

    def render(_event: ft.ControlEvent | None = None) -> None:
        width = page.width or screen_common.FRAME_WIDTH
        height = page.height or screen_common.FRAME_HEIGHT
        if width < 720:
            scale = min(
                width / screen_common.FRAME_WIDTH,
                height / screen_common.FRAME_HEIGHT,
                1.15,
            )
            screen = mobile_screen(scale, on_back, on_home)
            layout = screen_common.mobile_background(width, height, scale, screen)
        else:
            screen = desktop_screen(width, height, on_back, on_home)
            layout = screen_common.desktop_background(width, height, screen)
        root.content = layout
        page.update()

    page.on_resize = render
    render()


if __name__ == "__main__":
    ft.run(main, assets_dir=str(screen_common.ASSETS_DIR))

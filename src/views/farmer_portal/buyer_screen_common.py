from __future__ import annotations

import flet as ft
from . import farmer_dashboard as dashboard


FRAME_WIDTH = 393
FRAME_HEIGHT = 852
BACKGROUND_ASSET = dashboard.BACKGROUND_ASSET
LANDSCAPE_PANEL_WIDTH_RATIO = 0.69


def desktop_panel_width(
    width: float,
    height: float,
    content_width: float,
    scale: float,
) -> float:
    panel_width = 1160 * scale
    if width > height:
        panel_width = max(panel_width, width * LANDSCAPE_PANEL_WIDTH_RATIO)
    return min(content_width, panel_width)


def mobile_background(
    width: float,
    height: float,
    scale: float,
    screen: ft.Control,
) -> ft.Stack:
    screen_width = FRAME_WIDTH * scale
    screen_height = FRAME_HEIGHT * scale
    screen_left = (width - screen_width) / 2
    screen_top = (height - screen_height) / 2
    return ft.Stack(
        expand=True,
        clip_behavior=ft.ClipBehavior.NONE,
        controls=[
            ft.Image(
                src=BACKGROUND_ASSET,
                width=width,
                height=height,
                fit=ft.BoxFit.COVER,
            ),
            ft.Container(
                width=width,
                height=height,
                bgcolor=ft.Colors.with_opacity(0.38, "#6F3A3A"),
            ),
            ft.Container(
                width=width,
                height=height,
                gradient=dashboard.dashboard_background_gradient(),
            ),
            ft.Container(
                width=width,
                height=height,
                bgcolor=ft.Colors.with_opacity(0.08, "#D5E5C9"),
            ),
            ft.Container(
                left=screen_left,
                top=screen_top,
                width=screen_width,
                height=screen_height,
                clip_behavior=ft.ClipBehavior.HARD_EDGE,
                content=screen,
            ),
        ],
    )


def desktop_background(
    width: float,
    height: float,
    screen: ft.Control,
) -> ft.Stack:
    return ft.Stack(
        expand=True,
        clip_behavior=ft.ClipBehavior.NONE,
        controls=[
            ft.Image(
                src=BACKGROUND_ASSET,
                width=width,
                height=height,
                fit=ft.BoxFit.COVER,
            ),
            ft.Container(
                width=width,
                height=height,
                bgcolor=ft.Colors.with_opacity(0.38, "#6F3A3A"),
            ),
            ft.Container(
                width=width,
                height=height,
                gradient=dashboard.dashboard_background_gradient(),
            ),
            screen,
        ],
    )


def configure_page(page: ft.Page) -> None:
    page.padding = 0
    page.spacing = 0
    page.bgcolor = "#337302"
    page.fonts = {"Inter": "fonts/Inter-Variable.ttf"}
    page.theme = ft.Theme(font_family="Inter")


def show_feedback(page: ft.Page, message: str) -> None:
    page.show_dialog(
        ft.SnackBar(
            content=ft.Text(message, color="#FFFFFF", font_family="Inter"),
            bgcolor="#265304",
            duration=3500,
        )
    )

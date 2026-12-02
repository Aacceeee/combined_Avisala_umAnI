from __future__ import annotations

import asyncio
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import flet as ft
import farmer_dashboard as dashboard
from navigation_palette import (
    NAV_ACTIVE,
    NAV_BORDER,
    NAV_MUTED,
    NAV_RAISED,
    NAV_SURFACE,
)


FRAME_WIDTH = 393
FRAME_HEIGHT = 852
MOBILE_BREAKPOINT = 720
BACKGROUND_ASSET = dashboard.BACKGROUND_ASSET
BACK_ASSET = "register/register_back.svg"
RANKING_PREVIEW_SECONDS = 1.5
NAV_ACTIONS: dict[str, Callable[[ft.ControlEvent], None] | None] = {
    "Home": None, "History": None, "Profile": None, "Settings": None,
}


def set_navigation_callbacks(*, home=None, history=None, profile=None, settings=None) -> None:
    NAV_ACTIONS.update({"Home": home, "History": history,
                        "Profile": profile, "Settings": settings})


@dataclass
class AssistantFormState:
    message: str = ""
    user_message: str = ""
    view: str = "compose"
    editing: bool = False
    response_stale: bool = False


DEMO_PREFERENCES = (
    ("Offered Price", "Prioritize buyers offering better prices."),
    ("Payment Conditions", "Prefer immediate or secure payment."),
    ("Geographic Distance", "Prefer buyers close to your location or farm."),
)


def clamp(value: float, lower: float, upper: float) -> float:
    return min(max(value, lower), upper)


def shadow(scale: float, blur: float = 4, offset_y: float = 4) -> ft.BoxShadow:
    return ft.BoxShadow(
        color=ft.Colors.with_opacity(0.25, ft.Colors.BLACK),
        blur_radius=blur * scale,
        offset=ft.Offset(0, offset_y * scale),
    )


def mobile_brand(scale: float) -> list[ft.Control]:
    return [
        ft.Image(
            src=dashboard.WORDMARK_ASSET,
            left=176 * scale,
            top=28 * scale,
            width=143 * scale,
            height=173 * scale,
            fit=ft.BoxFit.COVER,
        ),
        ft.Image(
            src=dashboard.BRAND_MARK_ASSET,
            left=75 * scale,
            top=61 * scale,
            width=95 * scale,
            height=83 * scale,
            fit=ft.BoxFit.COVER,
        ),
        ft.Container(
            left=16 * scale,
            top=146 * scale,
            width=361 * scale,
            height=22 * scale,
            alignment=ft.Alignment.CENTER,
            content=ft.Text(
                "Smarter Choices for Every Palay Harvest.",
                size=13 * scale,
                color="#FFFFFF",
                font_family="Inter",
                weight=ft.FontWeight.W_800,
                italic=True,
                no_wrap=True,
                text_align=ft.TextAlign.CENTER,
                style=ft.TextStyle(shadow=shadow(scale)),
            ),
        ),
    ]


def bottom_navigation(
    scale: float,
    *,
    active: str,
    on_home: Callable[[ft.ControlEvent], None] | None = None,
    on_settings: Callable[[ft.ControlEvent], None] | None = None,
) -> ft.Container:
    items = [
        ("Home", dashboard.HOME_ICON_ASSET),
        ("History", dashboard.HISTORY_ICON_ASSET),
        ("Profile", dashboard.PROFILE_ICON_ASSET),
        ("Settings", dashboard.SETTINGS_ICON_ASSET),
    ]
    return ft.Container(
        width=330 * scale,
        height=60 * scale,
        bgcolor=NAV_SURFACE,
        border=ft.Border.all(scale, NAV_BORDER),
        border_radius=40 * scale,
        blur=ft.Blur(12 * scale, 12 * scale),
        shadow=shadow(scale),
        content=ft.Row(
            alignment=ft.MainAxisAlignment.SPACE_EVENLY,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            controls=[
                ft.Container(
                    width=64 * scale,
                    height=54 * scale,
                    bgcolor=NAV_RAISED if label == active else None,
                    border_radius=28 * scale,
                    alignment=ft.Alignment.CENTER,
                    on_click=(on_home if label == "Home" and on_home is not None else
                              on_settings if label == "Settings" and on_settings is not None else
                              NAV_ACTIONS.get(label)),
                    content=ft.Column(
                        alignment=ft.MainAxisAlignment.CENTER,
                        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                        spacing=1 * scale,
                        controls=[
                            ft.Image(
                                src=icon,
                                width=19 * scale,
                                height=19 * scale,
                                fit=ft.BoxFit.CONTAIN,
                                color=NAV_ACTIVE if label == active else NAV_MUTED,
                                color_blend_mode=ft.BlendMode.SRC_IN,
                            ),
                            ft.Text(
                                label,
                                size=12 * scale,
                                color=NAV_ACTIVE if label == active else NAV_MUTED,
                                font_family="Inter",
                                weight=ft.FontWeight.W_600,
                                no_wrap=True,
                            ),
                            ft.Container(
                                width=45 * scale,
                                height=2 * scale,
                                bgcolor=NAV_ACTIVE if label == active else None,
                            ),
                        ],
                    ),
                )
                for label, icon in items
            ],
        ),
    )


def assistant_mark(scale: float, *, size: float) -> ft.Container:
    return ft.Container(
        width=size * scale,
        height=size * scale,
        bgcolor="#DCE8D5",
        border_radius=size * scale / 2,
        alignment=ft.Alignment.CENTER,
        shadow=shadow(scale),
        content=ft.Icon(
            ft.Icons.SMART_TOY,
            size=size * 0.62 * scale,
            color="#265304",
        ),
    )


def assistant_title_pill(scale: float, *, editing: bool = False) -> ft.Container:
    return ft.Container(
        bgcolor="#D9D9D9",
        border_radius=22 * scale,
        padding=ft.Padding.symmetric(
            horizontal=16 * scale,
            vertical=8 * scale,
        ),
        shadow=shadow(scale),
        content=ft.Row(
            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            spacing=8 * scale,
            controls=[
                ft.Text(
                    "Edit Your Message" if editing else "umAnI AI Assistant",
                    size=15 * scale,
                    color="#043108",
                    font_family="Inter",
                    weight=ft.FontWeight.W_800,
                    no_wrap=True,
                ),
                ft.Container(
                    bgcolor="#265304",
                    border_radius=12 * scale,
                    padding=ft.Padding.symmetric(
                        horizontal=6 * scale,
                        vertical=3 * scale,
                    ),
                    content=ft.Row(
                        spacing=3 * scale,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                        controls=[
                            ft.Icon(
                                ft.Icons.EDIT if editing else ft.Icons.AUTO_AWESOME,
                                size=12 * scale,
                                color="#FFFFFF",
                            ),
                            ft.Text(
                                "EDITING" if editing else "AI-Powered",
                                size=10 * scale,
                                color="#FFFFFF",
                                font_family="Inter",
                                weight=ft.FontWeight.W_600,
                                no_wrap=True,
                            ),
                        ],
                    ),
                ),
            ],
        ),
    )


def demo_badge(scale: float, *, label: str = "DEMO") -> ft.Container:
    return ft.Container(
        bgcolor="#E7EFDF",
        border_radius=12 * scale,
        padding=ft.Padding.symmetric(
            horizontal=7 * scale,
            vertical=3 * scale,
        ),
        content=ft.Text(
            label,
            size=9 * scale,
            color="#265304",
            font_family="Inter",
            weight=ft.FontWeight.W_800,
            no_wrap=True,
        ),
    )


def conversation_update_notice(scale: float) -> ft.Container:
    return ft.Container(
        height=38 * scale,
        alignment=ft.Alignment.CENTER,
        content=ft.Text(
            "AI suggestions need to be refreshed.",
            size=12 * scale,
            color="#FFFFFF",
            font_family="Inter",
            italic=True,
            text_align=ft.TextAlign.CENTER,
        ),
    )


def conversation_header(scale: float, width: float, height: float) -> ft.Container:
    return ft.Container(
        width=width,
        height=height,
        bgcolor="#D9D9D9",
        border_radius=28 * scale,
        padding=12 * scale,
        shadow=shadow(scale),
        content=ft.Row(
            spacing=12 * scale,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            controls=[
                assistant_mark(scale, size=48),
                ft.Column(
                    expand=True,
                    spacing=3 * scale,
                    controls=[
                        ft.Row(
                            spacing=8 * scale,
                            vertical_alignment=ft.CrossAxisAlignment.CENTER,
                            controls=[
                                ft.Text(
                                    "umAnI AI Assistant",
                                    size=16 * scale,
                                    color="#043108",
                                    font_family="Inter",
                                    weight=ft.FontWeight.W_800,
                                    no_wrap=True,
                                ),
                                ft.Container(expand=True),
                                ft.Container(
                                    bgcolor="#265304",
                                    border_radius=12 * scale,
                                    padding=ft.Padding.symmetric(
                                        horizontal=6 * scale,
                                        vertical=3 * scale,
                                    ),
                                    content=ft.Text(
                                        "AI-Powered",
                                        size=10 * scale,
                                        color="#FFFFFF",
                                        font_family="Inter",
                                        weight=ft.FontWeight.W_600,
                                        no_wrap=True,
                                    ),
                                ),
                            ],
                        ),
                        ft.Text(
                            "Tell us what you’re looking for.\n"
                            "Describe your ideal buyer.",
                            size=12 * scale,
                            color="#1F3E1A",
                            font_family="Inter",
                            max_lines=2,
                        ),
                    ],
                ),
            ],
        ),
    )


def review_action(
    scale: float,
    *,
    width: float,
    on_click: Callable[[ft.ControlEvent], None],
) -> ft.Container:
    return ft.Container(
        width=width,
        height=38 * scale,
        bgcolor="#265304",
        border=ft.Border.all(scale, "#FFFFFF"),
        border_radius=22 * scale,
        alignment=ft.Alignment.CENTER,
        shadow=shadow(scale),
        on_click=on_click,
        content=ft.Row(
            alignment=ft.MainAxisAlignment.CENTER,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            spacing=7 * scale,
            controls=[
                ft.Text(
                    "Review Preferences",
                    size=13 * scale,
                    color="#FFFFFF",
                    font_family="Inter",
                    weight=ft.FontWeight.W_700,
                    no_wrap=True,
                ),
                ft.Icon(
                    ft.Icons.ARROW_FORWARD,
                    size=16 * scale,
                    color="#FFFFFF",
                ),
            ],
        ),
    )


def conversation_messages(
    scale: float,
    *,
    width: float,
    user_message: str,
    response_stale: bool = False,
    desktop: bool = False,
) -> ft.ListView:
    user_width = min(
        width * 0.72,
        (500 if desktop else 245) * scale,
    )
    assistant_width = min(
        width * 0.72,
        (500 if desktop else 245) * scale,
    )
    user_bubble = ft.Container(
        width=user_width,
        bgcolor="#D9D9D9",
        border_radius=30 * scale,
        padding=14 * scale,
        shadow=shadow(scale),
        content=ft.Text(
            user_message,
            size=12 * scale,
            color="#173C15",
            font_family="Inter",
        ),
    )
    assistant_bubble = ft.Container(
        width=assistant_width,
        bgcolor="#D9D9D9",
        border_radius=30 * scale,
        padding=12 * scale,
        shadow=shadow(scale),
        content=ft.Column(
            spacing=5 * scale,
            controls=[
                ft.Row(
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    controls=[
                        ft.Text(
                            "umAnI AI",
                            size=14 * scale,
                            color="#043108",
                            font_family="Inter",
                            weight=ft.FontWeight.W_800,
                        ),
                        ft.Container(expand=True),
                        demo_badge(
                            scale,
                            label="PENDING" if response_stale else "DEMO",
                        ),
                    ],
                ),
                ft.Text(
                    (
                        "Your message has been updated. New suggestions "
                        "will appear when AI is connected."
                        if response_stale
                        else "Got it! Here’s what I understand:"
                    ),
                    size=12 * scale,
                    color="#173C15",
                    font_family="Inter",
                    weight=ft.FontWeight.W_600,
                ),
                *(
                    []
                    if response_stale
                    else [
                        ft.Column(
                            spacing=2 * scale,
                            controls=[
                                ft.Row(
                                    spacing=6 * scale,
                                    controls=[
                                        ft.Icon(
                                            ft.Icons.CHECK_CIRCLE,
                                            size=14 * scale,
                                            color="#168328",
                                        ),
                                        ft.Text(
                                            label,
                                            size=12 * scale,
                                            color="#173C15",
                                            font_family="Inter",
                                        ),
                                    ],
                                )
                                for label in (
                                    "Good offered price",
                                    "Immediate payment",
                                    "Near buyer location",
                                )
                            ],
                        ),
                        ft.Text(
                            "Sample reply — not real AI output.",
                            size=10 * scale,
                            color="#355333",
                            font_family="Inter",
                            italic=True,
                        ),
                    ]
                ),
            ],
        ),
    )
    return ft.ListView(
        expand=True,
        spacing=10 * scale,
        padding=0,
        controls=[
            ft.Container(
                width=width,
                content=ft.Row(
                    width=width,
                    alignment=ft.MainAxisAlignment.END,
                    vertical_alignment=ft.CrossAxisAlignment.END,
                    spacing=7 * scale,
                    controls=[
                        user_bubble,
                        ft.Container(
                            width=(36 if desktop else 27) * scale,
                            height=(36 if desktop else 27) * scale,
                            bgcolor="#37840B",
                            border_radius=(18 if desktop else 14) * scale,
                            alignment=ft.Alignment.CENTER,
                            shadow=shadow(scale),
                            content=ft.Icon(
                                ft.Icons.PERSON,
                                size=(24 if desktop else 18) * scale,
                                color="#FFFFFF",
                            ),
                        ),
                    ],
                ),
            ),
            ft.Container(
                width=width,
                content=ft.Row(
                    width=width,
                    vertical_alignment=ft.CrossAxisAlignment.START,
                    spacing=8 * scale,
                    controls=[
                        assistant_mark(scale, size=52 if desktop else 42),
                        assistant_bubble,
                    ],
                ),
            ),
        ],
    )


def preference_review_card(
    scale: float,
    *,
    width: float,
    height: float,
) -> ft.Container:
    return ft.Container(
        width=width,
        height=height,
        bgcolor="#D9D9D9",
        border_radius=36 * scale,
        padding=16 * scale,
        shadow=shadow(scale),
        content=ft.Column(
            spacing=7 * scale,
            controls=[
                ft.Row(
                    spacing=10 * scale,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    controls=[
                        ft.Icon(
                            ft.Icons.AUTO_AWESOME,
                            size=23 * scale,
                            color="#347500",
                        ),
                        ft.Text(
                            "Review Your Preferences",
                            size=20 * scale,
                            color="#043108",
                            font_family="Inter",
                            weight=ft.FontWeight.W_800,
                            no_wrap=True,
                        ),
                    ],
                ),
                ft.Text(
                    "Please review these sample criteria. The connected "
                    "AI will extract them from your message.",
                    size=13 * scale,
                    color="#173C15",
                    font_family="Inter",
                    max_lines=2,
                ),
                ft.Column(
                    spacing=6 * scale,
                    controls=[
                        ft.Container(
                            bgcolor="#FFFFFF",
                            border_radius=24 * scale,
                            padding=ft.Padding.symmetric(
                                horizontal=14 * scale,
                                vertical=8 * scale,
                            ),
                            shadow=shadow(scale, blur=5, offset_y=3),
                            content=ft.Column(
                                spacing=1 * scale,
                                controls=[
                                    ft.Text(
                                        title,
                                        size=14 * scale,
                                        color="#043108",
                                        font_family="Inter",
                                        weight=ft.FontWeight.W_800,
                                    ),
                                    ft.Text(
                                        description,
                                        size=12 * scale,
                                        color="#173C15",
                                        font_family="Inter",
                                        max_lines=2,
                                    ),
                                ],
                            ),
                        )
                        for title, description in DEMO_PREFERENCES
                    ],
                ),
                ft.Row(
                    spacing=10 * scale,
                    vertical_alignment=ft.CrossAxisAlignment.START,
                    controls=[
                        ft.Icon(
                            ft.Icons.INFO,
                            size=22 * scale,
                            color="#555555",
                        ),
                        ft.Text(
                            "When connected, these preferences will help "
                            "umAnI rank eligible buyers using AHP.",
                            expand=True,
                            size=12 * scale,
                            color="#555555",
                            font_family="Inter",
                            italic=True,
                            max_lines=3,
                        ),
                    ],
                ),
            ],
        ),
    )


def preferences_action(
    scale: float,
    *,
    width: float,
    label: str,
    primary: bool,
    on_click: Callable[[ft.ControlEvent], None],
) -> ft.Container:
    return ft.Container(
        width=width,
        height=(44 if primary else 40) * scale,
        bgcolor="#265304" if primary else "#D9D9D9",
        border=ft.Border.all(scale, "#FFFFFF" if primary else "#71A844"),
        border_radius=24 * scale,
        alignment=ft.Alignment.CENTER,
        shadow=shadow(scale),
        on_click=on_click,
        content=ft.Row(
            alignment=ft.MainAxisAlignment.CENTER,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            spacing=9 * scale,
            controls=[
                ft.Icon(
                    ft.Icons.ARROW_FORWARD if primary else ft.Icons.EDIT,
                    size=20 * scale,
                    color="#FFFFFF" if primary else "#347500",
                ),
                ft.Text(
                    label,
                    size=16 * scale,
                    color="#FFFFFF" if primary else "#347500",
                    font_family="Inter",
                    weight=ft.FontWeight.W_700,
                    no_wrap=True,
                ),
            ],
        ),
    )


def message_composer(
    scale: float,
    *,
    width: float,
    height: float,
    state: AssistantFormState,
    on_change: Callable[[ft.ControlEvent], None],
    on_send: Callable[[ft.ControlEvent], None],
    on_voice: Callable[[ft.ControlEvent], None],
) -> ft.Container:
    compact = height <= 70 * scale
    button_size = 30 * scale if compact else 40 * scale
    inner_height = 35 * scale if compact else 48 * scale
    label_size = 9 if compact else 12
    field_text_size = 12 if compact else 14
    return ft.Container(
        width=width,
        height=height,
        bgcolor="#D9D9D9",
        border_radius=22 * scale,
        padding=ft.Padding.only(
            left=12 * scale,
            right=10 * scale,
            top=3 * scale,
            bottom=5 * scale,
        ),
        content=ft.Column(
            spacing=0,
            controls=[
                ft.Text(
                    "EDIT YOUR MESSAGE" if state.editing else "YOUR MESSAGE",
                    size=label_size * scale,
                    color="#043108",
                    font_family="Inter",
                    weight=ft.FontWeight.W_800,
                    no_wrap=True,
                ),
                ft.Container(
                    height=inner_height,
                    bgcolor="#FFFFFF",
                    border_radius=20 * scale,
                    shadow=shadow(scale),
                    padding=ft.Padding.symmetric(horizontal=8 * scale),
                    content=ft.Row(
                        spacing=5 * scale,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                        controls=[
                            ft.TextField(
                                value=state.message,
                                expand=True,
                                height=inner_height * 0.82,
                                hint_text=(
                                    "Update your preferences..."
                                    if state.editing
                                    else "Type your preferences here..."
                                ),
                                hint_style=ft.TextStyle(
                                    size=field_text_size * scale,
                                    color="#5E6C5F",
                                    font_family="Inter",
                                ),
                                text_style=ft.TextStyle(
                                    size=field_text_size * scale,
                                    color="#043108",
                                    font_family="Inter",
                                ),
                                cursor_color="#336A09",
                                border=ft.NoInputBorder(),
                                content_padding=0,
                                filled=False,
                                dense=True,
                                on_change=on_change,
                                on_submit=on_send,
                            ),
                            ft.Container(
                                width=button_size,
                                height=button_size,
                                bgcolor="#E5E5E5",
                                border_radius=button_size / 2,
                                alignment=ft.Alignment.CENTER,
                                on_click=on_voice,
                                content=ft.Icon(
                                    ft.Icons.MIC,
                                    size=18 * scale,
                                    color="#265304",
                                ),
                            ),
                            ft.Container(
                                width=button_size + 3 * scale,
                                height=button_size + 3 * scale,
                                bgcolor="#265304",
                                border_radius=(button_size + 3 * scale) / 2,
                                alignment=ft.Alignment.CENTER,
                                shadow=shadow(scale),
                                on_click=on_send,
                                content=ft.Icon(
                                    ft.Icons.CHECK if state.editing else ft.Icons.SEND,
                                    size=18 * scale,
                                    color="#FFFFFF",
                                ),
                            ),
                        ],
                    ),
                ),
            ],
        ),
    )


def mobile_assistant(
    scale: float,
    state: AssistantFormState,
    on_change: Callable[[ft.ControlEvent], None],
    on_send: Callable[[ft.ControlEvent], None],
    on_voice: Callable[[ft.ControlEvent], None],
    on_back: Callable[[ft.ControlEvent], None],
) -> ft.Stack:
    return ft.Stack(
        width=FRAME_WIDTH * scale,
        height=FRAME_HEIGHT * scale,
        clip_behavior=ft.ClipBehavior.HARD_EDGE,
        controls=[
            ft.Container(
                left=12 * scale,
                top=62 * scale,
                width=42 * scale,
                height=36 * scale,
                on_click=on_back,
                content=ft.Image(src=BACK_ASSET, fit=ft.BoxFit.CONTAIN),
            ),
            *mobile_brand(scale),
            ft.Container(
                left=15 * scale,
                top=233 * scale,
                width=363 * scale,
                height=461 * scale,
                bgcolor="#4D0A0C07",
                border=ft.Border.all(scale, "#1CFFFFFF"),
                border_radius=40 * scale,
                blur=ft.Blur(12.5 * scale, 12.5 * scale),
                shadow=shadow(scale),
            ),
            ft.Container(
                left=158 * scale,
                top=277 * scale,
                content=assistant_mark(scale, size=77),
            ),
            ft.Container(
                left=57 * scale,
                top=367 * scale,
                width=279 * scale,
                height=38 * scale,
                alignment=ft.Alignment.CENTER,
                content=assistant_title_pill(scale, editing=state.editing),
            ),
            ft.Container(
                left=68 * scale,
                top=432 * scale,
                width=257 * scale,
                height=120 * scale,
                alignment=ft.Alignment.CENTER,
                content=ft.Text(
                    (
                        "Update your buyer\n"
                        "preferences, then save\n"
                        "your changes."
                        if state.editing
                        else "Tell us what you’re\n"
                        "looking for in a buyer.\n"
                        "You can type it in your\n"
                        "own words."
                    ),
                    size=18 * scale,
                    color="#FFFFFF",
                    font_family="Inter",
                    text_align=ft.TextAlign.CENTER,
                    max_lines=4,
                    style=ft.TextStyle(shadow=shadow(scale)),
                ),
            ),
            ft.Container(
                left=33 * scale,
                top=605 * scale,
                content=message_composer(
                    scale,
                    width=328 * scale,
                    height=67 * scale,
                    state=state,
                    on_change=on_change,
                    on_send=on_send,
                    on_voice=on_voice,
                ),
            ),
            ft.Container(
                left=31.5 * scale,
                top=774 * scale,
                content=bottom_navigation(scale, active="Home"),
            ),
        ],
    )


def mobile_conversation(
    scale: float,
    state: AssistantFormState,
    on_change: Callable[[ft.ControlEvent], None],
    on_send: Callable[[ft.ControlEvent], None],
    on_voice: Callable[[ft.ControlEvent], None],
    on_review: Callable[[ft.ControlEvent], None],
    on_back: Callable[[ft.ControlEvent], None],
) -> ft.Stack:
    return ft.Stack(
        width=FRAME_WIDTH * scale,
        height=FRAME_HEIGHT * scale,
        clip_behavior=ft.ClipBehavior.HARD_EDGE,
        controls=[
            ft.Container(
                left=12 * scale,
                top=62 * scale,
                width=42 * scale,
                height=36 * scale,
                on_click=on_back,
                content=ft.Image(src=BACK_ASSET, fit=ft.BoxFit.CONTAIN),
            ),
            *mobile_brand(scale),
            ft.Container(
                left=15 * scale,
                top=207 * scale,
                width=363 * scale,
                height=473 * scale,
                bgcolor="#4D0A0C07",
                border=ft.Border.all(scale, "#1CFFFFFF"),
                border_radius=40 * scale,
                blur=ft.Blur(12.5 * scale, 12.5 * scale),
                shadow=shadow(scale),
            ),
            ft.Container(
                left=33 * scale,
                top=228 * scale,
                content=conversation_header(
                    scale,
                    width=327 * scale,
                    height=80 * scale,
                ),
            ),
            ft.Container(
                left=29 * scale,
                top=319 * scale,
                width=335 * scale,
                height=235 * scale,
                content=conversation_messages(
                    scale,
                    width=335 * scale,
                    user_message=state.user_message,
                    response_stale=state.response_stale,
                ),
            ),
            ft.Container(
                left=33 * scale if state.response_stale else 101.5 * scale,
                top=560 * scale,
                width=328 * scale if state.response_stale else 190 * scale,
                alignment=ft.Alignment.CENTER,
                content=(
                    conversation_update_notice(scale)
                    if state.response_stale
                    else review_action(
                        scale,
                        width=190 * scale,
                        on_click=on_review,
                    )
                ),
            ),
            ft.Container(
                left=33 * scale,
                top=605 * scale,
                content=message_composer(
                    scale,
                    width=328 * scale,
                    height=67 * scale,
                    state=state,
                    on_change=on_change,
                    on_send=on_send,
                    on_voice=on_voice,
                ),
            ),
            ft.Container(
                left=31.5 * scale,
                top=774 * scale,
                content=bottom_navigation(scale, active="Home"),
            ),
        ],
    )


def mobile_review(
    scale: float,
    on_confirm: Callable[[ft.ControlEvent], None],
    on_edit: Callable[[ft.ControlEvent], None],
    on_back: Callable[[ft.ControlEvent], None],
) -> ft.Stack:
    return ft.Stack(
        width=FRAME_WIDTH * scale,
        height=FRAME_HEIGHT * scale,
        clip_behavior=ft.ClipBehavior.HARD_EDGE,
        controls=[
            ft.Container(
                left=12 * scale,
                top=62 * scale,
                width=42 * scale,
                height=36 * scale,
                on_click=on_back,
                content=ft.Image(src=BACK_ASSET, fit=ft.BoxFit.CONTAIN),
            ),
            *mobile_brand(scale),
            ft.Container(
                left=15 * scale,
                top=207 * scale,
                width=363 * scale,
                height=473 * scale,
                bgcolor="#4D0A0C07",
                border=ft.Border.all(scale, "#1CFFFFFF"),
                border_radius=40 * scale,
                blur=ft.Blur(12.5 * scale, 12.5 * scale),
                shadow=shadow(scale),
            ),
            ft.Container(
                left=33 * scale,
                top=230 * scale,
                content=preference_review_card(
                    scale,
                    width=327 * scale,
                    height=335 * scale,
                ),
            ),
            ft.Container(
                left=74 * scale,
                top=577 * scale,
                content=preferences_action(
                    scale,
                    width=245 * scale,
                    label="Confirm Preferences",
                    primary=True,
                    on_click=on_confirm,
                ),
            ),
            ft.Container(
                left=74 * scale,
                top=628 * scale,
                content=preferences_action(
                    scale,
                    width=245 * scale,
                    label="Edit Message",
                    primary=False,
                    on_click=on_edit,
                ),
            ),
            ft.Container(
                left=31.5 * scale,
                top=774 * scale,
                content=bottom_navigation(scale, active="Home"),
            ),
        ],
    )


def desktop_navigation(
    scale: float,
    *,
    active: str = "Home",
    on_home: Callable[[ft.ControlEvent], None] | None = None,
    on_settings: Callable[[ft.ControlEvent], None] | None = None,
) -> ft.Container:
    items = [
        ("Home", dashboard.HOME_ICON_ASSET),
        ("History", dashboard.HISTORY_ICON_ASSET),
        ("Profile", dashboard.PROFILE_ICON_ASSET),
        ("Settings", dashboard.SETTINGS_ICON_ASSET),
    ]
    return ft.Container(
        bgcolor=NAV_SURFACE,
        border=ft.Border.all(scale, NAV_BORDER),
        border_radius=24 * scale,
        blur=ft.Blur(12 * scale, 12 * scale),
        padding=6 * scale,
        content=ft.Row(
            spacing=3 * scale,
            controls=[
                ft.Container(
                    on_click=(on_home if label == "Home" and on_home is not None else
                              on_settings if label == "Settings" and on_settings is not None else
                              NAV_ACTIONS.get(label)),
                    content=dashboard.build_desktop_nav_item(
                        label,
                        icon,
                        scale,
                        selected=label == active,
                    ),
                )
                for label, icon in items
            ],
        ),
    )


def desktop_header(
    scale: float,
    on_back: Callable[[ft.ControlEvent], None],
    *,
    active: str = "Home",
    on_home: Callable[[ft.ControlEvent], None] | None = None,
    on_settings: Callable[[ft.ControlEvent], None] | None = None,
    width: float | None = None,
) -> ft.Control:
    back = ft.Container(
        width=42 * scale,
        height=36 * scale,
        on_click=on_back,
        content=ft.Image(src=BACK_ASSET, fit=ft.BoxFit.CONTAIN),
    )
    brand = dashboard.build_desktop_brand(scale)
    navigation = desktop_navigation(
        scale,
        active=active,
        on_home=on_home,
        on_settings=on_settings,
    )
    if width is not None and width < 1000:
        return ft.Column(
            spacing=12 * scale,
            controls=[
                ft.Row(
                    spacing=16 * scale,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    controls=[back, brand],
                ),
                ft.Container(
                    alignment=ft.Alignment.CENTER,
                    content=navigation,
                ),
            ],
        )
    return ft.Row(
        spacing=16 * scale,
        vertical_alignment=ft.CrossAxisAlignment.CENTER,
        controls=[
            back,
            brand,
            ft.Container(expand=True),
            navigation,
        ],
    )


def desktop_assistant(
    width: float,
    height: float,
    state: AssistantFormState,
    on_change: Callable[[ft.ControlEvent], None],
    on_send: Callable[[ft.ControlEvent], None],
    on_voice: Callable[[ft.ControlEvent], None],
    on_back: Callable[[ft.ControlEvent], None],
) -> ft.Control:
    scale = clamp(min(width / 1360, height / 900), 0.65, 1.12)
    side_margin = clamp(width * 0.05, 28, 84)
    content_width = width - 2 * side_margin
    header = desktop_header(scale, on_back, width=width)
    header_height = (138 if width < 1000 else 78) * scale
    panel_top_min = 20 * scale + header_height + 20 * scale
    available_height = max(260 * scale, height - panel_top_min - 16 * scale)
    panel_width = min(content_width, 980 * scale)
    panel_height = min(620 * scale, available_height)
    panel_top = max((height - panel_height) / 2, panel_top_min)
    panel_top = min(
        panel_top,
        max(panel_top_min, height - panel_height - 16 * scale),
    )
    panel = ft.Container(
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
        shadow=shadow(scale, blur=18, offset_y=8),
        padding=32 * scale,
        content=ft.Column(
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            spacing=20 * scale,
            controls=[
                assistant_mark(scale, size=88),
                ft.Container(
                    width=min(410 * scale, panel_width - 64 * scale),
                    alignment=ft.Alignment.CENTER,
                    content=assistant_title_pill(scale, editing=state.editing),
                ),
                ft.Container(
                    expand=True,
                    alignment=ft.Alignment.CENTER,
                    content=ft.Text(
                        (
                            "Update your buyer preferences, then save "
                            "your changes."
                            if state.editing
                            else "Tell us what you’re looking for in a buyer. "
                            "You can type it in your own words."
                        ),
                        width=min(560 * scale, panel_width - 100 * scale),
                        size=22 * scale,
                        color="#FFFFFF",
                        font_family="Inter",
                        text_align=ft.TextAlign.CENTER,
                        max_lines=3,
                        style=ft.TextStyle(shadow=shadow(scale)),
                    ),
                ),
                message_composer(
                    scale,
                    width=min(720 * scale, panel_width - 64 * scale),
                    height=82 * scale,
                    state=state,
                    on_change=on_change,
                    on_send=on_send,
                    on_voice=on_voice,
                ),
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
            ft.Container(
                left=(width - panel_width) / 2,
                top=panel_top,
                width=panel_width,
                height=panel_height,
                content=panel,
            ),
        ],
    )


def desktop_conversation(
    width: float,
    height: float,
    state: AssistantFormState,
    on_change: Callable[[ft.ControlEvent], None],
    on_send: Callable[[ft.ControlEvent], None],
    on_voice: Callable[[ft.ControlEvent], None],
    on_review: Callable[[ft.ControlEvent], None],
    on_back: Callable[[ft.ControlEvent], None],
) -> ft.Control:
    scale = clamp(min(width / 1360, height / 900), 0.65, 1.12)
    side_margin = clamp(width * 0.05, 28, 84)
    content_width = width - 2 * side_margin
    header = desktop_header(scale, on_back, width=width)
    header_height = (138 if width < 1000 else 78) * scale
    panel_top_min = 20 * scale + header_height + 20 * scale
    available_height = max(300 * scale, height - panel_top_min - 16 * scale)
    panel_width = min(content_width, 1000 * scale)
    panel_height = min(660 * scale, available_height)
    panel_top = max((height - panel_height) / 2, panel_top_min)
    panel_top = min(
        panel_top,
        max(panel_top_min, height - panel_height - 16 * scale),
    )
    inner_width = panel_width - 64 * scale
    panel = ft.Container(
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
        shadow=shadow(scale, blur=18, offset_y=8),
        padding=32 * scale,
        content=ft.Column(
            width=inner_width,
            expand=True,
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            spacing=14 * scale,
            controls=[
                conversation_header(
                    scale,
                    width=inner_width,
                    height=86 * scale,
                ),
                ft.Container(
                    width=inner_width,
                    expand=True,
                    content=conversation_messages(
                        scale,
                        width=inner_width,
                        user_message=state.user_message,
                        response_stale=state.response_stale,
                        desktop=True,
                    ),
                ),
                ft.Container(
                    width=inner_width,
                    alignment=ft.Alignment.CENTER,
                    content=(
                        conversation_update_notice(scale)
                        if state.response_stale
                        else review_action(
                            scale,
                            width=min(280 * scale, inner_width),
                            on_click=on_review,
                        )
                    ),
                ),
                message_composer(
                    scale,
                    width=inner_width,
                    height=82 * scale,
                    state=state,
                    on_change=on_change,
                    on_send=on_send,
                    on_voice=on_voice,
                ),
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
            ft.Container(
                left=(width - panel_width) / 2,
                top=panel_top,
                width=panel_width,
                height=panel_height,
                content=panel,
            ),
        ],
    )


def desktop_review(
    width: float,
    height: float,
    on_confirm: Callable[[ft.ControlEvent], None],
    on_edit: Callable[[ft.ControlEvent], None],
    on_back: Callable[[ft.ControlEvent], None],
) -> ft.Control:
    scale = clamp(min(width / 1360, height / 900), 0.65, 1.12)
    side_margin = clamp(width * 0.05, 28, 84)
    content_width = width - 2 * side_margin
    header = desktop_header(scale, on_back, width=width)
    header_height = (138 if width < 1000 else 78) * scale
    panel_top_min = 20 * scale + header_height + 20 * scale
    available_height = max(260 * scale, height - panel_top_min - 16 * scale)
    panel_width = min(content_width, 960 * scale)
    panel_height = min(700 * scale, available_height)
    panel_top = max((height - panel_height) / 2, panel_top_min)
    panel_top = min(
        panel_top,
        max(panel_top_min, height - panel_height - 16 * scale),
    )
    card_width = min(760 * scale, panel_width - 64 * scale)
    action_width = min(460 * scale, panel_width - 64 * scale)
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
                shadow=shadow(scale, blur=18, offset_y=8),
                padding=24 * scale,
                content=ft.Column(
                    horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                    alignment=ft.MainAxisAlignment.CENTER,
                    spacing=12 * scale,
                    scroll=ft.ScrollMode.AUTO,
                    controls=[
                        preference_review_card(
                            scale,
                            width=card_width,
                            height=350 * scale,
                        ),
                        preferences_action(
                            scale,
                            width=action_width,
                            label="Confirm Preferences",
                            primary=True,
                            on_click=on_confirm,
                        ),
                        preferences_action(
                            scale,
                            width=action_width,
                            label="Edit Message",
                            primary=False,
                            on_click=on_edit,
                        ),
                    ],
                ),
            ),
        ],
    )


def ranking_skeleton_bar(
    scale: float,
    *,
    width: float,
    height: float,
) -> ft.Container:
    return ft.Container(
        width=width,
        height=height,
        bgcolor="#B9BDB8",
        border_radius=height / 2,
    )


def ranking_result_skeleton(
    scale: float,
    *,
    width: float,
    desktop: bool,
    variant: int,
) -> ft.Container:
    avatar_size = (48 if desktop else 38) * scale
    title_widths = (210, 170, 190) if desktop else (118, 94, 135)
    detail_widths = (265, 225, 245) if desktop else (94, 80, 105)
    return ft.Container(
        width=width,
        height=(88 if desktop else 66) * scale,
        bgcolor="#F0F1EF",
        border=ft.Border.all(
            scale,
            ft.Colors.with_opacity(0.55, "#FFFFFF"),
        ),
        border_radius=18 * scale,
        padding=12 * scale,
        content=ft.Row(
            spacing=12 * scale,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            controls=[
                ft.Container(
                    width=avatar_size,
                    height=avatar_size,
                    bgcolor="#C8CCC6",
                    border_radius=avatar_size / 2,
                ),
                ft.Column(
                    expand=True,
                    spacing=8 * scale,
                    controls=[
                        ranking_skeleton_bar(
                            scale,
                            width=title_widths[variant] * scale,
                            height=10 * scale,
                        ),
                        ft.Row(
                            spacing=8 * scale,
                            controls=[
                                ranking_skeleton_bar(
                                    scale,
                                    width=detail_widths[variant] * scale,
                                    height=7 * scale,
                                ),
                                ranking_skeleton_bar(
                                    scale,
                                    width=(48 if desktop else 34) * scale,
                                    height=7 * scale,
                                ),
                            ],
                        ),
                    ],
                ),
                ft.Column(
                    horizontal_alignment=ft.CrossAxisAlignment.END,
                    spacing=7 * scale,
                    controls=[
                        ranking_skeleton_bar(
                            scale,
                            width=(54 if desktop else 42) * scale,
                            height=17 * scale,
                        ),
                        ranking_skeleton_bar(
                            scale,
                            width=(36 if desktop else 28) * scale,
                            height=6 * scale,
                        ),
                    ],
                ),
            ],
        ),
    )


def ranking_surface(
    scale: float,
    *,
    width: float,
    height: float,
    desktop: bool,
) -> ft.Container:
    content_width = min(width, (840 if desktop else 327) * scale)
    row_width = min(
        content_width - 36 * scale,
        (720 if desktop else 291) * scale,
    )
    return ft.Container(
        width=content_width,
        height=height,
        bgcolor="#D9D9D9",
        border_radius=(38 if not desktop else 34) * scale,
        padding=(28 if desktop else 16) * scale,
        shadow=shadow(scale, blur=8, offset_y=5),
        content=ft.Column(
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            alignment=ft.MainAxisAlignment.CENTER,
            spacing=(12 if desktop else 8) * scale,
            scroll=ft.ScrollMode.AUTO,
            controls=[
                ft.ProgressRing(
                    width=(38 if desktop else 34) * scale,
                    height=(38 if desktop else 34) * scale,
                    color="#347500",
                    stroke_width=5 * scale,
                    semantics_label="Ranking eligible buyers",
                ),
                ft.Text(
                    "Finding the best-fit buyers",
                    size=(26 if desktop else 20) * scale,
                    color="#043108",
                    font_family="Inter",
                    weight=ft.FontWeight.W_800,
                    text_align=ft.TextAlign.CENTER,
                ),
                ft.Text(
                    "Comparing eligible buyers against your preferences. "
                    "This may take a little while.",
                    width=row_width,
                    size=(15 if desktop else 12) * scale,
                    color="#173C15",
                    font_family="Inter",
                    text_align=ft.TextAlign.CENTER,
                    max_lines=2,
                ),
                ft.Column(
                    width=row_width,
                    spacing=(10 if desktop else 8) * scale,
                    controls=[
                        ranking_result_skeleton(
                            scale,
                            width=row_width,
                            desktop=desktop,
                            variant=index,
                        )
                        for index in range(3)
                    ],
                ),
            ],
        ),
    )


def mobile_buyer_ranking(
    scale: float,
    on_back: Callable[[ft.ControlEvent], None],
) -> ft.Stack:
    return ft.Stack(
        width=FRAME_WIDTH * scale,
        height=FRAME_HEIGHT * scale,
        clip_behavior=ft.ClipBehavior.HARD_EDGE,
        controls=[
            ft.Container(
                left=12 * scale,
                top=62 * scale,
                width=42 * scale,
                height=36 * scale,
                on_click=on_back,
                content=ft.Image(src=BACK_ASSET, fit=ft.BoxFit.CONTAIN),
            ),
            *mobile_brand(scale),
            ft.Container(
                left=15 * scale,
                top=194 * scale,
                width=363 * scale,
                height=474 * scale,
                bgcolor="#4D0A0C07",
                border=ft.Border.all(scale, "#1CFFFFFF"),
                border_radius=40 * scale,
                blur=ft.Blur(12.5 * scale, 12.5 * scale),
                shadow=shadow(scale),
            ),
            ft.Container(
                left=33 * scale,
                top=220 * scale,
                content=ranking_surface(
                    scale,
                    width=327 * scale,
                    height=398 * scale,
                    desktop=False,
                ),
            ),
            ft.Container(
                left=31.5 * scale,
                top=774 * scale,
                content=bottom_navigation(scale, active="Home"),
            ),
        ],
    )


def desktop_buyer_ranking(
    width: float,
    height: float,
    on_back: Callable[[ft.ControlEvent], None],
) -> ft.Stack:
    scale = clamp(min(width / 1366, height / 900), 0.72, 1.12)
    side_margin = clamp(width * 0.05, 28, 84)
    content_width = width - 2 * side_margin
    header = desktop_header(scale, on_back, width=width)
    header_height = (138 if width < 1000 else 78) * scale
    panel_top_min = 20 * scale + header_height + 20 * scale
    available_height = max(260 * scale, height - panel_top_min - 16 * scale)
    panel_width = min(content_width, 1080 * scale)
    panel_height = min(700 * scale, available_height)
    panel_top = max((height - panel_height) / 2, panel_top_min)
    panel_top = min(
        panel_top,
        max(panel_top_min, height - panel_height - 16 * scale),
    )
    surface_height = panel_height - 52 * scale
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
                shadow=shadow(scale, blur=18, offset_y=8),
                padding=26 * scale,
                content=ft.Row(
                    alignment=ft.MainAxisAlignment.CENTER,
                    controls=[
                        ranking_surface(
                            scale,
                            width=panel_width - 52 * scale,
                            height=surface_height,
                            desktop=True,
                        )
                    ],
                ),
            ),
        ],
    )


def show_feedback(page: ft.Page, message: str) -> None:
    page.show_dialog(
        ft.SnackBar(
            content=ft.Text(message, color="#FFFFFF", font_family="Inter"),
            bgcolor="#265304",
            duration=3500,
        )
    )


def main(page: ft.Page, *, on_exit=None, on_complete=None, on_home=None,
         on_history=None, on_profile=None, on_settings=None) -> None:
    ranking_transition = 0

    def wrap_navigation(callback):
        if callback is None:
            return None

        def navigate(event: ft.ControlEvent) -> None:
            nonlocal ranking_transition
            ranking_transition += 1
            callback(event)

        return navigate

    set_navigation_callbacks(
        home=wrap_navigation(on_home),
        history=wrap_navigation(on_history),
        profile=wrap_navigation(on_profile),
        settings=wrap_navigation(on_settings),
    )
    page.padding = 0
    page.spacing = 0
    page.bgcolor = "#337302"
    page.fonts = {"Inter": "fonts/Inter-Variable.ttf"}
    page.theme = ft.Theme(font_family="Inter")
    state = AssistantFormState()

    def on_change(event: ft.ControlEvent) -> None:
        state.message = event.control.value or ""

    def on_send(_event: ft.ControlEvent) -> None:
        message = state.message.strip()
        if not message:
            show_feedback(page, "Type your preferences before sending.")
        elif len(message) > 500:
            show_feedback(page, "Keep your message under 500 characters.")
        elif state.editing:
            state.user_message = message
            state.message = ""
            state.editing = False
            state.response_stale = True
            state.view = "conversation"
            render()
        elif state.view == "compose":
            state.user_message = message
            state.message = ""
            state.view = "conversation"
            state.response_stale = False
            render()
        else:
            show_feedback(
                page,
                "This chat uses a sample reply. Follow-up messages aren't "
                "sent until the AI service is connected.",
            )

    def on_voice(_event: ft.ControlEvent) -> None:
        show_feedback(
            page,
            "Voice input isn't available here. You can type your preferences.",
        )

    def on_review(_event: ft.ControlEvent) -> None:
        state.view = "review"
        render()

    def on_edit(_event: ft.ControlEvent) -> None:
        state.view = "compose"
        state.message = state.user_message
        state.editing = True
        render()

    def on_back(_event: ft.ControlEvent) -> None:
        nonlocal ranking_transition
        if state.view == "ranking":
            ranking_transition += 1
            state.view = "review"
        elif state.view == "review":
            state.view = "conversation"
        elif state.view == "conversation":
            state.view = "compose"
            state.message = state.user_message
            state.editing = True
        elif state.editing:
            state.view = "conversation"
            state.message = state.user_message
            state.editing = False
        else:
            if on_exit is not None:
                on_exit(_event)
                return
            show_feedback(page, "Back navigation isn't connected in this preview.")
            return
        render()

    async def finish_ranking_transition(
        transition: int,
        event: ft.ControlEvent,
    ) -> None:
        await asyncio.sleep(RANKING_PREVIEW_SECONDS)
        if transition == ranking_transition and state.view == "ranking":
            if on_complete is not None:
                on_complete(event)

    def on_confirm(_event: ft.ControlEvent) -> None:
        nonlocal ranking_transition
        ranking_transition += 1
        state.view = "ranking"
        render()
        if on_complete is not None:
            page.run_task(finish_ranking_transition, ranking_transition, _event)

    root = ft.Stack(expand=True, clip_behavior=ft.ClipBehavior.NONE)
    page.add(root)

    def render(_event: ft.ControlEvent | None = None) -> None:
        width = page.width or FRAME_WIDTH
        height = page.height or FRAME_HEIGHT
        if width < MOBILE_BREAKPOINT:
            scale = min(width / FRAME_WIDTH, height / FRAME_HEIGHT, 1.15)
            screen_width = FRAME_WIDTH * scale
            screen_height = FRAME_HEIGHT * scale
            screen_left = (width - screen_width) / 2
            screen_top = (height - screen_height) / 2
            if state.view == "conversation":
                mobile_screen = mobile_conversation(
                    scale,
                    state,
                    on_change,
                    on_send,
                    on_voice,
                    on_review,
                    on_back,
                )
            elif state.view == "ranking":
                mobile_screen = mobile_buyer_ranking(scale, on_back)
            elif state.view == "review":
                mobile_screen = mobile_review(
                    scale,
                    on_confirm,
                    on_edit,
                    on_back,
                )
            else:
                mobile_screen = mobile_assistant(
                    scale,
                    state,
                    on_change,
                    on_send,
                    on_voice,
                    on_back,
                )
            layers: list[ft.Control] = [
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
                    content=mobile_screen,
                ),
            ]
        else:
            if state.view == "conversation":
                desktop_screen = desktop_conversation(
                    width,
                    height,
                    state,
                    on_change,
                    on_send,
                    on_voice,
                    on_review,
                    on_back,
                )
            elif state.view == "ranking":
                desktop_screen = desktop_buyer_ranking(width, height, on_back)
            elif state.view == "review":
                desktop_screen = desktop_review(
                    width,
                    height,
                    on_confirm,
                    on_edit,
                    on_back,
                )
            else:
                desktop_screen = desktop_assistant(
                    width,
                    height,
                    state,
                    on_change,
                    on_send,
                    on_voice,
                    on_back,
                )
            layers = [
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
                desktop_screen,
            ]
        root.controls = layers
        page.update()

    page.on_resize = render
    render()


if __name__ == "__main__":
    ft.run(main, assets_dir=str(Path(__file__).resolve().parent / "assets"))

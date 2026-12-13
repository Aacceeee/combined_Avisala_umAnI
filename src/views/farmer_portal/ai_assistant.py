from __future__ import annotations

import asyncio
import inspect
import logging
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

import flet as ft
import services.validation
from services.farmer_portal import ahp
from . import farmer_dashboard as dashboard
from .navigation_palette import (
    NAV_ACTIVE,
    NAV_BORDER,
    NAV_MUTED,
    NAV_RAISED,
    NAV_SURFACE,
)
from services.farmer_portal import preference_parser
from services.farmer_portal.preference_parser import ParsedPreference
from services.farmer_portal.gemini_service import (
    extract_preferences,
    PreferenceExtractionError,
    GeminiExtractionResult,
    gemini_result_to_parsed_preference,
    ExtractedPreferences,
    Negation,
    Acceptance,
    interpret_interview_answer,
    InterviewInterpretationError,
)
from services.farmer_portal.preference_validation import (
    validate_interview,
    _parse_interview_answer,
    InterviewState,
    InterviewAnswer,
    INTERVIEW_QUESTIONS,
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


CRITERIA_PAIRS = tuple(
    (ahp.CRITERIA_ORDER[row], ahp.CRITERIA_ORDER[column])
    for row in range(3)
    for column in range(row + 1, 3)
)
PAYMENT_METHOD_PAIRS = tuple(
    (ahp.PAYMENT_METHOD_ORDER[row], ahp.PAYMENT_METHOD_ORDER[column])
    for row in range(3)
    for column in range(row + 1, 3)
)

SAATY_INTENSITY_DESCRIPTIONS = {
    1: "equally preferred to",
    2: "equally to moderately preferred over",
    3: "moderately preferred over",
    4: "moderately to strongly preferred over",
    5: "strongly preferred over",
    6: "strongly to very strongly preferred over",
    7: "very strongly preferred over",
    8: "very strongly to extremely preferred over",
    9: "extremely preferred over",
}

SAATY_OPTION_KEYS_AND_VALUES: tuple[tuple[str, float], ...] = tuple(
    [(str(intensity), float(intensity)) for intensity in range(9, 1, -1)]
    + [("1", 1.0)]
    + [(f"1/{intensity}", 1.0 / intensity) for intensity in range(2, 10)]
)
SAATY_VALUES_BY_KEY = dict(SAATY_OPTION_KEYS_AND_VALUES)


def saaty_key_for_value(value: float | None) -> str | None:
    if value is None:
        return None
    for key, candidate in SAATY_OPTION_KEYS_AND_VALUES:
        if abs(value - candidate) <= 1e-12:
            return key
    return None


def saaty_meaning_text(
    left_label: str,
    right_label: str,
    value: float | None,
) -> str:
    key = saaty_key_for_value(value)
    if key is None:
        return "Not selected yet. Choose the direction and Saaty intensity."
    if key == "1":
        return f"{left_label} and {right_label} are equally preferred (1)."
    if key.startswith("1/"):
        intensity = int(key.split("/", 1)[1])
        return (
            f"{right_label} is {SAATY_INTENSITY_DESCRIPTIONS[intensity]} "
            f"{left_label} ({key})."
        )
    intensity = int(key)
    return (
        f"{left_label} is {SAATY_INTENSITY_DESCRIPTIONS[intensity]} "
        f"{right_label} ({key})."
    )


def saaty_dropdown_options(
    left_label: str,
    right_label: str,
) -> list[ft.dropdown.Option]:
    options: list[ft.dropdown.Option] = []
    for key, _ in SAATY_OPTION_KEYS_AND_VALUES:
        if key == "1":
            text = "1 — Equal preference"
        elif key.startswith("1/"):
            intensity = int(key.split("/", 1)[1])
            text = (
                f"{key} — {right_label} "
                f"({SAATY_INTENSITY_DESCRIPTIONS[intensity]})"
            )
        else:
            intensity = int(key)
            text = (
                f"{key} — {left_label} "
                f"({SAATY_INTENSITY_DESCRIPTIONS[intensity]})"
            )
        options.append(ft.dropdown.Option(key=key, text=text))
    return options


@dataclass(frozen=True)
class ConfirmedAHPPreferences:
    preference_message: str
    criteria_judgments: dict[tuple[str, str], float]
    payment_method_judgments: dict[tuple[str, str], float]
    criteria_consistency: ahp.AHPWeightResult
    payment_method_consistency: ahp.AHPWeightResult


@dataclass
class AssistantFormState:
    message: str = ""
    user_message: str = ""
    view: str = "compose"
    editing: bool = False
    response_stale: bool = False
    parsed_preference: ParsedPreference | None = None
    gemini_result: GeminiExtractionResult | None = None
    conversation_id: str | None = None
    conversation_history: list[dict] = field(default_factory=list)
    conversation_list_view: ft.ListView | None = None
    sending: bool = False
    # Accumulated extracted preferences across conversation turns
    accumulated_extracted: ExtractedPreferences | None = None
    # Current dialog reference for proper closing
    current_dialog: ft.AlertDialog | None = None
    criteria_judgments: dict[tuple[str, str], float | None] = field(
        default_factory=lambda: {pair: None for pair in CRITERIA_PAIRS}
    )
    payment_method_judgments: dict[tuple[str, str], float | None] = field(
        default_factory=lambda: {pair: None for pair in PAYMENT_METHOD_PAIRS}
    )
    # Interview state for guided conversational interview
    interview_state: InterviewState = field(default_factory=InterviewState)
    # Q&A conversation history for Gemini context during the interview
    interview_history: list[dict] = field(default_factory=list)
    # Index of the interview question currently displayed (0-based)
    interview_display_index: int = 0
    interview_warning: str | None = None
    editing_interview: bool = False


def evaluate_judgment_set(
    judgments: dict[tuple[str, str], float | None],
    matrix_builder: Callable[[dict[tuple[str, str], float]], ahp.Matrix],
    order: tuple[str, ...],
) -> tuple[ahp.AHPWeightResult | None, str, bool]:
    if any(value is None for value in judgments.values()):
        return None, "Select all 3 comparisons to calculate consistency.", False
    complete = {pair: float(value) for pair, value in judgments.items() if value is not None}
    try:
        matrix = matrix_builder(complete)
        result = ahp.calculate_priority_vector(matrix, order)
    except (ValueError, ahp.AHPComputationError) as error:
        return None, str(error), False
    if not result.passes_consistency:
        return (
            result,
            (
                f"Inconsistent (CR = {result.consistency_ratio:.3f} > 0.10). "
                "Please revise these judgments so they align logically."
            ),
            False,
        )
    return (
        result,
        f"Consistent (CR = {result.consistency_ratio:.3f} <= 0.10).",
        True,
    )


def _confirmation_judgments(
    state: AssistantFormState,
) -> tuple[
    dict[tuple[str, str], float | None],
    dict[tuple[str, str], float | None],
] | None:
    if state.interview_state is not None and state.interview_state.answers:
        if (
            not state.interview_state.is_complete()
            or not state.interview_state.completed
        ):
            return None
        return (
            {
                pair: float(value)
                for pair, value in state.interview_state.get_criteria_judgments().items()
            },
            {
                pair: float(value)
                for pair, value in state.interview_state.get_payment_judgments().items()
            },
        )

    if state.gemini_result is not None:
        criteria, payment, _, _ = _prepare_ahp_from_ai_preferences(state)
        if criteria is None or payment is None:
            return None
        return criteria, payment

    return state.criteria_judgments, state.payment_method_judgments


def _preference_consistency_issues(state: AssistantFormState) -> tuple[str, ...]:
    judgments = _confirmation_judgments(state)
    if judgments is None:
        return ()

    criteria_judgments, payment_judgments = judgments
    _, criteria_message, criteria_ok = evaluate_judgment_set(
        criteria_judgments,
        ahp.build_criteria_matrix,
        ahp.CRITERIA_ORDER,
    )
    _, payment_message, payment_ok = evaluate_judgment_set(
        payment_judgments,
        ahp.build_payment_method_matrix,
        ahp.PAYMENT_METHOD_ORDER,
    )
    issues = []
    if not criteria_ok:
        issues.append(f"Criteria comparisons: {criteria_message}")
    if not payment_ok:
        issues.append(f"Payment-method comparisons: {payment_message}")
    return tuple(issues)


def can_confirm_preferences(state: AssistantFormState) -> bool:
    judgments = _confirmation_judgments(state)
    if judgments is None:
        return False
    criteria_result, _, _ = evaluate_judgment_set(
        judgments[0],
        ahp.build_criteria_matrix,
        ahp.CRITERIA_ORDER,
    )
    payment_result, _, _ = evaluate_judgment_set(
        judgments[1],
        ahp.build_payment_method_matrix,
        ahp.PAYMENT_METHOD_ORDER,
    )
    return criteria_result is not None and payment_result is not None


def build_confirmed_preferences(state: AssistantFormState) -> ConfirmedAHPPreferences:
    criteria_result, criteria_message, _ = evaluate_judgment_set(
        state.criteria_judgments,
        ahp.build_criteria_matrix,
        ahp.CRITERIA_ORDER,
    )
    if criteria_result is None:
        raise ValueError(f"Criteria comparisons: {criteria_message}")

    payment_result, payment_message, _ = evaluate_judgment_set(
        state.payment_method_judgments,
        ahp.build_payment_method_matrix,
        ahp.PAYMENT_METHOD_ORDER,
    )
    if payment_result is None:
        raise ValueError(f"Payment-method comparisons: {payment_message}")

    return ConfirmedAHPPreferences(
        preference_message=state.user_message,
        criteria_judgments={
            pair: float(value)
            for pair, value in state.criteria_judgments.items()
            if value is not None
        },
        payment_method_judgments={
            pair: float(value)
            for pair, value in state.payment_method_judgments.items()
            if value is not None
        },
        criteria_consistency=criteria_result,
        payment_method_consistency=payment_result,
    )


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
        height=24 * scale,
        alignment=ft.Alignment.CENTER,
        content=ft.Text(
            "Message saved. Confirm your AHP comparisons below.",
            size=11 * scale,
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
    conversation_history: list[dict],
    response_stale: bool = False,
    desktop: bool = False,
    sending: bool = False,
    list_view: ft.ListView | None = None,
) -> ft.ListView:
    """Render the full conversation history as a chat interface."""
    controls = []

    # Iterate through conversation history in pairs (user, assistant)
    i = 0
    while i < len(conversation_history):
        msg = conversation_history[i]
        if msg.get("role") == "user":
            user_content = msg.get("content", "")
            user_width = min(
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
                    user_content,
                    size=15 * scale,
                    color="#173C15",
                    font_family="Inter",
                ),
            )

            # Check if there's an assistant response next
            assistant_content = None
            is_thinking = False
            if i + 1 < len(conversation_history):
                next_msg = conversation_history[i + 1]
                if next_msg.get("role") == "model":
                    assistant_content = next_msg.get("content", "")
                    i += 1  # Skip the assistant message in next iteration

            # If we're at the end and sending, show thinking indicator
            if i == len(conversation_history) - 1 and sending and assistant_content is None:
                is_thinking = True
                assistant_content = "umAnI AI is thinking..."

            assistant_width = min(
                width * 0.72,
                (500 if desktop else 245) * scale,
            )

            # Build assistant bubble content
            assistant_bubble_content = []
            if assistant_content:
                assistant_bubble_content.append(
                    ft.Text(
                        "umAnI AI",
                        size=14 * scale,
                        color="#043108",
                        font_family="Inter",
                        weight=ft.FontWeight.W_800,
                    ),
                )
                assistant_bubble_content.append(
                    ft.Text(
                        assistant_content,
                        size=15 * scale,
                        color="#173C15",
                        font_family="Inter",
                        italic=is_thinking,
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
                    controls=assistant_bubble_content,
                ),
            )

            # User message row (right-aligned)
            controls.append(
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
            )

            # Assistant message row (left-aligned)
            if assistant_content:
                controls.append(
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
                )
        elif msg.get("role") == "model":
            assistant_content = msg.get("content", "")
            if assistant_content:
                assistant_width = min(
                    width * 0.72,
                    (500 if desktop else 245) * scale,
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
                            ft.Text(
                                "umAnI AI",
                                size=14 * scale,
                                color="#043108",
                                font_family="Inter",
                                weight=ft.FontWeight.W_800,
                            ),
                            ft.Text(
                                assistant_content,
                                size=15 * scale,
                                color="#173C15",
                                font_family="Inter",
                            ),
                        ],
                    ),
                )
                controls.append(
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
                )
        i += 1

    if list_view is None:
        return ft.ListView(
            expand=True,
            spacing=10 * scale,
            padding=ft.Padding.only(top=8 * scale, bottom=8 * scale),
            auto_scroll=True,
            controls=controls,
        )

    list_view.controls = controls
    list_view.spacing = 10 * scale
    list_view.padding = ft.Padding.only(top=8 * scale, bottom=8 * scale)
    list_view.auto_scroll = True
    return list_view


def _build_assistant_bubble_content(
    scale: float,
    *,
    response_stale: bool,
    parsed_preference: ParsedPreference | None,
    gemini_result: GeminiExtractionResult | None = None,
) -> list[ft.Control]:
    controls = [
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
                    label=(
                        "PREVIOUS RESPONSE (OFFLINE)"
                        if gemini_result is not None and gemini_result.is_cached
                        else ("PENDING" if response_stale else ("AI REPLY" if gemini_result else "INTERPRETED"))
                    ),
                ),
            ],
        ),
    ]

    if gemini_result is not None and gemini_result.is_cached and gemini_result.cached_at:
        controls.append(
            ft.Text(
                f"Last updated: {gemini_result.cached_at}",
                size=10 * scale,
                color="#355333",
                font_family="Inter",
                italic=True,
            ),
        )

    if gemini_result is not None:
        controls.append(
            ft.Text(
                gemini_result.assistant_reply,
                size=12 * scale,
                color="#173C15",
                font_family="Inter",
            ),
        )
        return controls

    if parsed_preference is None:
        controls.append(
            ft.Text(
                (
                    "Your message has been updated. New suggestions "
                    "will appear when AI is connected."
                    if response_stale
                    else "Here's what I understood from your message:"
                ),
                size=12 * scale,
                color="#173C15",
                font_family="Inter",
                weight=ft.FontWeight.W_600,
            ),
        )
        return controls

    controls.append(
        ft.Text(
            "Here's what I understood from your message:",
            size=12 * scale,
            color="#173C15",
            font_family="Inter",
            weight=ft.FontWeight.W_600,
        ),
    )

    criteria_items = _format_criteria_preferences(scale, parsed_preference)
    if criteria_items:
        controls.extend(criteria_items)

    payment_items = _format_payment_preferences(scale, parsed_preference)
    if payment_items:
        controls.extend(payment_items)

    confidence_text = (
        f"Criteria confidence: {parsed_preference.criteria_confidence:.0%}  |  "
        f"Payment confidence: {parsed_preference.payment_confidence:.0%}"
    )
    controls.append(
        ft.Text(
            confidence_text,
            size=10 * scale,
            color="#355333",
            font_family="Inter",
            italic=True,
        ),
    )

    return controls


def _format_criteria_preferences(
    scale: float, parsed: ParsedPreference
) -> list[ft.Control]:
    items = []
    template = preference_parser.get_criteria_template(parsed.criteria_template_id)
    if template is None:
        return items

    weight_labels = list(zip(preference_parser.CRITERIA_ORDER, template.weights))
    for criterion_id, weight in weight_labels:
        label = ahp.CRITERIA_LABELS.get(criterion_id, criterion_id)
        pct = weight * 100
        items.append(
            ft.Row(
                spacing=6 * scale,
                controls=[
                    ft.Icon(
                        ft.Icons.CHECK_CIRCLE,
                        size=14 * scale,
                        color="#168328",
                    ),
                    ft.Text(
                        f"{label}: {pct:.1f}%",
                        size=12 * scale,
                        color="#173C15",
                        font_family="Inter",
                    ),
                ],
            )
        )
    return items


def _format_payment_preferences(
    scale: float, parsed: ParsedPreference
) -> list[ft.Control]:
    items = []
    template = preference_parser.get_payment_template(parsed.payment_template_id)
    if template is None:
        return items

    weight_labels = list(zip(preference_parser.PAYMENT_METHOD_ORDER, template.weights))
    for method_id, weight in weight_labels:
        label = ahp.PAYMENT_METHOD_LABELS.get(method_id, method_id)
        pct = weight * 100
        items.append(
            ft.Row(
                spacing=6 * scale,
                controls=[
                    ft.Icon(
                        ft.Icons.CHECK_CIRCLE,
                        size=14 * scale,
                        color="#168328",
                    ),
                    ft.Text(
                        f"{label}: {pct:.1f}%",
                        size=12 * scale,
                        color="#173C15",
                        font_family="Inter",
                    ),
                ],
            )
        )
    return items

def _judgment_pair_control(
    scale: float,
    *,
    key_prefix: str,
    pair: tuple[str, str],
    labels: dict[str, str],
    current_value: float | None,
    on_select: Callable[[tuple[str, str], float | None], None],
) -> ft.Container:
    left_id, right_id = pair
    left_label = labels[left_id]
    right_label = labels[right_id]

    def handle_select(event: ft.ControlEvent) -> None:
        selected_key = getattr(event.control, "value", None)
        if selected_key is None:
            selected_key = getattr(event, "data", None)
        on_select(pair, SAATY_VALUES_BY_KEY.get(selected_key))

    return ft.Container(
        bgcolor="#FFFFFF",
        border_radius=18 * scale,
        padding=ft.Padding.symmetric(
            horizontal=12 * scale,
            vertical=8 * scale,
        ),
        shadow=shadow(scale, blur=4, offset_y=2),
        content=ft.Column(
            spacing=4 * scale,
            controls=[
                ft.Text(
                    f"{left_label} vs {right_label}",
                    size=12 * scale,
                    color="#043108",
                    font_family="Inter",
                    weight=ft.FontWeight.W_800,
                ),
                ft.Dropdown(
                    key=f"{key_prefix}:{left_id}:{right_id}",
                    value=saaty_key_for_value(current_value),
                    hint_text="Select 1–9 or 1/2–1/9",
                    options=saaty_dropdown_options(left_label, right_label),
                    enable_search=False,
                    dense=True,
                    text_size=11 * scale,
                    color="#043108",
                    bgcolor="#F6F9F3",
                    border_radius=12 * scale,
                    on_select=handle_select,
                ),
                ft.Text(
                    saaty_meaning_text(left_label, right_label, current_value),
                    size=10 * scale,
                    color="#31562C",
                    font_family="Inter",
                    max_lines=2,
                ),
            ],
        ),
    )


def _consistency_status_banner(
    scale: float,
    *,
    title: str,
    result: ahp.AHPWeightResult | None,
    message: str,
    is_valid: bool,
    labels: dict[str, str],
) -> ft.Container:
    if is_valid:
        bgcolor = "#E7EFDF"
        text_color = "#173C15"
    elif result is not None and not result.passes_consistency:
        bgcolor = "#FCE8E6"
        text_color = "#7F1D1D"
    else:
        bgcolor = "#EEF1EC"
        text_color = "#355333"

    details = []
    if result is not None and is_valid:
        weights_summary = " · ".join(
            f"{labels[identifier]}: {weight * 100:.1f}%"
            for identifier, weight in zip(result.order, result.priorities)
        )
        details.append(
            ft.Text(
                weights_summary,
                size=10 * scale,
                color=text_color,
                font_family="Inter",
                weight=ft.FontWeight.W_600,
            )
        )

    return ft.Container(
        bgcolor=bgcolor,
        border_radius=14 * scale,
        padding=ft.Padding.symmetric(
            horizontal=10 * scale,
            vertical=7 * scale,
        ),
        content=ft.Column(
            spacing=2 * scale,
            controls=[
                ft.Text(
                    f"{title}: {message}",
                    size=11 * scale,
                    color=text_color,
                    font_family="Inter",
                    weight=ft.FontWeight.W_700,
                ),
                *details,
            ],
        ),
    )


def _format_ai_preferences_for_display(extracted: ExtractedPreferences) -> list[ft.Control]:
    """Format AI-extracted preferences as human-readable bullet points (legacy function for backward compatibility)."""
    controls = []

    # Criteria preferences
    criteria_labels = {
        "offered_price": "Offered Price",
        "payment_reliability": "Payment Reliability",
        "buyer_reputation": "Buyer Reputation",
        "distance_to_buyer": "Distance to Buyer",
        "organic_certification": "Organic Certification",
        "crop_quality": "Crop Quality",
        "harvest_timing": "Harvest Timing",
        "contract_flexibility": "Contract Flexibility",
        "market_access": "Market Access",
        "input_supply": "Input Supply",
        "technical_support": "Technical Support",
        "post_harvest_services": "Post-Harvest Services",
    }

    direction_labels = {
        "GREATER": "higher/better",
        "LESS": "lower/less",
        "EQUAL": "equal",
    }

    intensity_labels = {
        "SLIGHT": "slightly",
        "MODERATE": "moderately",
        "STRONG": "strongly",
        "VERY_STRONG": "very strongly",
        "UNSPECIFIED": "",
    }

    for key, label in criteria_labels.items():
        val = extracted.criteria.get(key)
        if val is not None and val.type != "NONE" and val.direction:
            intensity = intensity_labels.get(val.intensity, "")
            direction = direction_labels.get(val.direction, val.direction.lower())
            related = ""
            if val.related_to:
                related_label = criteria_labels.get(val.related_to, val.related_to)
                related = f" (vs {related_label})"
            text = f"\u2022 {label}: prefer {direction} {intensity}{related}".strip()
            controls.append(
                ft.Text(
                    text,
                    size=11,
                    color="#173C15",
                    font_family="Inter",
                )
            )

    # Payment method preferences
    payment_labels = {
        "cash_upon_weighing": "Cash Upon Weighing",
        "bank_transfer": "Bank Transfer",
        "cash_on_delivery": "Cash on Delivery",
    }

    for key, label in payment_labels.items():
        val = extracted.payment_methods.get(key)
        if val is not None and val.type != "NONE" and val.direction:
            intensity = intensity_labels.get(val.intensity, "")
            direction = direction_labels.get(val.direction, val.direction.lower())
            text = f"\u2022 {label}: prefer {direction} {intensity}".strip()
            controls.append(
                ft.Text(
                    text,
                    size=11,
                    color="#173C15",
                    font_family="Inter",
                )
            )

    # Restrictions
    for restriction in extracted.restrictions:
        if restriction.type == "DISTANCE_CAP":
            controls.append(
                ft.Text(
                    f"\u2022 Maximum distance: {restriction.value_km:.0f} km",
                    size=11,
                    color="#173C15",
                    font_family="Inter",
                )
            )
        elif restriction.type == "PAYMENT_EXCLUSION":
            payment_label = payment_labels.get(restriction.method, restriction.method)
            controls.append(
                ft.Text(
                    f"\u2022 Exclude payment: {payment_label}",
                    size=11,
                    color="#173C15",
                    font_family="Inter",
                )
            )

    # Negations
    for negation in extracted.negations:
        payment_label = payment_labels.get(negation.method, negation.method)
        controls.append(
            ft.Text(
                f"\u2022 Do not want: {payment_label}",
                size=11,
                color="#173C15",
                font_family="Inter",
            )
        )

    # Acceptances
    for acceptance in extracted.acceptances:
        payment_label = payment_labels.get(acceptance.method, acceptance.method)
        controls.append(
            ft.Text(
                f"\u2022 Accept: {payment_label}",
                size=11,
                color="#173C15",
                font_family="Inter",
            )
        )

    if not controls:
        controls.append(
            ft.Text(
                "No specific preferences detected yet.",
                size=11,
                color="#173C15",
                font_family="Inter",
                italic=True,
            )
        )

    return controls


def _build_category_card(category_name: str, items: list[str], scale: float) -> ft.Container:
    """Build a category card with title and preference items."""
    item_controls = [
        ft.Text(
            item,
            size=11,
            color="#173C15",
            font_family="Inter",
        )
        for item in items
    ]

    return ft.Container(
        bgcolor="#FFFFFF",
        border_radius=14 * scale,
        padding=12 * scale,
        content=ft.Column(
            spacing=6 * scale,
            controls=[
                ft.Text(
                    category_name,
                    size=13 * scale,
                    color="#043108",
                    font_family="Inter",
                    weight=ft.FontWeight.W_700,
                ),
                ft.Container(
                    content=ft.Column(
                        spacing=3 * scale,
                        controls=item_controls,
                    ),
                    padding=ft.Padding.only(left=8 * scale),
                ),
            ],
        ),
    )


def _format_preferences_by_category(extracted: ExtractedPreferences, scale: float) -> list[ft.Control]:
    """Format AI-extracted preferences into three farmer-friendly categories:
    1. Offered Price
    2. Payment Conditions
    3. Geographic Distance
    """
    controls = []

    # Category 1: Offered Price
    # Maps from: offered_price, crop_quality
    offered_price_items = []

    # offered_price
    val = extracted.criteria.get("offered_price")
    if val is not None and val.type != "NONE" and val.direction:
        direction_labels = {"GREATER": "higher", "LESS": "lower", "EQUAL": "equal"}
        intensity_labels = {"SLIGHT": "slightly", "MODERATE": "moderately", "STRONG": "strongly", "VERY_STRONG": "very strongly", "UNSPECIFIED": ""}
        intensity = intensity_labels.get(val.intensity, "")
        direction = direction_labels.get(val.direction, val.direction.lower())
        text = f"Prefer {direction} price {intensity}".strip()
        offered_price_items.append(text)

    # crop_quality (maps to offered_price in AHP)
    val = extracted.criteria.get("crop_quality")
    if val is not None and val.type != "NONE" and val.direction:
        direction_labels = {"GREATER": "higher", "LESS": "lower", "EQUAL": "equal"}
        intensity_labels = {"SLIGHT": "slightly", "MODERATE": "moderately", "STRONG": "strongly", "VERY_STRONG": "very strongly", "UNSPECIFIED": ""}
        intensity = intensity_labels.get(val.intensity, "")
        direction = direction_labels.get(val.direction, val.direction.lower())
        text = f"Prefer {direction} crop quality {intensity}".strip()
        offered_price_items.append(text)

    if offered_price_items:
        controls.append(_build_category_card("Offered Price", offered_price_items, scale))

    # Category 2: Payment Conditions
    # Maps from: payment_reliability, buyer_reputation, organic_certification, contract_flexibility,
    #            input_supply, technical_support, post_harvest_services, plus payment methods
    payment_condition_items = []

    criteria_to_payment = [
        "payment_reliability", "buyer_reputation", "organic_certification",
        "contract_flexibility", "input_supply", "technical_support", "post_harvest_services"
    ]

    criteria_labels = {
        "payment_reliability": "Payment reliability",
        "buyer_reputation": "Buyer reputation",
        "organic_certification": "Organic certification",
        "contract_flexibility": "Contract flexibility",
        "input_supply": "Input supply",
        "technical_support": "Technical support",
        "post_harvest_services": "Post-harvest services",
    }

    direction_labels = {"GREATER": "higher", "LESS": "lower", "EQUAL": "equal"}
    intensity_labels = {"SLIGHT": "slightly", "MODERATE": "moderately", "STRONG": "strongly", "VERY_STRONG": "very strongly", "UNSPECIFIED": ""}

    for key in criteria_to_payment:
        val = extracted.criteria.get(key)
        if val is not None and val.type != "NONE" and val.direction:
            label = criteria_labels.get(key, key)
            intensity = intensity_labels.get(val.intensity, "")
            direction = direction_labels.get(val.direction, val.direction.lower())
            text = f"Prefer {direction} {label} {intensity}".strip()
            payment_condition_items.append(text)

    # Payment methods
    payment_labels = {
        "cash_upon_weighing": "Cash Upon Weighing",
        "bank_transfer": "Bank Transfer",
        "cash_on_delivery": "Cash on Delivery",
    }

    for key, label in payment_labels.items():
        val = extracted.payment_methods.get(key)
        if val is not None and val.type != "NONE" and val.direction:
            intensity = intensity_labels.get(val.intensity, "")
            direction = direction_labels.get(val.direction, val.direction.lower())
            text = f"Prefer {direction} {label} {intensity}".strip()
            payment_condition_items.append(text)

    # Acceptances (explicit acceptance of payment method)
    for acceptance in extracted.acceptances:
        payment_label = payment_labels.get(acceptance.method, acceptance.method)
        payment_condition_items.append(f"Accept: {payment_label}")

    # Negations (explicit rejection of payment method)
    for negation in extracted.negations:
        payment_label = payment_labels.get(negation.method, negation.method)
        payment_condition_items.append(f"Do not want: {payment_label}")

    if payment_condition_items:
        controls.append(_build_category_card("Payment Conditions", payment_condition_items, scale))

    # Category 3: Geographic Distance
    # Maps from: distance_to_buyer, harvest_timing, market_access
    geographic_distance_items = []

    geo_criteria = [
        ("distance_to_buyer", "Distance to buyer"),
        ("harvest_timing", "Harvest timing"),
        ("market_access", "Market access"),
    ]

    for key, label in geo_criteria:
        val = extracted.criteria.get(key)
        if val is not None and val.type != "NONE" and val.direction:
            intensity = intensity_labels.get(val.intensity, "")
            direction = direction_labels.get(val.direction, val.direction.lower())
            text = f"Prefer {direction} {label} {intensity}".strip()
            geographic_distance_items.append(text)

    # Distance cap restriction
    for restriction in extracted.restrictions:
        if restriction.type == "DISTANCE_CAP":
            geographic_distance_items.append(f"Maximum distance: {restriction.value_km:.0f} km")

    if geographic_distance_items:
        controls.append(_build_category_card("Geographic Distance", geographic_distance_items, scale))

    if not controls:
        controls.append(
            ft.Container(
                bgcolor="#FFFFFF",
                border_radius=14 * scale,
                padding=12 * scale,
                content=ft.Text(
                    "No specific preferences detected yet.",
                    size=11,
                    color="#173C15",
                    font_family="Inter",
                    italic=True,
                ),
            )
        )

    return controls
    #            input_supply, technical_support, post_harvest_services, plus payment methods
    payment_condition_items = []

    criteria_to_payment = [
        "payment_reliability", "buyer_reputation", "organic_certification",
        "contract_flexibility", "input_supply", "technical_support", "post_harvest_services"
    ]

    criteria_labels = {
        "payment_reliability": "Payment reliability",
        "buyer_reputation": "Buyer reputation",
        "organic_certification": "Organic certification",
        "contract_flexibility": "Contract flexibility",
        "input_supply": "Input supply",
        "technical_support": "Technical support",
        "post_harvest_services": "Post-harvest services",
    }

    direction_labels = {"GREATER": "higher", "LESS": "lower", "EQUAL": "equal"}
    intensity_labels = {"SLIGHT": "slightly", "MODERATE": "moderately", "STRONG": "strongly", "VERY_STRONG": "very strongly", "UNSPECIFIED": ""}

    for key in criteria_to_payment:
        val = extracted.criteria.get(key)
        if val is not None and val.type != "NONE" and val.direction:
            label = criteria_labels.get(key, key)
            intensity = intensity_labels.get(val.intensity, "")
            direction = direction_labels.get(val.direction, val.direction.lower())
            text = f"Prefer {direction} {label} {intensity}".strip()
            payment_condition_items.append(text)

    # Payment methods
    payment_labels = {
        "cash_upon_weighing": "Cash Upon Weighing",
        "bank_transfer": "Bank Transfer",
        "cash_on_delivery": "Cash on Delivery",
    }

    for key, label in payment_labels.items():
        val = extracted.payment_methods.get(key)
        if val is not None and val.type != "NONE" and val.direction:
            intensity = intensity_labels.get(val.intensity, "")
            direction = direction_labels.get(val.direction, val.direction.lower())
            text = f"Prefer {direction} {label} {intensity}".strip()
            payment_condition_items.append(text)

    # Acceptances (explicit acceptance of payment method)
    for acceptance in extracted.acceptances:
        payment_label = payment_labels.get(acceptance.method, acceptance.method)
        payment_condition_items.append(f"Accept: {payment_label}")

    # Negations (explicit rejection of payment method)
    for negation in extracted.negations:
        payment_label = payment_labels.get(negation.method, negation.method)
        payment_condition_items.append(f"Do not want: {payment_label}")

    if payment_condition_items:
        controls.append(_build_category_card("Payment Conditions", payment_condition_items, scale))

    # Category 3: Geographic Distance
    # Maps from: distance_to_buyer, harvest_timing, market_access
    geographic_distance_items = []

    geo_criteria = [
        ("distance_to_buyer", "Distance to buyer"),
        ("harvest_timing", "Harvest timing"),
        ("market_access", "Market access"),
    ]

    for key, label in geo_criteria:
        val = extracted.criteria.get(key)
        if val is not None and val.type != "NONE" and val.direction:
            intensity = intensity_labels.get(val.intensity, "")
            direction = direction_labels.get(val.direction, val.direction.lower())
            text = f"Prefer {direction} {label} {intensity}".strip()
            geographic_distance_items.append(text)

    # Distance cap restriction
    for restriction in extracted.restrictions:
        if restriction.type == "DISTANCE_CAP":
            geographic_distance_items.append(f"Maximum distance: {restriction.value_km:.0f} km")

    if geographic_distance_items:
        controls.append(_build_category_card("Geographic Distance", geographic_distance_items, scale))

    if not controls:
        controls.append(
            ft.Container(
                bgcolor="#FFFFFF",
                border_radius=14 * scale,
                padding=12 * scale,
                content=ft.Text(
                    "No specific preferences detected yet.",
                    size=11,
                    color="#173C15",
                    font_family="Inter",
                    italic=True,
                ),
            )
        )

    return controls


def _build_category_card(category_name: str, items: list[str], scale: float) -> ft.Container:
    """Build a category card with title and preference items."""
    item_controls = [
        ft.Text(
            item,
            size=11,
            color="#173C15",
            font_family="Inter",
        )
        for item in items
    ]

    return ft.Container(
        bgcolor="#FFFFFF",
        border_radius=14 * scale,
        padding=12 * scale,
        content=ft.Column(
            spacing=6 * scale,
            controls=[
                ft.Text(
                    category_name,
                    size=13 * scale,
                    color="#043108",
                    font_family="Inter",
                    weight=ft.FontWeight.W_700,
                ),
                ft.Container(
                    content=ft.Column(
                        spacing=3 * scale,
                        controls=item_controls,
                    ),
                    padding=ft.Padding.only(left=8 * scale),
                ),
            ],
        ),
    )


def _format_interview_answers_for_display(
    interview_state: InterviewState,
    scale: float,
    width: float,
) -> list[ft.Control]:
    """Format the 6 validated interview answers into farmer-friendly review cards."""
    intensity_labels = {
        "EQUAL": "Equal",
        "SLIGHT": "Slightly",
        "MODERATE": "Moderately",
        "STRONG": "Strongly",
        "VERY_STRONG": "Very strongly",
        "EXTREME": "Extremely",
    }
    criteria_items: list[str] = []
    payment_items: list[str] = []
    for question in INTERVIEW_QUESTIONS:
        ans = interview_state.answers.get(question["id"])
        if ans is None:
            continue
        left_label = question["left_label"]
        right_label = question["right_label"]
        if ans.direction == "EQUAL" or ans.intensity == "EQUAL":
            summary = f"{left_label} and {right_label}: Equally preferred"
        elif ans.direction == "LEFT":
            strength = intensity_labels.get(ans.intensity, ans.intensity)
            summary = f"{left_label} over {right_label} ({strength})"
        else:
            strength = intensity_labels.get(ans.intensity, ans.intensity)
            summary = f"{right_label} over {left_label} ({strength})"
        if question["layer"] == "criteria":
            criteria_items.append(summary)
        else:
            payment_items.append(summary)

    controls: list[ft.Control] = []
    if criteria_items:
        controls.append(_build_category_card("Selling Criteria Priorities", criteria_items, scale))
    if payment_items:
        controls.append(_build_category_card("Payment Method Priorities", payment_items, scale))

    if len(controls) == 2 and width >= 560 * scale:
        card_width = (width - 8 * scale) / 2
        for control in controls:
            control.width = card_width
        return [
            ft.Row(
                width=width,
                spacing=8 * scale,
                vertical_alignment=ft.CrossAxisAlignment.START,
                controls=controls,
            )
        ]

    for control in controls:
        control.width = width
    return controls


def preference_confirmation_card(
    scale: float,
    *,
    width: float,
    height: float,
    state: AssistantFormState | None = None,
) -> ft.Container:
    """Farmer-friendly confirmation card showing preferences in three categories:
    1. Offered Price
    2. Payment Conditions
    3. Geographic Distance
    """
    form_state = state or AssistantFormState()

    # Check if AI preferences are available
    ai_criteria_judgments = None
    ai_payment_judgments = None
    ai_criteria_template_id = None
    ai_payment_template_id = None
    ai_preferences_ready = False

    interview_ready = (
        form_state.interview_state is not None
        and form_state.interview_state.is_complete()
        and form_state.interview_state.completed
    )
    if interview_ready:
        ai_preferences_ready = True
    elif form_state.gemini_result is not None:
        ai_criteria_judgments, ai_payment_judgments, ai_criteria_template_id, ai_payment_template_id = _prepare_ahp_from_ai_preferences(form_state)
        # Preferences are ready only when BOTH judgments AND template matches exist
        if (ai_criteria_judgments is not None and ai_payment_judgments is not None
            and ai_criteria_template_id is not None and ai_payment_template_id is not None):
            ai_preferences_ready = True

    message_preview = (
        [
            ft.Container(
                bgcolor="#EEF1EC",
                border_radius=14 * scale,
                padding=ft.Padding.symmetric(
                    horizontal=10 * scale,
                    vertical=7 * scale,
                ),
                content=ft.Text(
                    f'Your message: "{form_state.user_message}"',
                    size=10 * scale,
                    color="#355333",
                    font_family="Inter",
                    italic=True,
                ),
            )
        ]
        if form_state.user_message
        else []
    )

    # AI preferences banner - farmer-friendly
    ai_banner = []
    interview_warning_controls: list[ft.Control] = []
    consistency_issues = _preference_consistency_issues(form_state)
    consistency_warning_controls: list[ft.Control] = []
    if consistency_issues:
        consistency_warning_controls = [
            ft.Container(
                bgcolor="#FFF3E0",
                border_radius=12 * scale,
                padding=ft.Padding.symmetric(
                    horizontal=10 * scale,
                    vertical=7 * scale,
                ),
                content=ft.Text(
                    "You can continue to view buyers, but a definitive ranking "
                    "requires both preference sets to pass the consistency "
                    "check (CR <= 0.10). "
                    + " ".join(consistency_issues),
                    size=10 * scale,
                    color="#8A3B00",
                    font_family="Inter",
                ),
            )
        ]
    if interview_ready and form_state.interview_warning:
        interview_warning_controls = [
            ft.Container(
                bgcolor="#FFF3E0",
                border_radius=12 * scale,
                padding=ft.Padding.symmetric(
                    horizontal=10 * scale,
                    vertical=7 * scale,
                ),
                content=ft.Text(
                    f"{form_state.interview_warning} "
                    "Your answers can still be used if the AHP consistency check passes.",
                    size=10 * scale,
                    color="#8A3B00",
                    font_family="Inter",
                ),
            )
        ]
    if ai_preferences_ready:
        ai_banner = [
            ft.Container(
                bgcolor="#E7EFDF",
                border_radius=14 * scale,
                padding=ft.Padding.symmetric(
                    horizontal=12 * scale,
                    vertical=8 * scale,
                ),
                content=ft.Column(
                    spacing=4 * scale,
                    controls=[
                        ft.Row(
                            spacing=8 * scale,
                            controls=[
                                ft.Icon(ft.Icons.AUTO_AWESOME, size=18 * scale, color="#265304"),
                                ft.Text(
                                    "Your preferences are ready for review",
                                    size=12 * scale,
                                    color="#265304",
                                    font_family="Inter",
                                    weight=ft.FontWeight.W_700,
                                ),
                            ],
                        ),
                        ft.Text(
                            "Review the three categories below. Confirm Preferences "
                            "continues to the buyer list; a definitive ranking "
                            "requires both consistency checks to pass.",
                            size=10 * scale,
                            color="#355333",
                            font_family="Inter",
                            italic=True,
                        ),
                    ],
                ),
            )
        ]
    else:
        ai_banner = [
            ft.Container(
                bgcolor="#FFF3E0",
                border_radius=14 * scale,
                padding=ft.Padding.symmetric(
                    horizontal=12 * scale,
                    vertical=8 * scale,
                ),
                content=ft.Column(
                    spacing=4 * scale,
                    controls=[
                        ft.Row(
                            spacing=8 * scale,
                            controls=[
                                ft.Icon(ft.Icons.WARNING_AMBER, size=18 * scale, color="#E65100"),
                                ft.Text(
                                    "Some preferences need clarification",
                                    size=12 * scale,
                                    color="#E65100",
                                    font_family="Inter",
                                    weight=ft.FontWeight.W_700,
                                ),
                            ],
                        ),
                        ft.Text(
                            "Not all preferences could be matched. You can edit your message or tap Confirm to proceed anyway.",
                            size=10 * scale,
                            color="#BF360C",
                            font_family="Inter",
                            italic=True,
                        ),
                    ],
                ),
            )
        ]

    # Extracted preferences display - grouped by three categories
    extracted_controls = []
    # Use accumulated preferences if available, otherwise fall back to latest Gemini result
    if interview_ready and form_state.interview_state is not None:
        extracted_controls = _format_interview_answers_for_display(
            form_state.interview_state,
            scale,
            width - 32 * scale,
        )
    else:
        display_extracted = form_state.accumulated_extracted or (form_state.gemini_result.extracted if form_state.gemini_result else None)
        if display_extracted is not None:
            extracted_controls = _format_preferences_by_category(display_extracted, scale)

    return ft.Container(
        width=width,
        height=height,
        bgcolor="#D9D9D9",
        border_radius=36 * scale,
        padding=16 * scale,
        shadow=shadow(scale),
        content=ft.Column(
            spacing=8 * scale,
            scroll=ft.ScrollMode.AUTO,
            controls=[
                ft.Row(
                    spacing=10 * scale,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    controls=[
                        ft.Icon(
                            ft.Icons.CHECK_CIRCLE_OUTLINE,
                            size=22 * scale,
                            color="#347500",
                        ),
                        ft.Text(
                            "Review Your Preferences",
                            size=18 * scale,
                            color="#043108",
                            font_family="Inter",
                            weight=ft.FontWeight.W_800,
                            no_wrap=True,
                        ),
                    ],
                ),
                *ai_banner,
                *interview_warning_controls,
                *consistency_warning_controls,
                *message_preview,
                *extracted_controls,
            ],
        ),
    )


def _build_interview_question_card(
    scale: float,
    *,
    width: float,
    question: dict,
    current_answer: InterviewAnswer | None,
    on_select: Callable[[str, str, str], None],
) -> ft.Container:
    """Build a single interview question card with direction and intensity selection."""
    left_label = question["left_label"]
    right_label = question["right_label"]
    question_id = question["id"]

    # Direction options
    direction_options = [
        ft.dropdown.Option(key="LEFT", text=f"{left_label} is more important"),
        ft.dropdown.Option(key="RIGHT", text=f"{right_label} is more important"),
        ft.dropdown.Option(key="EQUAL", text="Both are equally important"),
    ]

    # Intensity options (only shown when direction is not EQUAL)
    intensity_options = [
        ft.dropdown.Option(key="SLIGHT", text="Slightly"),
        ft.dropdown.Option(key="MODERATE", text="Moderately"),
        ft.dropdown.Option(key="STRONG", text="Strongly"),
        ft.dropdown.Option(key="VERY_STRONG", text="Very Strongly"),
        ft.dropdown.Option(key="EXTREME", text="Extremely"),
    ]

    current_direction = current_answer.direction if current_answer else None
    current_intensity = current_answer.intensity if current_answer else None

    def on_direction_change(e: ft.ControlEvent) -> None:
        selected = e.control.value
        # When direction changes to EQUAL, intensity becomes EQUAL
        if selected == "EQUAL":
            on_select(question_id, "EQUAL", "EQUAL")
        else:
            # Keep current intensity or default to SLIGHT
            intensity = current_intensity if current_intensity and current_intensity != "EQUAL" else "SLIGHT"
            on_select(question_id, selected, intensity)

    def on_intensity_change(e: ft.ControlEvent) -> None:
        selected = e.control.value
        on_select(question_id, current_direction or "LEFT", selected)

    # Show intensity dropdown only when direction is not EQUAL
    show_intensity = current_direction and current_direction != "EQUAL"

    return ft.Container(
        width=width,
        bgcolor="#FFFFFF",
        border_radius=18 * scale,
        padding=ft.Padding.symmetric(horizontal=16 * scale, vertical=14 * scale),
        shadow=ft.BoxShadow(
            color=ft.Colors.with_opacity(0.15, ft.Colors.BLACK),
            blur_radius=8 * scale,
            offset=ft.Offset(0, 4 * scale),
        ),
        content=ft.Column(
            width=width - 32 * scale,
            spacing=12 * scale,
            controls=[
                ft.Text(
                    "Which is more important to you?",
                    size=11 * scale,
                    color="#355333",
                    font_family="Inter",
                    weight=ft.FontWeight.W_500,
                ),
                ft.Dropdown(
                    key=f"direction_{question_id}",
                    width=width - 32 * scale,
                    value=current_direction,
                    hint_text="Select direction",
                    options=direction_options,
                    enable_search=False,
                    dense=True,
                    text_size=12 * scale,
                    color="#043108",
                    bgcolor="#F6F9F3",
                    border_radius=10 * scale,
                    on_select=on_direction_change,
                ),
                ft.Container(
                    visible=show_intensity,
                    content=ft.Column(
                        width=width - 32 * scale,
                        spacing=6 * scale,
                        controls=[
                            ft.Text(
                                "How much more important?",
                                size=11 * scale,
                                color="#355333",
                                font_family="Inter",
                                weight=ft.FontWeight.W_500,
                            ),
                            ft.Dropdown(
                                key=f"intensity_{question_id}",
                                width=width - 32 * scale,
                                value=current_intensity,
                                hint_text="Select intensity",
                                options=intensity_options,
                                enable_search=False,
                                dense=True,
                                text_size=12 * scale,
                                color="#043108",
                                bgcolor="#F6F9F3",
                                border_radius=10 * scale,
                                on_select=on_intensity_change,
                            ),
                        ],
                    ),
                ),
            ],
        ),
    )


def _build_interview_progress_bar(scale: float, completed: int, total: int) -> ft.Container:
    """Build a progress indicator showing interview completion."""
    progress = completed / total
    return ft.Container(
        content=ft.Column(
            spacing=6 * scale,
            controls=[
                ft.Row(
                    spacing=8 * scale,
                    controls=[
                        ft.Text(
                            f"Progress: {completed}/{total} questions",
                            size=11 * scale,
                            color="#355333",
                            font_family="Inter",
                            weight=ft.FontWeight.W_600,
                        ),
                        ft.Container(expand=True),
                        ft.Text(
                            f"{int(progress * 100)}%",
                            size=11 * scale,
                            color="#265304",
                            font_family="Inter",
                            weight=ft.FontWeight.W_700,
                        ),
                    ],
                ),
                ft.Container(
                    height=6 * scale,
                    bgcolor="#E0E8D8",
                    border_radius=3 * scale,
                    content=ft.Container(
                        width=300 * scale * progress,
                        bgcolor="#265304",
                        border_radius=3 * scale,
                    ),
                ),
            ],
        ),
    )


def interview_card(
    scale: float,
    *,
    width: float,
    height: float,
    state: AssistantFormState,
    interview_state: InterviewState,
    on_answer: Callable[[str, str | None, str | None, str | None], None],
    on_back: Callable[[ft.ControlEvent], None],
    on_previous: Callable[[ft.ControlEvent], None] | None = None,
    on_next: Callable[[ft.ControlEvent], None] | None = None,
    on_edit_interview: Callable[[ft.ControlEvent], None] | None = None,
) -> ft.Container:
    """Render the guided interview UI - one question at a time.

    The farmer can answer by typing a natural-language response (routed to
    Gemini) or by selecting direction/intensity from the dropdown controls.
    Previous/Next navigate between questions; Next is disabled while the
    current question is unanswered.
    """
    total_questions = len(INTERVIEW_QUESTIONS)

    # Clamp display index to valid range
    display_index = max(0, min(state.interview_display_index, total_questions - 1))
    current_question = INTERVIEW_QUESTIONS[display_index]
    current_question_index = display_index
    current_answer = interview_state.answers.get(current_question["id"])
    completed_count = len(interview_state.answers)

    def handle_direction_change(question_id: str, direction: str, intensity: str) -> None:
        on_answer(question_id, direction, intensity, None)

    def handle_text_answer(text_value: str) -> None:
        text_value = (text_value or "").strip()
        if not text_value:
            return
        on_answer(current_question["id"], None, None, text_value)

    # Natural-language text input field (created as a variable so the Send
    # button can read its value)
    answer_field = ft.TextField(
        value=current_answer.intensity if current_answer else "",
        expand=True,
        hint_text=(
            "e.g. \"Price is more important than distance\""
            if not current_answer
            else f"Answered: {current_answer.direction} / {current_answer.intensity}"
        ),
        hint_style=ft.TextStyle(
            size=11 * scale,
            color="#5E6C5F",
            font_family="Inter",
        ),
        text_style=ft.TextStyle(
            size=12 * scale,
            color="#043108",
            font_family="Inter",
        ),
        cursor_color="#336A09",
        border=ft.InputBorder.NONE,
        content_padding=0,
        filled=False,
        dense=True,
        on_submit=lambda e: handle_text_answer(e.control.value),
        on_change=lambda e: None,
    )

    return ft.Container(
        width=width,
        height=height,
        bgcolor="#D9D9D9",
        border_radius=36 * scale,
        padding=16 * scale,
        shadow=ft.BoxShadow(
            color=ft.Colors.with_opacity(0.25, ft.Colors.BLACK),
            blur_radius=12 * scale,
            offset=ft.Offset(0, 6 * scale),
        ),
        content=ft.Column(
            spacing=12 * scale,
            scroll=ft.ScrollMode.AUTO,
            horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
            controls=[
                ft.Row(
                    spacing=10 * scale,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    controls=[
                        ft.IconButton(
                            icon=ft.Icons.ARROW_BACK,
                            icon_size=22 * scale,
                            icon_color="#043108",
                            on_click=on_back,
                            tooltip="Back to previous screen",
                        ),
                        ft.IconButton(
                            icon=ft.Icons.EDIT,
                            icon_size=22 * scale,
                            icon_color="#043108",
                            on_click=on_edit_interview,
                            tooltip="Edit this answer",
                        ),
                        ft.Text(
                            "Guided Interview",
                            size=18 * scale,
                            color="#043108",
                            font_family="Inter",
                            weight=ft.FontWeight.W_800,
                        ),
                        ft.Container(expand=True),
                        ft.Container(
                            bgcolor="#265304",
                            border_radius=12 * scale,
                            padding=ft.Padding.symmetric(horizontal=8 * scale, vertical=4 * scale),
                            content=ft.Text(
                                "AI-Powered",
                                size=10 * scale,
                                color="#FFFFFF",
                                font_family="Inter",
                                weight=ft.FontWeight.W_600,
                            ),
                        ),
                    ],
                ),
                ft.Text(
                    "I'll ask you 6 simple questions to understand your buyer preferences precisely.",
                    size=12 * scale,
                    color="#1F3E1A",
                    font_family="Inter",
                ),
                _build_interview_progress_bar(scale, completed_count, total_questions),
                ft.Container(height=8 * scale),
                # Question card: text input (primary) + dropdowns (optional)
                ft.Container(
                    width=width - 32 * scale,
                    bgcolor="#FFFFFF",
                    border_radius=18 * scale,
                    padding=ft.Padding.symmetric(horizontal=16 * scale, vertical=14 * scale),
                    shadow=ft.BoxShadow(
                        color=ft.Colors.with_opacity(0.15, ft.Colors.BLACK),
                        blur_radius=8 * scale,
                        offset=ft.Offset(0, 4 * scale),
                    ),
                    content=ft.Column(
                        spacing=12 * scale,
                        controls=[
                            ft.Row(
                                spacing=8 * scale,
                                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                                controls=[
                                    ft.Container(
                                        bgcolor="#E7EFDF",
                                        border_radius=20 * scale,
                                        padding=ft.Padding.symmetric(horizontal=10 * scale, vertical=4 * scale),
                                        content=ft.Text(
                                            f"Question {current_question_index + 1} of {total_questions}",
                                            size=11 * scale,
                                            color="#265304",
                                            font_family="Inter",
                                            weight=ft.FontWeight.W_700,
                                        ),
                                    ),
                                    ft.Container(expand=True),
                                    ft.Icon(ft.Icons.AUTO_AWESOME, size=16 * scale, color="#265304"),
                                ],
                            ),
                            ft.Text(
                                current_question["question"],
                                size=13 * scale,
                                color="#043108",
                                font_family="Inter",
                                weight=ft.FontWeight.W_600,
                            ),
                            ft.Container(height=6 * scale),
                            # Natural-language text input (primary answer method)
                            ft.Text(
                                "Your answer (type in your own words):",
                                size=11 * scale,
                                color="#355333",
                                font_family="Inter",
                                weight=ft.FontWeight.W_500,
                            ),
                            ft.Container(
                                bgcolor="#FFFFFF",
                                border_radius=12 * scale,
                                padding=ft.Padding.symmetric(horizontal=10 * scale, vertical=2 * scale),
                                shadow=ft.BoxShadow(
                                    color=ft.Colors.with_opacity(0.1, ft.Colors.BLACK),
                                    blur_radius=4 * scale,
                                    offset=ft.Offset(0, 2 * scale),
                                ),
                                content=ft.Row(
                                    spacing=8 * scale,
                                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                                    controls=[
                                        answer_field,
                                        ft.Container(
                                            width=34 * scale,
                                            height=34 * scale,
                                            bgcolor="#265304",
                                            border_radius=17 * scale,
                                            alignment=ft.Alignment.CENTER,
                                            shadow=ft.BoxShadow(
                                                color=ft.Colors.with_opacity(0.25, ft.Colors.BLACK),
                                                blur_radius=4 * scale,
                                                offset=ft.Offset(0, 2 * scale),
                                            ),
                                            on_click=lambda _e: handle_text_answer(answer_field.value or ""),
                                            content=ft.Icon(
                                                ft.Icons.SEND,
                                                size=16 * scale,
                                                color="#FFFFFF",
                                            ),
                                        ),
                                    ],
                                ),
                                ),
                                ft.Container(height=8 * scale),
                            # Optional selectable controls (direction + intensity)
                            ft.Container(
                                width=width - 64 * scale,
                                bgcolor="#F6F9F3",
                                border_radius=12 * scale,
                                padding=ft.Padding.symmetric(horizontal=10 * scale, vertical=8 * scale),
                                content=ft.Column(
                                    spacing=8 * scale,
                                    controls=[
                                        ft.Text(
                                            "Or select:",
                                            size=10 * scale,
                                            color="#6E7C6F",
                                            font_family="Inter",
                                            weight=ft.FontWeight.W_500,
                                        ),
                                        _build_interview_question_card(
                                            scale,
                                            width=width - 84 * scale,
                                            question=current_question,
                                            current_answer=current_answer,
                                            on_select=handle_direction_change,
                                        ),
                                    ],
                                ),
                            ),
                        ],
                    ),
                ),
                ft.Container(height=12 * scale),
                # Navigation buttons
                ft.Row(
                    spacing=12 * scale,
                    controls=[
                        ft.Container(
                            expand=True,
                            content=ft.Button(
                                content=ft.Text(
                                    "Previous" if current_question_index > 0 else "Back",
                                    size=14 * scale,
                                    color="#043108",
                                    font_family="Inter",
                                    weight=ft.FontWeight.W_600,
                                    no_wrap=True,
                                ),
                                on_click=on_previous,
                                disabled=current_question_index == 0,
                                style=ft.ButtonStyle(
                                    bgcolor="#D9D9D9",
                                    color="#043108",
                                    shape=ft.RoundedRectangleBorder(radius=22 * scale),
                                    padding=ft.Padding.symmetric(vertical=12 * scale),
                                ),
                            ),
                        ),
                        ft.Container(
                            expand=True,
                            content=ft.Button(
                                content=ft.Text(
                                    "Next" if current_question_index < total_questions - 1 else "Confirm Preferences",
                                    size=14 * scale,
                                    color="#FFFFFF",
                                    font_family="Inter",
                                    weight=ft.FontWeight.W_600,
                                    no_wrap=True,
                                ),
                                on_click=on_next,
                                disabled=current_answer is None,
                                style=ft.ButtonStyle(
                                    bgcolor="#265304",
                                    color="#FFFFFF",
                                    shape=ft.RoundedRectangleBorder(radius=22 * scale),
                                    padding=ft.Padding.symmetric(vertical=12 * scale),
                                ),
                            ),
                        ),
                    ],
                ),
            ],
        ),
    )


def preference_review_card(
    scale: float,
    *,
    width: float,
    height: float,
    state: AssistantFormState | None = None,
    on_criteria_change: Callable[[tuple[str, str], float | None], None] | None = None,
    on_payment_change: Callable[[tuple[str, str], float | None], None] | None = None,
) -> ft.Container:
    form_state = state or AssistantFormState()
    criteria_handler = on_criteria_change or (lambda _pair, _value: None)
    payment_handler = on_payment_change or (lambda _pair, _value: None)

    # Check if AI preferences are available and can be auto-prepared
    ai_criteria_judgments = None
    ai_payment_judgments = None
    ai_criteria_template_id = None
    ai_payment_template_id = None
    ai_preferences_ready = False

    interview_ready = (
        form_state.interview_state is not None
        and form_state.interview_state.is_complete()
        and form_state.interview_state.completed
    )
    if interview_ready:
        ai_preferences_ready = True
    elif form_state.gemini_result is not None:
        ai_criteria_judgments, ai_payment_judgments, ai_criteria_template_id, ai_payment_template_id = _prepare_ahp_from_ai_preferences(form_state)
        if ai_criteria_judgments is not None and ai_payment_judgments is not None:
            ai_preferences_ready = True
            # Pre-fill form state with AI-prepared judgments
            for pair, value in ai_criteria_judgments.items():
                form_state.criteria_judgments[pair] = value
            for pair, value in ai_payment_judgments.items():
                form_state.payment_method_judgments[pair] = value

    criteria_result, criteria_message, criteria_ok = evaluate_judgment_set(
        form_state.criteria_judgments,
        ahp.build_criteria_matrix,
        ahp.CRITERIA_ORDER,
    )
    payment_result, payment_message, payment_ok = evaluate_judgment_set(
        form_state.payment_method_judgments,
        ahp.build_payment_method_matrix,
        ahp.PAYMENT_METHOD_ORDER,
    )

    message_preview = (
        [
            ft.Container(
                bgcolor="#EEF1EC",
                border_radius=14 * scale,
                padding=ft.Padding.symmetric(
                    horizontal=10 * scale,
                    vertical=7 * scale,
                ),
                content=ft.Text(
                    f'Saved note (for reference only): "{form_state.user_message}"',
                    size=10 * scale,
                    color="#355333",
                    font_family="Inter",
                    italic=True,
                ),
            )
        ]
        if form_state.user_message
        else []
    )

    # AI preferences banner
    ai_banner = []
    if ai_preferences_ready:
        ai_banner = [
            ft.Container(
                bgcolor="#E7EFDF",
                border_radius=14 * scale,
                padding=ft.Padding.symmetric(
                    horizontal=12 * scale,
                    vertical=8 * scale,
                ),
                content=ft.Column(
                    spacing=4 * scale,
                    controls=[
                        ft.Row(
                            spacing=8 * scale,
                            controls=[
                                ft.Icon(ft.Icons.AUTO_AWESOME, size=18 * scale, color="#265304"),
                                ft.Text(
                                    "AI preferences detected and mapped to templates",
                                    size=12 * scale,
                                    color="#265304",
                                    font_family="Inter",
                                    weight=ft.FontWeight.W_700,
                                ),
                            ],
                        ),
                        ft.Text(
                            f"Criteria template: {ai_criteria_template_id or 'Not matched'}  |  "
                            f"Payment template: {ai_payment_template_id or 'Not matched'}",
                            size=10 * scale,
                            color="#355333",
                            font_family="Inter",
                        ),
                        ft.Text(
                            "Pairwise comparisons are pre-filled from your conversation. "
                            "Review and confirm to proceed.",
                            size=10 * scale,
                            color="#355333",
                            font_family="Inter",
                            italic=True,
                        ),
                    ],
                ),
            )
        ]
    else:
        ai_banner = [
            ft.Text(
                "Set all 6 pairwise comparisons using Saaty's scale (1–9 "
                "and reciprocals 1/2–1/9). AI interpretation is not "
                "connected yet, so no values are inferred automatically.",
                size=11 * scale,
                color="#173C15",
                font_family="Inter",
            ),
        ]

    return ft.Container(
        width=width,
        height=height,
        bgcolor="#D9D9D9",
        border_radius=36 * scale,
        padding=16 * scale,
        shadow=shadow(scale),
        content=ft.Column(
            spacing=8 * scale,
            scroll=ft.ScrollMode.AUTO,
            controls=[
                ft.Row(
                    spacing=10 * scale,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    controls=[
                        ft.Icon(
                            ft.Icons.TUNE,
                            size=22 * scale,
                            color="#347500",
                        ),
                        ft.Text(
                            "Confirm AHP Preferences",
                            size=18 * scale,
                            color="#043108",
                            font_family="Inter",
                            weight=ft.FontWeight.W_800,
                            no_wrap=True,
                        ),
                    ],
                ),
                *ai_banner,
                *message_preview,
                ft.Text(
                    "1. Criteria Comparisons",
                    size=13 * scale,
                    color="#043108",
                    font_family="Inter",
                    weight=ft.FontWeight.W_800,
                ),
                *[
                    _judgment_pair_control(
                        scale,
                        key_prefix="criteria",
                        pair=pair,
                        labels=ahp.CRITERIA_LABELS,
                        current_value=form_state.criteria_judgments.get(pair),
                        on_select=criteria_handler,
                    )
                    for pair in CRITERIA_PAIRS
                ],
                _consistency_status_banner(
                    scale,
                    title="Criteria consistency",
                    result=criteria_result,
                    message=criteria_message,
                    is_valid=criteria_ok,
                    labels=ahp.CRITERIA_LABELS,
                ),
                ft.Text(
                    "2. Payment-Method Comparisons",
                    size=13 * scale,
                    color="#043108",
                    font_family="Inter",
                    weight=ft.FontWeight.W_800,
                ),
                *[
                    _judgment_pair_control(
                        scale,
                        key_prefix="payment",
                        pair=pair,
                        labels=ahp.PAYMENT_METHOD_LABELS,
                        current_value=form_state.payment_method_judgments.get(pair),
                        on_select=payment_handler,
                    )
                    for pair in PAYMENT_METHOD_PAIRS
                ],
                _consistency_status_banner(
                    scale,
                    title="Payment consistency",
                    result=payment_result,
                    message=payment_message,
                    is_valid=payment_ok,
                    labels=ahp.PAYMENT_METHOD_LABELS,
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
    enabled: bool = True,
    key: str | None = None,
) -> ft.Container:
    bgcolor = (
        ("#265304" if enabled else "#6E8162")
        if primary
        else "#D9D9D9"
    )
    foreground = (
        ("#FFFFFF" if enabled else "#E2E8DF")
        if primary
        else "#347500"
    )
    return ft.Container(
        key=key,
        width=width,
        height=(44 if primary else 40) * scale,
        bgcolor=bgcolor,
        border=ft.Border.all(scale, "#FFFFFF" if primary else "#71A844"),
        border_radius=24 * scale,
        alignment=ft.Alignment.CENTER,
        shadow=shadow(scale),
        on_click=on_click if enabled else None,
        content=ft.Row(
            alignment=ft.MainAxisAlignment.CENTER,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            spacing=9 * scale,
            controls=[
                ft.Icon(
                    ft.Icons.ARROW_FORWARD if primary else ft.Icons.EDIT,
                    size=20 * scale,
                    color=foreground,
                ),
                ft.Text(
                    label,
                    size=16 * scale,
                    color=foreground,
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

    # Show loading spinner when sending
    send_button_content = ft.Icon(
        ft.Icons.CHECK if state.editing else ft.Icons.SEND,
        size=18 * scale,
        color="#FFFFFF",
    )
    send_button_bgcolor = "#265304"
    send_button_disabled = False

    if state.sending:
        send_button_content = ft.ProgressRing(
            width=18 * scale,
            height=18 * scale,
            color="#FFFFFF",
            stroke_width=2 * scale,
        )
        send_button_bgcolor = "#6E8162"
        send_button_disabled = True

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
                                border=ft.InputBorder.NONE,
                                content_padding=0,
                                filled=False,
                                dense=True,
                                on_change=on_change,
                                on_submit=on_send,
                                disabled=state.sending,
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
                                bgcolor=send_button_bgcolor,
                                border_radius=(button_size + 3 * scale) / 2,
                                alignment=ft.Alignment.CENTER,
                                shadow=shadow(scale),
                                on_click=None if send_button_disabled else on_send,
                                content=send_button_content,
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
                height=150 * scale,
                alignment=ft.Alignment.CENTER,
                content=ft.Column(
                    horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                    spacing=4 * scale,
                    controls=[
                        ft.Text(
                            "Hello! I'm umAnI AI. I can help you evaluate suitable buyers for your harvest.",
                            size=14 * scale,
                            color="#FFFFFF",
                            font_family="Inter",
                            text_align=ft.TextAlign.CENTER,
                            max_lines=3,
                            style=ft.TextStyle(shadow=shadow(scale)),
                        ),
                        ft.Text(
                            "Tell me what matters most when selling your crops. You can describe your preferences in your own words, and I'll guide you along the way.",
                            size=13 * scale,
                            color="#E0E0E0",
                            font_family="Inter",
                            text_align=ft.TextAlign.CENTER,
                            max_lines=4,
                        ),
                        ft.Container(height=8 * scale),
                        ft.Text(
                            "Examples of what you can express:",
                            size=12 * scale,
                            color="#B0B0B0",
                            font_family="Inter",
                            weight=ft.FontWeight.W_600,
                            text_align=ft.TextAlign.CENTER,
                        ),
                        ft.Text(
                            "\u2022 Higher selling price: \"I want a buyer who offers a higher price for my palay.\"",
                            size=11 * scale,
                            color="#D0D0D0",
                            font_family="Inter",
                            text_align=ft.TextAlign.CENTER,
                        ),
                        ft.Text(
                            "\u2022 Nearby buyer: \"I prefer buyers near my location.\"",
                            size=11 * scale,
                            color="#D0D0D0",
                            font_family="Inter",
                            text_align=ft.TextAlign.CENTER,
                        ),
                        ft.Text(
                            "\u2022 Payment arrangement: \"I prefer Cash on Delivery.\"",
                            size=11 * scale,
                            color="#D0D0D0",
                            font_family="Inter",
                            text_align=ft.TextAlign.CENTER,
                        ),
                    ],
                ),
            ),
            ft.Container(
                left=33 * scale,
                top=620 * scale,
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
    state.conversation_list_view = conversation_messages(
        scale,
        width=335 * scale,
        conversation_history=state.conversation_history,
        response_stale=state.response_stale,
        sending=state.sending,
        list_view=state.conversation_list_view,
    )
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
                height=(205 if state.response_stale else 235) * scale,
                content=state.conversation_list_view,
            ),
            *(
                [
                    ft.Container(
                        left=33 * scale,
                        top=528 * scale,
                        width=328 * scale,
                        alignment=ft.Alignment.CENTER,
                        content=conversation_update_notice(scale),
                    )
                ]
                if state.response_stale
                else []
            ),
            *(
                [
                    ft.Container(
                        left=101.5 * scale,
                        top=560 * scale,
                        width=190 * scale,
                        alignment=ft.Alignment.CENTER,
                        content=review_action(
                            scale,
                            width=190 * scale,
                            on_click=on_review,
                        ),
                    )
                ]
                if state.interview_state is not None
                and state.interview_state.is_complete()
                and state.interview_state.completed
                else []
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
    *,
    state: AssistantFormState | None = None,
) -> ft.Stack:
    form_state = state or AssistantFormState()
    # Check if preferences are ready for confirmation (interview or AI flow)
    ready = can_confirm_preferences(form_state)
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
                content=preference_confirmation_card(
                    scale,
                    width=327 * scale,
                    height=335 * scale,
                    state=form_state,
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
                    enabled=ready,
                    key="confirm-button",
                ),
            ),
            ft.Container(
                left=74 * scale,
                top=628 * scale,
                content=preferences_action(
                    scale,
                    width=245 * scale,
                    label=(
                        "Edit Answers"
                        if form_state.interview_state.answers
                        else "Edit Message"
                    ),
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
                    content=ft.Column(
                        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                        spacing=8 * scale,
                        controls=[
                            ft.Text(
                                (
                                    "Update your buyer preferences, then save "
                                    "your changes."
                                    if state.editing
                                    else "Hello! I'm umAnI AI. I can help you evaluate suitable buyers for your harvest.\n\n"
                                    "Tell me what matters most when selling your crops. You can describe your preferences in your own words, and I'll guide you along the way."
                                ),
                                width=min(560 * scale, panel_width - 100 * scale),
                                size=18 * scale,
                                color="#FFFFFF",
                                font_family="Inter",
                                text_align=ft.TextAlign.CENTER,
                                max_lines=5,
                                style=ft.TextStyle(shadow=shadow(scale)),
                            ),
                            ft.Container(height=8 * scale),
                            ft.Text(
                                "Examples of what you can express:",
                                size=14 * scale,
                                color="#B0B0B0",
                                font_family="Inter",
                                weight=ft.FontWeight.W_600,
                                text_align=ft.TextAlign.CENTER,
                            ),
                            ft.Text(
                                "\u2022 Higher selling price: \"I want a buyer who offers a higher price for my palay.\"",
                                size=13 * scale,
                                color="#D0D0D0",
                                font_family="Inter",
                                text_align=ft.TextAlign.CENTER,
                            ),
                            ft.Text(
                                "\u2022 Nearby buyer: \"I prefer buyers near my location.\"",
                                size=13 * scale,
                                color="#D0D0D0",
                                font_family="Inter",
                                text_align=ft.TextAlign.CENTER,
                            ),
                            ft.Text(
                                "\u2022 Payment arrangement: \"I prefer Cash on Delivery.\"",
                                size=13 * scale,
                                color="#D0D0D0",
                                font_family="Inter",
                                text_align=ft.TextAlign.CENTER,
                            ),
                        ],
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
    state.conversation_list_view = conversation_messages(
        scale,
        width=inner_width,
        conversation_history=state.conversation_history,
        response_stale=state.response_stale,
        desktop=True,
        sending=state.sending,
        list_view=state.conversation_list_view,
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
                    padding=ft.Padding.only(top=8 * scale),
                    content=state.conversation_list_view,
                ),
                *(
                    [
                        ft.Container(
                            width=inner_width,
                            alignment=ft.Alignment.CENTER,
                            content=conversation_update_notice(scale),
                        )
                    ]
                    if state.response_stale
                    else []
                ),
                *(
                    [
                        ft.Container(
                            width=inner_width,
                            alignment=ft.Alignment.CENTER,
                            content=review_action(
                                scale,
                                width=min(280 * scale, inner_width),
                                on_click=on_review,
                            ),
                        )
                    ]
                    if state.interview_state is not None
                    and state.interview_state.is_complete()
                    and state.interview_state.completed
                    else []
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
    *,
    state: AssistantFormState | None = None,
) -> ft.Control:
    form_state = state or AssistantFormState()
    # Check if preferences are ready for confirmation (interview or AI flow)
    ready = can_confirm_preferences(form_state)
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
                        preference_confirmation_card(
                            scale,
                            width=card_width,
                            height=440 * scale,
                            state=form_state,
                        ),
                        preferences_action(
                            scale,
                            width=action_width,
                            label="Confirm Preferences",
                            primary=True,
                            on_click=on_confirm,
                            enabled=ready,
                            key="confirm-button",
                        ),
                        preferences_action(
                            scale,
                            width=action_width,
                            label=(
                                "Edit Answers"
                                if form_state.interview_state.answers
                                else "Edit Message"
                            ),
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
    page.snack_bar = ft.SnackBar(
        content=ft.Text(message, color="#FFFFFF", font_family="Inter"),
        bgcolor="#265304",
        duration=3500,
    )
    page.snack_bar.open = True
    page.update()


def _invoke_on_complete(
    callback: Callable[..., None],
    event: ft.ControlEvent,
    confirmed: ConfirmedAHPPreferences,
) -> None:
    try:
        parameters = list(inspect.signature(callback).parameters.values())
    except (TypeError, ValueError):
        callback(event, confirmed)
        return
    accepts_varargs = any(
        parameter.kind == inspect.Parameter.VAR_POSITIONAL
        for parameter in parameters
    )
    positional = [
        parameter
        for parameter in parameters
        if parameter.kind
        in (
            inspect.Parameter.POSITIONAL_ONLY,
            inspect.Parameter.POSITIONAL_OR_KEYWORD,
        )
    ]
    if accepts_varargs or len(positional) >= 2:
        callback(event, confirmed)
    elif len(positional) == 1:
        callback(event)
    else:
        callback()


def _close_dialog_and_edit(page: ft.Page, state: AssistantFormState) -> None:
    """Close the current dialog and restore the farmer's message for editing."""
    if state.current_dialog is not None:
        state.current_dialog.open = False
        state.current_dialog.update()
        state.current_dialog = None
    state.view = "compose"
    state.message = state.user_message
    state.editing = True


def _merge_extracted_preferences(
    state: AssistantFormState, result: GeminiExtractionResult
) -> None:
    """Merge newly extracted preferences with existing accumulated ones.

    This implements the authoritative cumulative preference state management:
    A. New preference: Add without deleting unrelated preferences
    B. Clarification: Update specific criterion, preserve confirmed preferences
    C. Correction: Replace incorrect value with corrected value (not both)
    D. Rejection: Rejected payment condition not recorded as accepted
    E. Change of mind: Latest explicit instruction supersedes previous for same criterion
    F. Unrelated messages: Correction about payment doesn't erase price/distance
    """
    new_extracted = result.extracted

    if state.accumulated_extracted is None:
        # First extraction - initialize accumulated state
        state.accumulated_extracted = new_extracted
        return

    # Merge criteria preferences
    merged_criteria = {}
    for key in state.accumulated_extracted.criteria.keys():
        existing = state.accumulated_extracted.criteria.get(key)
        new = new_extracted.criteria.get(key)

        # If new has a value and it's different from existing, use new (correction/update)
        # If new is None, keep existing (preserve unrelated preferences)
        if new is not None:
            merged_criteria[key] = new
        else:
            merged_criteria[key] = existing

    # Merge payment methods
    merged_payment_methods = {}
    for key in state.accumulated_extracted.payment_methods.keys():
        existing = state.accumulated_extracted.payment_methods.get(key)
        new = new_extracted.payment_methods.get(key)

        if new is not None:
            merged_payment_methods[key] = new
        else:
            merged_payment_methods[key] = existing

    # Merge restrictions - replace with new if provided, otherwise keep existing
    merged_restrictions = list(state.accumulated_extracted.restrictions)
    for new_restriction in new_extracted.restrictions:
        # Check if restriction of same type/method already exists
        found = False
        for i, existing_restriction in enumerate(merged_restrictions):
            if (existing_restriction.type == new_restriction.type and
                existing_restriction.method == new_restriction.method):
                merged_restrictions[i] = new_restriction
                found = True
                break
        if not found:
            merged_restrictions.append(new_restriction)

    # Merge negations - track explicitly rejected payment methods
    # Use a set to track rejected methods, add new ones
    rejected_methods = {n.method for n in state.accumulated_extracted.negations}
    for new_negation in new_extracted.negations:
        rejected_methods.add(new_negation.method)
    merged_negations = tuple(
        Negation(method=m, raw="") for m in rejected_methods
    ) if rejected_methods else ()

    # Merge acceptances - track explicitly accepted payment methods
    # If a method is in negations, remove it from acceptances (rejection takes precedence)
    accepted_methods = {a.method for a in state.accumulated_extracted.acceptances}
    for new_acceptance in new_extracted.acceptances:
        if new_acceptance.method not in rejected_methods:
            accepted_methods.add(new_acceptance.method)
    # Remove any accepted methods that are now rejected
    accepted_methods = {m for m in accepted_methods if m not in rejected_methods}
    merged_acceptances = tuple(
        Acceptance(method=m, raw="") for m in accepted_methods
    ) if accepted_methods else ()

    # Create new accumulated ExtractedPreferences
    state.accumulated_extracted = ExtractedPreferences(
        criteria=merged_criteria,
        payment_methods=merged_payment_methods,
        restrictions=tuple(merged_restrictions),
        negations=merged_negations,
        acceptances=merged_acceptances,
    )


def _prepare_ahp_from_ai_preferences(
    state: AssistantFormState,
) -> tuple[dict[tuple[str, str], float] | None, dict[tuple[str, str], float] | None, str | None, str | None]:
    """Prepare AHP inputs from AI-extracted preferences.

    Returns:
        Tuple of (criteria_judgments, payment_judgments, criteria_template_id, payment_template_id)
        Returns (None, None, None, None) if AI preferences cannot be mapped to templates.
    """
    # Use accumulated extracted preferences if available, otherwise fall back to latest Gemini result
    extracted = state.accumulated_extracted or (state.gemini_result.extracted if state.gemini_result else None)
    if extracted is None:
        return None, None, None, None

    from services.farmer_portal.preference_validation import (
        _extract_criteria_judgments,
        _extract_payment_judgments,
        _find_template_match,
        CRITERIA_ORDER,
        PAYMENT_METHOD_ORDER,
    )

    # Map Gemini's 12 criteria keys to AHP's 3 criteria keys
    GEMINI_TO_AHP_CRITERIA = {
        "offered_price": "offered_price",
        "distance_to_buyer": "distance",
        "payment_reliability": "payment_conditions",
        "buyer_reputation": "payment_conditions",
        "organic_certification": "payment_conditions",
        "crop_quality": "offered_price",
        "harvest_timing": "distance",
        "contract_flexibility": "payment_conditions",
        "market_access": "distance",
        "input_supply": "payment_conditions",
        "technical_support": "payment_conditions",
        "post_harvest_services": "payment_conditions",
    }

    # Reverse mapping for related_to field translation
    # For reverse mapping, we need to handle multiple Gemini keys mapping to same AHP key
    # We'll use the first one found

    def map_related_to(related: str | None) -> str | None:
        """Map Gemini related_to key to AHP key."""
        if related is None:
            return None
        # If already an AHP key, return as-is
        if related in CRITERIA_ORDER:
            return related
        # Otherwise try to map from Gemini key
        return GEMINI_TO_AHP_CRITERIA.get(related)

    # Convert Gemini extraction result to the format expected by preference_validation
    # Build state dict for criteria - map from Gemini keys to AHP keys
    criteria_state = {}
    for ahp_key in CRITERIA_ORDER:
        # Find the first Gemini criterion that maps to this AHP criterion
        gemini_val = None
        for gemini_key, mapped_ahp_key in GEMINI_TO_AHP_CRITERIA.items():
            if mapped_ahp_key == ahp_key:
                val = extracted.criteria.get(gemini_key)
                if val is not None:
                    gemini_val = val
                    break

        if gemini_val is not None:
            criteria_state[ahp_key] = {
                "type": gemini_val.type,
                "intensity": gemini_val.intensity,
                "related_to": map_related_to(gemini_val.related_to),
                "direction": gemini_val.direction,
            }
        else:
            criteria_state[ahp_key] = {}

    # Build state dict for payment methods
    payment_state = {}
    for key in PAYMENT_METHOD_ORDER:
        val = extracted.payment_methods.get(key)
        if val is not None:
            payment_state[key] = {
                "type": val.type,
                "intensity": val.intensity,
                "related_to": val.related_to,
                "direction": val.direction,
            }
        else:
            payment_state[key] = {}

    # Extract pairwise judgments
    criteria_judgments_decimal = _extract_criteria_judgments({"criteria": criteria_state})
    payment_judgments_decimal = _extract_payment_judgments({"payment_methods": payment_state})

    # Convert Decimal to float for AHP
    criteria_judgments = {k: float(v) for k, v in criteria_judgments_decimal.items()}
    payment_judgments = {k: float(v) for k, v in payment_judgments_decimal.items()}

    # Find matching templates
    criteria_template_id = _find_template_match(criteria_judgments_decimal, "criteria")
    payment_template_id = _find_template_match(payment_judgments_decimal, "payment")

    return criteria_judgments, payment_judgments, criteria_template_id, payment_template_id


def desktop_interview_screen(
    width: float,
    height: float,
    state: AssistantFormState,
    on_answer: Callable[[str, str | None, str | None, str | None], None],
    on_back: Callable[[ft.ControlEvent], None],
    on_previous: Callable[[ft.ControlEvent], None],
    on_next: Callable[[ft.ControlEvent], None],
    on_edit_interview: Callable[[ft.ControlEvent], None],
) -> ft.Container:
    scale = clamp(min(width / 1360, height / 900), 0.65, 1.12)
    side_margin = clamp(width * 0.05, 28, 84)
    content_width = width - 2 * side_margin
    panel_width = min(content_width, 960 * scale)
    panel_height = min(700 * scale, height - 100 * scale)
    card = interview_card(
        scale,
        width=panel_width - 64 * scale,
        height=panel_height - 64 * scale,
        state=state,
        interview_state=state.interview_state,
        on_answer=on_answer,
        on_back=on_back,
        on_previous=on_previous,
        on_next=on_next,
        on_edit_interview=on_edit_interview,
    )
    return ft.Container(
        width=width,
        height=height,
        alignment=ft.Alignment.CENTER,
        content=card,
    )


def main(page: ft.Page, *, on_exit=None, on_complete=None, on_home=None,
         on_history=None, on_profile=None, on_settings=None, supabase=None) -> None:
    ranking_transition = 0
    confirmed_preferences: ConfirmedAHPPreferences | None = None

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
    # Approved flow: Open AI Assistant -> automatic AI greeting -> Question 1.
    # The interview starts immediately; no open-ended preference extraction or
    # Review click is required before the guided interview begins.
    state.view = "conversation"
    state.interview_display_index = 0
    initial_greeting = (
        "Hello! I'm umAnI AI. I'll ask you 6 quick questions to understand "
        "what you prioritize when choosing a buyer."
    )
    first_question = INTERVIEW_QUESTIONS[0]["question"]
    state.conversation_history.append({"role": "model", "content": initial_greeting})
    state.conversation_history.append({"role": "model", "content": first_question})
    state.interview_history.append({"role": "model", "content": first_question})

    def on_change(event: ft.ControlEvent) -> None:
        state.message = event.control.value or ""

    def on_criteria_change(
        pair: tuple[str, str],
        value: float | None,
    ) -> None:
        state.criteria_judgments[pair] = value
        render()

    def on_payment_change(
        pair: tuple[str, str],
        value: float | None,
    ) -> None:
        state.payment_method_judgments[pair] = value
        render()

    async def call_gemini_and_update(message: str) -> None:
        state.sending = True
        render()
        try:
            if supabase is None:
                raise PreferenceExtractionError("No authenticated session. Please sign in again.")
            result = await extract_preferences(supabase, message, state.conversation_id, state.conversation_history)
            state.gemini_result = result
            state.conversation_id = state.conversation_id or f"conv-{hash(message)}"

            # Update conversation history with this exchange
            state.conversation_history.append({"role": "user", "content": message})
            state.conversation_history.append({"role": "model", "content": result.assistant_reply})

            # Merge new extracted preferences with existing ones
            _merge_extracted_preferences(state, result)

            parsed = gemini_result_to_parsed_preference(result)
            _apply_parsed_preferences(state, parsed)

            state.user_message = message
            state.message = ""
            state.view = "conversation"
            state.response_stale = False

            # Only show clarification dialog when there are actual extracted preferences
            # that need clarification. Empty extractions (greetings, jokes, unrelated)
            # should just show the assistant_reply in the chat.
            has_extracted_preferences = any(
                v is not None for v in result.extracted.criteria.values()
            ) or any(
                v is not None for v in result.extracted.payment_methods.values()
            ) or result.extracted.restrictions or result.extracted.negations or result.extracted.acceptances

            if result.clarification_needed and has_extracted_preferences:
                _show_clarification_dialog(page, parsed, state, result.suggested_question)
        except PreferenceExtractionError as error:
            if error.status == 401:
                show_feedback(page, "Your session expired. Please sign in again.")
            else:
                logging.getLogger(__name__).warning(
                    "Gemini preference extraction failed (%s)",
                    getattr(error, "status", "unknown"),
                )
                show_feedback(page, "The AI assistant could not process that message. Please try again.")
        except Exception:
            logging.getLogger(__name__).exception(
                "Unexpected error while extracting farmer preferences"
            )
            show_feedback(page, "The AI assistant encountered an unexpected problem. Your previous answers are still saved.")
        finally:
            state.sending = False
            render()

    def on_send(_event: ft.ControlEvent) -> None:
        message = state.message.strip()
        ok, error = services.validation.text_length(
            message,
            "Preference message",
            min_length=2,
            max_length=500,
        )
        if not ok:
            show_feedback(page, error)
            return
        if state.sending:
            return

        if state.editing:
            # Editing a previously submitted message - update conversation history and re-call Gemini
            # Find and update the last user message in conversation history
            if state.conversation_history:
                # Find the last user message index
                last_user_idx = None
                for i in range(len(state.conversation_history) - 1, -1, -1):
                    if state.conversation_history[i].get("role") == "user":
                        last_user_idx = i
                        break

                if last_user_idx is not None:
                    # Update the user message
                    state.conversation_history[last_user_idx]["content"] = message
                    # Remove any AI response that came after this user message
                    if last_user_idx + 1 < len(state.conversation_history):
                        if state.conversation_history[last_user_idx + 1].get("role") == "model":
                            state.conversation_history = state.conversation_history[:last_user_idx + 1]

            state.user_message = message
            state.message = ""
            state.editing = False
            state.response_stale = False
            state.view = "conversation"
            # Re-call Gemini with the updated conversation history
            page.run_task(call_gemini_and_update, message)
            return

        if state.view == "compose":
            page.run_task(call_gemini_and_update, message)
            return

        # Conversational interview in conversation view
        if state.view == "conversation":
            current_question = None
            if 0 <= state.interview_display_index < len(INTERVIEW_QUESTIONS):
                candidate = INTERVIEW_QUESTIONS[state.interview_display_index]
                if candidate["id"] not in state.interview_state.answers:
                    current_question = candidate
            if current_question is None:
                for idx, candidate in enumerate(INTERVIEW_QUESTIONS):
                    if candidate["id"] not in state.interview_state.answers:
                        state.interview_display_index = idx
                        current_question = candidate
                        break
            if current_question is not None:
                state.conversation_history.append({"role": "user", "content": message})
                state.user_message = message
                state.message = ""
                state.sending = True
                render()
                page.run_task(_handle_interview_text_answer, current_question["id"], message)
                return
            if state.interview_state.is_complete() and state.interview_state.completed:
                state.view = "review"
                render()
                return
            return

        show_feedback(
            page,
            "Unable to send message. Please try again.",
        )

    def _apply_parsed_preferences(
        state: AssistantFormState, parsed: ParsedPreference
    ) -> None:
        state.parsed_preference = parsed
        for pair, value in parsed.criteria_judgments.items():
            state.criteria_judgments[pair] = value
        for pair, value in parsed.payment_judgments.items():
            state.payment_method_judgments[pair] = value


    def _show_clarification_dialog(
        page: ft.Page, parsed: ParsedPreference, state: AssistantFormState, suggested_question: str | None = None
    ) -> None:
        reason = suggested_question or parsed.clarification_reason or "Please clarify your preferences."
        dialog = ft.AlertDialog(
            modal=True,
            title=ft.Text("Clarification Needed", weight=ft.FontWeight.BOLD),
            content=ft.Text(
                f"We need more information to understand your preferences:\n\n"
                f"{reason}\n\n"
                f"Please edit your message and try again.",
                size=14,
            ),
            actions=[
                ft.TextButton("Edit Message", on_click=lambda _e: _close_dialog_and_edit(page, state)),
            ],
            actions_alignment=ft.MainAxisAlignment.END,
        )
        state.current_dialog = dialog
        page.show_dialog(dialog)


    def _close_dialog_and_edit(page: ft.Page, state: AssistantFormState) -> None:
        if state.current_dialog is not None:
            state.current_dialog.open = False
            state.current_dialog.update()
            state.current_dialog = None
        state.view = "compose"
        state.message = state.user_message
        state.editing = True

    def on_voice(_event: ft.ControlEvent) -> None:
        show_feedback(
            page,
            "Voice input isn't available here. You can type your preferences.",
        )

    def on_review(_event: ft.ControlEvent) -> None:
        # Start guided interview instead of direct review
        if state.interview_state.is_complete() and state.interview_state.completed:
            state.view = "review"
            render()
            return
        show_feedback(page, "Please finish answering the remaining questions first.")
        render()

    async def _handle_interview_text_answer(
        question_id: str,
        farmer_message: str,
    ) -> None:
        """Interpret a natural-language interview answer via Gemini, then let Python validate and store."""
        question = next((q for q in INTERVIEW_QUESTIONS if q["id"] == question_id), None)
        if question is None:
            state.sending = False
            render()
            return

        # Record the question in history before asking Gemini
        # Ensure the current question is recorded in interview_history without duplicating it
        if not state.interview_history or state.interview_history[-1].get("content") != question["question"]:
            state.interview_history.append({"role": "model", "content": question["question"]})

        normalized_message = farmer_message.strip().casefold().strip(" \t\r\n.,!?;:")
        if normalized_message in {
            "yes", "yeah", "yep", "yup", "no", "nope", "nah", "oo", "opo", "hindi", "di",
        }:
            state.interview_history.extend(
                [
                    {"role": "user", "content": farmer_message},
                    {
                        "role": "model",
                        "content": (
                            f"A yes/no answer doesn't tell me which option you prefer. "
                            f"Please choose one: do you prefer {question['left_label']} more, "
                            f"{question['right_label']} more, or equally?"
                            if question["layer"] == "payment"
                            else (
                                f"A yes/no answer doesn't tell me which option you prefer. "
                                f"Please choose one: is {question['left_label']} more important, "
                                f"is {question['right_label']} more important, or are they equally important?"
                            )
                        ),
                    },
                ]
            )
            state.conversation_history.append(
                {"role": "model", "content": state.interview_history[-1]["content"]}
            )
            state.sending = False
            render()
            return

        try:
            interpretation = await interpret_interview_answer(
                question_id=question["id"],
                layer=question["layer"],
                left_label=question["left_label"],
                right_label=question["right_label"],
                question_text=question["question"],
                farmer_message=farmer_message,
                conversation_history=list(state.interview_history),
            )

            # Unclear answer: ask the farmer to clarify the same question.
            # Do not store anything; Gemini's assistant_reply already asks for clarification.
            if interpretation.confidence < 0.5:
                state.interview_history.append({"role": "user", "content": farmer_message})
                state.interview_history.append({"role": "model", "content": interpretation.assistant_reply})
                state.conversation_history.append({"role": "model", "content": interpretation.assistant_reply})
                return

            # Cached interpretation must not become a current farmer answer.
            # Show it as an offline reference and ask the farmer to retry
            # when the AI service is available.
            if interpretation.is_cached:
                cached_label = (
                    f"PREVIOUS RESPONSE (OFFLINE) — Last updated: {interpretation.cached_at}"
                    if interpretation.cached_at
                    else "PREVIOUS RESPONSE (OFFLINE)"
                )
                state.interview_history.append({"role": "user", "content": farmer_message})
                state.interview_history.append({"role": "model", "content": interpretation.assistant_reply})
                state.conversation_history.append({"role": "model", "content": interpretation.assistant_reply})
                state.conversation_history.append({
                    "role": "model",
                    "content": (
                        f"{cached_label}\n"
                        "This response is from a previous AI session (offline cache). "
                        "It has NOT been saved as your answer. "
                        "Please retry when the AI service is available to confirm your answer."
                    ),
                })
                state.sending = False
                render()
                return

            # Gemini's structured result goes to Python validation — Python is authoritative.
            answer = _parse_interview_answer(
                question_id=question_id,
                layer=question["layer"],
                pair=question["pair"],
                direction=interpretation.direction,
                intensity=interpretation.intensity,
            )
            state.interview_state.set_answer(answer)

            # Record the farmer's answer and Gemini's acknowledgment in history
            state.interview_history.append({"role": "user", "content": farmer_message})
            state.interview_history.append({"role": "model", "content": interpretation.assistant_reply})

            state.conversation_history.append({"role": "model", "content": interpretation.assistant_reply})
            # Python controls validation, progression, and completion
            validation = validate_interview(state.interview_state)
            state.interview_warning = " ".join(validation.warnings) or None

            next_index = next(
                (i for i, q in enumerate(INTERVIEW_QUESTIONS) if q["id"] not in state.interview_state.answers),
                None,
            )
            if next_index is not None:
                state.interview_display_index = next_index
                next_question = INTERVIEW_QUESTIONS[next_index]["question"]
                state.conversation_history.append({"role": "model", "content": next_question})
                state.interview_history.append({"role": "model", "content": next_question})
            elif validation.valid and state.interview_state.completed:
                if not state.editing_interview:
                    state.conversation_history.append({
                        "role": "model",
                        "content": "Thank you! All 6 of your preferences are recorded and validated. Tap 'Review Preferences' below to review and confirm them.",
                    })
                state.view = "review"
                render()
            else:
                # Determine which layer failed from validation errors
                criteria_failed = any("criteria" in e.lower() for e in validation.errors)
                payment_failed = any("payment" in e.lower() for e in validation.errors)

                # Select candidate questions in the failed layer only
                if criteria_failed:
                    layer_question_ids = {q["id"] for q in INTERVIEW_QUESTIONS[:3]}
                elif payment_failed:
                    layer_question_ids = {q["id"] for q in INTERVIEW_QUESTIONS[3:]}
                else:
                    layer_question_ids = {question_id}

                # Clear the most recently stored answer in the failed layer only.
                # Preserve answers from the unrelated layer.
                answer_keys = list(state.interview_state.answers.keys())
                last_in_layer = None
                for key in reversed(answer_keys):
                    if key in layer_question_ids:
                        last_in_layer = key
                        break

                if last_in_layer is not None:
                    state.interview_state.clear_answer(last_in_layer)
                    for idx, q in enumerate(INTERVIEW_QUESTIONS):
                        if q["id"] == last_in_layer:
                            state.interview_display_index = idx
                            question = q
                            break

                error_detail = validation.errors[0] if validation.errors else "Your preferences could not be validated."
                state.interview_warning = error_detail
                state.interview_display_index = INTERVIEW_QUESTIONS.index(question)
                state.view = "interview"
        except InterviewInterpretationError as error:
            # Gemini failed — preserve all existing answers, offer retry
            logging.getLogger(__name__).warning(
                "Gemini interview interpretation failed (%s)",
                getattr(error, "status", "unknown"),
            )
            error_msg = "AI interpretation unavailable. Your previous answers are saved — please try answering again."
            state.conversation_history.append({"role": "model", "content": error_msg})
            show_feedback(page, error_msg)
        except ValueError as error:
            error_msg = f"I couldn't validate that answer ({error}). Please try answering again."
            state.conversation_history.append({"role": "model", "content": error_msg})
            show_feedback(page, error_msg)
        except Exception:
            logging.getLogger(__name__).exception(
                "Unexpected error while interpreting a farmer interview answer"
            )
            error_msg = "An unexpected problem occurred. Your previous answers are saved — please try again."
            state.conversation_history.append({"role": "model", "content": error_msg})
            show_feedback(page, error_msg)
        finally:
            state.sending = False
            render()

    def on_interview_answer(
        question_id: str,
        direction: str | None = None,
        intensity: str | None = None,
        farmer_message: str | None = None,
    ) -> None:
        """Handle answer to an interview question.

        Accepts either a natural-language message (routed to Gemini) or
        direct direction/intensity values (from selectable controls).
        Python always owns storage, validation, progression, and completion.
        """
        # Find the question definition
        question = next((q for q in INTERVIEW_QUESTIONS if q["id"] == question_id), None)
        if question is None:
            return

        if farmer_message is not None:
            # Natural-language answer: interpret via Gemini, then Python validates
            page.run_task(_handle_interview_text_answer, question_id, farmer_message)
            return

        # Selectable control answer: direct Python validation (no Gemini)
        if direction is None or intensity is None:
            show_feedback(page, "Please select a direction and intensity.")
            return

        try:
            answer = _parse_interview_answer(
                question_id=question_id,
                layer=question["layer"],
                pair=question["pair"],
                direction=direction,
                intensity=intensity,
            )
            state.interview_state.set_answer(answer)

            # Record in history for Gemini context
            state.interview_history.append({"role": "model", "content": question["question"]})
            state.interview_history.append({"role": "user", "content": f"{direction} ({intensity})"})

            # Validate after each answer change
            from services.farmer_portal.preference_validation import validate_interview
            validation = validate_interview(state.interview_state)
            state.interview_warning = " ".join(validation.warnings) or None

            # Finish the interview immediately; the review screen handles edits.
            if (
                state.interview_state.is_complete()
                and state.interview_state.completed
                and not state.editing_interview
            ):
                state.view = "review"
        except ValueError as error:
            show_feedback(page, str(error))
        render()

    def on_interview_back(_event: ft.ControlEvent) -> None:
        """Back from interview: previous question, or exit assistant on Q1."""
        idx = state.interview_display_index
        if idx > 0:
            state.interview_display_index = idx - 1
        else:
            # On first question, back exits the assistant
            if on_exit is not None:
                on_exit(_event)
                return
        render()

    def on_interview_previous(_event: ft.ControlEvent) -> None:
        idx = state.interview_display_index
        if idx > 0:
            state.interview_display_index = idx - 1
            render()

    def on_interview_next(_event: ft.ControlEvent) -> None:
        idx = state.interview_display_index
        total = len(INTERVIEW_QUESTIONS)
        if idx < total - 1:
            current_q = INTERVIEW_QUESTIONS[idx]
            if current_q["id"] in state.interview_state.answers:
                state.interview_display_index = idx + 1
                render()
        elif state.interview_state.is_complete() and state.interview_state.completed:
            state.editing_interview = False
            state.view = "review"
            render()

    def on_interview_edit(_event: ft.ControlEvent) -> None:
        """Edit the current interview answer: invalidate confirmation, preserve other answers."""
        state.editing_interview = True
        if state.interview_state:
            state.interview_state.invalidate_confirmation()
        render()

    def on_edit(_event: ft.ControlEvent) -> None:
        # Preserve interview answers and allow the farmer to revise any answer.
        if state.interview_state and state.interview_state.answers:
            state.interview_state.invalidate_confirmation()
            state.editing_interview = True
            state.interview_display_index = 0
            state.view = "interview"
            render()
            return
        state.view = "compose"
        state.message = state.user_message
        state.editing = True
        state.parsed_preference = None
        state.gemini_result = None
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
            state.parsed_preference = None
            state.gemini_result = None
        elif state.view == "interview":
            # Back from interview goes to previous question (or exits on Q1)
            idx = state.interview_display_index
            if idx > 0:
                state.interview_display_index = idx - 1
            elif on_exit is not None:
                on_exit(_event)
                return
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
        confirmed: ConfirmedAHPPreferences,
    ) -> None:
        await asyncio.sleep(RANKING_PREVIEW_SECONDS)
        if transition == ranking_transition and state.view == "ranking":
            if on_complete is not None:
                try:
                    _invoke_on_complete(on_complete, event, confirmed)
                except Exception:
                    if state.interview_state is not None:
                        state.interview_state.invalidate_confirmation()
                    state.view = "review"
                    render()
                    logging.getLogger(__name__).exception(
                        "Unexpected error while ranking buyers"
                    )
                    show_feedback(page, "Unable to rank buyers. Your preferences are saved; please try again.")

    def on_confirm(_event: ft.ControlEvent) -> None:
        nonlocal ranking_transition, confirmed_preferences
        try:
            # Check if we have interview state - re-validate before confirming
            if state.interview_state is not None and state.interview_state.answers:
                validation = validate_interview(state.interview_state)
                if not validation.valid or not state.interview_state.completed:
                    error_msg = validation.errors[0] if validation.errors else "Please complete all 6 interview questions first."
                    show_feedback(page, error_msg)
                    return
                # Use interview-derived judgments
                criteria_judgments = state.interview_state.get_criteria_judgments()
                payment_judgments = state.interview_state.get_payment_judgments()

                # Convert Decimal to float for AHP
                for pair, value in criteria_judgments.items():
                    state.criteria_judgments[pair] = float(value)
                for pair, value in payment_judgments.items():
                    state.payment_method_judgments[pair] = float(value)

            else:
                # Fallback: Prepare AHP inputs from AI-extracted preferences
                if state.gemini_result is not None:
                    ai_criteria_judgments, ai_payment_judgments, ai_criteria_template_id, ai_payment_template_id = _prepare_ahp_from_ai_preferences(state)
                    if ai_criteria_judgments is None or ai_payment_judgments is None:
                        _show_confirmation_clarification(page, state, "I couldn't prepare your preferences for comparison. Please clarify your priorities.")
                        return

                    # Validate template compatibility for AI preferences using accumulated state
                    from services.farmer_portal.preference_validation import validate_template_compatibility

                    # Use accumulated extracted preferences for validation
                    extracted = state.accumulated_extracted or state.gemini_result.extracted
                    criteria_state = {}
                    for key in ahp.CRITERIA_ORDER:
                        val = extracted.criteria.get(key)
                        if val is not None:
                            criteria_state[key] = {
                                "type": val.type,
                                "intensity": val.intensity,
                                "related_to": val.related_to,
                                "direction": val.direction,
                            }
                        else:
                            criteria_state[key] = {}

                    payment_state = {}
                    for key in ahp.PAYMENT_METHOD_ORDER:
                        val = extracted.payment_methods.get(key)
                        if val is not None:
                            payment_state[key] = {
                                "type": val.type,
                                "intensity": val.intensity,
                                "related_to": val.related_to,
                                "direction": val.direction,
                            }
                        else:
                            payment_state[key] = {}

                    validation_result = validate_template_compatibility({
                        "criteria": criteria_state,
                        "payment_methods": payment_state,
                    })
                    if not validation_result.valid:
                        # Generate a natural clarification question based on what's missing
                        clarification_question = _generate_clarification_question(validation_result.errors, extracted)
                        _show_confirmation_clarification(page, state, clarification_question)
                        return

                    # Pre-fill form state with AI-prepared AHP judgments
                    for pair, value in ai_criteria_judgments.items():
                        state.criteria_judgments[pair] = value
                    for pair, value in ai_payment_judgments.items():
                        state.payment_method_judgments[pair] = value

            confirmed = build_confirmed_preferences(state)
            if state.interview_state is not None and state.interview_state.answers:
                state.interview_state.mark_confirmed()
        except ValueError as error:
            show_feedback(page, str(error))
            return
        except Exception:  # noqa: BLE001
            logging.getLogger(__name__).exception(
                "Unexpected error while confirming farmer preferences"
            )
            show_feedback(page, "Your preferences could not be confirmed. Please review them and try again.")
            return
        confirmed_preferences = confirmed
        ranking_transition += 1
        state.view = "ranking"
        render()
        if on_complete is not None:
            page.run_task(
                finish_ranking_transition,
                ranking_transition,
                _event,
                confirmed,
            )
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
                    state=state,
                )
            elif state.view == "interview":
                mobile_screen = interview_card(
                    scale,
                    width=screen_width - 32 * scale,
                    height=screen_height - 200 * scale,
                    state=state,
                    interview_state=state.interview_state,
                    on_answer=on_interview_answer,
                    on_back=on_interview_back,
                    on_previous=on_interview_previous,
                    on_next=on_interview_next,
                    on_edit_interview=on_interview_edit,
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
                    state=state,
                )
            elif state.view == "interview":
                desktop_screen = desktop_interview_screen(
                    width,
                    height,
                    state,
                    on_interview_answer,
                    on_interview_back,
                    on_interview_previous,
                    on_interview_next,
                    on_interview_edit,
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


def _generate_clarification_question(
    errors: tuple[str, ...],
    extracted: ExtractedPreferences,
) -> str:
    """Generate a natural clarification question based on validation errors."""
    criteria_errors = [e for e in errors if "criteria" in e.lower()]
    payment_errors = [e for e in errors if "payment" in e.lower()]

    questions = []

    if criteria_errors:
        # Check which criteria relationships are missing
        has_price = extracted.criteria.get("offered_price") is not None and extracted.criteria["offered_price"].type != "NONE"
        has_distance = extracted.criteria.get("distance_to_buyer") is not None and extracted.criteria["distance_to_buyer"].type != "NONE"
        has_payment_cond = extracted.criteria.get("payment_reliability") is not None and extracted.criteria["payment_reliability"].type != "NONE"

        # Count how many criteria have explicit preferences
        explicit_count = sum(1 for v in [has_price, has_distance, has_payment_cond] if v)

        if explicit_count < 2:
            questions.append("To compare buyers fairly, I need to know how you prioritize all three factors: price, distance, and payment conditions. Could you tell me how payment conditions compare to price and distance for you?")
        elif has_price and has_distance and not has_payment_cond:
            questions.append("You've told me about price and distance preferences. How important are payment conditions compared to those? For example, would you accept a slightly lower price from a buyer who offers better payment terms?")
        elif has_price and has_payment_cond and not has_distance:
            questions.append("You've mentioned price and payment conditions. How does distance factor in? Would you travel further for a better price or better payment terms?")
        elif has_distance and has_payment_cond and not has_price:
            questions.append("You've mentioned distance and payment conditions. How important is the offered price? Would you accept a lower price from a closer buyer with better payment terms?")
        else:
            questions.append("To find the best buyer match, I need to understand the relative importance of price, distance, and payment conditions. Could you clarify how these three factors compare to each other?")

    if payment_errors:
        # Check which payment methods are mentioned
        payment_methods = [
            "cash_upon_weighing", "bank_transfer_24h", "bank_transfer_48h",
            "bank_transfer_7d", "mobile_money", "partial_advance",
            "installment_30d", "installment_60d", "barter_trade", "check_payment"
        ]
        mentioned_methods = [
            m for m in payment_methods
            if extracted.payment_methods.get(m) is not None and extracted.payment_methods[m].type != "NONE"
        ]

        if len(mentioned_methods) < 2:
            questions.append("For payment preferences, I need to know how you rank at least two payment methods. You mentioned cash - how does that compare to bank transfer or cash on delivery?")
        else:
            questions.append("To compare payment methods fairly, I need to understand the relative preference between them. Could you clarify how you rank your preferred payment methods?")

    if not questions:
        questions.append("I need a bit more information to match your preferences to our approved comparison templates. Could you clarify how you prioritize price, distance, and payment conditions relative to each other?")

    return " ".join(questions)


def _show_confirmation_clarification(
    page: ft.Page, state: AssistantFormState, question: str
) -> None:
    """Show clarification dialog during confirmation phase."""
    dialog = ft.AlertDialog(
        modal=True,
        title=ft.Text("Clarification Needed", weight=ft.FontWeight.BOLD),
        content=ft.Text(
            f"{question}\n\n"
            f"Please edit your message to add the missing details.",
            size=14,
        ),
        actions=[
            ft.TextButton("Edit Message", on_click=lambda _e: _close_dialog_and_edit(page, state)),
        ],
        actions_alignment=ft.MainAxisAlignment.END,
    )
    state.current_dialog = dialog
    page.show_dialog(dialog)


if __name__ == "__main__":
    ft.run(main, assets_dir=str(Path(__file__).resolve().parent / "assets"))

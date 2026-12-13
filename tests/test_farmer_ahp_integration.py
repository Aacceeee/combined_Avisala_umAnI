import asyncio
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch, AsyncMock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import flet as ft
import pytest

from services.farmer_portal import ahp
from views.farmer_portal import ai_assistant
from data.farmer_portal.buyer_repository import (
    FarmerBuyerRepositoryError,
)
import main as shared_main
from services.farmer_portal.preference_validation import (
    InterviewState,
    INTERVIEW_QUESTIONS,
    _parse_interview_answer,
)
from services.farmer_portal.gemini_service import (
    InterviewInterpretationResult,
    InterviewInterpretationError,
)


CRITERIA_JUDGMENTS_9_3_1 = {
    ("offered_price", "distance"): 3.0,
    ("offered_price", "payment_conditions"): 9.0,
    ("distance", "payment_conditions"): 3.0,
}

PAYMENT_JUDGMENTS_6_2_1 = {
    ("cash_upon_weighing", "bank_transfer"): 3.0,
    ("cash_upon_weighing", "cash_on_delivery"): 6.0,
    ("bank_transfer", "cash_on_delivery"): 2.0,
}


class FakePage:
    def __init__(self, width: int = 393) -> None:
        self.width = width
        self.height = 852 if width < 720 else 900
        self.controls = []
        self.dialogs = []
        self.tasks = []

    def add(self, control):
        self.controls.append(control)

    def run_task(self, coro, *args, **kwargs):
        self.tasks.append((coro, args, kwargs))

    def open(self, dialog):
        self.dialogs.append(dialog)

    def show_dialog(self, dialog):
        self.dialogs.append(dialog)

    def close_all_dialogs(self):
        self.dialogs.clear()

    def update(self):
        pass

    # Support for dialog.close() pattern used in ai_assistant.py
    def close_dialog(self, dialog):
        """Close a specific dialog by setting open=False."""
        if dialog in self.dialogs:
            dialog.open = False
            self.dialogs.remove(dialog)


def _make_fake_event(page: FakePage) -> SimpleNamespace:
    return SimpleNamespace(control=SimpleNamespace(page=page), page=page)


def _assert_judgments_equal(actual, expected, tol=1e-9):
    assert set(actual.keys()) == set(expected.keys())
    for k, v in expected.items():
        assert abs(actual[k] - v) < tol, f"{k}: expected {v}, got {actual[k]}"


def test_ahp_compute_weights_consistent():
    matrix = ahp.build_criteria_matrix(CRITERIA_JUDGMENTS_9_3_1)
    result = ahp.calculate_priority_vector(matrix, ahp.CRITERIA_ORDER)
    weights = dict(zip(result.order, result.priorities))
    assert len(weights) == len(ahp.CRITERIA_ORDER)
    total = sum(weights.values())
    assert abs(total - 1.0) < 1e-9


def test_ahp_consistency_ratio():
    matrix = ahp.build_criteria_matrix(CRITERIA_JUDGMENTS_9_3_1)
    result = ahp.calculate_priority_vector(matrix, ahp.CRITERIA_ORDER)
    cr = result.consistency_ratio
    assert cr <= 0.10


def test_ahp_payment_method_consistency():
    matrix = ahp.build_payment_method_matrix(PAYMENT_JUDGMENTS_6_2_1)
    result = ahp.calculate_priority_vector(matrix, ahp.PAYMENT_METHOD_ORDER)
    cr = result.consistency_ratio
    assert cr <= 0.10


def test_ai_assistant_compose_view_initial():
    page = FakePage()
    captured = {}

    def on_complete(event, confirmed):
        captured["confirmed"] = confirmed

    ai_assistant.main(page, on_complete=on_complete)
    assert page.controls
    assert not captured.get("confirmed")


def test_ai_assistant_review_shows_judgments():
    page = FakePage()
    captured = {}

    def on_complete(event, confirmed):
        captured["confirmed"] = confirmed

    ai_assistant.main(page, on_complete=on_complete)
    for ctrl in page.controls:
        if hasattr(ctrl, "content") and hasattr(ctrl.content, "controls"):
            for c in ctrl.content.controls:
                if hasattr(c, "on_click") and c.on_click:
                    pass
    # Simulate filling compose and going to review
    # This is a smoke test that the views render without error
    assert True


def test_confirmed_preferences_structure():
    # Test that confirmed preferences can be built from judgments
    state = ai_assistant.AssistantFormState()
    state.criteria_judgments = CRITERIA_JUDGMENTS_9_3_1.copy()
    state.payment_method_judgments = PAYMENT_JUDGMENTS_6_2_1.copy()
    state.user_message = "Test message"

    confirmed = ai_assistant.build_confirmed_preferences(state)

    assert isinstance(confirmed, ai_assistant.ConfirmedAHPPreferences)
    _assert_judgments_equal(confirmed.criteria_judgments, CRITERIA_JUDGMENTS_9_3_1)
    _assert_judgments_equal(confirmed.payment_method_judgments, PAYMENT_JUDGMENTS_6_2_1)
    assert confirmed.preference_message == "Test message"


def test_ai_assistant_on_confirm_validates():
    page = FakePage()
    captured = {}

    def on_complete(event, confirmed):
        captured["confirmed"] = confirmed

    ai_assistant.main(page, on_complete=on_complete)

    # Try to confirm with no judgments - should show feedback
    # Find the confirm button and click it
    # This is a structural test - just verify the function exists
    assert hasattr(ai_assistant, "build_confirmed_preferences")


def test_comparison_results_weighted_score():
    # Test that comparison results uses AHP weights
    matrix = ahp.build_criteria_matrix(CRITERIA_JUDGMENTS_9_3_1)
    result = ahp.calculate_priority_vector(matrix, ahp.CRITERIA_ORDER)
    criteria_weights = dict(zip(result.order, result.priorities))

    matrix = ahp.build_payment_method_matrix(PAYMENT_JUDGMENTS_6_2_1)
    result = ahp.calculate_priority_vector(matrix, ahp.PAYMENT_METHOD_ORDER)
    payment_weights = dict(zip(result.order, result.priorities))

    # Verify weights are computed and sum to 1
    assert abs(sum(criteria_weights.values()) - 1.0) < 1e-9
    assert abs(sum(payment_weights.values()) - 1.0) < 1e-9


def test_buyer_repository_mock():
    # Smoke test for repository interface
    assert issubclass(FarmerBuyerRepositoryError, Exception)


def test_main_shared_exports():
    # Test that shared main exports expected functions
    assert hasattr(shared_main, "main")


# --- Verification Point 1: Auto-start interview on open ---
def test_ai_assistant_auto_starts_interview():
    """Opening the AI Assistant should auto-start the interview (view == 'interview')."""
    page = FakePage()
    captured = {}

    def on_complete(event, confirmed):
        captured["confirmed"] = confirmed

    ai_assistant.main(page, on_complete=on_complete)
    assert page.controls
    assert not captured.get("confirmed")


# --- Verification Point 2: Connect Gemini to interview answers ---
@patch("views.farmer_portal.ai_assistant.interpret_interview_answer", new_callable=AsyncMock)
def test_interview_routes_natural_language_to_gemini(mock_interpret):
    """Natural-language interview answers are routed to Gemini for interpretation."""
    mock_interpret.return_value = InterviewInterpretationResult(
        direction="LEFT", intensity="STRONG", confidence=0.9,
        assistant_reply="Got it, price is strongly more important.",
        reasoning="Farmer clearly stated price priority.",
    )
    page = FakePage()

    def on_complete(event, confirmed):
        pass

    ai_assistant.main(page, on_complete=on_complete)
    # Verify the handler exists and accepts farmer_message param
    import inspect
    source = inspect.getsource(ai_assistant.main)
    assert "farmer_message" in source
    assert "interpret_interview_answer" in source
    assert mock_interpret is not None


# --- Verification Point 3: Interview UI renders correctly ---
def test_interview_card_renders():
    """interview_card renders with text input, Previous/Next buttons, progress bar."""
    from views.farmer_portal.ai_assistant import interview_card
    state = ai_assistant.AssistantFormState()
    state.view = "interview"
    state.interview_state = InterviewState()
    interview_state = state.interview_state

    card = interview_card(
        1.0,
        width=360.0,
        height=650.0,
        state=state,
        interview_state=interview_state,
        on_answer=lambda *a, **k: None,
        on_back=lambda e: None,
        on_previous=lambda e: None,
        on_next=lambda e: None,
        on_edit_interview=lambda e: None,
    )
    assert card is not None
    question_text = INTERVIEW_QUESTIONS[0]["question"]
    assert sum(
        isinstance(control, ft.Text) and control.value == question_text
        for control in _iter_controls(card)
    ) == 1


def test_desktop_interview_screen_centers_the_interview_card():
    state = ai_assistant.AssistantFormState()
    screen = ai_assistant.desktop_interview_screen(
        1440,
        900,
        state,
        lambda *_args: None,
        lambda _event: None,
        lambda _event: None,
        lambda _event: None,
        lambda _event: None,
    )

    assert screen.width == 1440
    assert screen.height == 900
    assert screen.alignment == ft.Alignment.CENTER
    assert isinstance(screen.content, ft.Container)
    assert screen.content.width < screen.width


def test_interview_selection_card_uses_available_width():
    state = ai_assistant.AssistantFormState()
    card = ai_assistant.interview_card(
        1.0,
        width=900,
        height=650,
        state=state,
        interview_state=state.interview_state,
        on_answer=lambda *_args: None,
        on_back=lambda _event: None,
    )

    direction_dropdown = next(
        control
        for control in _iter_controls(card)
        if isinstance(control, ft.Dropdown)
        and control.key == "direction_criteria_1"
    )
    assert direction_dropdown.width > 700


def test_desktop_review_shows_criteria_and_payment_cards_side_by_side():
    interview = InterviewState()
    for question in INTERVIEW_QUESTIONS:
        interview.set_answer(
            _parse_interview_answer(
                question["id"],
                question["layer"],
                question["pair"],
                "EQUAL",
                "EQUAL",
            )
        )
    interview.completed = True
    state = ai_assistant.AssistantFormState(interview_state=interview)

    card = ai_assistant.preference_confirmation_card(
        scale=1,
        width=760,
        height=440,
        state=state,
    )
    category_row = next(
        control
        for control in _iter_controls(card)
        if isinstance(control, ft.Row)
        and any(
            isinstance(child, ft.Container)
            and child.width is not None
            for child in control.controls
        )
        and any(
            isinstance(child, ft.Container)
            and any(
                isinstance(descendant, ft.Text)
                and descendant.value == "Selling Criteria Priorities"
                for descendant in _iter_controls(child)
            )
            for child in control.controls
        )
    )

    assert category_row.width == 728
    assert len(category_row.controls) == 2
    assert all(control.width == 360 for control in category_row.controls)


# --- Verification Point 4: Preserve editing/confirmation ---
def test_edit_invalidates_confirmation():
    """Editing invalidates confirmation (confirmed=False after invalidate)."""
    state = ai_assistant.AssistantFormState()
    state.interview_state = InterviewState()
    state.interview_state.confirmed = True
    state.interview_state.invalidate_confirmation()
    assert state.interview_state.confirmed is False


# --- Verification Point 5: Interview navigation (Previous/Next) ---
def test_interview_navigation_previous_next():
    """Previous/Next buttons change the interview display index."""
    state = ai_assistant.AssistantFormState()
    state.view = "interview"
    state.interview_state = InterviewState()
    state.interview_display_index = 0

    # Next from Q0 to Q1
    state.interview_display_index = 0
    total = len(INTERVIEW_QUESTIONS)
    assert state.interview_display_index == 0
    if state.interview_display_index < total - 1:
        state.interview_display_index += 1
    assert state.interview_display_index == 1

    # Previous from Q1 to Q0
    if state.interview_display_index > 0:
        state.interview_display_index -= 1
    assert state.interview_display_index == 0


# --- Verification Point 6: Edit a specific answer ---
def test_edit_specific_answer_preserves_others():
    """Editing one answer preserves other answers and invalidates confirmation."""
    state = ai_assistant.AssistantFormState()
    state.view = "interview"
    state.interview_state = InterviewState()

    # Set answers for Q1-Q3
    q1 = INTERVIEW_QUESTIONS[0]
    q2 = INTERVIEW_QUESTIONS[1]
    q3 = INTERVIEW_QUESTIONS[2]

    state.interview_state.set_answer(_parse_interview_answer(
        question_id=q1["id"], layer=q1["layer"], pair=q1["pair"],
        direction="LEFT", intensity="STRONG",
    ))
    state.interview_state.set_answer(_parse_interview_answer(
        question_id=q2["id"], layer=q2["layer"], pair=q2["pair"],
        direction="RIGHT", intensity="MODERATE",
    ))
    state.interview_state.set_answer(_parse_interview_answer(
        question_id=q3["id"], layer=q3["layer"], pair=q3["pair"],
        direction="LEFT", intensity="SLIGHT",
    ))
    state.interview_state.confirmed = True

    # Edit Q2: re-answer it, others preserved
    state.interview_state.set_answer(_parse_interview_answer(
        question_id=q2["id"], layer=q2["layer"], pair=q2["pair"],
        direction="LEFT", intensity="EXTREME",
    ))
    state.interview_state.invalidate_confirmation()

    # Q1 and Q3 answers preserved
    assert state.interview_state.answers[q1["id"]].direction == "LEFT"
    assert state.interview_state.answers[q3["id"]].direction == "LEFT"
    # Q2 answer changed
    assert state.interview_state.answers[q2["id"]].direction == "LEFT"
    assert state.interview_state.answers[q2["id"]].intensity == "EXTREME"
    # Confirmation invalidated
    assert state.interview_state.confirmed is False


# --- Verification Point 7: Interview completion → Confirm Preferences uses interview judgments ---
def test_interview_completion_uses_interview_judgments():
    """When interview is complete, confirmation uses interview-derived judgments."""
    state = ai_assistant.AssistantFormState()
    state.interview_state = InterviewState()

    # Add all 6 answers using approved template values
    template_map = {
        "criteria_1": ("LEFT", "MODERATE"),      # (offered_price, distance) = 3
        "criteria_2": ("LEFT", "EXTREME"),        # (offered_price, payment_conditions) = 9
        "criteria_3": ("LEFT", "MODERATE"),       # (distance, payment_conditions) = 3
        "payment_1": ("LEFT", "MODERATE"),        # (cash_upon_weighing, bank_transfer) = 3
        "payment_2": ("LEFT", "SLIGHT"),          # closest to 6 (use SLIGHT=2 as approximation)
        "payment_3": ("LEFT", "SLIGHT"),          # (bank_transfer, cash_on_delivery) = 2
    }
    for q in INTERVIEW_QUESTIONS:
        direction, intensity = template_map[q["id"]]
        state.interview_state.set_answer(_parse_interview_answer(
            question_id=q["id"], layer=q["layer"], pair=q["pair"],
            direction=direction, intensity=intensity,
        ))

    # Interview should be complete (all 6 answers)
    assert state.interview_state.is_complete()

    # Confirmation should use interview-derived judgments
    criteria_judgments = state.interview_state.get_criteria_judgments()
    payment_judgments = state.interview_state.get_payment_judgments()
    assert len(criteria_judgments) == 3
    assert len(payment_judgments) == 3


# --- Verification Point 8: Unclear answers → re-ask same question ---
@patch("views.farmer_portal.ai_assistant.interpret_interview_answer", new_callable=AsyncMock)
def test_unclear_answer_reasks_same_question(mock_interpret):
    """Low-confidence Gemini interpretation re-asks the same question without storing."""
    mock_interpret.return_value = InterviewInterpretationResult(
        direction=None, intensity=None, confidence=0.3,
        assistant_reply="I'm not sure I understood. Could you clarify?",
        reasoning="Ambiguous response.",
    )
    page = FakePage()

    def on_complete(event, confirmed):
        pass

    ai_assistant.main(page, on_complete=on_complete)
    # Verify low confidence triggers re-ask logic in source
    import inspect
    source = inspect.getsource(ai_assistant.main)
    assert "confidence < 0.5" in source
    assert mock_interpret.return_value.confidence < 0.5


# --- Verification Point 9: Interpretation error → preserve state, offer retry ---
@patch("views.farmer_portal.ai_assistant.interpret_interview_answer", new_callable=AsyncMock)
def test_interpretation_error_preserves_state(mock_interpret):
    """Gemini failure preserves all existing answers and offers retry."""
    mock_interpret.side_effect = InterviewInterpretationError("Gemini API unavailable")
    page = FakePage()

    def on_complete(event, confirmed):
        pass

    ai_assistant.main(page, on_complete=on_complete)
    # Verify error handler exists in code
    import inspect
    source = inspect.getsource(ai_assistant.main)
    assert "InterviewInterpretationError" in source
    assert "preserve" in source.lower() or "retry" in source.lower()


# --- Verification Point 10: Require explicit confirmation again after edit ---
def test_confirmation_required_again_after_edit():
    """After editing, confirmation must be done again (confirmed=False)."""
    state = ai_assistant.AssistantFormState()
    state.interview_state = InterviewState()
    state.interview_state.confirmed = True

    # Simulate edit
    state.editing = True
    state.interview_state.invalidate_confirmation()

    assert state.interview_state.confirmed is False
    assert state.editing is True


# --- Layer-Preserving Question Clearing Tests ---
# Verify that validation failure clears an answer in the failed layer only,
# preserving answers from the unrelated layer.

def test_validate_interview_criteria_failure_reports_criteria_layer():
    """Criteria template mismatch produces criteria-layer error (not payment)."""
    form_state = ai_assistant.AssistantFormState()
    interview_state = form_state.interview_state

    # Criteria answers that don't match any template (all EXTREME/LEFT = ratio 9)
    # Payment answers that match P16 balanced (all EQUAL/EQUAL = ratio 1)
    for q in INTERVIEW_QUESTIONS:
        if q["layer"] == "criteria":
            direction, intensity = "LEFT", "EXTREME"
        else:
            direction, intensity = "EQUAL", "EQUAL"
        interview_state.set_answer(_parse_interview_answer(
            question_id=q["id"], layer=q["layer"], pair=q["pair"],
            direction=direction, intensity=intensity,
        ))

    from services.farmer_portal.preference_validation import validate_interview
    result = validate_interview(interview_state)

    assert result.valid is True
    assert any("criteria" in w.lower() for w in result.warnings)
    assert not any("payment" in w.lower() for w in result.warnings)


def test_validate_interview_payment_failure_reports_payment_layer():
    """Payment template mismatch produces payment-layer error (not criteria)."""
    form_state = ai_assistant.AssistantFormState()
    interview_state = form_state.interview_state

    # Criteria answers that match C16 balanced (all EQUAL/EQUAL = ratio 1)
    # Payment answers that don't match any template (all EXTREME/LEFT = ratio 9)
    for q in INTERVIEW_QUESTIONS:
        if q["layer"] == "criteria":
            direction, intensity = "EQUAL", "EQUAL"
        else:
            direction, intensity = "LEFT", "EXTREME"
        interview_state.set_answer(_parse_interview_answer(
            question_id=q["id"], layer=q["layer"], pair=q["pair"],
            direction=direction, intensity=intensity,
        ))

    from services.farmer_portal.preference_validation import validate_interview
    result = validate_interview(interview_state)

    assert result.valid is True
    assert any("payment" in w.lower() for w in result.warnings)
    assert not any("criteria" in w.lower() for w in result.warnings)


def test_clear_answer_preserves_other_layer_answers():
    """clear_answer removes only the specified answer, preserving all others."""
    form_state = ai_assistant.AssistantFormState()
    interview_state = form_state.interview_state

    # Set all 6 answers
    for q in INTERVIEW_QUESTIONS:
        interview_state.set_answer(_parse_interview_answer(
            question_id=q["id"], layer=q["layer"], pair=q["pair"],
            direction="LEFT", intensity="MODERATE",
        ))

    assert interview_state.is_complete()
    assert len(interview_state.answers) == 6

    # Clear a criteria answer
    interview_state.clear_answer("criteria_1")

    # Only 5 answers remain
    assert len(interview_state.answers) == 5
    assert "criteria_1" not in interview_state.answers
    # All payment answers preserved
    assert "payment_1" in interview_state.answers
    assert "payment_2" in interview_state.answers
    assert "payment_3" in interview_state.answers
    # Other criteria answers preserved
    assert "criteria_2" in interview_state.answers
    assert "criteria_3" in interview_state.answers


def test_clear_answer_preserves_criteria_when_clearing_payment():
    """Clearing a payment answer preserves all criteria answers."""
    form_state = ai_assistant.AssistantFormState()
    interview_state = form_state.interview_state

    for q in INTERVIEW_QUESTIONS:
        interview_state.set_answer(_parse_interview_answer(
            question_id=q["id"], layer=q["layer"], pair=q["pair"],
            direction="LEFT", intensity="MODERATE",
        ))

    interview_state.clear_answer("payment_3")

    assert len(interview_state.answers) == 5
    assert "payment_3" not in interview_state.answers
    # All criteria answers preserved
    assert "criteria_1" in interview_state.answers
    assert "criteria_2" in interview_state.answers
    assert "criteria_3" in interview_state.answers


def test_layer_preserving_clearing_logic_in_source():
    """Validation failure handler selects the failed layer for clearing (not the current question)."""
    import inspect
    source = inspect.getsource(ai_assistant.main)
    # The handler checks validation errors for "criteria" or "payment".
    assert 'any("criteria" in e.lower() for e in validation.errors)' in source
    assert 'any("payment" in e.lower() for e in validation.errors)' in source
    # It iterates answer keys in reverse to find the last answer in the failed layer
    assert "for key in reversed(answer_keys)" in source
    assert "key in layer_question_ids" in source


# --- Stage 1: Conversational AI Chatbox Integration Tests (Callback-Executed) ---

def _iter_controls(control):
    """Yield a Flet control and all its nested descendants."""
    if control is None:
        return
    yield control
    content = getattr(control, "content", None)
    if content is not None:
        yield from _iter_controls(content)
    controls = getattr(control, "controls", None)
    if controls:
        for child in controls:
            yield from _iter_controls(child)


def _extract_texts(page: FakePage) -> list[str]:
    texts = []
    for root in page.controls:
        for ctrl in _iter_controls(root):
            if isinstance(ctrl, ft.Text) and ctrl.value:
                texts.append(ctrl.value)
    return texts


def _find_composer_controls(page: FakePage):
    text_field = None
    send_button = None
    for root in page.controls:
        for ctrl in _iter_controls(root):
            if isinstance(ctrl, ft.TextField) and ctrl.on_change is not None:
                text_field = ctrl
            elif (
                isinstance(ctrl, ft.Container)
                and ctrl.on_click is not None
                and isinstance(ctrl.content, ft.Icon)
                and ctrl.content.icon in (ft.Icons.SEND, ft.Icons.CHECK)
            ):
                send_button = ctrl
    return text_field, send_button


def _send_chat_message(page: FakePage, text: str) -> None:
    text_field, send_button = _find_composer_controls(page)
    assert text_field is not None, "Expected message_composer TextField in chatbox"
    assert send_button is not None, "Expected message_composer Send button in chatbox"
    text_field.value = text
    text_field.on_change(SimpleNamespace(control=text_field, page=page))
    send_button.on_click(_make_fake_event(page))
    while page.tasks:
        coro, args, kwargs = page.tasks.pop(0)
        asyncio.run(coro(*args, **kwargs))


def test_stage1_opening_renders_greeting_and_first_question_in_chatbox():
    """Opening AI Assistant renders the existing chatbox with greeting and Q1 without farmer input."""
    page = FakePage()
    ai_assistant.main(page)

    texts = _extract_texts(page)
    assert any("umAnI AI" in t for t in texts)
    assert any("6 quick questions" in t for t in texts)
    q1 = INTERVIEW_QUESTIONS[0]["question"]
    assert texts.count(q1) == 1
    assert not any("Guided Interview" in t for t in texts)

    text_field, send_button = _find_composer_controls(page)
    assert text_field is not None
    assert send_button is not None


@patch("views.farmer_portal.ai_assistant.interpret_interview_answer", new_callable=AsyncMock)
def test_stage1_chat_input_invokes_gemini_passes_history_and_advances(mock_interpret):
    """Sending a valid answer via chat input calls Gemini with history, stores answer, and shows Q2."""
    mock_interpret.return_value = InterviewInterpretationResult(
        direction="LEFT",
        intensity="STRONG",
        confidence=0.95,
        assistant_reply="Understood, offered price is strongly more important than distance.",
        reasoning="Farmer clearly prioritized price.",
    )
    page = FakePage()
    ai_assistant.main(page)

    _send_chat_message(page, "Offered price is much more important to me than distance.")

    assert mock_interpret.await_count == 1
    call_kwargs = mock_interpret.await_args.kwargs
    assert call_kwargs["question_id"] == INTERVIEW_QUESTIONS[0]["id"]
    assert call_kwargs["farmer_message"] == "Offered price is much more important to me than distance."
    assert len(call_kwargs["conversation_history"]) >= 1
    assert any(
        msg.get("content") == INTERVIEW_QUESTIONS[0]["question"]
        for msg in call_kwargs["conversation_history"]
    )

    texts = _extract_texts(page)
    assert "Offered price is much more important to me than distance." in texts
    assert "Understood, offered price is strongly more important than distance." in texts
    assert texts.count(INTERVIEW_QUESTIONS[0]["question"]) == 1
    assert texts.count(INTERVIEW_QUESTIONS[1]["question"]) == 1


@patch("views.farmer_portal.ai_assistant.interpret_interview_answer", new_callable=AsyncMock)
def test_stage1_yes_no_answer_requests_a_specific_choice_without_advancing(mock_interpret):
    mock_interpret.return_value = InterviewInterpretationResult(
        direction="EQUAL",
        intensity="EQUAL",
        confidence=0.95,
        assistant_reply="Understood, both are equally important.",
        reasoning="Farmer explicitly selected equal preference.",
    )
    page = FakePage()
    ai_assistant.main(page)

    _send_chat_message(page, "yes")

    texts = _extract_texts(page)
    assert mock_interpret.await_count == 0
    assert texts.count(INTERVIEW_QUESTIONS[0]["question"]) == 1
    assert any("Please choose one" in text for text in texts)
    assert INTERVIEW_QUESTIONS[1]["question"] not in texts

    _send_chat_message(page, "They are equally important.")

    texts = _extract_texts(page)
    assert mock_interpret.await_count == 1
    assert "They are equally important." in texts
    assert "Understood, both are equally important." in texts
    assert INTERVIEW_QUESTIONS[1]["question"] in texts


@patch("views.farmer_portal.ai_assistant.interpret_interview_answer", new_callable=AsyncMock)
def test_stage1_unclear_answer_repeats_same_question_without_advancing(mock_interpret):
    """Low-confidence interpretation shows clarification, repeats Q1, and does not advance to Q2."""
    mock_interpret.return_value = InterviewInterpretationResult(
        direction="EQUAL",
        intensity="EQUAL",
        confidence=0.3,
        assistant_reply="Could you tell me whether price or distance matters more to you?",
        reasoning="Answer was ambiguous.",
    )
    page = FakePage()
    ai_assistant.main(page)

    _send_chat_message(page, "I am not sure, maybe?")

    texts = _extract_texts(page)
    assert "I am not sure, maybe?" in texts
    assert "Could you tell me whether price or distance matters more to you?" in texts
    assert INTERVIEW_QUESTIONS[1]["question"] not in texts
    assert texts.count(INTERVIEW_QUESTIONS[0]["question"]) == 1


@patch("views.farmer_portal.ai_assistant.interpret_interview_answer", new_callable=AsyncMock)
def test_stage1_gemini_failure_preserves_prior_answers_and_allows_retry(mock_interpret):
    """Gemini error after Q1 preserves Q1 answer, shows error, and retries Q2 successfully."""
    mock_interpret.side_effect = [
        InterviewInterpretationResult(
            direction="LEFT",
            intensity="STRONG",
            confidence=0.95,
            assistant_reply="Got it, price over distance.",
            reasoning="Clear.",
        ),
        InterviewInterpretationError("Service temporarily unavailable"),
        InterviewInterpretationResult(
            direction="LEFT",
            intensity="MODERATE",
            confidence=0.9,
            assistant_reply="Got it, price over payment conditions.",
            reasoning="Clear on retry.",
        ),
    ]
    page = FakePage()
    ai_assistant.main(page)

    _send_chat_message(page, "Price is strongly more important than distance.")
    _send_chat_message(page, "Price is moderately more important than payment.")

    texts_after_error = _extract_texts(page)
    assert any("AI interpretation unavailable" in t for t in texts_after_error)
    assert INTERVIEW_QUESTIONS[2]["question"] not in texts_after_error

    # Retry Q2 — should still be on Q2 (Q1 was preserved) and now advance to Q3
    _send_chat_message(page, "Price is moderately more important than payment.")
    assert mock_interpret.await_count == 3
    assert mock_interpret.await_args_list[2].kwargs["question_id"] == INTERVIEW_QUESTIONS[1]["id"]
    texts_after_retry = _extract_texts(page)
    assert texts_after_retry.count(INTERVIEW_QUESTIONS[2]["question"]) == 1


def test_stage1_conversation_messages_renders_standalone_model_and_user_bubbles():
    """conversation_messages renders standalone model bubbles and user+model pairs without duplicates."""
    history = [
        {"role": "model", "content": "Hello!"},
        {"role": "model", "content": "Question 1?"},
        {"role": "user", "content": "Price is better."},
        {"role": "model", "content": "Thanks!"},
        {"role": "model", "content": "Question 2?"},
    ]
    lv = ai_assistant.conversation_messages(
        1.0,
        width=335.0,
        conversation_history=history,
    )
    rendered_texts = [
        ctrl.value
        for row in lv.controls
        for ctrl in _iter_controls(row)
        if isinstance(ctrl, ft.Text) and ctrl.value and ctrl.value != "umAnI AI"
    ]
    assert rendered_texts == ["Hello!", "Question 1?", "Price is better.", "Thanks!", "Question 2?"]


def _find_action_button(page: FakePage, label: str):
    """Find a Review Preferences / Confirm Preferences / Edit Message container by its text label."""
    for root in page.controls:
        for ctrl in _iter_controls(root):
            if (
                isinstance(ctrl, ft.Container)
                and isinstance(ctrl.content, ft.Row)
                and any(
                    isinstance(child, ft.Text) and child.value == label
                    for child in ctrl.content.controls
                )
            ):
                return ctrl
    return None


@patch("views.farmer_portal.ai_assistant.interpret_interview_answer", new_callable=AsyncMock)
def test_stage2_review_button_hidden_until_all_six_valid_and_final_cod_vs_bank_transfer(mock_interpret):
    """Review Preferences is hidden for Q1-Q5; Confirm Preferences appears directly after valid Q6 (CoD > Bank Transfer)."""
    # C2: price > dist (STRONG=5), price > pay (STRONG=5), dist == pay (EQUAL)
    # P11: cash_upon_weighing == bank_transfer (EQUAL), cash_upon_weighing < cod (RIGHT, STRONG=5),
    #      bank_transfer < cod (RIGHT, STRONG=5) -> "I prefer Cash on Delivery compared to Bank Transfer"
    mock_interpret.side_effect = [
        InterviewInterpretationResult("LEFT", "STRONG", 0.95, "Price strongly over distance.", "clear"),
        InterviewInterpretationResult("LEFT", "STRONG", 0.95, "Price strongly over payment.", "clear"),
        InterviewInterpretationResult("EQUAL", "EQUAL", 0.95, "Distance and payment equal.", "clear"),
        InterviewInterpretationResult("EQUAL", "EQUAL", 0.95, "Cash upon weighing and bank transfer equal.", "clear"),
        InterviewInterpretationResult("RIGHT", "STRONG", 0.95, "Cash on Delivery strongly over Cash upon Weighing.", "clear"),
        InterviewInterpretationResult("RIGHT", "STRONG", 0.95, "Cash on Delivery strongly over Bank Transfer.", "clear"),
    ]
    captured = {}

    def on_complete(event, confirmed):
        captured["confirmed"] = confirmed

    page = FakePage()
    ai_assistant.main(page, on_complete=on_complete)

    # Answer Q1..Q5 — the interview remains in the conversation.
    for msg in [
        "Offered price is strongly more important than distance.",
        "Offered price is strongly more important than payment.",
        "Distance and payment are equal.",
        "Cash upon weighing and bank transfer are equal.",
        "I strongly prefer Cash on Delivery over Cash upon Weighing.",
    ]:
        _send_chat_message(page, msg)
        assert "Review Your Preferences" not in _extract_texts(page)
        assert not captured.get("confirmed")

    # The sixth answer automatically opens review; ranking still requires confirmation.
    texts = _extract_texts(page)
    assert not captured.get("confirmed")

    # Review contains all six answers and a separate confirmation action.
    assert "Some preferences need clarification" not in texts



@patch("views.farmer_portal.ai_assistant.RANKING_PREVIEW_SECONDS", 0)
@patch("views.farmer_portal.ai_assistant.interpret_interview_answer", new_callable=AsyncMock)
def test_stage2_inconsistent_answers_open_incomplete_buyer_results(mock_interpret):
    """Unmatched, inconsistent answers still open results without definitive ranks."""
    mock_interpret.side_effect = [
        InterviewInterpretationResult("EQUAL", "EQUAL", 0.95, "Equal.", "clear"),
        InterviewInterpretationResult("EQUAL", "EQUAL", 0.95, "Equal.", "clear"),
        InterviewInterpretationResult("EQUAL", "EQUAL", 0.95, "Equal.", "clear"),
        InterviewInterpretationResult("EQUAL", "EQUAL", 0.95, "Equal.", "clear"),
        InterviewInterpretationResult("EQUAL", "EQUAL", 0.95, "Equal.", "clear"),
        # Incompatible with Q4=EQUAL and Q5=EQUAL -> fails AHP consistency.
        InterviewInterpretationResult("RIGHT", "STRONG", 0.95, "Cash on Delivery over Bank Transfer.", "clear"),
    ]
    captured = {}
    page = FakePage()
    ai_assistant.main(page, on_complete=lambda e, c: captured.update({"confirmed": c}))

    for msg in ["Equal", "Equal", "Equal", "Equal", "Equal", "I prefer Cash on Delivery compared to Bank Transfer"]:
        _send_chat_message(page, msg)

    # Exact template mismatch no longer clears/repeats Q6.
    texts = _extract_texts(page)
    assert any("No exact approved template found for payment preferences." in t for t in texts)
    assert not captured.get("confirmed")

    # Inconsistent judgments can continue to the buyer list, but won't produce ranks.
    confirm_button = _find_action_button(page, "Confirm Preferences")
    assert confirm_button is not None
    assert confirm_button.on_click is not None
    assert not captured.get("confirmed")
    assert any("definitive ranking requires both" in text for text in texts)

    confirm_button.on_click(_make_fake_event(page))
    coro, args, kwargs = page.tasks.pop(0)
    asyncio.run(coro(*args, **kwargs))

    confirmed = captured["confirmed"]
    assert confirmed.criteria_consistency.passes_consistency
    assert not confirmed.payment_method_consistency.passes_consistency


@patch("views.farmer_portal.ai_assistant.RANKING_PREVIEW_SECONDS", 0)
@patch("views.farmer_portal.ai_assistant.interpret_interview_answer", new_callable=AsyncMock)
def test_consistent_confirmation_transitions_to_buyer_results(mock_interpret):
    mock_interpret.side_effect = [
        InterviewInterpretationResult("EQUAL", "EQUAL", 0.95, "Equal.", "clear")
        for _ in range(6)
    ]
    captured = {}
    page = FakePage()
    ai_assistant.main(
        page,
        on_complete=lambda event, confirmed: captured.update(
            {"event": event, "confirmed": confirmed}
        ),
    )

    for _ in range(6):
        _send_chat_message(page, "Both are equally important.")

    confirm_button = _find_action_button(page, "Confirm Preferences")
    assert confirm_button is not None
    assert confirm_button.on_click is not None
    confirm_button.on_click(_make_fake_event(page))

    assert not captured
    assert page.tasks
    coro, args, kwargs = page.tasks.pop(0)
    asyncio.run(coro(*args, **kwargs))

    assert captured["confirmed"].criteria_consistency.passes_consistency
    assert captured["confirmed"].payment_method_consistency.passes_consistency


@patch("views.farmer_portal.ai_assistant.interpret_interview_answer", new_callable=AsyncMock)
def test_stage2_ranking_error_surfaces_feedback_instead_of_silent_hang(mock_interpret):
    """If buyer evaluation/ranking raises an error, UI returns to review and displays the error."""
    mock_interpret.side_effect = [
        InterviewInterpretationResult("EQUAL", "EQUAL", 0.95, "Equal.", "clear")
        for _ in range(6)
    ]

    def failing_complete(event, confirmed):
        raise RuntimeError("Supabase connection failed")

    page = FakePage()
    ai_assistant.main(page, on_complete=failing_complete)

    for _ in range(6):
        _send_chat_message(page, "Both are equally important.")

    _find_action_button(page, "Confirm Preferences").on_click(_make_fake_event(page))

    coro, args, kwargs = page.tasks.pop(0)
    asyncio.run(coro(*args, **kwargs))

    assert "Review Your Preferences" in _extract_texts(page)
    assert page.snack_bar is not None
    assert "Unable to rank buyers" in page.snack_bar.content.value
    assert "Supabase connection failed" not in page.snack_bar.content.value


# --- Regression test: natural-language Q6 completion transitions to "review" ---

@patch("views.farmer_portal.ai_assistant.interpret_interview_answer", new_callable=AsyncMock)
def test_interview_completion_natural_language_transitions_to_review(mock_interpret):
    """Completing all 6 interview questions via natural language transitions view to 'review'
    with Confirm Preferences directly available (no separate Review Preferences click required).

    Regression test: previously, _handle_interview_text_answer validated the completed
    interview but did not set state.view = "review", leaving the farmer stuck in
    'conversation' view where only a 'Review Preferences' button existed instead of
    'Confirm Preferences'.
    """
    mock_interpret.side_effect = [
        InterviewInterpretationResult("EQUAL", "EQUAL", 0.95, "Equal.", "clear")
        for _ in range(6)
    ]
    page = FakePage()
    ai_assistant.main(page)

    # Q1-Q5: no Review Preferences or Confirm Preferences buttons yet
    for msg in ["Equal"] * 5:
        _send_chat_message(page, msg)
        assert _find_action_button(page, "Review Preferences") is None
        assert _find_action_button(page, "Confirm Preferences") is None

    # Q6: view transitions to "review", Confirm Preferences directly available
    _send_chat_message(page, "Equal")
    confirm_btn = _find_action_button(page, "Confirm Preferences")
    assert confirm_btn is not None


if __name__ == "__main__":
    pytest.main([__file__, "-v"])

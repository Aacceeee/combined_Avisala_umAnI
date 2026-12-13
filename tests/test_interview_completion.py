import flet as ft

from views.farmer_portal.ai_assistant import (
    AssistantFormState,
    desktop_review,
    mobile_review,
)
from services.farmer_portal.preference_validation import (
    INTERVIEW_QUESTIONS,
    InterviewState,
    _parse_interview_answer,
    validate_interview,
)


def _interview_with_answers(
    criteria_answers: tuple[tuple[str, str], ...],
    payment_answers: tuple[tuple[str, str], ...],
) -> InterviewState:
    state = InterviewState()
    for question, (direction, intensity) in zip(
        INTERVIEW_QUESTIONS,
        criteria_answers + payment_answers,
        strict=True,
    ):
        state.set_answer(
            _parse_interview_answer(
                question["id"],
                question["layer"],
                question["pair"],
                direction,
                intensity,
            )
        )
    return state


def test_complete_consistent_answers_without_exact_templates_can_proceed() -> None:
    state = _interview_with_answers(
        (("LEFT", "STRONG"), ("LEFT", "MODERATE"), ("EQUAL", "EQUAL")),
        (("EQUAL", "EQUAL"), ("EQUAL", "EQUAL"), ("EQUAL", "EQUAL")),
    )

    result = validate_interview(state)

    assert result.valid is True
    assert state.completed is True
    assert "No exact approved template found for criteria." in result.warnings


def test_incomplete_interview_still_cannot_proceed() -> None:
    state = _interview_with_answers(
        (("LEFT", "STRONG"), ("LEFT", "MODERATE"), ("EQUAL", "EQUAL")),
        (("EQUAL", "EQUAL"), ("EQUAL", "EQUAL"), ("EQUAL", "EQUAL")),
    )
    state.clear_answer("payment_3")

    result = validate_interview(state)

    assert result.valid is False
    assert state.completed is False
    assert result.errors == ("All 6 interview questions must be answered before proceeding.",)


def test_unmatched_interview_opens_review_with_warning_and_actions() -> None:
    interview = _interview_with_answers(
        (("LEFT", "STRONG"), ("LEFT", "MODERATE"), ("EQUAL", "EQUAL")),
        (("EQUAL", "EQUAL"), ("EQUAL", "EQUAL"), ("EQUAL", "EQUAL")),
    )
    result = validate_interview(interview)
    review = mobile_review(
        1.0,
        lambda _event: None,
        lambda _event: None,
        lambda _event: None,
        state=AssistantFormState(
            interview_state=interview,
            interview_warning=" ".join(result.warnings),
        ),
    )

    def walk(control: ft.Control):
        yield control
        for child in getattr(control, "controls", []) or []:
            yield from walk(child)
        content = getattr(control, "content", None)
        if content is not None and not isinstance(content, str):
            yield from walk(content)

    controls = list(walk(review))
    texts = [
        control.value
        for control in controls
        if isinstance(control, ft.Text) and isinstance(control.value, str)
    ]
    confirm_action = next(
        control
        for control in controls
        if isinstance(control, ft.Container)
        and isinstance(control.content, ft.Row)
        and any(
            isinstance(child, ft.Text) and child.value == "Confirm Preferences"
            for child in control.content.controls
        )
    )

    assert "Edit Answers" in texts
    assert any("No exact approved template found for criteria." in text for text in texts)
    assert confirm_action.on_click is not None


def test_inconsistent_interview_can_continue_with_unranked_results() -> None:
    interview = _interview_with_answers(
        (("LEFT", "MODERATE"), ("LEFT", "STRONG"), ("LEFT", "MODERATE")),
        (("RIGHT", "MODERATE"), ("RIGHT", "MODERATE"), ("LEFT", "MODERATE")),
    )
    validation = validate_interview(interview)
    state = AssistantFormState(
        interview_state=interview,
        interview_warning=" ".join(validation.warnings),
    )

    def walk(root: ft.Control):
        controls = []
        pending = [root]
        while pending:
            control = pending.pop()
            controls.append(control)
            pending.extend(getattr(control, "controls", []) or [])
            content = getattr(control, "content", None)
            if content is not None and not isinstance(content, str):
                pending.append(content)
        return controls

    for review in (
        mobile_review(
            1.0,
            lambda _event: None,
            lambda _event: None,
            lambda _event: None,
            state=state,
        ),
        desktop_review(
            1366,
            900,
            lambda _event: None,
            lambda _event: None,
            lambda _event: None,
            state=state,
        ),
    ):
        controls = walk(review)
        confirm_action = next(
            control
            for control in controls
            if isinstance(control, ft.Container)
            and isinstance(control.content, ft.Row)
            and any(
                isinstance(child, ft.Text)
                and child.value == "Confirm Preferences"
                for child in control.content.controls
            )
        )
        assert confirm_action.on_click is not None
        texts = [
            control.value
            for control in controls
            if isinstance(control, ft.Text) and isinstance(control.value, str)
        ]
        assert any("Inconsistent (CR = 0.117 > 0.10)." in text for text in texts)
        assert any("definitive ranking requires both" in text for text in texts)

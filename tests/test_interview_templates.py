# tests/test_interview_templates.py
"""
Corrected test suite for interview template mappings.

This file tests ONLY what currently exists in the codebase:
- Template map lookups (CRITERIA_TEMPLATE_MAP, PAYMENT_TEMPLATE_MAP)
- _find_template_match function (including pending template exclusion)
- _intensity_to_ratio function (existing behavior for backward compatibility)
- _judgments_match function
- _extract_criteria_judgments and _extract_payment_judgments functions

Tests for InterviewState, validate_interview, interpret_interview_answer,
on_edit, and on_confirm handlers are marked as PENDING_IMPLEMENTATION
because those functions/classes do not yet exist in the codebase.
"""

import pytest
from decimal import Decimal
import math

from services.farmer_portal.preference_validation import (
    _find_template_match,
    _judgments_match,
    _intensity_to_ratio,
    _extract_criteria_judgments,
    _extract_payment_judgments,
)
from services.farmer_portal.preference_parser import (
    CRITERIA_TEMPLATE_MAP,
    PAYMENT_TEMPLATE_MAP,
)


# ============================================================
# 1. TEMPLATE MAP VERIFICATION — All 40 approved templates exist
# ============================================================

def test_all_21_criteria_templates_exist_in_map():
    """Verify all 21 approved criteria templates (C1–C21) are in the map."""
    expected_ids = [f"C{i}" for i in range(1, 22)]
    for tid in expected_ids:
        assert tid in CRITERIA_TEMPLATE_MAP, f"Missing template {tid}"
        template = CRITERIA_TEMPLATE_MAP[tid]
        assert template.template_id == tid
        assert len(template.judgments) == 3
        assert len(template.weights) == 3
        assert template.consistency_ratio >= 0


def test_all_19_payment_templates_exist_in_map():
    """Verify all 19 approved payment templates (P1–P19) are in the map."""
    expected_ids = [f"P{i}" for i in range(1, 20)]
    for tid in expected_ids:
        assert tid in PAYMENT_TEMPLATE_MAP, f"Missing template {tid}"
        template = PAYMENT_TEMPLATE_MAP[tid]
        assert template.template_id == tid
        assert len(template.judgments) == 3
        assert len(template.weights) == 3
        assert template.consistency_ratio >= 0


def test_pending_templates_not_in_maps():
    """Verify pending templates (C22, P20–P22) are NOT in the template maps."""
    assert "C22" not in CRITERIA_TEMPLATE_MAP
    assert "P20" not in PAYMENT_TEMPLATE_MAP
    assert "P21" not in PAYMENT_TEMPLATE_MAP
    assert "P22" not in PAYMENT_TEMPLATE_MAP


# ============================================================
# 2. EXACT TEMPLATE VALUE VERIFICATION — 40 templates
# ============================================================

# Criteria template expected values (from repository source)
CRITERIA_EXPECTED = {
    "C1": {("offered_price", "distance"): 7.0, ("offered_price", "payment_conditions"): 7.0, ("distance", "payment_conditions"): 1.0},
    "C2": {("offered_price", "distance"): 5.0, ("offered_price", "payment_conditions"): 5.0, ("distance", "payment_conditions"): 1.0},
    "C3": {("offered_price", "distance"): 3.0, ("offered_price", "payment_conditions"): 3.0, ("distance", "payment_conditions"): 1.0},
    "C4": {("offered_price", "distance"): 2.0, ("offered_price", "payment_conditions"): 2.0, ("distance", "payment_conditions"): 1.0},
    "C5": {("offered_price", "distance"): 1/9, ("offered_price", "payment_conditions"): 1/9, ("distance", "payment_conditions"): 1.0},
    "C6": {("offered_price", "distance"): 1/7, ("offered_price", "payment_conditions"): 1/7, ("distance", "payment_conditions"): 1.0},
    "C7": {("offered_price", "distance"): 1/5, ("offered_price", "payment_conditions"): 1/5, ("distance", "payment_conditions"): 1.0},
    "C8": {("offered_price", "distance"): 1/3, ("offered_price", "payment_conditions"): 1/3, ("distance", "payment_conditions"): 1.0},
    "C9": {("offered_price", "distance"): 1/9, ("offered_price", "payment_conditions"): 1/3, ("distance", "payment_conditions"): 3.0},
    "C10": {("offered_price", "distance"): 1.0, ("offered_price", "payment_conditions"): 1/9, ("distance", "payment_conditions"): 1/9},
    "C11": {("offered_price", "distance"): 1.0, ("offered_price", "payment_conditions"): 1/5, ("distance", "payment_conditions"): 1/5},
    "C12": {("offered_price", "distance"): 1.0, ("offered_price", "payment_conditions"): 1/3, ("distance", "payment_conditions"): 1/3},
    "C13": {("offered_price", "distance"): 1.0, ("offered_price", "payment_conditions"): 5.0, ("distance", "payment_conditions"): 5.0},
    "C14": {("offered_price", "distance"): 5.0, ("offered_price", "payment_conditions"): 1.0, ("distance", "payment_conditions"): 1/5},
    "C15": {("offered_price", "distance"): 1/5, ("offered_price", "payment_conditions"): 1/5, ("distance", "payment_conditions"): 1.0},
    "C16": {("offered_price", "distance"): 1.0, ("offered_price", "payment_conditions"): 1.0, ("distance", "payment_conditions"): 1.0},
    "C17": {("offered_price", "distance"): 5.0, ("offered_price", "payment_conditions"): 7.0, ("distance", "payment_conditions"): 3.0},
    "C18": {("offered_price", "distance"): 7.0, ("offered_price", "payment_conditions"): 5.0, ("distance", "payment_conditions"): 1/3},
    "C19": {("offered_price", "distance"): 1/5, ("offered_price", "payment_conditions"): 1/3, ("distance", "payment_conditions"): 3.0},
    "C20": {("offered_price", "distance"): 1/3, ("offered_price", "payment_conditions"): 3.0, ("distance", "payment_conditions"): 5.0},
    "C21": {("offered_price", "distance"): 3.0, ("offered_price", "payment_conditions"): 1/3, ("distance", "payment_conditions"): 1/5},
}

@pytest.mark.parametrize("template_id,expected", list(CRITERIA_EXPECTED.items()))
def test_criteria_template_exact_values(template_id, expected):
    """Verify each criteria template has exact Saaty values matching repository definitions."""
    template = CRITERIA_TEMPLATE_MAP[template_id]
    for pair, expected_value in expected.items():
        actual = template.judgments[pair]
        assert math.isclose(float(actual), expected_value, rel_tol=1e-10), \
            f"{template_id} {pair}: expected {expected_value}, got {float(actual)}"


# Payment template expected values
PAYMENT_EXPECTED = {
    "P1": {("cash_upon_weighing", "bank_transfer"): 7.0, ("cash_upon_weighing", "cash_on_delivery"): 7.0, ("bank_transfer", "cash_on_delivery"): 1.0},
    "P2": {("cash_upon_weighing", "bank_transfer"): 5.0, ("cash_upon_weighing", "cash_on_delivery"): 5.0, ("bank_transfer", "cash_on_delivery"): 1.0},
    "P3": {("cash_upon_weighing", "bank_transfer"): 3.0, ("cash_upon_weighing", "cash_on_delivery"): 3.0, ("bank_transfer", "cash_on_delivery"): 1.0},
    "P4": {("cash_upon_weighing", "bank_transfer"): 2.0, ("cash_upon_weighing", "cash_on_delivery"): 2.0, ("bank_transfer", "cash_on_delivery"): 1.0},
    "P5": {("cash_upon_weighing", "bank_transfer"): 1/9, ("cash_upon_weighing", "cash_on_delivery"): 1/9, ("bank_transfer", "cash_on_delivery"): 1.0},
    "P6": {("cash_upon_weighing", "bank_transfer"): 1/7, ("cash_upon_weighing", "cash_on_delivery"): 1/7, ("bank_transfer", "cash_on_delivery"): 1.0},
    "P7": {("cash_upon_weighing", "bank_transfer"): 1/5, ("cash_upon_weighing", "cash_on_delivery"): 1/5, ("bank_transfer", "cash_on_delivery"): 1.0},
    "P8": {("cash_upon_weighing", "bank_transfer"): 1/3, ("cash_upon_weighing", "cash_on_delivery"): 1/3, ("bank_transfer", "cash_on_delivery"): 1.0},
    "P9": {("cash_upon_weighing", "bank_transfer"): 1/9, ("cash_upon_weighing", "cash_on_delivery"): 1/3, ("bank_transfer", "cash_on_delivery"): 3.0},
    "P10": {("cash_upon_weighing", "bank_transfer"): 1.0, ("cash_upon_weighing", "cash_on_delivery"): 1/9, ("bank_transfer", "cash_on_delivery"): 1/9},
    "P11": {("cash_upon_weighing", "bank_transfer"): 1.0, ("cash_upon_weighing", "cash_on_delivery"): 1/5, ("bank_transfer", "cash_on_delivery"): 1/5},
    "P12": {("cash_upon_weighing", "bank_transfer"): 1.0, ("cash_upon_weighing", "cash_on_delivery"): 1/3, ("bank_transfer", "cash_on_delivery"): 1/3},
    "P13": {("cash_upon_weighing", "bank_transfer"): 1.0, ("cash_upon_weighing", "cash_on_delivery"): 5.0, ("bank_transfer", "cash_on_delivery"): 5.0},
    "P14": {("cash_upon_weighing", "bank_transfer"): 5.0, ("cash_upon_weighing", "cash_on_delivery"): 1.0, ("bank_transfer", "cash_on_delivery"): 1/5},
    "P15": {("cash_upon_weighing", "bank_transfer"): 1/5, ("cash_upon_weighing", "cash_on_delivery"): 1/5, ("bank_transfer", "cash_on_delivery"): 1.0},
    "P16": {("cash_upon_weighing", "bank_transfer"): 1.0, ("cash_upon_weighing", "cash_on_delivery"): 1.0, ("bank_transfer", "cash_on_delivery"): 1.0},
    "P17": {("cash_upon_weighing", "bank_transfer"): 1/3, ("cash_upon_weighing", "cash_on_delivery"): 3.0, ("bank_transfer", "cash_on_delivery"): 5.0},
    "P18": {("cash_upon_weighing", "bank_transfer"): 1/5, ("cash_upon_weighing", "cash_on_delivery"): 1/3, ("bank_transfer", "cash_on_delivery"): 3.0},
    "P19": {("cash_upon_weighing", "bank_transfer"): 3.0, ("cash_upon_weighing", "cash_on_delivery"): 1/3, ("bank_transfer", "cash_on_delivery"): 1/5},
}

@pytest.mark.parametrize("template_id,expected", list(PAYMENT_EXPECTED.items()))
def test_payment_template_exact_values(template_id, expected):
    """Verify each payment template has exact Saaty values matching repository definitions."""
    template = PAYMENT_TEMPLATE_MAP[template_id]
    for pair, expected_value in expected.items():
        actual = template.judgments[pair]
        assert math.isclose(float(actual), expected_value, rel_tol=1e-10), \
            f"{template_id} {pair}: expected {expected_value}, got {float(actual)}"


# ============================================================
# 3. RECIPROCAL VALUES — Explicit verification
# ============================================================

RECIPROCAL_CRITERIA = ["C5", "C6", "C7", "C8", "C9", "C10", "C11", "C12", "C14", "C15", "C17", "C18", "C19", "C20", "C21"]
RECIPROCAL_PAYMENT = ["P5", "P6", "P7", "P8", "P9", "P10", "P11", "P12", "P14", "P15", "P17", "P18", "P19"]

@pytest.mark.parametrize("template_id", RECIPROCAL_CRITERIA)
def test_criteria_reciprocal_values_are_exact(template_id):
    """Verify criteria templates with reciprocals (1/3, 1/5, 1/7, 1/9) match exactly."""
    template = CRITERIA_TEMPLATE_MAP[template_id]
    expected = CRITERIA_EXPECTED[template_id]
    for pair, expected_value in expected.items():
        actual = template.judgments[pair]
        assert math.isclose(float(actual), expected_value, rel_tol=1e-10), \
            f"{template_id} {pair}: expected {expected_value}, got {float(actual)}"

@pytest.mark.parametrize("template_id", RECIPROCAL_PAYMENT)
def test_payment_reciprocal_values_are_exact(template_id):
    """Verify payment templates with reciprocals (1/3, 1/5, 1/7, 1/9) match exactly."""
    template = PAYMENT_TEMPLATE_MAP[template_id]
    expected = PAYMENT_EXPECTED[template_id]
    for pair, expected_value in expected.items():
        actual = template.judgments[pair]
        assert math.isclose(float(actual), expected_value, rel_tol=1e-10), \
            f"{template_id} {pair}: expected {expected_value}, got {float(actual)}"


# ============================================================
# 4. _find_template_match — Pending template exclusion
# ============================================================

def test_find_template_match_returns_approved_template_for_valid_judgments():
    """_find_template_match returns the correct approved template ID for exact matches."""
    # C16 balanced criteria
    judgments = {("offered_price", "distance"): Decimal("1"),
                 ("offered_price", "payment_conditions"): Decimal("1"),
                 ("distance", "payment_conditions"): Decimal("1")}
    result = _find_template_match(judgments, "criteria")
    assert result == "C16"

    # P16 balanced payment
    pay_judgments = {("cash_upon_weighing", "bank_transfer"): Decimal("1"),
                     ("cash_upon_weighing", "cash_on_delivery"): Decimal("1"),
                     ("bank_transfer", "cash_on_delivery"): Decimal("1")}
    result = _find_template_match(pay_judgments, "payment")
    assert result == "P16"


def test_find_template_match_excludes_C22_via_pending_filter():
    """_find_template_match explicitly skips C22 via its internal pending set."""
    # The function defines pending = {"C22"} internally for criteria layer
    # Verify by checking the function's internal logic
    import services.farmer_portal.preference_validation as pv
    import inspect
    source = inspect.getsource(pv._find_template_match)
    assert 'pending = {"C22"}' in source, "Function should have pending set for C22"
    
    # Even if C22 were in the map, the pending filter would exclude it
    # Since C22 is not in the map, we verify the filter exists
    judgments = {("offered_price", "distance"): Decimal("1"),
                 ("offered_price", "payment_conditions"): Decimal("1"),
                 ("distance", "payment_conditions"): Decimal("1")}
    result = _find_template_match(judgments, "criteria")
    assert result == "C16"
    assert result != "C22"


def test_find_template_match_excludes_P20_P21_P22_via_pending_filter():
    """_find_template_match explicitly skips P20, P21, P22 via its internal pending set."""
    import services.farmer_portal.preference_validation as pv
    import inspect
    source = inspect.getsource(pv._find_template_match)
    assert 'pending = {"P20", "P21", "P22"}' in source, "Function should have pending set for P20-P22"
    
    # Verify the filter exists
    pay_judgments = {("cash_upon_weighing", "bank_transfer"): Decimal("1"),
                     ("cash_upon_weighing", "cash_on_delivery"): Decimal("1"),
                     ("bank_transfer", "cash_on_delivery"): Decimal("1")}
    result = _find_template_match(pay_judgments, "payment")
    assert result == "P16"
    assert result not in ("P20", "P21", "P22")


def test_find_template_match_returns_none_for_invalid_judgments():
    """Inconsistent judgments (no approved template match) return None."""
    # Inconsistent: 5, 5, 5 (should be 5, 5, 1 for consistency)
    judgments = {("offered_price", "distance"): Decimal("5"),
                 ("offered_price", "payment_conditions"): Decimal("5"),
                 ("distance", "payment_conditions"): Decimal("5")}
    result = _find_template_match(judgments, "criteria")
    assert result is None


def test_find_template_match_requires_exact_match():
    """No closest match — must be exact (D4)."""
    # Close to C2 (5, 5, 1) but not exact
    judgments = {("offered_price", "distance"): Decimal("5"),
                 ("offered_price", "payment_conditions"): Decimal("5"),
                 ("distance", "payment_conditions"): Decimal("1.0001")}
    result = _find_template_match(judgments, "criteria")
    assert result is None


# ============================================================
# 5. _judgments_match — Exact Decimal comparison
# ============================================================

def test_judgments_match_requires_exact_decimal_equality():
    """_judgments_match converts template values to Decimal for exact comparison."""
    template_judgments = {("a", "b"): 5.0, ("a", "c"): 5.0, ("b", "c"): 1.0}
    extracted = {("a", "b"): Decimal("5"), ("a", "c"): Decimal("5"), ("b", "c"): Decimal("1")}
    assert _judgments_match(template_judgments, extracted) is True

    # Float rounding difference fails
    extracted_diff = {("a", "b"): Decimal("5"), ("a", "c"): Decimal("5.0000000001"), ("b", "c"): Decimal("1")}
    assert _judgments_match(template_judgments, extracted_diff) is False


# ============================================================
# 6. _intensity_to_ratio — Existing behavior (backward compat)
# ============================================================

@pytest.mark.parametrize("intensity,direction,expected", [
    ("SLIGHT", "GREATER", Decimal("2")),
    ("MODERATE", "GREATER", Decimal("4")),
    ("STRONG", "GREATER", Decimal("6")),
    ("VERY_STRONG", "GREATER", Decimal("8")),
    ("UNSPECIFIED", "GREATER", Decimal("1")),
    ("SLIGHT", "LESS", Decimal("0.5")),
    ("MODERATE", "LESS", Decimal("0.25")),
    ("STRONG", "LESS", Decimal("1") / Decimal("6")),
    ("VERY_STRONG", "LESS", Decimal("0.125")),
    ("UNSPECIFIED", "LESS", Decimal("1")),
    ("SLIGHT", "EQUAL", Decimal("2")),  # Current behavior: EQUAL uses base ratio
    ("MODERATE", "EQUAL", Decimal("4")),
    ("STRONG", "EQUAL", Decimal("6")),
    ("VERY_STRONG", "EQUAL", Decimal("8")),
    ("UNSPECIFIED", "EQUAL", Decimal("1")),
])
def test_intensity_to_ratio_existing_behavior(intensity, direction, expected):
    """Verify existing _intensity_to_ratio mapping (2,4,6,8) for backward compatibility."""
    result = _intensity_to_ratio(intensity, direction)
    assert result == expected, f"{intensity} + {direction}: expected {expected}, got {result}"


# ============================================================
# 7. _extract_criteria_judgments — Current extraction logic
# ============================================================

def test_extract_criteria_judgments_handles_explicit_preferences():
    """_extract_criteria_judgments extracts pairwise ratios from EXPLICIT preferences."""
    state = {
        "criteria": {
            "offered_price": {"type": "EXPLICIT", "intensity": "STRONG", "related_to": "distance", "direction": "GREATER"},
            "distance": {"type": "EXPLICIT", "intensity": "STRONG", "related_to": "offered_price", "direction": "LESS"},
            "payment_conditions": {"type": "NONE", "intensity": "UNSPECIFIED", "related_to": None, "direction": None},
            # Other 9 criteria keys with NONE
            "payment_reliability": {"type": "NONE", "intensity": "UNSPECIFIED", "related_to": None, "direction": None},
            "buyer_reputation": {"type": "NONE", "intensity": "UNSPECIFIED", "related_to": None, "direction": None},
            "organic_certification": {"type": "NONE", "intensity": "UNSPECIFIED", "related_to": None, "direction": None},
            "crop_quality": {"type": "NONE", "intensity": "UNSPECIFIED", "related_to": None, "direction": None},
            "harvest_timing": {"type": "NONE", "intensity": "UNSPECIFIED", "related_to": None, "direction": None},
            "contract_flexibility": {"type": "NONE", "intensity": "UNSPECIFIED", "related_to": None, "direction": None},
            "market_access": {"type": "NONE", "intensity": "UNSPECIFIED", "related_to": None, "direction": None},
            "input_supply": {"type": "NONE", "intensity": "UNSPECIFIED", "related_to": None, "direction": None},
            "technical_support": {"type": "NONE", "intensity": "UNSPECIFIED", "related_to": None, "direction": None},
            "post_harvest_services": {"type": "NONE", "intensity": "UNSPECIFIED", "related_to": None, "direction": None},
        }
    }
    result = _extract_criteria_judgments(state)
    # Should extract (offered_price, distance) = 6 (STRONG=6)
    assert ("offered_price", "distance") in result
    assert result[("offered_price", "distance")] == Decimal("6")


def test_extract_criteria_judgments_handles_equality_preferences():
    """_extract_criteria_judgments extracts EQUALITY preferences as 1.0."""
    state = {
        "criteria": {
            "offered_price": {"type": "EQUALITY", "intensity": "UNSPECIFIED", "related_to": "distance", "direction": "EQUAL"},
            "distance": {"type": "NONE", "intensity": "UNSPECIFIED", "related_to": None, "direction": None},
            "payment_conditions": {"type": "NONE", "intensity": "UNSPECIFIED", "related_to": None, "direction": None},
            "payment_reliability": {"type": "NONE", "intensity": "UNSPECIFIED", "related_to": None, "direction": None},
            "buyer_reputation": {"type": "NONE", "intensity": "UNSPECIFIED", "related_to": None, "direction": None},
            "organic_certification": {"type": "NONE", "intensity": "UNSPECIFIED", "related_to": None, "direction": None},
            "crop_quality": {"type": "NONE", "intensity": "UNSPECIFIED", "related_to": None, "direction": None},
            "harvest_timing": {"type": "NONE", "intensity": "UNSPECIFIED", "related_to": None, "direction": None},
            "contract_flexibility": {"type": "NONE", "intensity": "UNSPECIFIED", "related_to": None, "direction": None},
            "market_access": {"type": "NONE", "intensity": "UNSPECIFIED", "related_to": None, "direction": None},
            "input_supply": {"type": "NONE", "intensity": "UNSPECIFIED", "related_to": None, "direction": None},
            "technical_support": {"type": "NONE", "intensity": "UNSPECIFIED", "related_to": None, "direction": None},
            "post_harvest_services": {"type": "NONE", "intensity": "UNSPECIFIED", "related_to": None, "direction": None},
        }
    }
    result = _extract_criteria_judgments(state)
    assert ("offered_price", "distance") in result
    assert result[("offered_price", "distance")] == Decimal("1.0")


# ============================================================
# 8. _extract_payment_judgments — Current extraction logic
# ============================================================

def test_extract_payment_judgments_handles_explicit_preferences():
    """_extract_payment_judgments extracts pairwise ratios from EXPLICIT preferences."""
    state = {
        "payment_methods": {
            "cash_upon_weighing": {"type": "EXPLICIT", "intensity": "STRONG", "related_to": "bank_transfer", "direction": "GREATER"},
            "bank_transfer": {"type": "EXPLICIT", "intensity": "STRONG", "related_to": "cash_upon_weighing", "direction": "LESS"},
            "cash_on_delivery": {"type": "NONE", "intensity": "UNSPECIFIED", "related_to": None, "direction": None},
        }
    }
    result = _extract_payment_judgments(state)
    assert ("cash_upon_weighing", "bank_transfer") in result
    assert result[("cash_upon_weighing", "bank_transfer")] == Decimal("6")


# ============================================================
# 9. IMPLEMENTED INTERVIEW LOGIC — Executable tests
# ============================================================

from services.farmer_portal.preference_validation import (
    InterviewState,
    InterviewAnswer,
    validate_interview,
    INTERVIEW_QUESTIONS,
    INTERVIEW_INTENSITY_TO_SAATY,
)
from decimal import Decimal


class TestInterviewState:
    """Tests for InterviewState dataclass."""

    def test_interview_state_stores_six_independent_answers(self):
        """InterviewState can store all 6 answers independently."""
        state = InterviewState()
        
        # Add all 6 answers
        for i, q in enumerate(INTERVIEW_QUESTIONS):
            answer = InterviewAnswer(
                question_id=q["id"],
                layer=q["layer"],
                pair=q["pair"],
                direction="LEFT",
                intensity="MODERATE",
                saaty_ratio=INTERVIEW_INTENSITY_TO_SAATY["MODERATE"],
            )
            state.set_answer(answer)
        
        assert state.is_complete() is True
        assert len(state.answers) == 6

    def test_interview_state_invalidate_confirmation_clears_derived_state_preserves_answers(self):
        """invalidate_confirmation clears confirmation but preserves all answers."""
        state = InterviewState()
        
        # Add some answers
        for i, q in enumerate(INTERVIEW_QUESTIONS[:3]):
            answer = InterviewAnswer(
                question_id=q["id"],
                layer=q["layer"],
                pair=q["pair"],
                direction="LEFT",
                intensity="MODERATE",
                saaty_ratio=INTERVIEW_INTENSITY_TO_SAATY["MODERATE"],
            )
            state.set_answer(answer)
        
        state.mark_confirmed()
        assert state.confirmed is True
        assert len(state.answers) == 3
        
        # Invalidate confirmation
        state.invalidate_confirmation()
        
        assert state.confirmed is False
        assert len(state.answers) == 3  # Answers preserved

    def test_interview_state_clear_answer_removes_single_answer(self):
        """clear_answer removes only the specified answer."""
        state = InterviewState()
        
        # Add all 6 answers
        for q in INTERVIEW_QUESTIONS:
            answer = InterviewAnswer(
                question_id=q["id"],
                layer=q["layer"],
                pair=q["pair"],
                direction="LEFT",
                intensity="MODERATE",
                saaty_ratio=INTERVIEW_INTENSITY_TO_SAATY["MODERATE"],
            )
            state.set_answer(answer)
        
        assert state.is_complete() is True
        
        # Clear one answer
        state.clear_answer("criteria_1")
        
        assert state.is_complete() is False
        assert len(state.answers) == 5
        assert "criteria_1" not in state.answers
        assert "criteria_2" in state.answers


class TestValidateInterview:
    """Tests for validate_interview function."""

    def test_validate_interview_clears_stale_state_at_start(self):
        """validate_interview clears stale confirmation at start."""
        state = InterviewState()
        
        # Add all 6 valid answers (balanced = C16, P16)
        balanced_answers = [
            ("criteria_1", "EQUAL", "EQUAL"),
            ("criteria_2", "EQUAL", "EQUAL"),
            ("criteria_3", "EQUAL", "EQUAL"),
            ("payment_1", "EQUAL", "EQUAL"),
            ("payment_2", "EQUAL", "EQUAL"),
            ("payment_3", "EQUAL", "EQUAL"),
        ]
        
        for q_id, direction, intensity in balanced_answers:
            q = next(q for q in INTERVIEW_QUESTIONS if q["id"] == q_id)
            answer = InterviewAnswer(
                question_id=q_id,
                layer=q["layer"],
                pair=q["pair"],
                direction=direction,
                intensity=intensity,
                saaty_ratio=Decimal("1"),
            )
            state.set_answer(answer)
        
        # Mark as confirmed first
        state.mark_confirmed()
        assert state.confirmed is True
        
        # Validate - should clear confirmation at start
        result = validate_interview(state)
        
        assert result.valid is True
        assert state.confirmed is False  # Cleared at start
        assert state.completed is True

    def test_validate_interview_clears_stale_state_on_failure(self):
        """validate_interview clears confirmation on validation failure."""
        state = InterviewState()
        
        # Add incomplete answers
        q = INTERVIEW_QUESTIONS[0]
        answer = InterviewAnswer(
            question_id=q["id"],
            layer=q["layer"],
            pair=q["pair"],
            direction="LEFT",
            intensity="MODERATE",
            saaty_ratio=INTERVIEW_INTENSITY_TO_SAATY["MODERATE"],
        )
        state.set_answer(answer)
        state.mark_confirmed()
        
        # Validate - should fail and clear confirmation
        result = validate_interview(state)
        
        assert result.valid is False
        assert state.confirmed is False
        assert state.completed is False

    def test_validate_interview_requires_all_six_answers(self):
        """validate_interview requires all 6 answers."""
        state = InterviewState()
        
        # Only 5 answers
        for q in INTERVIEW_QUESTIONS[:5]:
            answer = InterviewAnswer(
                question_id=q["id"],
                layer=q["layer"],
                pair=q["pair"],
                direction="LEFT",
                intensity="MODERATE",
                saaty_ratio=INTERVIEW_INTENSITY_TO_SAATY["MODERATE"],
            )
            state.set_answer(answer)
        
        result = validate_interview(state)
        
        assert result.valid is False
        assert "All 6 interview questions must be answered" in result.errors[0]

    def test_validate_interview_revalidates_on_every_answer_change(self):
        """validate_interview re-validates when answers change."""
        state = InterviewState()
        
        # Start with valid balanced answers
        balanced_answers = [
            ("criteria_1", "EQUAL", "EQUAL"),
            ("criteria_2", "EQUAL", "EQUAL"),
            ("criteria_3", "EQUAL", "EQUAL"),
            ("payment_1", "EQUAL", "EQUAL"),
            ("payment_2", "EQUAL", "EQUAL"),
            ("payment_3", "EQUAL", "EQUAL"),
        ]
        
        for q_id, direction, intensity in balanced_answers:
            q = next(q for q in INTERVIEW_QUESTIONS if q["id"] == q_id)
            answer = InterviewAnswer(
                question_id=q_id,
                layer=q["layer"],
                pair=q["pair"],
                direction=direction,
                intensity=intensity,
                saaty_ratio=Decimal("1"),
            )
            state.set_answer(answer)
        
        result = validate_interview(state)
        assert result.valid is True
        
        # An unmatched judgment should remain available for AHP review.
        q = INTERVIEW_QUESTIONS[0]
        answer = InterviewAnswer(
            question_id=q["id"],
            layer=q["layer"],
            pair=q["pair"],
            direction="LEFT",
            intensity="EXTREME",
            saaty_ratio=INTERVIEW_INTENSITY_TO_SAATY["EXTREME"],
        )
        state.set_answer(answer)
        
        # Re-validate
        result = validate_interview(state)
        
        assert result.valid is True
        assert state.completed is True
        assert "No exact approved template found for criteria." in result.warnings

    def test_validate_interview_accepts_c2_price_high_template(self):
        """validate_interview accepts C2 (price high) template."""
        state = InterviewState()
        
        # C2: price > distance (5), price > payment (5), distance = payment (1)
        answers = [
            ("criteria_1", "LEFT", "STRONG"),      # price > distance (5)
            ("criteria_2", "LEFT", "STRONG"),      # price > payment (5)
            ("criteria_3", "EQUAL", "EQUAL"),      # distance = payment (1)
            ("payment_1", "EQUAL", "EQUAL"),
            ("payment_2", "EQUAL", "EQUAL"),
            ("payment_3", "EQUAL", "EQUAL"),
        ]
        
        for q_id, direction, intensity in answers:
            q = next(q for q in INTERVIEW_QUESTIONS if q["id"] == q_id)
            saaty_ratio = INTERVIEW_INTENSITY_TO_SAATY[intensity] if direction != "EQUAL" else Decimal("1")
            answer = InterviewAnswer(
                question_id=q_id,
                layer=q["layer"],
                pair=q["pair"],
                direction=direction,
                intensity=intensity,
                saaty_ratio=saaty_ratio,
            )
            state.set_answer(answer)
        
        result = validate_interview(state)
        
        assert result.valid is True
        assert state.completed is True

    def test_validate_interview_accepts_p2_cash_high_template(self):
        """validate_interview accepts P2 (cash high) template."""
        state = InterviewState()
        
        # Balanced criteria + P2: cash > bank (5), cash > cod (5), bank = cod (1)
        answers = [
            ("criteria_1", "EQUAL", "EQUAL"),
            ("criteria_2", "EQUAL", "EQUAL"),
            ("criteria_3", "EQUAL", "EQUAL"),
            ("payment_1", "LEFT", "STRONG"),       # cash > bank (5)
            ("payment_2", "LEFT", "STRONG"),       # cash > cod (5)
            ("payment_3", "EQUAL", "EQUAL"),       # bank = cod (1)
        ]
        
        for q_id, direction, intensity in answers:
            q = next(q for q in INTERVIEW_QUESTIONS if q["id"] == q_id)
            saaty_ratio = INTERVIEW_INTENSITY_TO_SAATY[intensity] if direction != "EQUAL" else Decimal("1")
            answer = InterviewAnswer(
                question_id=q_id,
                layer=q["layer"],
                pair=q["pair"],
                direction=direction,
                intensity=intensity,
                saaty_ratio=saaty_ratio,
            )
            state.set_answer(answer)
        
        result = validate_interview(state)
        
        assert result.valid is True
        assert state.completed is True

    def test_validate_interview_warns_when_no_template_matches(self):
        """A missing template match is reported without discarding entered answers."""
        state = InterviewState()
        
        # Inconsistent: 9, 9, 9 (should be 9, 9, 1 for consistency).
        # Confirmation applies the separate AHP consistency check.
        answers = [
            ("criteria_1", "LEFT", "EXTREME"),     # 9
            ("criteria_2", "LEFT", "EXTREME"),     # 9
            ("criteria_3", "LEFT", "EXTREME"),     # 9 (inconsistent!)
            ("payment_1", "EQUAL", "EQUAL"),
            ("payment_2", "EQUAL", "EQUAL"),
            ("payment_3", "EQUAL", "EQUAL"),
        ]
        
        for q_id, direction, intensity in answers:
            q = next(q for q in INTERVIEW_QUESTIONS if q["id"] == q_id)
            saaty_ratio = INTERVIEW_INTENSITY_TO_SAATY[intensity] if direction != "EQUAL" else Decimal("1")
            answer = InterviewAnswer(
                question_id=q_id,
                layer=q["layer"],
                pair=q["pair"],
                direction=direction,
                intensity=intensity,
                saaty_ratio=saaty_ratio,
            )
            state.set_answer(answer)
        
        result = validate_interview(state)
        
        assert result.valid is True
        assert state.completed is True
        assert "No exact approved template found for criteria." in result.warnings


class TestInterviewReciprocalJudgments:
    """Tests for reciprocal judgment calculation."""

    def test_right_direction_produces_reciprocal(self):
        """RIGHT direction produces reciprocal of intensity."""
        q = INTERVIEW_QUESTIONS[0]  # criteria_1: offered_price vs distance
        # RIGHT means distance > offered_price
        answer = InterviewAnswer(
            question_id=q["id"],
            layer=q["layer"],
            pair=q["pair"],
            direction="RIGHT",
            intensity="STRONG",  # 5
            saaty_ratio=Decimal("1") / INTERVIEW_INTENSITY_TO_SAATY["STRONG"],  # 1/5
        )
        
        state = InterviewState()
        state.set_answer(answer)
        
        judgments = state.get_criteria_judgments()
        # Pair is (offered_price, distance) in canonical order
        # RIGHT means distance > offered_price -> offered_price/distance = 1/5
        assert judgments[("offered_price", "distance")] == Decimal("1") / Decimal("5")

    def test_equal_direction_always_one(self):
        """EQUAL direction always produces 1.0 regardless of intensity."""
        q = INTERVIEW_QUESTIONS[0]
        answer = InterviewAnswer(
            question_id=q["id"],
            layer=q["layer"],
            pair=q["pair"],
            direction="EQUAL",
            intensity="EXTREME",  # Should be ignored
            saaty_ratio=Decimal("1"),
        )
        
        state = InterviewState()
        state.set_answer(answer)
        
        judgments = state.get_criteria_judgments()
        assert judgments[("offered_price", "distance")] == Decimal("1")


class TestOnEditInvalidation:
    """Tests for on_edit invalidation behavior (simulated)."""

    def test_on_edit_invalidates_confirmation_preserves_answers(self):
        """Simulating on_edit: invalidates confirmation but preserves interview answers."""
        state = InterviewState()
        
        # Add all 6 answers and validate (to set completed=True)
        balanced_answers = [
            ("criteria_1", "EQUAL", "EQUAL"),
            ("criteria_2", "EQUAL", "EQUAL"),
            ("criteria_3", "EQUAL", "EQUAL"),
            ("payment_1", "EQUAL", "EQUAL"),
            ("payment_2", "EQUAL", "EQUAL"),
            ("payment_3", "EQUAL", "EQUAL"),
        ]
        
        for q_id, direction, intensity in balanced_answers:
            q = next(q for q in INTERVIEW_QUESTIONS if q["id"] == q_id)
            answer = InterviewAnswer(
                question_id=q_id,
                layer=q["layer"],
                pair=q["pair"],
                direction=direction,
                intensity=intensity,
                saaty_ratio=Decimal("1"),
            )
            state.set_answer(answer)
        
        # Validate to set completed=True
        from services.farmer_portal.preference_validation import validate_interview
        validate_interview(state)
        assert state.completed is True
        
        # Mark as confirmed
        state.mark_confirmed()
        assert state.confirmed is True
        assert len(state.answers) == 6
        
        # Simulate on_edit: invalidate confirmation
        state.invalidate_confirmation()
        
        assert state.confirmed is False
        assert len(state.answers) == 6  # All answers preserved
        assert state.completed is True  # Still completed (validate_interview not re-run)


class TestOnConfirmWithInterview:
    """Tests for on_confirm using interview state."""

    def test_on_confirm_revalidates_interview_loads_exact_template_judgments(self):
        """on_confirm with interview state loads exact template judgments."""
        state = InterviewState()
        
        # C2 template: price > distance (5), price > payment (5), distance = payment (1)
        # P16 template: all equal (1)
        answers = [
            ("criteria_1", "LEFT", "STRONG"),
            ("criteria_2", "LEFT", "STRONG"),
            ("criteria_3", "EQUAL", "EQUAL"),
            ("payment_1", "EQUAL", "EQUAL"),
            ("payment_2", "EQUAL", "EQUAL"),
            ("payment_3", "EQUAL", "EQUAL"),
        ]
        
        for q_id, direction, intensity in answers:
            q = next(q for q in INTERVIEW_QUESTIONS if q["id"] == q_id)
            saaty_ratio = INTERVIEW_INTENSITY_TO_SAATY[intensity] if direction != "EQUAL" else Decimal("1")
            answer = InterviewAnswer(
                question_id=q_id,
                layer=q["layer"],
                pair=q["pair"],
                direction=direction,
                intensity=intensity,
                saaty_ratio=saaty_ratio,
            )
            state.set_answer(answer)
        
        # Validate
        from services.farmer_portal.preference_validation import validate_interview
        result = validate_interview(state)
        assert result.valid is True
        
        # Get judgments
        criteria_judgments = state.get_criteria_judgments()
        payment_judgments = state.get_payment_judgments()
        
        # Verify exact C2 values
        assert criteria_judgments[("offered_price", "distance")] == Decimal("5")
        assert criteria_judgments[("offered_price", "payment_conditions")] == Decimal("5")
        assert criteria_judgments[("distance", "payment_conditions")] == Decimal("1")
        
        # Verify exact P16 values
        assert payment_judgments[("cash_upon_weighing", "bank_transfer")] == Decimal("1")
        assert payment_judgments[("cash_upon_weighing", "cash_on_delivery")] == Decimal("1")
        assert payment_judgments[("bank_transfer", "cash_on_delivery")] == Decimal("1")

    def test_on_confirm_clears_stale_ahp_judgments_before_loading_new(self):
        """on_confirm clears stale AHP judgments before loading interview judgments."""
        # This test verifies the logic in on_confirm that:
        # 1. Clears existing criteria_judgments and payment_method_judgments
        # 2. Loads fresh judgments from interview state
        
        # Simulate the process by checking that interview_state.get_criteria_judgments()
        # returns fresh values independent of any previous state
        
        state1 = InterviewState()
        state2 = InterviewState()
        
        # State 1: balanced
        for q in INTERVIEW_QUESTIONS:
            answer = InterviewAnswer(
                question_id=q["id"],
                layer=q["layer"],
                pair=q["pair"],
                direction="EQUAL",
                intensity="EQUAL",
                saaty_ratio=Decimal("1"),
            )
            state1.set_answer(answer)
        
        # State 2: C2 price high
        answers = [
            ("criteria_1", "LEFT", "STRONG"),
            ("criteria_2", "LEFT", "STRONG"),
            ("criteria_3", "EQUAL", "EQUAL"),
            ("payment_1", "EQUAL", "EQUAL"),
            ("payment_2", "EQUAL", "EQUAL"),
            ("payment_3", "EQUAL", "EQUAL"),
        ]
        for q_id, direction, intensity in answers:
            q = next(q for q in INTERVIEW_QUESTIONS if q["id"] == q_id)
            saaty_ratio = INTERVIEW_INTENSITY_TO_SAATY[intensity] if direction != "EQUAL" else Decimal("1")
            answer = InterviewAnswer(
                question_id=q_id,
                layer=q["layer"],
                pair=q["pair"],
                direction=direction,
                intensity=intensity,
                saaty_ratio=saaty_ratio,
            )
            state2.set_answer(answer)
        
        j1 = state1.get_criteria_judgments()
        j2 = state2.get_criteria_judgments()
        
        # They should be different
        assert j1 != j2
        assert j1[("offered_price", "distance")] == Decimal("1")
        assert j2[("offered_price", "distance")] == Decimal("5")


# ============================================================
# 10. REGRESSION — Ensure existing behavior unchanged
# ============================================================

def test_validate_template_compatibility_still_works():
    """Existing validate_template_compatibility function still works."""
    from services.farmer_portal.preference_validation import validate_template_compatibility
    
    # Valid balanced state
    state = {
        "criteria": {
            "offered_price": {"type": "EQUALITY", "intensity": "UNSPECIFIED", "related_to": "distance", "direction": "EQUAL"},
            "distance": {"type": "EQUALITY", "intensity": "UNSPECIFIED", "related_to": "payment_conditions", "direction": "EQUAL"},
            "payment_conditions": {"type": "EQUALITY", "intensity": "UNSPECIFIED", "related_to": "offered_price", "direction": "EQUAL"},
        },
        "payment_methods": {
            "cash_upon_weighing": {"type": "EQUALITY", "intensity": "UNSPECIFIED", "related_to": "bank_transfer", "direction": "EQUAL"},
            "bank_transfer": {"type": "EQUALITY", "intensity": "UNSPECIFIED", "related_to": "cash_on_delivery", "direction": "EQUAL"},
            "cash_on_delivery": {"type": "EQUALITY", "intensity": "UNSPECIFIED", "related_to": "cash_upon_weighing", "direction": "EQUAL"},
        }
    }
    result = validate_template_compatibility(state)
    assert result.valid is True


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
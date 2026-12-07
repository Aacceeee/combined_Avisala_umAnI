"""Application-side validation for AI-extracted preferences.

Functional validators (Simplification #3): no class, just pure functions.
Imports from preference_parser — NOT ahp (audit Critical #1).
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from decimal import Decimal
from typing import Any

from .preference_parser import (
    CRITERIA_TEMPLATE_MAP,
    PAYMENT_TEMPLATE_MAP,
    CRITERIA_ORDER,
    PAYMENT_METHOD_ORDER,
)

# Interview intensity mapping (farmer-facing scale)
# Equal=1, Slight=2, Moderate=3, Strong=5, Very Strong=7, Extreme=9
INTERVIEW_INTENSITY_TO_SAATY = {
    "EQUAL": Decimal("1"),
    "SLIGHT": Decimal("2"),
    "MODERATE": Decimal("3"),
    "STRONG": Decimal("5"),
    "VERY_STRONG": Decimal("7"),
    "EXTREME": Decimal("9"),
}

# Canonical interview questions in order (6 questions total)
# First 3: Criteria pairwise comparisons (C1-C3 in AHP)
# Last 3: Payment pairwise comparisons (P1-P3 in AHP)
INTERVIEW_QUESTIONS = (
    # Criteria layer: 3 canonical pairs from CRITERIA_ORDER
    {
        "id": "criteria_1",
        "layer": "criteria",
        "pair": ("offered_price", "distance"),
        "left_label": "Offered Price",
        "right_label": "Geographic Distance",
        "question": "When selling your harvest, is the offered price more important, less important, or equally important compared to how far the buyer is from you?",
    },
    {
        "id": "criteria_2",
        "layer": "criteria",
        "pair": ("offered_price", "payment_conditions"),
        "left_label": "Offered Price",
        "right_label": "Payment Conditions",
        "question": "Is the offered price more important, less important, or equally important compared to the payment conditions (cash on weighing, bank transfer, cash on delivery)?",
    },
    {
        "id": "criteria_3",
        "layer": "criteria",
        "pair": ("distance", "payment_conditions"),
        "left_label": "Geographic Distance",
        "right_label": "Payment Conditions",
        "question": "Is the buyer's distance more important, less important, or equally important compared to the payment conditions?",
    },
    # Payment layer: 3 canonical pairs from PAYMENT_METHOD_ORDER
    {
        "id": "payment_1",
        "layer": "payment",
        "pair": ("cash_upon_weighing", "bank_transfer"),
        "left_label": "Cash Upon Weighing",
        "right_label": "Bank Transfer",
        "question": "Do you prefer Cash Upon Weighing (cash after harvest is weighed) more, less, or equally compared to Bank Transfer (deposit to your account in 1-3 business days)?",
    },
    {
        "id": "payment_2",
        "layer": "payment",
        "pair": ("cash_upon_weighing", "cash_on_delivery"),
        "left_label": "Cash Upon Weighing",
        "right_label": "Cash on Delivery",
        "question": "Do you prefer Cash Upon Weighing more, less, or equally compared to Cash on Delivery (cash when buyer collects from your location)?",
    },
    {
        "id": "payment_3",
        "layer": "payment",
        "pair": ("bank_transfer", "cash_on_delivery"),
        "left_label": "Bank Transfer",
        "right_label": "Cash on Delivery",
        "question": "Do you prefer Bank Transfer more, less, or equally compared to Cash on Delivery?",
    },
)

VALID_INTERVIEW_INTENSITIES = {"EQUAL", "SLIGHT", "MODERATE", "STRONG", "VERY_STRONG", "EXTREME"}
VALID_INTERVIEW_DIRECTIONS = {"LEFT", "RIGHT", "EQUAL"}


@dataclass(frozen=True)
class InterviewAnswer:
    """Single answer to an interview question."""
    question_id: str
    layer: str  # "criteria" or "payment"
    pair: tuple[str, str]
    direction: str  # "LEFT", "RIGHT", "EQUAL"
    intensity: str  # "EQUAL", "SLIGHT", "MODERATE", "STRONG", "VERY_STRONG", "EXTREME"
    saaty_ratio: Decimal


@dataclass
class InterviewState:
    """Stores the 6 independent interview answers."""
    answers: dict[str, InterviewAnswer] = None
    completed: bool = False
    confirmed: bool = False

    def __post_init__(self):
        if self.answers is None:
            self.answers = {}

    def get_answer(self, question_id: str) -> InterviewAnswer | None:
        return self.answers.get(question_id)

    def set_answer(self, answer: InterviewAnswer) -> None:
        self.answers[answer.question_id] = answer
        # Reset confirmation when any answer changes
        self.confirmed = False

    def clear_answer(self, question_id: str) -> None:
        if question_id in self.answers:
            del self.answers[question_id]
            self.confirmed = False
            self.completed = False

    def is_complete(self) -> bool:
        """Check if all 6 questions have been answered."""
        return len(self.answers) == 6

    def invalidate_confirmation(self) -> None:
        """Invalidate confirmation but preserve all answers."""
        self.confirmed = False

    def mark_confirmed(self) -> None:
        self.confirmed = True

    def get_criteria_judgments(self) -> dict[tuple[str, str], Decimal]:
        """Convert criteria answers to AHP pairwise judgments."""
        judgments = {}
        for q in INTERVIEW_QUESTIONS[:3]:  # First 3 are criteria
            ans = self.answers.get(q["id"])
            if ans is None:
                continue
            pair = q["pair"]
            # Convert direction + intensity to Saaty ratio
            if ans.direction == "EQUAL" or ans.intensity == "EQUAL":
                ratio = Decimal("1")
            elif ans.direction == "LEFT":
                # Left is preferred over right
                ratio = INTERVIEW_INTENSITY_TO_SAATY[ans.intensity]
            elif ans.direction == "RIGHT":
                # Right is preferred over left -> reciprocal
                ratio = Decimal("1") / INTERVIEW_INTENSITY_TO_SAATY[ans.intensity]
            else:
                ratio = Decimal("1")
            # Store in canonical order (lower index first in CRITERIA_ORDER)
            idx_a = CRITERIA_ORDER.index(pair[0])
            idx_b = CRITERIA_ORDER.index(pair[1])
            if idx_a < idx_b:
                judgments[pair] = ratio
            else:
                judgments[(pair[1], pair[0])] = Decimal("1") / ratio
        return judgments

    def get_payment_judgments(self) -> dict[tuple[str, str], Decimal]:
        """Convert payment answers to AHP pairwise judgments."""
        judgments = {}
        for q in INTERVIEW_QUESTIONS[3:]:  # Last 3 are payment
            ans = self.answers.get(q["id"])
            if ans is None:
                continue
            pair = q["pair"]
            if ans.direction == "EQUAL" or ans.intensity == "EQUAL":
                ratio = Decimal("1")
            elif ans.direction == "LEFT":
                ratio = INTERVIEW_INTENSITY_TO_SAATY[ans.intensity]
            elif ans.direction == "RIGHT":
                ratio = Decimal("1") / INTERVIEW_INTENSITY_TO_SAATY[ans.intensity]
            else:
                ratio = Decimal("1")
            # Store in canonical order (lower index first in PAYMENT_METHOD_ORDER)
            idx_a = PAYMENT_METHOD_ORDER.index(pair[0])
            idx_b = PAYMENT_METHOD_ORDER.index(pair[1])
            if idx_a < idx_b:
                judgments[pair] = ratio
            else:
                judgments[(pair[1], pair[0])] = Decimal("1") / ratio
        return judgments


def _parse_interview_answer(
    question_id: str,
    layer: str,
    pair: tuple[str, str],
    direction: str,
    intensity: str,
) -> InterviewAnswer:
    """Parse and validate a single interview answer, computing Saaty ratio."""
    if direction not in VALID_INTERVIEW_DIRECTIONS:
        raise ValueError(f"Invalid direction: {direction}. Must be LEFT, RIGHT, or EQUAL")
    if intensity not in VALID_INTERVIEW_INTENSITIES:
        raise ValueError(f"Invalid intensity: {intensity}. Must be one of {VALID_INTERVIEW_INTENSITIES}")

    # Compute Saaty ratio
    if direction == "EQUAL" or intensity == "EQUAL":
        saaty_ratio = Decimal("1")
    elif direction == "LEFT":
        saaty_ratio = INTERVIEW_INTENSITY_TO_SAATY[intensity]
    else:  # RIGHT
        saaty_ratio = Decimal("1") / INTERVIEW_INTENSITY_TO_SAATY[intensity]

    return InterviewAnswer(
        question_id=question_id,
        layer=layer,
        pair=pair,
        direction=direction,
        intensity=intensity,
        saaty_ratio=saaty_ratio,
    )


def validate_interview(state: InterviewState) -> ValidationResult:
    """
    Validate the complete interview state.
    
    Rules:
    - Must have all 6 answers
    - Each answer must have valid direction and intensity
    - Exact template matches are reported, but are not required
    - Clears stale confirmation on any failure
    - Re-validates on every answer change
    """
    errors = []
    warnings = []

    # Clear stale confirmation at start of validation
    state.confirmed = False

    # Check all 6 questions answered
    if not state.is_complete():
        errors.append("All 6 interview questions must be answered before proceeding.")
        return ValidationResult(valid=False, errors=tuple(errors), warnings=tuple(warnings))

    # Validate each answer structure
    for q in INTERVIEW_QUESTIONS:
        ans = state.answers.get(q["id"])
        if ans is None:
            errors.append(f"Missing answer for question: {q['id']}")
            continue
        if ans.direction not in VALID_INTERVIEW_DIRECTIONS:
            errors.append(f"Invalid direction for {q['id']}: {ans.direction}")
        if ans.intensity not in VALID_INTERVIEW_INTENSITIES:
            errors.append(f"Invalid intensity for {q['id']}: {ans.intensity}")

    if errors:
        state.completed = False
        return ValidationResult(valid=False, errors=tuple(errors), warnings=tuple(warnings))

    # Derive judgments and check template matching
    criteria_judgments = state.get_criteria_judgments()
    payment_judgments = state.get_payment_judgments()

    criteria_match = _find_template_match(criteria_judgments, "criteria")
    payment_match = _find_template_match(payment_judgments, "payment")

    if not criteria_match:
        warnings.append(
            "No exact approved template found for criteria."
        )
    if not payment_match:
        warnings.append(
            "No exact approved template found for payment preferences."
        )

    # All valid - mark as completed
    state.completed = True
    return ValidationResult(valid=True, errors=tuple(errors), warnings=tuple(warnings))

# Gemini's 12 criterion keys (from gemini_service.CRITERIA_TEMPLATES)
GEMINI_CRITERIA_KEYS = (
    "offered_price", "payment_reliability", "buyer_reputation",
    "distance_to_buyer", "organic_certification", "crop_quality",
    "harvest_timing", "contract_flexibility", "market_access",
    "input_supply", "technical_support", "post_harvest_services",
)

# Map Gemini criterion keys to AHP criterion keys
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

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class ValidationResult:
    valid: bool
    errors: tuple[str, ...]
    warnings: tuple[str, ...]


VALID_INTENTS = {
    "EXPLICIT_PREFERENCE", "RELATIVE_PREFERENCE", "EQUALITY",
    "ACCEPTANCE", "RESTRICTION", "NEGATION", "MENTION",
    "AMBIGUOUS", "CORRECTION"
}
VALID_LAYERS = {"CRITERIA", "PAYMENT_METHODS", "BOTH"}
VALID_TYPES = {"EXPLICIT", "RELATIVE", "EQUALITY", "MENTION", "NONE"}
VALID_INTENSITIES = {"SLIGHT", "MODERATE", "STRONG", "VERY_STRONG", "UNSPECIFIED"}
VALID_DIRECTIONS = {"GREATER", "LESS", "EQUAL"}

FORBIDDEN_FIELDS = {
    "template_id", "template_hints", "weights", "saaty", "cr",
    "lambda_max", "buyer_id", "price", "distance", "score",
    "ranking", "conversation_state"
}


def validate_structure(response: dict[str, Any]) -> ValidationResult:
    """Gate 1: Structure Validation — every AI response."""
    errors = []
    warnings = []

    required = ["recognized_statement", "intent", "layer", "extracted", "gaps", "ambiguities", "clarification_needed"]
    for field in required:
        if field not in response:
            errors.append(f"Missing required field: {field}")

    if response.get("intent") not in VALID_INTENTS:
        errors.append(f"Invalid intent: {response.get('intent')}")
    if response.get("layer") not in VALID_LAYERS:
        errors.append(f"Invalid layer: {response.get('layer')}")
    if not isinstance(response.get("clarification_needed"), bool):
        errors.append("clarification_needed must be boolean")

    for field in FORBIDDEN_FIELDS:
        if field in response:
            errors.append(f"Forbidden field in AI response: {field}")

    extracted = response.get("extracted", {})
    _validate_criteria(extracted.get("criteria", {}), errors)
    _validate_payment_methods(extracted.get("payment_methods", {}), errors)
    _validate_restrictions(extracted.get("restrictions", []), errors)
    _validate_negations(extracted.get("negations", []), errors)
    _validate_acceptances(extracted.get("acceptances", []), errors)

    for gap in response.get("gaps", []):
        if gap.get("type") not in {"MISSING_PAIRWISE", "UNSPECIFIED_INTENSITY"}:
            errors.append(f"Invalid gap type: {gap.get('type')}")
        if not gap.get("description"):
            errors.append("Gap missing description")

    for amb in response.get("ambiguities", []):
        if not amb.get("text") or not isinstance(amb.get("possible"), list) or not amb.get("clarification"):
            errors.append("Invalid ambiguity structure")

    if response.get("clarification_needed") and not response.get("suggested_question"):
        errors.append("clarification_needed=true requires suggested_question")

    return ValidationResult(valid=len(errors) == 0, errors=tuple(errors), warnings=tuple(warnings))


def _validate_criteria(criteria: dict[str, Any], errors: list[str]) -> None:
    for key in GEMINI_CRITERIA_KEYS:
        entry = criteria.get(key)
        if not entry:
            errors.append(f"Missing criteria entry: {key}")
            continue
        if entry.get("type") not in VALID_TYPES:
            errors.append(f"Invalid type for {key}: {entry.get('type')}")
        if entry.get("intensity") not in VALID_INTENSITIES:
            errors.append(f"Invalid intensity for {key}: {entry.get('intensity')}")
        related = entry.get("related_to")
        if related and related not in GEMINI_CRITERIA_KEYS:
            errors.append(f"Invalid related_to for {key}: {related}")
        direction = entry.get("direction")
        if direction and direction not in VALID_DIRECTIONS:
            errors.append(f"Invalid direction for {key}: {direction}")


def _validate_payment_methods(methods: dict[str, Any], errors: list[str]) -> None:
    for key in PAYMENT_METHOD_ORDER:
        entry = methods.get(key)
        if not entry:
            errors.append(f"Missing payment method entry: {key}")
            continue
        if entry.get("type") not in VALID_TYPES:
            errors.append(f"Invalid type for {key}: {entry.get('type')}")
        if entry.get("intensity") not in VALID_INTENSITIES:
            errors.append(f"Invalid intensity for {key}: {entry.get('intensity')}")
        related = entry.get("related_to")
        if related and related not in PAYMENT_METHOD_ORDER:
            errors.append(f"Invalid related_to for {key}: {related}")
        direction = entry.get("direction")
        if direction and direction not in VALID_DIRECTIONS:
            errors.append(f"Invalid direction for {key}: {direction}")


def _validate_restrictions(restrictions: list[dict], errors: list[str]) -> None:
    seen = set()
    for r in restrictions:
        rtype = r.get("type")
        if rtype not in {"DISTANCE_CAP", "PAYMENT_EXCLUSION"}:
            errors.append(f"Invalid restriction type: {rtype}")
            continue
        if rtype == "DISTANCE_CAP":
            val = r.get("value_km")
            if not isinstance(val, (int, float)) or val <= 0:
                errors.append("DISTANCE_CAP requires value_km > 0")
        elif rtype == "PAYMENT_EXCLUSION":
            method = r.get("method")
            if method not in PAYMENT_METHOD_ORDER:
                errors.append(f"Invalid payment exclusion method: {method}")
        if not r.get("raw"):
            errors.append("Restriction missing raw text")

        key = (rtype, r.get("method"), r.get("value_km"))
        if key in seen:
            errors.append(f"Duplicate conflicting restriction: {r}")
        seen.add(key)


def _validate_negations(negations: list[dict], errors: list[str]) -> None:
    for n in negations:
        if n.get("method") not in PAYMENT_METHOD_ORDER:
            errors.append(f"Invalid negation method: {n.get('method')}")
        if not n.get("raw"):
            errors.append("Negation missing raw text")


def _validate_acceptances(acceptances: list[dict], errors: list[str]) -> None:
    for a in acceptances:
        if a.get("method") not in PAYMENT_METHOD_ORDER:
            errors.append(f"Invalid acceptance method: {a.get('method')}")
        if not a.get("raw"):
            errors.append("Acceptance missing raw text")


def validate_template_compatibility(state: dict) -> ValidationResult:
    """Gate 2: Template Compatibility — at REVIEW transition.

    Exact match required (D4). D1 pending templates (C22, P20-P22) excluded until B1.
    """
    errors = []
    warnings = []

    criteria_judgments = _extract_criteria_judgments(state)
    payment_judgments = _extract_payment_judgments(state)

    criteria_match = _find_template_match(criteria_judgments, "criteria")
    payment_match = _find_template_match(payment_judgments, "payment")

    if not criteria_match:
        errors.append("No valid criteria template matches confirmed preferences")
    if not payment_match:
        errors.append("No valid payment template matches confirmed preferences")

    return ValidationResult(valid=len(errors) == 0, errors=tuple(errors), warnings=tuple(warnings))


def _extract_criteria_judgments(state: dict) -> dict[tuple[str, str], Decimal]:
    """Extract pairwise ratios from confirmed state."""
    judgments: dict[tuple[str, str], Decimal] = {}

    criteria = state.get("criteria", {})
    for key in CRITERIA_ORDER:
        entry = criteria.get(key, {})
        entry_type = entry.get("type")
        intensity = entry.get("intensity")
        related = entry.get("related_to")
        direction = entry.get("direction")

        if entry_type == "EXPLICIT" and related and direction:
            # Map Gemini related_to key to AHP key if needed
            # Accept both Gemini keys (e.g., "distance_to_buyer") and AHP keys (e.g., "distance")
            ahp_related = GEMINI_TO_AHP_CRITERIA.get(related)
            if ahp_related is None:
                # Not a Gemini key - check if it's already a valid AHP key
                if related in CRITERIA_ORDER:
                    ahp_related = related
                else:
                    log.warning(
                        "Invalid related_to '%s' for criterion '%s' — not a recognized Gemini or AHP criterion key. "
                        "Skipping this pairwise judgment.",
                        related, key
                    )
                    continue
            
            # Compute ratio in canonical order (lower index first)
            try:
                idx_key = CRITERIA_ORDER.index(key)
                idx_related = CRITERIA_ORDER.index(ahp_related)
            except ValueError:
                log.warning(
                    "Failed to index criteria for key='%s', related='%s' (mapped to '%s'). "
                    "Skipping this pairwise judgment.",
                    key, related, ahp_related
                )
                continue
            base_ratio = _intensity_to_ratio(intensity, "GREATER")  # ratio for GREATER direction
            
            if idx_key < idx_related:
                # key comes first in canonical order
                if direction == "GREATER":
                    ratio = base_ratio
                elif direction == "LESS":
                    ratio = Decimal("1") / base_ratio
                else:  # EQUAL
                    ratio = Decimal("1")
                pair = (key, ahp_related)
            else:
                # related comes first in canonical order
                if direction == "GREATER":
                    # key > related, but related comes first -> related/key = 1/ratio
                    ratio = Decimal("1") / base_ratio
                elif direction == "LESS":
                    # key < related, related comes first -> related/key = ratio
                    ratio = base_ratio
                else:  # EQUAL
                    ratio = Decimal("1")
                pair = (ahp_related, key)
            
            judgments[pair] = ratio

    # Derive equality and relative preferences
    for i, a in enumerate(CRITERIA_ORDER):
        for b in CRITERIA_ORDER[i + 1:]:
            pair = (a, b)
            if pair in judgments or (b, a) in judgments:
                continue

            entry_a = criteria.get(a, {})
            entry_b = criteria.get(b, {})

            if entry_a.get("type") == "EQUALITY" and entry_a.get("related_to") == b:
                judgments[pair] = Decimal("1.0")
            elif entry_b.get("type") == "EQUALITY" and entry_b.get("related_to") == a:
                judgments[pair] = Decimal("1.0")
            elif entry_a.get("type") == "RELATIVE" and entry_a.get("related_to") == b and entry_a.get("direction"):
                ratio = _intensity_to_ratio(entry_a.get("intensity"), entry_a.get("direction"))
                judgments[pair] = ratio
            elif entry_b.get("type") == "RELATIVE" and entry_b.get("related_to") == a and entry_b.get("direction"):
                ratio = _intensity_to_ratio(entry_b.get("intensity"), entry_b.get("direction"))
                judgments[(b, a)] = ratio

    return judgments


def _extract_payment_judgments(state: dict) -> dict[tuple[str, str], Decimal]:
    """Extract pairwise ratios for payment methods."""
    judgments: dict[tuple[str, str], Decimal] = {}

    payment_methods = state.get("payment_methods", {})
    for key in PAYMENT_METHOD_ORDER:
        entry = payment_methods.get(key, {})
        entry_type = entry.get("type")
        intensity = entry.get("intensity")
        related = entry.get("related_to")
        direction = entry.get("direction")

        if entry_type == "EXPLICIT" and related and direction:
            # Validate related_to is a known payment method key
            if related not in PAYMENT_METHOD_ORDER:
                log.warning(
                    "Invalid related_to '%s' for payment method '%s' — not a recognized payment method key. "
                    "Skipping this pairwise judgment.",
                    related, key
                )
                continue
            
            # Compute ratio in canonical order (lower index first)
            try:
                idx_key = PAYMENT_METHOD_ORDER.index(key)
                idx_related = PAYMENT_METHOD_ORDER.index(related)
            except ValueError:
                log.warning(
                    "Failed to index payment methods for key='%s', related='%s'. "
                    "Skipping this pairwise judgment.",
                    key, related
                )
                continue
            base_ratio = _intensity_to_ratio(intensity, "GREATER")  # ratio for GREATER direction
            
            if idx_key < idx_related:
                # key comes first in canonical order
                if direction == "GREATER":
                    ratio = base_ratio
                elif direction == "LESS":
                    ratio = Decimal("1") / base_ratio
                else:  # EQUAL
                    ratio = Decimal("1")
                pair = (key, related)
            else:
                # related comes first in canonical order
                if direction == "GREATER":
                    # key > related, but related comes first -> related/key = 1/ratio
                    ratio = Decimal("1") / base_ratio
                elif direction == "LESS":
                    # key < related, related comes first -> related/key = ratio
                    ratio = base_ratio
                else:  # EQUAL
                    ratio = Decimal("1")
                pair = (related, key)
            
            judgments[pair] = ratio

    # Derive equality and relative preferences
    for i, a in enumerate(PAYMENT_METHOD_ORDER):
        for b in PAYMENT_METHOD_ORDER[i + 1:]:
            pair = (a, b)
            if pair in judgments or (b, a) in judgments:
                continue

            entry_a = payment_methods.get(a, {})
            entry_b = payment_methods.get(b, {})

            if entry_a.get("type") == "EQUALITY" and entry_a.get("related_to") == b:
                judgments[pair] = Decimal("1.0")
            elif entry_b.get("type") == "EQUALITY" and entry_b.get("related_to") == a:
                judgments[pair] = Decimal("1.0")
            elif entry_a.get("type") == "RELATIVE" and entry_a.get("related_to") == b and entry_a.get("direction"):
                ratio = _intensity_to_ratio(entry_a.get("intensity"), entry_a.get("direction"))
                judgments[pair] = ratio
            elif entry_b.get("type") == "RELATIVE" and entry_b.get("related_to") == a and entry_b.get("direction"):
                ratio = _intensity_to_ratio(entry_b.get("intensity"), entry_b.get("direction"))
                judgments[(b, a)] = ratio

    return judgments


def _intensity_to_ratio(intensity: str, direction: str) -> Decimal:
    """Map intensity + direction to Saaty ratio."""
    intensity_map = {
        "SLIGHT": Decimal("2"),
        "MODERATE": Decimal("4"),
        "STRONG": Decimal("6"),
        "VERY_STRONG": Decimal("8"),
        "UNSPECIFIED": Decimal("1"),
    }
    base = intensity_map.get(intensity, Decimal("1"))
    if direction == "LESS":
        return Decimal("1") / base
    return base


def _normalize_pair(a: str, b: str, is_criteria: bool) -> tuple[str, str] | None:
    """Normalize pair to canonical ordering (lower index first)."""
    order = CRITERIA_ORDER if is_criteria else PAYMENT_METHOD_ORDER
    try:
        idx_a = order.index(a)
        idx_b = order.index(b)
    except ValueError:
        return None
    if idx_a < idx_b:
        return (a, b)
    return (b, a)


def _find_template_match(judgments: dict, layer: str) -> str | None:
    """Find exact template match for judgments. D1 pending templates excluded."""
    if layer == "criteria":
        templates = CRITERIA_TEMPLATE_MAP
        pending = {"C22"}
    else:
        templates = PAYMENT_TEMPLATE_MAP
        pending = {"P20", "P21", "P22"}

    for tid, template in templates.items():
        if tid in pending:
            continue  # D1 blocker B1
        if _judgments_match(template.judgments, judgments):
            return tid
    return None


def _judgments_match(template_judgments: dict, extracted_judgments: dict) -> bool:
    """Match within tolerance — no closest match (D4)."""
    template_decimal = {k: Decimal(str(v)) for k, v in template_judgments.items()}
    if set(template_decimal.keys()) != set(extracted_judgments.keys()):
        return False
    for key in template_decimal:
        if abs(template_decimal[key] - extracted_judgments[key]) > Decimal("1e-12"):
            return False
    return True
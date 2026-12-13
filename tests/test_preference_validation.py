"""Tests for preference_validation.py"""

from decimal import Decimal
from services.farmer_portal.preference_validation import (
    validate_structure,
    validate_template_compatibility,
    ValidationResult,
    _extract_criteria_judgments,
    _extract_payment_judgments,
    _find_template_match,
    _judgments_match,
    _intensity_to_ratio,
    VALID_INTENTS,
    VALID_LAYERS,
    VALID_TYPES,
    VALID_INTENSITIES,
    VALID_DIRECTIONS,
    FORBIDDEN_FIELDS,
)


class TestValidateStructure:
    """Gate 1: Structure Validation tests."""

    def test_valid_response_passes(self):
        """A complete valid response should pass services.validation."""
        response = self._minimal_valid_response()
        result = validate_structure(response)
        assert result.valid is True
        assert len(result.errors) == 0

    def test_missing_required_field_fails(self):
        """Missing any required field should fail."""
        response = self._minimal_valid_response()
        del response["intent"]
        result = validate_structure(response)
        assert result.valid is False
        assert any("Missing required field: intent" in e for e in result.errors)

    def test_invalid_intent_fails(self):
        """Invalid intent enum value should fail."""
        response = self._minimal_valid_response()
        response["intent"] = "INVALID_INTENT"
        result = validate_structure(response)
        assert result.valid is False
        assert any("Invalid intent" in e for e in result.errors)

    def test_invalid_layer_fails(self):
        """Invalid layer enum value should fail."""
        response = self._minimal_valid_response()
        response["layer"] = "INVALID_LAYER"
        result = validate_structure(response)
        assert result.valid is False
        assert any("Invalid layer" in e for e in result.errors)

    def test_clarification_needed_not_boolean_fails(self):
        """clarification_needed must be boolean."""
        response = self._minimal_valid_response()
        response["clarification_needed"] = "true"
        result = validate_structure(response)
        assert result.valid is False
        assert any("clarification_needed must be boolean" in e for e in result.errors)

    def test_forbidden_fields_rejected(self):
        """Forbidden fields (Saaty, weights, buyer data) should be rejected."""
        for field in FORBIDDEN_FIELDS:
            response = self._minimal_valid_response()
            response[field] = "test"
            result = validate_structure(response)
            assert result.valid is False, f"Field {field} should be forbidden"
            assert any(f"Forbidden field in AI response: {field}" in e for e in result.errors)

    def test_criteria_entries_validation(self):
        """Each criteria entry must have valid type, intensity, related_to, direction."""
        response = self._minimal_valid_response()
        # Invalid type
        response["extracted"]["criteria"]["offered_price"]["type"] = "INVALID"
        result = validate_structure(response)
        assert result.valid is False
        assert any("Invalid type for offered_price" in e for e in result.errors)

        # Invalid intensity
        response = self._minimal_valid_response()
        response["extracted"]["criteria"]["offered_price"]["intensity"] = "INVALID"
        result = validate_structure(response)
        assert result.valid is False
        assert any("Invalid intensity for offered_price" in e for e in result.errors)

        # Invalid related_to
        response = self._minimal_valid_response()
        response["extracted"]["criteria"]["offered_price"]["related_to"] = "invalid_key"
        result = validate_structure(response)
        assert result.valid is False
        assert any("Invalid related_to for offered_price" in e for e in result.errors)

        # Invalid direction
        response = self._minimal_valid_response()
        response["extracted"]["criteria"]["offered_price"]["direction"] = "INVALID"
        result = validate_structure(response)
        assert result.valid is False
        assert any("Invalid direction for offered_price" in e for e in result.errors)

    def test_payment_method_entries_validation(self):
        """Each payment method entry must have valid type, intensity, related_to, direction."""
        response = self._minimal_valid_response()
        response["extracted"]["payment_methods"]["cash_upon_weighing"]["type"] = "INVALID"
        result = validate_structure(response)
        assert result.valid is False
        assert any("Invalid type for cash_upon_weighing" in e for e in result.errors)

    def test_restrictions_validation(self):
        """Restrictions must have valid type, value_km/method, and raw text."""
        response = self._minimal_valid_response()
        response["extracted"]["restrictions"] = [{"type": "INVALID"}]
        result = validate_structure(response)
        assert result.valid is False
        assert any("Invalid restriction type" in e for e in result.errors)

        # DISTANCE_CAP requires value_km > 0
        response = self._minimal_valid_response()
        response["extracted"]["restrictions"] = [{"type": "DISTANCE_CAP", "value_km": 0, "raw": "test"}]
        result = validate_structure(response)
        assert result.valid is False
        assert any("DISTANCE_CAP requires value_km > 0" in e for e in result.errors)

        response["extracted"]["restrictions"] = [{"type": "DISTANCE_CAP", "value_km": -5, "raw": "test"}]
        result = validate_structure(response)
        assert result.valid is False
        assert any("DISTANCE_CAP requires value_km > 0" in e for e in result.errors)

        # PAYMENT_EXCLUSION requires valid method
        response = self._minimal_valid_response()
        response["extracted"]["restrictions"] = [{"type": "PAYMENT_EXCLUSION", "method": "invalid", "raw": "test"}]
        result = validate_structure(response)
        assert result.valid is False
        assert any("Invalid payment exclusion method" in e for e in result.errors)

        # Missing raw
        response = self._minimal_valid_response()
        response["extracted"]["restrictions"] = [{"type": "DISTANCE_CAP", "value_km": 10}]
        result = validate_structure(response)
        assert result.valid is False
        assert any("Restriction missing raw text" in e for e in result.errors)

    def test_duplicate_restrictions_rejected(self):
        """Duplicate conflicting restrictions should be rejected."""
        response = self._minimal_valid_response()
        response["extracted"]["restrictions"] = [
            {"type": "DISTANCE_CAP", "value_km": 10, "raw": "test"},
            {"type": "DISTANCE_CAP", "value_km": 10, "raw": "test2"},
        ]
        result = validate_structure(response)
        assert result.valid is False
        assert any("Duplicate conflicting restriction" in e for e in result.errors)

    def test_negations_validation(self):
        """Negations must have valid method and raw text."""
        response = self._minimal_valid_response()
        response["extracted"]["negations"] = [{"method": "invalid", "raw": "test"}]
        result = validate_structure(response)
        assert result.valid is False
        assert any("Invalid negation method" in e for e in result.errors)

        response["extracted"]["negations"] = [{"method": "cash_upon_weighing"}]
        result = validate_structure(response)
        assert result.valid is False
        assert any("Negation missing raw text" in e for e in result.errors)

    def test_acceptances_validation(self):
        """Acceptances must have valid method and raw text."""
        response = self._minimal_valid_response()
        response["extracted"]["acceptances"] = [{"method": "invalid", "raw": "test"}]
        result = validate_structure(response)
        assert result.valid is False
        assert any("Invalid acceptance method" in e for e in result.errors)

    def test_gaps_validation(self):
        """Gaps must have valid type and description."""
        response = self._minimal_valid_response()
        response["gaps"] = [{"type": "INVALID"}]
        result = validate_structure(response)
        assert result.valid is False
        assert any("Invalid gap type" in e for e in result.errors)

        response["gaps"] = [{"type": "MISSING_PAIRWISE"}]
        result = validate_structure(response)
        assert result.valid is False
        assert any("Gap missing description" in e for e in result.errors)

    def test_ambiguities_validation(self):
        """Ambiguities must have text, possible list, and clarification."""
        response = self._minimal_valid_response()
        response["ambiguities"] = [{"text": "test"}]
        result = validate_structure(response)
        assert result.valid is False
        assert any("Invalid ambiguity structure" in e for e in result.errors)

    def test_clarification_needed_requires_question(self):
        """If clarification_needed=true, suggested_question must be provided."""
        response = self._minimal_valid_response()
        response["clarification_needed"] = True
        response["suggested_question"] = ""
        result = validate_structure(response)
        assert result.valid is False
        assert any("clarification_needed=true requires suggested_question" in e for e in result.errors)

    def _minimal_valid_response(self) -> dict:
        return {
            "recognized_statement": "test",
            "intent": "EXPLICIT_PREFERENCE",
            "layer": "CRITERIA",
            "clarification_needed": False,
            "gaps": [],
            "ambiguities": [],
            "extracted": {
                "criteria": {
                    "offered_price": {"type": "NONE", "intensity": "UNSPECIFIED", "related_to": None, "direction": None},
                    "payment_reliability": {"type": "NONE", "intensity": "UNSPECIFIED", "related_to": None, "direction": None},
                    "buyer_reputation": {"type": "NONE", "intensity": "UNSPECIFIED", "related_to": None, "direction": None},
                    "distance_to_buyer": {"type": "NONE", "intensity": "UNSPECIFIED", "related_to": None, "direction": None},
                    "organic_certification": {"type": "NONE", "intensity": "UNSPECIFIED", "related_to": None, "direction": None},
                    "crop_quality": {"type": "NONE", "intensity": "UNSPECIFIED", "related_to": None, "direction": None},
                    "harvest_timing": {"type": "NONE", "intensity": "UNSPECIFIED", "related_to": None, "direction": None},
                    "contract_flexibility": {"type": "NONE", "intensity": "UNSPECIFIED", "related_to": None, "direction": None},
                    "market_access": {"type": "NONE", "intensity": "UNSPECIFIED", "related_to": None, "direction": None},
                    "input_supply": {"type": "NONE", "intensity": "UNSPECIFIED", "related_to": None, "direction": None},
                    "technical_support": {"type": "NONE", "intensity": "UNSPECIFIED", "related_to": None, "direction": None},
                    "post_harvest_services": {"type": "NONE", "intensity": "UNSPECIFIED", "related_to": None, "direction": None},
                },
                "payment_methods": {
                    "cash_upon_weighing": {"type": "NONE", "intensity": "UNSPECIFIED", "related_to": None, "direction": None},
                    "bank_transfer": {"type": "NONE", "intensity": "UNSPECIFIED", "related_to": None, "direction": None},
                    "cash_on_delivery": {"type": "NONE", "intensity": "UNSPECIFIED", "related_to": None, "direction": None},
                },
                "restrictions": [],
                "negations": [],
                "acceptances": [],
            },
        }


class TestIntensityToRatio:
    """Test _intensity_to_ratio helper."""

    def test_slight_greater(self):
        assert _intensity_to_ratio("SLIGHT", "GREATER") == Decimal("2")
    def test_moderate_greater(self):
        assert _intensity_to_ratio("MODERATE", "GREATER") == Decimal("4")
    def test_strong_greater(self):
        assert _intensity_to_ratio("STRONG", "GREATER") == Decimal("6")
    def test_very_strong_greater(self):
        assert _intensity_to_ratio("VERY_STRONG", "GREATER") == Decimal("8")

    def test_slight_less(self):
        assert _intensity_to_ratio("SLIGHT", "LESS") == Decimal("1") / Decimal("2")
    def test_moderate_less(self):
        assert _intensity_to_ratio("MODERATE", "LESS") == Decimal("1") / Decimal("4")

    def test_equal_direction(self):
        assert _intensity_to_ratio("UNSPECIFIED", "EQUAL") == Decimal("1")

    def test_unspecified_defaults_to_one(self):
        assert _intensity_to_ratio("UNSPECIFIED", "GREATER") == Decimal("1")


class TestExtractCriteriaJudgments:
    """Test _extract_criteria_judgments helper."""

    def test_explicit_preference_extracted(self):
        state = {
            "criteria": {
                "offered_price": {"type": "EXPLICIT", "intensity": "STRONG", "related_to": "distance", "direction": "GREATER"},
                "distance": {"type": "NONE", "intensity": "UNSPECIFIED"},
                "payment_conditions": {"type": "NONE", "intensity": "UNSPECIFIED"},
            }
        }
        judgments = _extract_criteria_judgments(state)
        assert ("offered_price", "distance") in judgments
        assert judgments[("offered_price", "distance")] == Decimal("6")

    def test_equality_extracted(self):
        state = {
            "criteria": {
                "offered_price": {"type": "EQUALITY", "related_to": "distance"},
                "distance": {"type": "NONE", "intensity": "UNSPECIFIED"},
                "payment_conditions": {"type": "NONE", "intensity": "UNSPECIFIED"},
            }
        }
        judgments = _extract_criteria_judgments(state)
        assert ("offered_price", "distance") in judgments
        assert judgments[("offered_price", "distance")] == Decimal("1.0")

    def test_relative_preference_extracted(self):
        state = {
            "criteria": {
                "offered_price": {"type": "RELATIVE", "intensity": "MODERATE", "related_to": "distance", "direction": "GREATER"},
                "distance": {"type": "NONE", "intensity": "UNSPECIFIED"},
                "payment_conditions": {"type": "NONE", "intensity": "UNSPECIFIED"},
            }
        }
        judgments = _extract_criteria_judgments(state)
        assert ("offered_price", "distance") in judgments
        assert judgments[("offered_price", "distance")] == Decimal("4")

    def test_pair_normalization_orders_correctly(self):
        """Pair should be ordered by CRITERIA_ORDER index (lower first)."""
        state = {
            "criteria": {
                "distance": {"type": "EXPLICIT", "intensity": "STRONG", "related_to": "offered_price", "direction": "LESS"},
                "offered_price": {"type": "NONE", "intensity": "UNSPECIFIED"},
                "payment_conditions": {"type": "NONE", "intensity": "UNSPECIFIED"},
            }
        }
        judgments = _extract_criteria_judgments(state)
        # distance LESS than offered_price = offered_price GREATER than distance
        assert ("offered_price", "distance") in judgments
        assert judgments[("offered_price", "distance")] == Decimal("6")


class TestExtractPaymentJudgments:
    """Test _extract_payment_judgments helper."""

    def test_explicit_payment_preference_extracted(self):
        state = {
            "payment_methods": {
                "cash_upon_weighing": {"type": "EXPLICIT", "intensity": "VERY_STRONG", "related_to": "bank_transfer", "direction": "GREATER"},
                "bank_transfer": {"type": "NONE", "intensity": "UNSPECIFIED"},
                "cash_on_delivery": {"type": "NONE", "intensity": "UNSPECIFIED"},
            }
        }
        judgments = _extract_payment_judgments(state)
        assert ("cash_upon_weighing", "bank_transfer") in judgments
        assert judgments[("cash_upon_weighing", "bank_transfer")] == Decimal("8")

    def test_payment_equality_extracted(self):
        state = {
            "payment_methods": {
                "cash_upon_weighing": {"type": "EQUALITY", "related_to": "bank_transfer"},
                "bank_transfer": {"type": "NONE", "intensity": "UNSPECIFIED"},
                "cash_on_delivery": {"type": "NONE", "intensity": "UNSPECIFIED"},
            }
        }
        judgments = _extract_payment_judgments(state)
        assert ("cash_upon_weighing", "bank_transfer") in judgments
        assert judgments[("cash_upon_weighing", "bank_transfer")] == Decimal("1.0")


class TestRuntimeErrorRegression:
    """Regression tests for the tuple.index(x): x not in tuple runtime error."""

    def test_gemini_related_to_keys_do_not_crash_extraction(self):
        """
        Reproduces the reported crash: when Gemini returns related_to values
        using its 12 criterion keys (e.g., 'distance_to_buyer', 'payment_reliability'),
        the extraction should not raise ValueError.
        """
        # State with Gemini criterion keys in related_to (raw AI response format)
        state = {
            "criteria": {
                "offered_price": {
                    "type": "EXPLICIT", 
                    "intensity": "STRONG", 
                    "related_to": "distance_to_buyer",  # Gemini key, not AHP key
                    "direction": "GREATER"
                },
                "payment_reliability": {
                    "type": "EXPLICIT",
                    "intensity": "MODERATE",
                    "related_to": "buyer_reputation",  # Gemini key
                    "direction": "GREATER"
                },
                "distance_to_buyer": {"type": "NONE", "intensity": "UNSPECIFIED"},
                "buyer_reputation": {"type": "NONE", "intensity": "UNSPECIFIED"},
                "organic_certification": {"type": "NONE", "intensity": "UNSPECIFIED"},
                "crop_quality": {"type": "NONE", "intensity": "UNSPECIFIED"},
                "harvest_timing": {"type": "NONE", "intensity": "UNSPECIFIED"},
                "contract_flexibility": {"type": "NONE", "intensity": "UNSPECIFIED"},
                "market_access": {"type": "NONE", "intensity": "UNSPECIFIED"},
                "input_supply": {"type": "NONE", "intensity": "UNSPECIFIED"},
                "technical_support": {"type": "NONE", "intensity": "UNSPECIFIED"},
                "post_harvest_services": {"type": "NONE", "intensity": "UNSPECIFIED"},
            }
        }
        
        # Should not raise ValueError: tuple.index(x): x not in tuple
        judgments = _extract_criteria_judgments(state)
        
        # Should produce valid judgments mapped to AHP keys
        assert ("offered_price", "distance") in judgments
        assert judgments[("offered_price", "distance")] == Decimal("6")
        assert ("payment_conditions", "payment_conditions") not in judgments  # No self-pairs

    def test_invalid_related_to_logged_and_skipped(self, caplog):
        """Invalid related_to values should be logged and skipped, not crash."""
        import logging
        caplog.set_level(logging.WARNING)
        
        state = {
            "criteria": {
                "offered_price": {
                    "type": "EXPLICIT",
                    "intensity": "STRONG",
                    "related_to": "nonexistent_criterion",  # Invalid key
                    "direction": "GREATER"
                },
                "distance": {"type": "NONE", "intensity": "UNSPECIFIED"},
                "payment_conditions": {"type": "NONE", "intensity": "UNSPECIFIED"},
            }
        }
        
        judgments = _extract_criteria_judgments(state)
        
        # Should not crash, should skip invalid entry
        assert len(judgments) == 0
        # Should log a warning
        assert any("Invalid related_to 'nonexistent_criterion'" in record.message for record in caplog.records)

    def test_payment_invalid_related_to_logged_and_skipped(self, caplog):
        """Invalid payment method related_to should be logged and skipped."""
        import logging
        caplog.set_level(logging.WARNING)
        
        state = {
            "payment_methods": {
                "cash_upon_weighing": {
                    "type": "EXPLICIT",
                    "intensity": "STRONG",
                    "related_to": "invalid_payment_method",
                    "direction": "GREATER"
                },
                "bank_transfer": {"type": "NONE", "intensity": "UNSPECIFIED"},
                "cash_on_delivery": {"type": "NONE", "intensity": "UNSPECIFIED"},
            }
        }
        
        judgments = _extract_payment_judgments(state)
        
        assert len(judgments) == 0
        assert any("Invalid related_to 'invalid_payment_method'" in record.message for record in caplog.records)

    def test_validate_structure_accepts_gemini_criteria_keys(self):
        """Structure validation should accept all 12 Gemini criterion keys."""
        from services.farmer_portal.preference_validation import validate_structure
        
        response = {
            "recognized_statement": "test",
            "intent": "EXPLICIT_PREFERENCE",
            "layer": "CRITERIA",
            "clarification_needed": False,
            "gaps": [],
            "ambiguities": [],
            "extracted": {
                "criteria": {
                    "offered_price": {"type": "NONE", "intensity": "UNSPECIFIED", "related_to": None, "direction": None},
                    "payment_reliability": {"type": "NONE", "intensity": "UNSPECIFIED", "related_to": None, "direction": None},
                    "buyer_reputation": {"type": "NONE", "intensity": "UNSPECIFIED", "related_to": None, "direction": None},
                    "distance_to_buyer": {"type": "NONE", "intensity": "UNSPECIFIED", "related_to": None, "direction": None},
                    "organic_certification": {"type": "NONE", "intensity": "UNSPECIFIED", "related_to": None, "direction": None},
                    "crop_quality": {"type": "NONE", "intensity": "UNSPECIFIED", "related_to": None, "direction": None},
                    "harvest_timing": {"type": "NONE", "intensity": "UNSPECIFIED", "related_to": None, "direction": None},
                    "contract_flexibility": {"type": "NONE", "intensity": "UNSPECIFIED", "related_to": None, "direction": None},
                    "market_access": {"type": "NONE", "intensity": "UNSPECIFIED", "related_to": None, "direction": None},
                    "input_supply": {"type": "NONE", "intensity": "UNSPECIFIED", "related_to": None, "direction": None},
                    "technical_support": {"type": "NONE", "intensity": "UNSPECIFIED", "related_to": None, "direction": None},
                    "post_harvest_services": {"type": "NONE", "intensity": "UNSPECIFIED", "related_to": None, "direction": None},
                },
                "payment_methods": {
                    "cash_upon_weighing": {"type": "NONE", "intensity": "UNSPECIFIED", "related_to": None, "direction": None},
                    "bank_transfer": {"type": "NONE", "intensity": "UNSPECIFIED", "related_to": None, "direction": None},
                    "cash_on_delivery": {"type": "NONE", "intensity": "UNSPECIFIED", "related_to": None, "direction": None},
                },
                "restrictions": [],
                "negations": [],
                "acceptances": [],
            },
        }
        
        result = validate_structure(response)
        assert result.valid is True

    def test_validate_structure_rejects_invalid_gemini_related_to(self):
        """Structure validation should reject invalid related_to values for criteria."""
        from services.farmer_portal.preference_validation import validate_structure
        
        response = {
            "recognized_statement": "test",
            "intent": "EXPLICIT_PREFERENCE",
            "layer": "CRITERIA",
            "clarification_needed": False,
            "gaps": [],
            "ambiguities": [],
            "extracted": {
                "criteria": {
                    "offered_price": {"type": "EXPLICIT", "intensity": "STRONG", "related_to": "invalid_key", "direction": "GREATER"},
                    "payment_reliability": {"type": "NONE", "intensity": "UNSPECIFIED", "related_to": None, "direction": None},
                    "buyer_reputation": {"type": "NONE", "intensity": "UNSPECIFIED", "related_to": None, "direction": None},
                    "distance_to_buyer": {"type": "NONE", "intensity": "UNSPECIFIED", "related_to": None, "direction": None},
                    "organic_certification": {"type": "NONE", "intensity": "UNSPECIFIED", "related_to": None, "direction": None},
                    "crop_quality": {"type": "NONE", "intensity": "UNSPECIFIED", "related_to": None, "direction": None},
                    "harvest_timing": {"type": "NONE", "intensity": "UNSPECIFIED", "related_to": None, "direction": None},
                    "contract_flexibility": {"type": "NONE", "intensity": "UNSPECIFIED", "related_to": None, "direction": None},
                    "market_access": {"type": "NONE", "intensity": "UNSPECIFIED", "related_to": None, "direction": None},
                    "input_supply": {"type": "NONE", "intensity": "UNSPECIFIED", "related_to": None, "direction": None},
                    "technical_support": {"type": "NONE", "intensity": "UNSPECIFIED", "related_to": None, "direction": None},
                    "post_harvest_services": {"type": "NONE", "intensity": "UNSPECIFIED", "related_to": None, "direction": None},
                },
                "payment_methods": {
                    "cash_upon_weighing": {"type": "NONE", "intensity": "UNSPECIFIED", "related_to": None, "direction": None},
                    "bank_transfer": {"type": "NONE", "intensity": "UNSPECIFIED", "related_to": None, "direction": None},
                    "cash_on_delivery": {"type": "NONE", "intensity": "UNSPECIFIED", "related_to": None, "direction": None},
                },
                "restrictions": [],
                "negations": [],
                "acceptances": [],
            },
        }
        
        result = validate_structure(response)
        assert result.valid is False
        assert any("Invalid related_to for offered_price: invalid_key" in e for e in result.errors)


class TestFindTemplateMatch:
    """Test _find_template_match - exact match with pending excluded."""

    def test_criteria_exact_match_c16_balanced(self):
        """C16 has all judgments = 1.0"""
        judgments = {
            ("offered_price", "distance"): Decimal("1.0"),
            ("offered_price", "payment_conditions"): Decimal("1.0"),
            ("distance", "payment_conditions"): Decimal("1.0"),
        }
        match = _find_template_match(judgments, "criteria")
        assert match == "C16"

    def test_payment_exact_match_p16_balanced(self):
        """P16 has all judgments = 1.0"""
        judgments = {
            ("cash_upon_weighing", "bank_transfer"): Decimal("1.0"),
            ("cash_upon_weighing", "cash_on_delivery"): Decimal("1.0"),
            ("bank_transfer", "cash_on_delivery"): Decimal("1.0"),
        }
        match = _find_template_match(judgments, "payment")
        assert match == "P16"

    def test_criteria_c2_price_high(self):
        """C2: Price 5× Distance, Price 5× Payment, Distance 1× Payment"""
        judgments = {
            ("offered_price", "distance"): Decimal("5"),
            ("offered_price", "payment_conditions"): Decimal("5"),
            ("distance", "payment_conditions"): Decimal("1"),
        }
        match = _find_template_match(judgments, "criteria")
        assert match == "C2"

    def test_payment_p2_cash_high(self):
        """P2: Cash 5× Bank, Cash 5× COD, Bank 1× COD"""
        judgments = {
            ("cash_upon_weighing", "bank_transfer"): Decimal("5"),
            ("cash_upon_weighing", "cash_on_delivery"): Decimal("5"),
            ("bank_transfer", "cash_on_delivery"): Decimal("1"),
        }
        match = _find_template_match(judgments, "payment")
        assert match == "P2"

    def test_pending_templates_excluded(self):
        """C22, P20, P21, P22 should be excluded from matching."""
        # C22 judgments: Payment 3× Distance, Payment 5× Price, Distance 3× Price
        # This is: (payment_conditions, distance)=3, (payment_conditions, offered_price)=5, (distance, offered_price)=3
        # Normalized: (offered_price, distance)=1/3, (offered_price, payment_conditions)=1/5, (distance, payment_conditions)=1/3
        judgments = {
            ("offered_price", "distance"): Decimal("1") / Decimal("3"),
            ("offered_price", "payment_conditions"): Decimal("1") / Decimal("5"),
            ("distance", "payment_conditions"): Decimal("1") / Decimal("3"),
        }
        # Should NOT match C22 (pending), should return None
        match = _find_template_match(judgments, "criteria")
        assert match is None

    def test_pending_payment_excluded(self):
        """P20, P21, P22 should be excluded."""
        # P20: Cash 3× Bank, Cash 5× COD, Bank 3× COD
        judgments = {
            ("cash_upon_weighing", "bank_transfer"): Decimal("3"),
            ("cash_upon_weighing", "cash_on_delivery"): Decimal("5"),
            ("bank_transfer", "cash_on_delivery"): Decimal("3"),
        }
        match = _find_template_match(judgments, "payment")
        assert match is None

    def test_no_match_returns_none(self):
        """Judgments that don't match any template should return None."""
        judgments = {
            ("offered_price", "distance"): Decimal("999"),
            ("offered_price", "payment_conditions"): Decimal("999"),
            ("distance", "payment_conditions"): Decimal("999"),
        }
        match = _find_template_match(judgments, "criteria")
        assert match is None


class TestJudgmentsMatch:
    """Test _judgments_match - exact match required."""

    def test_exact_match_true(self):
        template = {("a", "b"): 5.0, ("a", "c"): 3.0, ("b", "c"): 1.0}
        extracted = {("a", "b"): Decimal("5"), ("a", "c"): Decimal("3"), ("b", "c"): Decimal("1")}
        assert _judgments_match(template, extracted) is True

    def test_mismatch_false(self):
        template = {("a", "b"): 5.0}
        extracted = {("a", "b"): Decimal("3")}
        assert _judgments_match(template, extracted) is False

    def test_extra_judgment_false(self):
        template = {("a", "b"): 5.0}
        extracted = {("a", "b"): Decimal("5"), ("a", "c"): Decimal("3")}
        assert _judgments_match(template, extracted) is False

    def test_missing_judgment_false(self):
        template = {("a", "b"): 5.0, ("a", "c"): 3.0}
        extracted = {("a", "b"): Decimal("5")}
        assert _judgments_match(template, extracted) is False

    def test_tolerant_near_match_true(self):
        """Values within 1e-12 tolerance match (floating point artifact)."""
        template = {("a", "b"): 5.0}
        extracted = {("a", "b"): Decimal("5.0000000000001")}
        assert _judgments_match(template, extracted) is True

    def test_tolerant_beyond_tolerance_false(self):
        """Values differing by more than 1e-12 are rejected (genuinely different)."""
        template = {("a", "b"): 5.0}
        extracted = {("a", "b"): Decimal("5.0000000001")}
        assert _judgments_match(template, extracted) is False

    def test_tolerant_multiple_pairs_within_tolerance_true(self):
        """All pairs within tolerance match."""
        template = {("a", "b"): 5.0, ("a", "c"): 3.0, ("b", "c"): 1.0}
        extracted = {
            ("a", "b"): Decimal("5.0000000000001"),
            ("a", "c"): Decimal("2.9999999999999"),
            ("b", "c"): Decimal("1"),
        }
        assert _judgments_match(template, extracted) is True


class TestValidateTemplateCompatibility:
    """Gate 2: Template Compatibility integration tests."""

    def test_balanced_both_layers_match(self):
        """C16 + P16 balanced preferences should match."""
        state = {
            "criteria": {
                "offered_price": {"type": "EQUALITY", "related_to": "distance"},
                "distance": {"type": "EQUALITY", "related_to": "payment_conditions"},
                "payment_conditions": {"type": "EQUALITY", "related_to": "offered_price"},
            },
            "payment_methods": {
                "cash_upon_weighing": {"type": "EQUALITY", "related_to": "bank_transfer"},
                "bank_transfer": {"type": "EQUALITY", "related_to": "cash_on_delivery"},
                "cash_on_delivery": {"type": "EQUALITY", "related_to": "cash_upon_weighing"},
            },
        }
        result = validate_template_compatibility(state)
        assert result.valid is True

    def test_criteria_match_payment_no_match(self):
        """If one layer matches but other doesn't, should fail."""
        state = {
            "criteria": {
                "offered_price": {"type": "EQUALITY", "related_to": "distance"},
                "distance": {"type": "EQUALITY", "related_to": "payment_conditions"},
                "payment_conditions": {"type": "NONE", "intensity": "UNSPECIFIED"},
            },
            "payment_methods": {
                "cash_upon_weighing": {"type": "EXPLICIT", "intensity": "STRONG", "related_to": "bank_transfer", "direction": "GREATER"},
                "bank_transfer": {"type": "NONE", "intensity": "UNSPECIFIED"},
                "cash_on_delivery": {"type": "NONE", "intensity": "UNSPECIFIED"},
            },
        }
        result = validate_template_compatibility(state)
        assert result.valid is False
        assert any("payment template" in e for e in result.errors)

    def test_criteria_no_match_payment_match(self):
        state = {
            "criteria": {
                "offered_price": {"type": "EXPLICIT", "intensity": "STRONG", "related_to": "distance", "direction": "GREATER"},
                "distance": {"type": "NONE", "intensity": "UNSPECIFIED"},
                "payment_conditions": {"type": "NONE", "intensity": "UNSPECIFIED"},
            },
            "payment_methods": {
                "cash_upon_weighing": {"type": "EQUALITY", "related_to": "bank_transfer"},
                "bank_transfer": {"type": "EQUALITY", "related_to": "cash_on_delivery"},
                "cash_on_delivery": {"type": "NONE", "intensity": "UNSPECIFIED"},
            },
        }
        result = validate_template_compatibility(state)
        assert result.valid is False
        assert any("criteria template" in e for e in result.errors)

    def test_pending_template_not_matched_even_if_exact(self):
        """Even if state exactly matches C22, it should fail because C22 is pending."""
        # C22 judgments: (payment_conditions, distance)=3, (payment_conditions, offered_price)=5, (distance, offered_price)=3
        state = {
            "criteria": {
                "payment_conditions": {"type": "EXPLICIT", "intensity": "MODERATE", "related_to": "offered_price", "direction": "GREATER"},
                "offered_price": {"type": "NONE", "intensity": "UNSPECIFIED"},
                "distance": {"type": "NONE", "intensity": "UNSPECIFIED"},
            },
            "payment_methods": {
                "cash_upon_weighing": {"type": "EQUALITY", "related_to": "bank_transfer"},
                "bank_transfer": {"type": "EQUALITY", "related_to": "cash_on_delivery"},
                "cash_on_delivery": {"type": "NONE", "intensity": "UNSPECIFIED"},
            },
        }
        result = validate_template_compatibility(state)
        assert result.valid is False
        assert any("criteria template" in e for e in result.errors)


class TestValidationResult:
    def test_validation_result_dataclass(self):
        result = ValidationResult(valid=True, errors=(), warnings=())
        assert result.valid is True
        assert result.errors == ()
        assert result.warnings == ()

        result = ValidationResult(valid=False, errors=("error1",), warnings=("warn1",))
        assert result.valid is False
        assert result.errors == ("error1",)
        assert result.warnings == ("warn1",)


class TestConstants:
    def test_valid_intents_contains_expected(self):
        assert "EXPLICIT_PREFERENCE" in VALID_INTENTS
        assert "RELATIVE_PREFERENCE" in VALID_INTENTS
        assert "EQUALITY" in VALID_INTENTS
        assert "ACCEPTANCE" in VALID_INTENTS
        assert "RESTRICTION" in VALID_INTENTS
        assert "NEGATION" in VALID_INTENTS
        assert "MENTION" in VALID_INTENTS
        assert "AMBIGUOUS" in VALID_INTENTS
        assert "CORRECTION" in VALID_INTENTS
        assert len(VALID_INTENTS) == 9

    def test_valid_layers(self):
        assert VALID_LAYERS == {"CRITERIA", "PAYMENT_METHODS", "BOTH"}

    def test_valid_types(self):
        assert VALID_TYPES == {"EXPLICIT", "RELATIVE", "EQUALITY", "MENTION", "NONE"}

    def test_valid_intensities(self):
        assert VALID_INTENSITIES == {"SLIGHT", "MODERATE", "STRONG", "VERY_STRONG", "UNSPECIFIED"}

    def test_valid_directions(self):
        assert VALID_DIRECTIONS == {"GREATER", "LESS", "EQUAL"}

    def test_forbidden_fields_contains_saaty_fields(self):
        assert "template_id" in FORBIDDEN_FIELDS
        assert "weights" in FORBIDDEN_FIELDS
        assert "saaty" in FORBIDDEN_FIELDS
        assert "cr" in FORBIDDEN_FIELDS
        assert "lambda_max" in FORBIDDEN_FIELDS
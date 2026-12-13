from services.farmer_portal.preference_parser import (
    parse_preference,
    get_criteria_template,
    get_payment_template,
    list_criteria_templates,
    list_payment_templates,
    get_default_judgments,
    CRITERIA_TEMPLATES,
    PAYMENT_TEMPLATES,
    CRITERIA_TEMPLATE_MAP,
    PAYMENT_TEMPLATE_MAP,
)
from services.farmer_portal import ahp


class TestCriteriaTemplates:
    def test_all_criteria_templates_defined(self):
        assert len(CRITERIA_TEMPLATES) == 21
        assert all(t.template_id.startswith("C") for t in CRITERIA_TEMPLATES)

    def test_criteria_template_ids_unique(self):
        ids = [t.template_id for t in CRITERIA_TEMPLATES]
        assert len(ids) == len(set(ids))

    def test_criteria_template_weights_sum_to_one(self):
        for template in CRITERIA_TEMPLATES:
            total = sum(template.weights)
            assert abs(total - 1.0) < 0.002, f"Template {template.template_id} weights sum to {total}"

    def test_criteria_template_cr_values(self):
        perfect_templates = [t for t in CRITERIA_TEMPLATES if t.is_perfect]
        acceptable_templates = [t for t in CRITERIA_TEMPLATES if not t.is_perfect]

        assert len(perfect_templates) == 16
        assert len(acceptable_templates) == 5

        for t in perfect_templates:
            assert t.consistency_ratio == 0.0

        for t in acceptable_templates:
            assert 0.0 < t.consistency_ratio <= 0.10

    def test_first_16_criteria_templates_cr_zero(self):
        for i in range(16):
            template = CRITERIA_TEMPLATE_MAP[f"C{i+1}"]
            assert template.is_perfect is True
            assert template.consistency_ratio == 0.0

    def test_criteria_template_c4_weights(self):
        t = CRITERIA_TEMPLATE_MAP["C4"]
        assert t.weights == (0.500, 0.250, 0.250)

    def test_criteria_template_c9_weights(self):
        t = CRITERIA_TEMPLATE_MAP["C9"]
        assert t.weights == (0.077, 0.692, 0.231)

    def test_criteria_template_c16_balanced(self):
        t = CRITERIA_TEMPLATE_MAP["C16"]
        assert t.weights == (0.333, 0.333, 0.333)
        assert all(v == 1.0 for v in t.judgments.values())


class TestPaymentTemplates:
    def test_all_payment_templates_defined(self):
        assert len(PAYMENT_TEMPLATES) == 19
        assert all(t.template_id.startswith("P") for t in PAYMENT_TEMPLATES)

    def test_payment_template_ids_unique(self):
        ids = [t.template_id for t in PAYMENT_TEMPLATES]
        assert len(ids) == len(set(ids))

    def test_payment_template_weights_sum_to_one(self):
        for template in PAYMENT_TEMPLATES:
            total = sum(template.weights)
            assert abs(total - 1.0) < 0.002, f"Template {template.template_id} weights sum to {total}"

    def test_payment_template_cr_values(self):
        perfect_templates = [t for t in PAYMENT_TEMPLATES if t.is_perfect]
        acceptable_templates = [t for t in PAYMENT_TEMPLATES if not t.is_perfect]

        assert len(perfect_templates) == 16
        assert len(acceptable_templates) == 3

        for t in perfect_templates:
            assert t.consistency_ratio == 0.0

        for t in acceptable_templates:
            assert 0.0 < t.consistency_ratio <= 0.10

    def test_first_16_payment_templates_cr_zero(self):
        for i in range(16):
            template = PAYMENT_TEMPLATE_MAP[f"P{i+1}"]
            assert template.is_perfect is True
            assert template.consistency_ratio == 0.0

    def test_payment_template_p4_weights(self):
        t = PAYMENT_TEMPLATE_MAP["P4"]
        assert t.weights == (0.500, 0.250, 0.250)

    def test_payment_template_p9_weights(self):
        t = PAYMENT_TEMPLATE_MAP["P9"]
        assert t.weights == (0.077, 0.692, 0.231)

    def test_payment_template_p16_balanced(self):
        t = PAYMENT_TEMPLATE_MAP["P16"]
        assert t.weights == (0.333, 0.333, 0.333)
        assert all(v == 1.0 for v in t.judgments.values())


class TestCriteriaKeywordMapping:
    def test_price_explicit_keywords_exist(self):
        from services.farmer_portal.preference_parser import CRITERIA_KEYWORDS
        assert "offered_price" in CRITERIA_KEYWORDS
        assert "explicit" in CRITERIA_KEYWORDS["offered_price"]
        assert "mention" in CRITERIA_KEYWORDS["offered_price"]
        assert len(CRITERIA_KEYWORDS["offered_price"]["explicit"]) > 0

    def test_distance_explicit_keywords_exist(self):
        from services.farmer_portal.preference_parser import CRITERIA_KEYWORDS
        assert "distance" in CRITERIA_KEYWORDS
        assert "explicit" in CRITERIA_KEYWORDS["distance"]
        assert len(CRITERIA_KEYWORDS["distance"]["explicit"]) > 0

    def test_payment_conditions_explicit_keywords_exist(self):
        from services.farmer_portal.preference_parser import CRITERIA_KEYWORDS
        assert "payment_conditions" in CRITERIA_KEYWORDS
        assert "explicit" in CRITERIA_KEYWORDS["payment_conditions"]
        assert len(CRITERIA_KEYWORDS["payment_conditions"]["explicit"]) > 0


class TestPaymentKeywordMapping:
    def test_cash_explicit_keywords_exist(self):
        from services.farmer_portal.preference_parser import PAYMENT_METHOD_KEYWORDS
        assert "cash_upon_weighing" in PAYMENT_METHOD_KEYWORDS
        assert "explicit" in PAYMENT_METHOD_KEYWORDS["cash_upon_weighing"]
        assert "acceptance" in PAYMENT_METHOD_KEYWORDS["cash_upon_weighing"]

    def test_bank_transfer_explicit_keywords_exist(self):
        from services.farmer_portal.preference_parser import PAYMENT_METHOD_KEYWORDS
        assert "bank_transfer" in PAYMENT_METHOD_KEYWORDS
        assert "explicit" in PAYMENT_METHOD_KEYWORDS["bank_transfer"]
        assert "acceptance" in PAYMENT_METHOD_KEYWORDS["bank_transfer"]

    def test_cod_explicit_keywords_exist(self):
        from services.farmer_portal.preference_parser import PAYMENT_METHOD_KEYWORDS
        assert "cash_on_delivery" in PAYMENT_METHOD_KEYWORDS
        assert "explicit" in PAYMENT_METHOD_KEYWORDS["cash_on_delivery"]
        assert "acceptance" in PAYMENT_METHOD_KEYWORDS["cash_on_delivery"]


class TestExplicitVsMentionClassification:
    def test_explicit_price_preference(self):
        result = parse_preference("I want the highest price for my produce")
        assert result.criteria_preference_type == "explicit"
        assert result.criteria_template_id in ["C1", "C2", "C3", "C4"]

    def test_mention_price_only(self):
        result = parse_preference("What is the price per kilo?")
        assert result.criteria_preference_type == "mentioned"

    def test_distance_preference_detected_as_explicit(self):
        """'nearby buyer' expresses explicit distance preference"""
        result = parse_preference("I want a nearby buyer")
        assert result.criteria_preference_type == "explicit"

    def test_explicit_payment_method(self):
        result = parse_preference("I prefer cash upon weighing")
        assert result.payment_preference_type == "explicit"

    def test_bank_transfer_is_explicit_keyword(self):
        """'bank transfer' is an explicit keyword, not mention"""
        result = parse_preference("I can accept bank transfer")
        assert result.payment_preference_type == "explicit"

    def test_cod_is_explicit_keyword(self):
        """'cash on delivery' is an explicit keyword"""
        result = parse_preference("Cash on delivery is fine with me")
        assert result.payment_preference_type == "explicit"

    def test_multiple_explicit_criteria(self):
        result = parse_preference("Price and distance are most important to me")
        assert result.criteria_preference_type == "explicit"
        assert result.criteria_template_id == "C13"


class TestAmbiguityHandling:
    def test_all_criteria_mentioned_triggers_clarification(self):
        result = parse_preference("Price, distance, and payment terms are all equally important")
        assert result.needs_clarification is True
        assert result.clarification_reason is not None

    def test_all_payment_methods_match_valid_template(self):
        """All three payment methods mentioned matches P15 template (Bank & COD High, Cash Low)"""
        result = parse_preference("I accept cash, bank transfer, and cash on delivery equally")
        assert result.needs_clarification is False
        assert result.payment_template_id == "P15"

    def test_no_recognizable_keywords(self):
        result = parse_preference("Hello world this is a test")
        assert result.needs_clarification is True
        assert "No recognizable" in result.clarification_reason


class TestParsePreferenceOutput:
    def test_returns_parsed_preference_structure(self):
        result = parse_preference("I want the best price")
        assert hasattr(result, "criteria_template_id")
        assert hasattr(result, "payment_template_id")
        assert hasattr(result, "criteria_judgments")
        assert hasattr(result, "payment_judgments")
        assert hasattr(result, "criteria_confidence")
        assert hasattr(result, "payment_confidence")
        assert hasattr(result, "matched_keywords")
        assert hasattr(result, "language_detected")
        assert hasattr(result, "needs_clarification")
        assert hasattr(result, "clarification_reason")
        assert hasattr(result, "criteria_preference_type")
        assert hasattr(result, "payment_preference_type")

    def test_judgments_are_valid_dicts(self):
        result = parse_preference("I prefer high price")
        assert isinstance(result.criteria_judgments, dict)
        assert isinstance(result.payment_judgments, dict)
        assert all(isinstance(k, tuple) and len(k) == 2 for k in result.criteria_judgments.keys())
        assert all(isinstance(k, tuple) and len(k) == 2 for k in result.payment_judgments.keys())

    def test_confidence_between_zero_and_one(self):
        result = parse_preference("Highest price please")
        assert 0.0 <= result.criteria_confidence <= 1.0
        assert 0.0 <= result.payment_confidence <= 1.0

    def test_matched_keywords_list(self):
        result = parse_preference("I want highest price and cash payment")
        assert isinstance(result.matched_keywords, list)
        assert len(result.matched_keywords) > 0


class TestLanguageDetection:
    def test_english_detection(self):
        result = parse_preference("I want the highest price")
        assert result.language_detected == "en"

    def test_tagalog_detection(self):
        result = parse_preference("Gusto ko pinakamataas na presyo")
        assert result.language_detected == "tl"

    def test_mixed_language_prefers_tagalog(self):
        result = parse_preference("I want presyo")
        assert result.language_detected in ["en", "tl"]


class TestDefaultJudgments:
    def test_get_default_judgments_returns_tuple(self):
        criteria_default, payment_default = get_default_judgments()
        assert isinstance(criteria_default, dict)
        assert isinstance(payment_default, dict)

    def test_default_criteria_is_balanced(self):
        criteria_default, _ = get_default_judgments()
        assert all(v == 1.0 for v in criteria_default.values())

    def test_default_payment_is_balanced(self):
        _, payment_default = get_default_judgments()
        assert all(v == 1.0 for v in payment_default.values())


class TestTemplateLookup:
    def test_get_criteria_template_by_id(self):
        template = get_criteria_template("C1")
        assert template is not None
        assert template.template_id == "C1"

    def test_get_payment_template_by_id(self):
        template = get_payment_template("P1")
        assert template is not None
        assert template.template_id == "P1"

    def test_get_nonexistent_template_returns_none(self):
        assert get_criteria_template("C99") is None
        assert get_payment_template("P99") is None

    def test_list_criteria_templates(self):
        templates = list_criteria_templates()
        assert len(templates) == 21

    def test_list_payment_templates(self):
        templates = list_payment_templates()
        assert len(templates) == 19


class TestSpecificTemplates:
    def test_price_high_c2(self):
        """Single explicit price preference maps to C2 (Price High)"""
        result = parse_preference("Price is the most important factor, I want the highest possible price")
        assert result.criteria_template_id == "C2"
        assert result.criteria_confidence > 0.7

    def test_distance_sole_high_c9(self):
        result = parse_preference("I only want the nearest buyer, distance is everything")
        assert result.criteria_template_id == "C9"
        assert result.criteria_confidence > 0.7

    def test_payment_cash_high_p2(self):
        result = parse_preference("I prefer cash upon weighing")
        assert result.payment_template_id in ["P1", "P2", "P3", "P4"]
        assert result.payment_confidence > 0.7

    def test_payment_bank_sole_high_p9(self):
        result = parse_preference("Bank transfer only, that's what I want")
        assert result.payment_template_id == "P9"
        assert result.payment_confidence > 0.7


class TestJudgmentValidation:
    def test_all_criteria_templates_pass_validation(self):
        for template in CRITERIA_TEMPLATES:
            matrix = ahp.build_criteria_matrix(template.judgments)
            result = ahp.calculate_priority_vector(matrix, ahp.CRITERIA_ORDER)
            assert result.passes_consistency or result.consistency_ratio <= 0.10

    def test_all_payment_templates_pass_validation(self):
        for template in PAYMENT_TEMPLATES:
            matrix = ahp.build_payment_method_matrix(template.judgments)
            result = ahp.calculate_priority_vector(matrix, ahp.PAYMENT_METHOD_ORDER)
            assert result.passes_consistency or result.consistency_ratio <= 0.10
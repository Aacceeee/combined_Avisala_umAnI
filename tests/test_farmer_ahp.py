import math
import sys
from decimal import Decimal
from fractions import Fraction
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from services.farmer_portal import ahp


CRITERIA_JUDGMENTS_9_3_1 = {
    ("offered_price", "distance"): 3,
    ("offered_price", "payment_conditions"): 9,
    ("distance", "payment_conditions"): 3,
}

PAYMENT_JUDGMENTS_6_2_1 = {
    ("cash_upon_weighing", "bank_transfer"): 3,
    ("cash_upon_weighing", "cash_on_delivery"): 6,
    ("bank_transfer", "cash_on_delivery"): 2,
}

INCONSISTENT_CRITERIA_JUDGMENTS = {
    ("offered_price", "distance"): 9,
    ("offered_price", "payment_conditions"): 1 / 9,
    ("distance", "payment_conditions"): 9,
}

INCONSISTENT_PAYMENT_JUDGMENTS = {
    ("cash_upon_weighing", "bank_transfer"): 9,
    ("cash_upon_weighing", "cash_on_delivery"): 1 / 9,
    ("bank_transfer", "cash_on_delivery"): 9,
}


def test_criteria_and_payment_identifiers_and_labels() -> None:
    assert ahp.CRITERIA_ORDER == (
        "offered_price",
        "distance",
        "payment_conditions",
    )
    assert ahp.CRITERIA_LABELS == {
        "offered_price": "Offered Price",
        "distance": "Distance",
        "payment_conditions": "Payment Conditions",
    }
    assert ahp.PAYMENT_METHOD_ORDER == (
        "cash_upon_weighing",
        "bank_transfer",
        "cash_on_delivery",
    )
    assert ahp.PAYMENT_METHOD_LABELS == {
        "cash_upon_weighing": "Cash upon weighing",
        "bank_transfer": "Bank transfer",
        "cash_on_delivery": "Cash on delivery",
    }


def test_build_criteria_matrix_constructs_reciprocals_and_diagonal() -> None:
    matrix = ahp.build_criteria_matrix(
        {
            ("offered_price", "distance"): 3,
            ("offered_price", "payment_conditions"): 1 / 5,
            ("distance", "payment_conditions"): 1 / 9,
        }
    )

    assert len(matrix) == 3
    for index in range(3):
        assert matrix[index][index] == 1.0
    assert matrix[0][1] == pytest.approx(3.0)
    assert matrix[1][0] == pytest.approx(1 / 3)
    assert matrix[0][2] == pytest.approx(1 / 5)
    assert matrix[2][0] == pytest.approx(5.0)
    assert matrix[1][2] == pytest.approx(1 / 9)
    assert matrix[2][1] == pytest.approx(9.0)


def test_build_payment_method_matrix_constructs_reciprocals_and_diagonal() -> None:
    matrix = ahp.build_payment_method_matrix(PAYMENT_JUDGMENTS_6_2_1)

    for index in range(3):
        assert matrix[index][index] == 1.0
    assert matrix[0][1] == pytest.approx(3.0)
    assert matrix[1][0] == pytest.approx(1 / 3)
    assert matrix[0][2] == pytest.approx(6.0)
    assert matrix[2][0] == pytest.approx(1 / 6)
    assert matrix[1][2] == pytest.approx(2.0)
    assert matrix[2][1] == pytest.approx(1 / 2)


@pytest.mark.parametrize(
    "bad_judgments",
    [
        None,
        [("offered_price", "distance", 3)],
        {
            ("offered_price", "distance"): 3,
            ("offered_price", "payment_conditions"): 9,
        },
        {
            ("distance", "offered_price"): 1 / 3,
            ("offered_price", "payment_conditions"): 9,
            ("distance", "payment_conditions"): 3,
        },
        {
            **CRITERIA_JUDGMENTS_9_3_1,
            ("offered_price", "offered_price"): 1,
        },
        {
            **CRITERIA_JUDGMENTS_9_3_1,
            ("offered_price", "distance"): 0,
        },
        {
            **CRITERIA_JUDGMENTS_9_3_1,
            ("offered_price", "distance"): -3,
        },
        {
            **CRITERIA_JUDGMENTS_9_3_1,
            ("offered_price", "distance"): 10,
        },
        {
            **CRITERIA_JUDGMENTS_9_3_1,
            ("offered_price", "distance"): 2.5,
        },
        {
            **CRITERIA_JUDGMENTS_9_3_1,
            ("offered_price", "distance"): True,
        },
        {
            **CRITERIA_JUDGMENTS_9_3_1,
            ("offered_price", "distance"): "3",
        },
        {
            **CRITERIA_JUDGMENTS_9_3_1,
            ("offered_price", "distance"): float("nan"),
        },
        {
            **CRITERIA_JUDGMENTS_9_3_1,
            ("offered_price", "distance"): float("inf"),
        },
    ],
)
def test_build_criteria_matrix_rejects_missing_and_invalid_judgments(
    bad_judgments,
) -> None:
    with pytest.raises(ValueError):
        ahp.build_criteria_matrix(bad_judgments)


def test_exact_consistency_criteria_example() -> None:
    matrix = ahp.build_criteria_matrix(CRITERIA_JUDGMENTS_9_3_1)
    result = ahp.calculate_priority_vector(matrix, ahp.CRITERIA_ORDER)

    assert result.order == ahp.CRITERIA_ORDER
    assert result.priorities == pytest.approx((9 / 13, 3 / 13, 1 / 13), abs=1e-12)
    assert math.fsum(result.priorities) == pytest.approx(1.0, abs=1e-12)
    assert result.lambda_max == pytest.approx(3.0, abs=1e-12)
    assert result.consistency_index == pytest.approx(0.0, abs=1e-12)
    assert result.consistency_ratio == pytest.approx(0.0, abs=1e-12)
    assert result.passes_consistency is True


def test_exact_consistency_payment_method_example() -> None:
    matrix = ahp.build_payment_method_matrix(PAYMENT_JUDGMENTS_6_2_1)
    result = ahp.calculate_priority_vector(matrix, ahp.PAYMENT_METHOD_ORDER)

    assert result.order == ahp.PAYMENT_METHOD_ORDER
    assert result.priorities == pytest.approx((6 / 9, 2 / 9, 1 / 9), abs=1e-12)
    assert math.fsum(result.priorities) == pytest.approx(1.0, abs=1e-12)
    assert result.lambda_max == pytest.approx(3.0, abs=1e-12)
    assert result.consistency_index == pytest.approx(0.0, abs=1e-12)
    assert result.consistency_ratio == pytest.approx(0.0, abs=1e-12)
    assert result.passes_consistency is True


def test_accepts_consistent_matrix_within_threshold_and_rejects_inconsistent() -> None:
    acceptable_matrix = ahp.build_criteria_matrix(
        {
            ("offered_price", "distance"): 3,
            ("offered_price", "payment_conditions"): 5,
            ("distance", "payment_conditions"): 2,
        }
    )
    acceptable = ahp.calculate_priority_vector(acceptable_matrix, ahp.CRITERIA_ORDER)
    assert acceptable.passes_consistency is True
    assert acceptable.consistency_ratio <= ahp.CONSISTENCY_RATIO_THRESHOLD
    assert math.fsum(acceptable.priorities) == pytest.approx(1.0, abs=1e-12)

    inconsistent_matrix = ahp.build_criteria_matrix(INCONSISTENT_CRITERIA_JUDGMENTS)
    inconsistent = ahp.calculate_priority_vector(
        inconsistent_matrix,
        ahp.CRITERIA_ORDER,
    )
    assert inconsistent.passes_consistency is False
    assert inconsistent.consistency_ratio > ahp.CONSISTENCY_RATIO_THRESHOLD
    assert inconsistent.lambda_max > 3.0
    assert inconsistent.consistency_index > 0.0
    assert math.fsum(inconsistent.priorities) == pytest.approx(1.0, abs=1e-12)


@pytest.mark.parametrize(
    "bad_matrix",
    [
        123,
        ((1.0, 1.0), (1.0, 1.0)),
        ((1.0, 2.0, 3.0), (0.5, 1.0, 2.0)),
        ((2.0, 1.0, 1.0), (1.0, 1.0, 1.0), (1.0, 1.0, 1.0)),
        ((1.0, 2.0, 1.0), (2.0, 1.0, 1.0), (1.0, 1.0, 1.0)),
        ((1.0, -2.0, 1.0), (-0.5, 1.0, 1.0), (1.0, 1.0, 1.0)),
        ((1.0, float("nan"), 1.0), (1.0, 1.0, 1.0), (1.0, 1.0, 1.0)),
        ((1.0, float("inf"), 1.0), (0.0, 1.0, 1.0), (1.0, 1.0, 1.0)),
    ],
)
def test_calculate_priority_vector_rejects_invalid_matrices(bad_matrix) -> None:
    with pytest.raises(ValueError):
        ahp.calculate_priority_vector(bad_matrix, ahp.CRITERIA_ORDER)


def test_calculate_priority_vector_convergence_and_parameter_validation() -> None:
    asymmetric_inconsistent_matrix = ahp.build_criteria_matrix(
        {
            ("offered_price", "distance"): 3,
            ("offered_price", "payment_conditions"): 1 / 5,
            ("distance", "payment_conditions"): 7,
        }
    )

    with pytest.raises(ahp.AHPComputationError):
        ahp.calculate_priority_vector(
            asymmetric_inconsistent_matrix,
            ahp.CRITERIA_ORDER,
            max_iterations=1,
        )

    with pytest.raises(ValueError):
        ahp.calculate_priority_vector(
            asymmetric_inconsistent_matrix,
            ahp.CRITERIA_ORDER,
            tolerance=0,
        )

    with pytest.raises(ValueError):
        ahp.calculate_priority_vector(
            asymmetric_inconsistent_matrix,
            ahp.CRITERIA_ORDER,
            max_iterations=0,
        )

    with pytest.raises(ValueError):
        ahp.calculate_priority_vector(
            asymmetric_inconsistent_matrix,
            ("offered_price", "offered_price", "distance"),
        )


def test_offered_price_priorities_example_and_matrix() -> None:
    result = ahp.calculate_offered_price_priorities((24, 22, 20))

    assert result.complete is True
    assert result.priorities == pytest.approx((24 / 66, 22 / 66, 20 / 66), abs=1e-12)
    assert math.fsum(result.priorities) == pytest.approx(1.0, abs=1e-12)
    assert result.priorities[0] > result.priorities[1] > result.priorities[2]
    assert result.matrix[0][1] == pytest.approx(24 / 22)
    assert result.matrix[1][0] == pytest.approx(22 / 24)
    assert result.matrix[0][2] == pytest.approx(24 / 20)


def test_offered_price_equal_values_and_currency_scaling_invariance() -> None:
    equal_result = ahp.calculate_offered_price_priorities((22.5, 22.5, 22.5))
    assert equal_result.priorities == pytest.approx((1 / 3, 1 / 3, 1 / 3), abs=1e-12)

    base = ahp.calculate_offered_price_priorities((24, 22, 20))
    scaled = ahp.calculate_offered_price_priorities(
        (24 * 58.25, 22 * 58.25, 20 * 58.25)
    )
    assert scaled.priorities == pytest.approx(base.priorities, abs=1e-12)


@pytest.mark.parametrize(
    "bad_prices",
    [
        (),
        (24, None, 20),
        (24, "22", 20),
        (24, "₱22.00 / kg", 20),
        (24, True, 20),
        (24, 0, 20),
        (24, -22, 20),
        (24, float("nan"), 20),
        (24, float("inf"), 20),
        (24, float("-inf"), 20),
        (Decimal("24"), Decimal("NaN"), Decimal("20")),
    ],
)
def test_offered_price_rejects_invalid_values(bad_prices) -> None:
    with pytest.raises(ValueError):
        ahp.calculate_offered_price_priorities(bad_prices)


def test_distance_priorities_example_and_matrix() -> None:
    result = ahp.calculate_distance_priorities((2, 4, 8))

    assert result.complete is True
    assert result.priorities == pytest.approx((4 / 7, 2 / 7, 1 / 7), abs=1e-12)
    assert math.fsum(result.priorities) == pytest.approx(1.0, abs=1e-12)
    assert result.priorities[0] > result.priorities[1] > result.priorities[2]
    assert result.matrix[0][1] == pytest.approx(4 / 2)
    assert result.matrix[1][0] == pytest.approx(2 / 4)
    assert result.matrix[0][2] == pytest.approx(8 / 2)


def test_distance_equal_values_unit_scaling_and_zero_handling() -> None:
    equal_result = ahp.calculate_distance_priorities((5, 5, 5))
    assert equal_result.complete is True
    assert equal_result.priorities == pytest.approx((1 / 3, 1 / 3, 1 / 3), abs=1e-12)

    km_result = ahp.calculate_distance_priorities((2, 4, 8))
    meters_result = ahp.calculate_distance_priorities((2000, 4000, 8000))
    miles_result = ahp.calculate_distance_priorities(
        (2 * 0.621371, 4 * 0.621371, 8 * 0.621371)
    )
    assert meters_result.priorities == pytest.approx(km_result.priorities, abs=1e-12)
    assert miles_result.priorities == pytest.approx(km_result.priorities, abs=1e-12)

    all_zero = ahp.calculate_distance_priorities((0, 0, 0))
    assert all_zero.complete is True
    assert all_zero.priorities == pytest.approx((1 / 3, 1 / 3, 1 / 3), abs=1e-12)

    mixed_zero = ahp.calculate_distance_priorities((0, 4, 8))
    assert mixed_zero.complete is False
    assert mixed_zero.priorities is None
    assert mixed_zero.matrix is None
    assert mixed_zero.incomplete_indices == (0,)


@pytest.mark.parametrize(
    "bad_distances",
    [
        (),
        (2, None, 8),
        (2, "4 km", 8),
        (2, False, 8),
        (2, -4, 8),
        (2, float("nan"), 8),
        (2, float("inf"), 8),
        (2, float("-inf"), 8),
        (Decimal("2"), Decimal("Infinity"), Decimal("8")),
    ],
)
def test_distance_rejects_invalid_values(bad_distances) -> None:
    with pytest.raises(ValueError):
        ahp.calculate_distance_priorities(bad_distances)


def test_payment_condition_priorities_mapping_ties_and_normalization() -> None:
    method_weights = (6 / 9, 2 / 9, 1 / 9)

    exact = ahp.calculate_payment_condition_priorities(
        ("Cash upon weighing", "Bank transfer", "Cash on delivery"),
        method_weights,
    )
    assert exact.unrecognized_indices == ()
    assert exact.method_ids == ahp.PAYMENT_METHOD_ORDER
    assert exact.priorities == pytest.approx((6 / 9, 2 / 9, 1 / 9), abs=1e-12)
    assert math.fsum(exact.priorities) == pytest.approx(1.0, abs=1e-12)

    tied = ahp.calculate_payment_condition_priorities(
        ("cash_upon_weighing", "Cash upon weighing", "bank_transfer"),
        method_weights,
    )
    assert tied.unrecognized_indices == ()
    assert tied.priorities[0] == pytest.approx(tied.priorities[1], abs=1e-12)
    assert tied.priorities == pytest.approx((3 / 7, 3 / 7, 1 / 7), abs=1e-12)
    assert math.fsum(tied.priorities) == pytest.approx(1.0, abs=1e-12)


@pytest.mark.parametrize(
    "unknown_label",
    [
        "Cash after delivery",
        "Bank Transfer",
        "cash upon weighing",
        "GCash",
        "",
        None,
        123,
    ],
)
def test_payment_condition_priorities_rejects_unrecognized_labels(
    unknown_label,
) -> None:
    result = ahp.calculate_payment_condition_priorities(
        ("Cash upon weighing", unknown_label),
        (6 / 9, 2 / 9, 1 / 9),
    )
    assert result.priorities is None
    assert result.unrecognized_indices == (1,)


def test_rank_buyers_hypothetical_example_scores_ranks_and_contributions() -> None:
    buyers = (
        ahp.BuyerOffer("C", 20, 8, "Cash on delivery"),
        ahp.BuyerOffer("A", 24, 2, "Cash upon weighing"),
        ahp.BuyerOffer("B", 22, 4, "Bank transfer"),
    )

    result = ahp.rank_buyers(
        buyers,
        CRITERIA_JUDGMENTS_9_3_1,
        PAYMENT_JUDGMENTS_6_2_1,
    )

    assert result.status == "ranked"
    assert result.issues == ()
    assert result.criteria_consistency is not None
    assert result.criteria_consistency.passes_consistency is True
    assert result.payment_method_consistency is not None
    assert result.payment_method_consistency.passes_consistency is True

    by_id = {buyer.buyer_id: buyer for buyer in result.buyers}
    assert [buyer.buyer_id for buyer in result.buyers] == ["A", "B", "C"]
    assert [buyer.rank for buyer in result.buyers] == [1, 2, 3]

    assert by_id["A"].overall_score == pytest.approx(0.434898, abs=1e-6)
    assert by_id["B"].overall_score == pytest.approx(0.313797, abs=1e-6)
    assert by_id["C"].overall_score == pytest.approx(0.251304, abs=1e-6)

    score_sum = math.fsum(buyer.overall_score for buyer in result.buyers)
    assert score_sum == pytest.approx(1.0, abs=ahp.SCORE_SUM_TOLERANCE)

    weights = result.criteria_consistency.priorities
    for buyer in result.buyers:
        assert buyer.offered_price_contribution == pytest.approx(
            weights[0] * buyer.offered_price_priority,
            abs=1e-12,
        )
        assert buyer.distance_contribution == pytest.approx(
            weights[1] * buyer.distance_priority,
            abs=1e-12,
        )
        assert buyer.payment_conditions_contribution == pytest.approx(
            weights[2] * buyer.payment_conditions_priority,
            abs=1e-12,
        )
        assert buyer.overall_score == pytest.approx(
            math.fsum(
                (
                    buyer.offered_price_contribution,
                    buyer.distance_contribution,
                    buyer.payment_conditions_contribution,
                )
            ),
            abs=1e-12,
        )


def test_rank_buyers_uses_competition_ranking_for_ties() -> None:
    buyers = (
        ahp.BuyerOffer("buyer-z", 24, 4, "Cash upon weighing"),
        ahp.BuyerOffer("buyer-a", 24, 4, "cash_upon_weighing"),
        ahp.BuyerOffer("buyer-c", 20, 8, "Cash on delivery"),
    )

    result = ahp.rank_buyers(
        buyers,
        CRITERIA_JUDGMENTS_9_3_1,
        PAYMENT_JUDGMENTS_6_2_1,
    )

    assert result.status == "ranked"
    assert [(b.buyer_id, b.rank) for b in result.buyers] == [
        ("buyer-a", 1),
        ("buyer-z", 1),
        ("buyer-c", 3),
    ]
    assert result.buyers[0].overall_score == pytest.approx(
        result.buyers[1].overall_score,
        abs=ahp.SCORE_TIE_TOLERANCE,
    )


def test_rank_buyers_zero_and_single_buyer_cases() -> None:
    empty_result = ahp.rank_buyers(
        (),
        CRITERIA_JUDGMENTS_9_3_1,
        PAYMENT_JUDGMENTS_6_2_1,
    )
    assert empty_result.status == "no_eligible_buyers"
    assert empty_result.buyers == ()

    single_result = ahp.rank_buyers(
        (ahp.BuyerOffer("solo", 24, 2, "Cash upon weighing"),),
        CRITERIA_JUDGMENTS_9_3_1,
        PAYMENT_JUDGMENTS_6_2_1,
    )
    assert single_result.status == "single_buyer"
    assert len(single_result.buyers) == 1
    assert single_result.buyers[0].buyer_id == "solo"
    assert single_result.buyers[0].overall_score is None
    assert single_result.buyers[0].rank is None
    assert single_result.buyers[0].offered_price_priority is None
    assert single_result.buyers[0].distance_priority is None
    assert single_result.buyers[0].payment_conditions_priority is None
    assert single_result.issues == ()
    assert single_result.criteria_consistency is not None
    assert single_result.criteria_consistency.passes_consistency is True
    assert single_result.criteria_consistency.priorities == pytest.approx(
        (9 / 13, 3 / 13, 1 / 13),
        abs=1e-12,
    )
    assert single_result.payment_method_consistency is not None
    assert single_result.payment_method_consistency.passes_consistency is True
    assert single_result.payment_method_consistency.priorities == pytest.approx(
        (6 / 9, 2 / 9, 1 / 9),
        abs=1e-12,
    )


def test_rank_buyers_single_buyer_incomplete_on_invalid_buyer_or_judgments() -> None:
    bad_buyer_result = ahp.rank_buyers(
        (ahp.BuyerOffer("solo", None, 2, "Cash after delivery"),),
        CRITERIA_JUDGMENTS_9_3_1,
        PAYMENT_JUDGMENTS_6_2_1,
    )
    assert bad_buyer_result.status == "incomplete"
    assert bad_buyer_result.criteria_consistency is not None
    assert bad_buyer_result.payment_method_consistency is not None
    assert bad_buyer_result.buyers[0].overall_score is None
    assert bad_buyer_result.buyers[0].rank is None
    assert {(i.buyer_id, i.field) for i in bad_buyer_result.issues} == {
        ("solo", "offered_price"),
        ("solo", "payment_method"),
    }

    inconsistent_judgments_result = ahp.rank_buyers(
        (ahp.BuyerOffer("solo", 24, 2, "Cash upon weighing"),),
        INCONSISTENT_CRITERIA_JUDGMENTS,
        {},
    )
    assert inconsistent_judgments_result.status == "incomplete"
    assert inconsistent_judgments_result.criteria_consistency is not None
    assert (
        inconsistent_judgments_result.criteria_consistency.passes_consistency
        is False
    )
    assert inconsistent_judgments_result.payment_method_consistency is None
    assert inconsistent_judgments_result.buyers[0].overall_score is None
    assert inconsistent_judgments_result.buyers[0].rank is None
    assert {(i.buyer_id, i.field) for i in inconsistent_judgments_result.issues} == {
        (None, "criteria_judgments"),
        (None, "payment_method_judgments"),
    }


def test_rank_buyers_incomplete_data_and_inconsistent_matrices() -> None:
    cases = [
        (
            "missing_price",
            (
                ahp.BuyerOffer("A", None, 2, "Cash upon weighing"),
                ahp.BuyerOffer("B", 22, 4, "Bank transfer"),
            ),
            CRITERIA_JUDGMENTS_9_3_1,
            PAYMENT_JUDGMENTS_6_2_1,
            ("A", "offered_price"),
        ),
        (
            "missing_distance",
            (
                ahp.BuyerOffer("A", 24, None, "Cash upon weighing"),
                ahp.BuyerOffer("B", 22, 4, "Bank transfer"),
            ),
            CRITERIA_JUDGMENTS_9_3_1,
            PAYMENT_JUDGMENTS_6_2_1,
            ("A", "distance"),
        ),
        (
            "mixed_zero_distance",
            (
                ahp.BuyerOffer("A", 24, 0, "Cash upon weighing"),
                ahp.BuyerOffer("B", 22, 4, "Bank transfer"),
            ),
            CRITERIA_JUDGMENTS_9_3_1,
            PAYMENT_JUDGMENTS_6_2_1,
            ("A", "distance"),
        ),
        (
            "unknown_payment",
            (
                ahp.BuyerOffer("A", 24, 2, "Cash after delivery"),
                ahp.BuyerOffer("B", 22, 4, "Bank transfer"),
            ),
            CRITERIA_JUDGMENTS_9_3_1,
            PAYMENT_JUDGMENTS_6_2_1,
            ("A", "payment_method"),
        ),
        (
            "inconsistent_criteria",
            (
                ahp.BuyerOffer("A", 24, 2, "Cash upon weighing"),
                ahp.BuyerOffer("B", 22, 4, "Bank transfer"),
            ),
            INCONSISTENT_CRITERIA_JUDGMENTS,
            PAYMENT_JUDGMENTS_6_2_1,
            (None, "criteria_judgments"),
        ),
        (
            "inconsistent_payment",
            (
                ahp.BuyerOffer("A", 24, 2, "Cash upon weighing"),
                ahp.BuyerOffer("B", 22, 4, "Bank transfer"),
            ),
            CRITERIA_JUDGMENTS_9_3_1,
            INCONSISTENT_PAYMENT_JUDGMENTS,
            (None, "payment_method_judgments"),
        ),
    ]

    for _, buyers, criteria_j, payment_j, expected_issue in cases:
        result = ahp.rank_buyers(buyers, criteria_j, payment_j)
        assert result.status == "incomplete"
        assert {buyer.buyer_id for buyer in result.buyers} == {"A", "B"}
        assert all(buyer.overall_score is None for buyer in result.buyers)
        assert all(buyer.rank is None for buyer in result.buyers)
        assert any(
            (issue.buyer_id, issue.field) == expected_issue
            for issue in result.issues
        )

    unknown_payment_result = ahp.rank_buyers(
        (
            ahp.BuyerOffer("A", 24, 2, "Cash after delivery"),
            ahp.BuyerOffer("B", 22, 4, "Bank transfer"),
        ),
        CRITERIA_JUDGMENTS_9_3_1,
        PAYMENT_JUDGMENTS_6_2_1,
    )
    by_id = {b.buyer_id: b for b in unknown_payment_result.buyers}
    assert by_id["A"].payment_method == "Cash after delivery"

    inconsistent_criteria_result = ahp.rank_buyers(
        (
            ahp.BuyerOffer("A", 24, 2, "Cash upon weighing"),
            ahp.BuyerOffer("B", 22, 4, "Bank transfer"),
        ),
        INCONSISTENT_CRITERIA_JUDGMENTS,
        PAYMENT_JUDGMENTS_6_2_1,
    )
    assert inconsistent_criteria_result.criteria_consistency is not None
    assert inconsistent_criteria_result.criteria_consistency.passes_consistency is False

    inconsistent_payment_result = ahp.rank_buyers(
        (
            ahp.BuyerOffer("A", 24, 2, "Cash upon weighing"),
            ahp.BuyerOffer("B", 22, 4, "Bank transfer"),
        ),
        CRITERIA_JUDGMENTS_9_3_1,
        INCONSISTENT_PAYMENT_JUDGMENTS,
    )
    assert inconsistent_payment_result.payment_method_consistency is not None
    assert (
        inconsistent_payment_result.payment_method_consistency.passes_consistency
        is False
    )


@pytest.mark.parametrize("intensity", range(1, 10))
def test_saaty_all_values_and_canonical_reciprocals(intensity: int) -> None:
    forward_matrix = ahp.build_criteria_matrix(
        {
            ("offered_price", "distance"): intensity,
            ("offered_price", "payment_conditions"): 1,
            ("distance", "payment_conditions"): 1,
        }
    )
    assert forward_matrix[0][1] == float(intensity)
    assert forward_matrix[1][0] == (1.0 if intensity == 1 else 1.0 / intensity)

    if intensity >= 2:
        reciprocal_matrix = ahp.build_criteria_matrix(
            {
                ("offered_price", "distance"): 1 / intensity,
                ("offered_price", "payment_conditions"): 1,
                ("distance", "payment_conditions"): 1,
            }
        )
        assert reciprocal_matrix[0][1] == 1.0 / intensity
        assert reciprocal_matrix[1][0] == float(intensity)


def test_saaty_canonicalization_snaps_within_tolerance_and_rejects_outside() -> None:
    snapped_matrix = ahp.build_criteria_matrix(
        {
            ("offered_price", "distance"): 1.0 / 7.0 + 1e-14,
            ("offered_price", "payment_conditions"): 1.0 + 5e-13,
            ("distance", "payment_conditions"): Decimal("7"),
        }
    )
    assert snapped_matrix[0][1] == 1.0 / 7.0
    assert snapped_matrix[1][0] == 7.0
    assert snapped_matrix[0][2] == 1.0
    assert snapped_matrix[2][0] == 1.0

    for out_of_tolerance in (1.0 / 9.0 + 1e-12, 1.0 + 2e-12, 1.0 - 2e-12):
        with pytest.raises(ValueError):
            ahp.build_criteria_matrix(
                {
                    ("offered_price", "distance"): out_of_tolerance,
                    ("offered_price", "payment_conditions"): 1,
                    ("distance", "payment_conditions"): 1,
                }
            )


def test_fraction_precision_is_preserved_without_float_truncation() -> None:
    parsed = ahp._finite_decimal(Fraction(1, 3), "Offered price")
    assert str(parsed) == "0." + ("3" * 50)

    high_1 = ahp._finite_decimal(Fraction(10**20 + 1, 1), "Offered price")
    high_2 = ahp._finite_decimal(Fraction(10**20 + 2, 1), "Offered price")
    assert high_1 == Decimal("100000000000000000001")
    assert high_2 == Decimal("100000000000000000002")
    assert high_2 > high_1

    price_result = ahp.calculate_offered_price_priorities(
        (Fraction(1, 3), Fraction(2, 3))
    )
    assert price_result.complete is True
    assert price_result.priorities == pytest.approx((1 / 3, 2 / 3), abs=1e-12)

    dist_result = ahp.calculate_distance_priorities((Fraction(1, 3), Fraction(2, 3)))
    assert dist_result.complete is True
    assert dist_result.priorities == pytest.approx((2 / 3, 1 / 3), abs=1e-12)


def test_consistency_ratio_near_threshold_boundary() -> None:
    just_below = ahp.build_criteria_matrix(
        {
            ("offered_price", "distance"): 2,
            ("offered_price", "payment_conditions"): 1,
            ("distance", "payment_conditions"): 1,
        }
    )
    below_result = ahp.calculate_priority_vector(just_below, ahp.CRITERIA_ORDER)
    assert below_result.consistency_ratio < ahp.CONSISTENCY_RATIO_THRESHOLD
    assert below_result.passes_consistency is True

    just_above = ahp.build_criteria_matrix(
        {
            ("offered_price", "distance"): 3,
            ("offered_price", "payment_conditions"): 1,
            ("distance", "payment_conditions"): 1,
        }
    )
    above_result = ahp.calculate_priority_vector(just_above, ahp.CRITERIA_ORDER)
    assert above_result.consistency_ratio > ahp.CONSISTENCY_RATIO_THRESHOLD
    assert above_result.passes_consistency is False


def test_rank_buyers_all_zero_distances() -> None:
    buyers = (
        ahp.BuyerOffer("A", 24, 0, "Cash upon weighing"),
        ahp.BuyerOffer("B", 22, 0.0, "Bank transfer"),
        ahp.BuyerOffer("C", 20, Decimal("0"), "Cash on delivery"),
    )
    result = ahp.rank_buyers(
        buyers,
        CRITERIA_JUDGMENTS_9_3_1,
        PAYMENT_JUDGMENTS_6_2_1,
    )

    assert result.status == "ranked"
    assert result.issues == ()
    assert all(
        buyer.distance_priority == pytest.approx(1 / 3, abs=1e-12)
        for buyer in result.buyers
    )
    assert [buyer.buyer_id for buyer in result.buyers] == ["A", "B", "C"]
    assert [buyer.rank for buyer in result.buyers] == [1, 2, 3]


def test_rank_buyers_missing_and_invalid_judgments() -> None:
    buyers = (
        ahp.BuyerOffer("A", 24, 2, "Cash upon weighing"),
        ahp.BuyerOffer("B", 22, 4, "Bank transfer"),
    )

    result = ahp.rank_buyers(
        buyers,
        {},
        {
            ("cash_upon_weighing", "bank_transfer"): 10,
            ("cash_upon_weighing", "cash_on_delivery"): 6,
            ("bank_transfer", "cash_on_delivery"): 2,
        },
    )
    assert result.status == "incomplete"
    assert result.criteria_consistency is None
    assert result.payment_method_consistency is None
    assert {buyer.buyer_id for buyer in result.buyers} == {"A", "B"}
    assert all(buyer.overall_score is None for buyer in result.buyers)
    assert all(buyer.rank is None for buyer in result.buyers)
    assert {(i.buyer_id, i.field) for i in result.issues} == {
        (None, "criteria_judgments"),
        (None, "payment_method_judgments"),
    }


@pytest.mark.parametrize(
    "bad_buyers",
    [
        (
            ahp.BuyerOffer("A", 24, 2, "Cash upon weighing"),
            ahp.BuyerOffer("A", 22, 4, "Bank transfer"),
        ),
        (
            ahp.BuyerOffer("", 24, 2, "Cash upon weighing"),
            ahp.BuyerOffer("B", 22, 4, "Bank transfer"),
        ),
        (
            ahp.BuyerOffer("   ", 24, 2, "Cash upon weighing"),
            ahp.BuyerOffer("B", 22, 4, "Bank transfer"),
        ),
    ],
)
def test_rank_buyers_rejects_duplicate_and_blank_buyer_ids(bad_buyers) -> None:
    with pytest.raises(ValueError):
        ahp.rank_buyers(
            bad_buyers,
            CRITERIA_JUDGMENTS_9_3_1,
            PAYMENT_JUDGMENTS_6_2_1,
        )


@pytest.mark.parametrize(
    ("bad_price", "bad_distance"),
    [
        ("₱24.00 / kg", -1),
        (0, float("nan")),
        (-5, float("inf")),
        (True, False),
        (float("nan"), "4 km"),
    ],
)
def test_rank_buyers_reports_invalid_price_and_distance_values(
    bad_price,
    bad_distance,
) -> None:
    result = ahp.rank_buyers(
        (
            ahp.BuyerOffer("A", bad_price, 2, "Cash upon weighing"),
            ahp.BuyerOffer("B", 22, bad_distance, "Bank transfer"),
        ),
        CRITERIA_JUDGMENTS_9_3_1,
        PAYMENT_JUDGMENTS_6_2_1,
    )
    assert result.status == "incomplete"
    assert {buyer.buyer_id for buyer in result.buyers} == {"A", "B"}
    assert all(buyer.overall_score is None for buyer in result.buyers)
    assert all(buyer.rank is None for buyer in result.buyers)
    assert {(i.buyer_id, i.field) for i in result.issues} == {
        ("A", "offered_price"),
        ("B", "distance"),
    }


@pytest.mark.parametrize(
    "bad_payment_judgments",
    [
        None,
        {},
        {
            ("cash_upon_weighing", "bank_transfer"): 3,
            ("cash_upon_weighing", "cash_on_delivery"): 6,
        },
        {
            ("bank_transfer", "cash_upon_weighing"): 1 / 3,
            ("cash_upon_weighing", "cash_on_delivery"): 6,
            ("bank_transfer", "cash_on_delivery"): 2,
        },
        {
            **PAYMENT_JUDGMENTS_6_2_1,
            ("cash_upon_weighing", "bank_transfer"): 0,
        },
        {
            **PAYMENT_JUDGMENTS_6_2_1,
            ("cash_upon_weighing", "bank_transfer"): 10,
        },
        {
            **PAYMENT_JUDGMENTS_6_2_1,
            ("cash_upon_weighing", "bank_transfer"): 2.5,
        },
        {
            **PAYMENT_JUDGMENTS_6_2_1,
            ("cash_upon_weighing", "bank_transfer"): float("-inf"),
        },
        {
            **PAYMENT_JUDGMENTS_6_2_1,
            ("cash_upon_weighing", "bank_transfer"): False,
        },
    ],
)
def test_build_payment_method_matrix_rejects_missing_and_invalid_judgments(
    bad_payment_judgments,
) -> None:
    with pytest.raises(ValueError):
        ahp.build_payment_method_matrix(bad_payment_judgments)

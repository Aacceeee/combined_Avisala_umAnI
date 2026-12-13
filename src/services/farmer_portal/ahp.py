from __future__ import annotations

"""Pure AHP calculations for comparing eligible farmer-buyer offers."""

import math
from dataclasses import dataclass, replace
from decimal import Decimal, DecimalException, localcontext
from numbers import Rational, Real
from typing import Literal, Mapping, Sequence


CRITERIA_ORDER = (
    "offered_price",
    "distance",
    "payment_conditions",
)

CRITERIA_LABELS = {
    "offered_price": "Offered Price",
    "distance": "Distance",
    "payment_conditions": "Payment Conditions",
}

PAYMENT_METHOD_ORDER = (
    "cash_upon_weighing",
    "bank_transfer",
    "cash_on_delivery",
)

PAYMENT_METHOD_LABELS = {
    "cash_upon_weighing": "Cash upon weighing",
    "bank_transfer": "Bank transfer",
    "cash_on_delivery": "Cash on delivery",
}
_PAYMENT_METHOD_IDS_BY_LABEL = {
    **{identifier: identifier for identifier in PAYMENT_METHOD_ORDER},
    **{
        label: identifier
        for identifier, label in PAYMENT_METHOD_LABELS.items()
    },
}


def _payment_method_id(method: object) -> str | None:
    if not isinstance(method, str):
        return None
    return _PAYMENT_METHOD_IDS_BY_LABEL.get(method)

RANDOM_INDEX_3 = 0.58
CONSISTENCY_RATIO_THRESHOLD = 0.10
POWER_ITERATION_TOLERANCE = 1e-12
POWER_ITERATION_MAX_ITERATIONS = 10_000
SCORE_SUM_TOLERANCE = 1e-12
SCORE_TIE_TOLERANCE = 1e-12

Matrix = tuple[tuple[float, ...], ...]
Judgments = Mapping[tuple[str, str], object]
ComparisonStatus = Literal[
    "no_eligible_buyers",
    "single_buyer",
    "incomplete",
    "ranked",
]


class AHPComputationError(RuntimeError):
    """Raised when a numerical AHP calculation cannot be completed safely."""


@dataclass(frozen=True)
class AHPWeightResult:
    order: tuple[str, ...]
    matrix: Matrix
    priorities: tuple[float, ...]
    lambda_max: float
    consistency_index: float
    consistency_ratio: float
    passes_consistency: bool


@dataclass(frozen=True)
class AlternativePriorityResult:
    priorities: tuple[float, ...] | None
    matrix: Matrix | None
    complete: bool
    issue: str | None = None
    incomplete_indices: tuple[int, ...] = ()


@dataclass(frozen=True)
class PaymentPriorityResult:
    priorities: tuple[float, ...] | None
    method_ids: tuple[str | None, ...]
    unrecognized_indices: tuple[int, ...] = ()


@dataclass(frozen=True)
class BuyerOffer:
    buyer_id: str
    offered_price: object
    distance: object
    payment_method: object


@dataclass(frozen=True)
class DataIssue:
    buyer_id: str | None
    field: str
    message: str
    value: object | None = None


@dataclass(frozen=True)
class BuyerEvaluation:
    buyer_id: str
    offered_price: object
    distance: object
    payment_method: object
    offered_price_priority: float | None = None
    distance_priority: float | None = None
    payment_conditions_priority: float | None = None
    offered_price_contribution: float | None = None
    distance_contribution: float | None = None
    payment_conditions_contribution: float | None = None
    overall_score: float | None = None
    rank: int | None = None


@dataclass(frozen=True)
class ComparisonResult:
    status: ComparisonStatus
    buyers: tuple[BuyerEvaluation, ...]
    criteria_consistency: AHPWeightResult | None = None
    payment_method_consistency: AHPWeightResult | None = None
    issues: tuple[DataIssue, ...] = ()


def build_criteria_matrix(judgments: Judgments) -> Matrix:
    """Build the reciprocal matrix ordered by ``CRITERIA_ORDER``.

    The three judgment keys must be the ordered upper-triangle pairs. Each
    value is the corresponding ``a[i][j]`` and must be a Saaty intensity or
    its reciprocal.
    """
    return _build_pairwise_matrix(judgments, CRITERIA_ORDER)


def build_payment_method_matrix(judgments: Judgments) -> Matrix:
    """Build the reciprocal matrix ordered by ``PAYMENT_METHOD_ORDER``."""
    return _build_pairwise_matrix(judgments, PAYMENT_METHOD_ORDER)


_SAATY_CANONICAL_PAIRS = tuple(
    (float(intensity), 1.0 if intensity == 1 else 1.0 / intensity)
    for intensity in range(1, 10)
) + tuple(
    (1.0 / intensity, float(intensity))
    for intensity in range(2, 10)
)


def _build_pairwise_matrix(judgments: Judgments, order: Sequence[str]) -> Matrix:
    if not isinstance(judgments, Mapping):
        raise ValueError("Pairwise judgments must be a mapping.")

    pairs = tuple(
        (order[row], order[column])
        for row in range(3)
        for column in range(row + 1, 3)
    )
    supplied_keys = set(judgments)
    expected_keys = set(pairs)
    missing = expected_keys - supplied_keys
    unexpected = supplied_keys - expected_keys
    if missing:
        raise ValueError(f"Missing pairwise judgments: {sorted(missing)!r}.")
    if unexpected:
        raise ValueError(f"Unexpected pairwise judgments: {sorted(unexpected)!r}.")

    matrix = [[1.0 if row == column else 0.0 for column in range(3)]
              for row in range(3)]
    for row, column in pairs:
        row_index = order.index(row)
        column_index = order.index(column)
        value, reciprocal = _saaty_value_and_reciprocal(
            judgments[(row, column)],
            (row, column),
        )
        matrix[row_index][column_index] = value
        matrix[column_index][row_index] = reciprocal

    return tuple(tuple(row) for row in matrix)


def _saaty_value(value: object, pair: tuple[str, str]) -> float:
    canonical_value, _ = _saaty_value_and_reciprocal(value, pair)
    return canonical_value


def _saaty_value_and_reciprocal(
    value: object,
    pair: tuple[str, str],
) -> tuple[float, float]:
    number = _finite_float(value, f"Judgment for {pair!r}")
    for candidate, reciprocal in _SAATY_CANONICAL_PAIRS:
        if math.isclose(number, candidate, rel_tol=1e-12, abs_tol=0.0):
            return candidate, reciprocal
    raise ValueError(
        f"Judgment for {pair!r} must be a Saaty intensity from 1 to 9 "
        "or its reciprocal."
    )


def calculate_priority_vector(
    matrix: Sequence[Sequence[object]],
    order: Sequence[str],
    *,
    tolerance: float = POWER_ITERATION_TOLERANCE,
    max_iterations: int = POWER_ITERATION_MAX_ITERATIONS,
) -> AHPWeightResult:
    """Calculate the principal right eigenvector and 3x3 consistency data.

    Power iteration uses an L-infinity convergence tolerance of ``tolerance``
    (default ``POWER_ITERATION_TOLERANCE = 1e-12``) and stops after at most
    ``max_iterations`` (default ``POWER_ITERATION_MAX_ITERATIONS = 10_000``).
    Failure to converge or invalid numerical values raise
    ``AHPComputationError``.
    """
    validated_matrix = _validate_reciprocal_matrix(matrix)
    normalized_order = tuple(order)
    if len(normalized_order) != 3 or len(set(normalized_order)) != 3:
        raise ValueError("Matrix order must contain three unique identifiers.")
    tolerance_value = _finite_float(tolerance, "Convergence tolerance")
    if tolerance_value <= 0:
        raise ValueError("Convergence tolerance must be positive.")
    if isinstance(max_iterations, bool) or not isinstance(max_iterations, int):
        raise ValueError("Maximum iterations must be a positive integer.")
    if max_iterations < 1:
        raise ValueError("Maximum iterations must be a positive integer.")

    vector = (1.0 / 3.0, 1.0 / 3.0, 1.0 / 3.0)
    converged = False
    for _ in range(max_iterations):
        product = _matrix_vector_product(validated_matrix, vector)
        total = math.fsum(product)
        if not math.isfinite(total) or total <= 0:
            raise AHPComputationError(
                "Power iteration produced an invalid normalization total."
            )
        updated = tuple(value / total for value in product)
        if not all(math.isfinite(value) and value > 0 for value in updated):
            raise AHPComputationError(
                "Power iteration produced an invalid priority vector."
            )
        difference = max(
            abs(updated[index] - vector[index]) for index in range(3)
        )
        vector = updated
        if difference <= tolerance_value:
            converged = True
            break

    if not converged:
        raise AHPComputationError(
            "Power iteration did not converge within the maximum iterations."
        )

    product = _matrix_vector_product(validated_matrix, vector)
    eigenvalue_ratios = tuple(
        product[index] / vector[index] for index in range(3)
    )
    lambda_max = math.fsum(eigenvalue_ratios) / 3.0
    if not math.isfinite(lambda_max):
        raise AHPComputationError("The principal eigenvalue is not finite.")
    if lambda_max < 3.0 and math.isclose(
        lambda_max, 3.0, rel_tol=0.0, abs_tol=1e-10
    ):
        lambda_max = 3.0
    if lambda_max < 3.0:
        raise AHPComputationError(
            "The calculated principal eigenvalue is below the matrix order."
        )

    consistency_index = (lambda_max - 3.0) / 2.0
    consistency_ratio = consistency_index / RANDOM_INDEX_3
    return AHPWeightResult(
        order=normalized_order,
        matrix=validated_matrix,
        priorities=vector,
        lambda_max=lambda_max,
        consistency_index=consistency_index,
        consistency_ratio=consistency_ratio,
        passes_consistency=(
            consistency_ratio <= CONSISTENCY_RATIO_THRESHOLD
        ),
    )


def _validate_reciprocal_matrix(matrix: Sequence[Sequence[object]]) -> Matrix:
    try:
        rows = tuple(tuple(row) for row in matrix)
    except TypeError as error:
        raise ValueError("The pairwise matrix must be a 3x3 sequence.") from error

    if len(rows) != 3 or any(len(row) != 3 for row in rows):
        raise ValueError("The pairwise matrix must be 3x3.")

    values = tuple(
        tuple(
            _finite_float(value, "Matrix entry")
            for value in row
        )
        for row in rows
    )
    if any(value <= 0 for row in values for value in row):
        raise ValueError("Pairwise matrix entries must be positive.")
    for index in range(3):
        if not math.isclose(values[index][index], 1.0, abs_tol=1e-12):
            raise ValueError("Pairwise matrix diagonal entries must equal 1.")
        for other in range(index + 1, 3):
            if not math.isclose(
                values[index][other] * values[other][index],
                1.0,
                rel_tol=1e-10,
                abs_tol=1e-12,
            ):
                raise ValueError("Pairwise matrix must be reciprocal.")
    return values


def _matrix_vector_product(matrix: Matrix, vector: Sequence[float]) -> tuple[float, ...]:
    result = tuple(
        math.fsum(matrix[row][column] * vector[column] for column in range(3))
        for row in range(3)
    )
    if not all(math.isfinite(value) and value > 0 for value in result):
        raise AHPComputationError("Matrix multiplication produced invalid values.")
    return result


def calculate_offered_price_priorities(
    prices: Sequence[object],
) -> AlternativePriorityResult:
    """Calculate ratio-derived priorities for positive prices per kilogram."""
    values = _positive_decimal_values(prices, "Offered price")
    with localcontext() as context:
        context.prec = 50
        total = sum(values, Decimal(0))
        priorities = tuple(float(value / total) for value in values)
        matrix = tuple(
            tuple(
                _finite_positive_ratio(values[row] / values[column])
                for column in range(len(values))
            )
            for row in range(len(values))
        )
    _validate_priority_sum(priorities, "Offered Price")
    return AlternativePriorityResult(priorities, matrix, True)


def calculate_distance_priorities(
    distances: Sequence[object],
) -> AlternativePriorityResult:
    """Calculate inverse-distance priorities without inventing a zero epsilon."""
    values = _nonnegative_decimal_values(distances, "Distance")
    zero_indices = tuple(index for index, value in enumerate(values) if value == 0)
    count = len(values)

    if len(zero_indices) == count:
        priorities = tuple(1.0 / count for _ in values)
        matrix = tuple(
            tuple(1.0 for _ in values)
            for _ in values
        )
        return AlternativePriorityResult(priorities, matrix, True)

    if zero_indices:
        return AlternativePriorityResult(
            priorities=None,
            matrix=None,
            complete=False,
            issue=(
                "Some distances are zero while others are positive; "
                "no distance priority is calculated without an approved policy."
            ),
            incomplete_indices=zero_indices,
        )

    with localcontext() as context:
        context.prec = 50
        minimum_distance = min(values)
        relative_inverse_values = tuple(
            minimum_distance / value for value in values
        )
        total = sum(relative_inverse_values, Decimal(0))
        priorities = tuple(
            float(value / total) for value in relative_inverse_values
        )
        matrix = tuple(
            tuple(
                _finite_positive_ratio(values[column] / values[row])
                for column in range(count)
            )
            for row in range(count)
        )

    _validate_priority_sum(priorities, "Distance")
    return AlternativePriorityResult(priorities, matrix, True)


def calculate_payment_condition_priorities(
    payment_methods: Sequence[object],
    method_priorities: Sequence[object],
) -> PaymentPriorityResult:
    """Map method weights to buyers using distributive normalization.

    ``method_priorities`` follows ``PAYMENT_METHOD_ORDER``. Only exact method
    identifiers and exact display labels are recognized.
    """
    if not payment_methods:
        raise ValueError("At least one payment method is required.")
    if len(method_priorities) != len(PAYMENT_METHOD_ORDER):
        raise ValueError(
            "Payment-method priorities must follow PAYMENT_METHOD_ORDER."
        )
    weights = tuple(
        _finite_float(value, "Payment-method priority")
        for value in method_priorities
    )
    if any(weight <= 0 for weight in weights):
        raise ValueError("Payment-method priorities must be positive.")
    _validate_priority_sum(weights, "Payment-method")

    method_ids = tuple(
        _payment_method_id(method)
        for method in payment_methods
    )
    unrecognized = tuple(
        index for index, method_id in enumerate(method_ids) if method_id is None
    )
    if unrecognized:
        return PaymentPriorityResult(None, method_ids, unrecognized)

    weights_by_method = dict(zip(PAYMENT_METHOD_ORDER, weights))
    raw_values = tuple(weights_by_method[method_id] for method_id in method_ids)
    total = math.fsum(raw_values)
    priorities = tuple(value / total for value in raw_values)
    _validate_priority_sum(priorities, "Payment Conditions")
    return PaymentPriorityResult(priorities, method_ids)


def rank_buyers(
    buyers: Sequence[BuyerOffer],
    criteria_judgments: Judgments,
    payment_method_judgments: Judgments,
) -> ComparisonResult:
    """Calculate a complete comparative ranking, or return an explicit status.

    Buyer data is never removed to make a ranking possible. Any incomplete
    required input prevents definitive scores and ranks for the whole set.
    """
    offers = tuple(buyers)
    _validate_buyer_identifiers(offers)
    if not offers:
        return ComparisonResult("no_eligible_buyers", ())

    issues: list[DataIssue] = []
    numeric_prices: list[Decimal | None] = []
    numeric_distances: list[Decimal | None] = []

    for offer in offers:
        try:
            numeric_prices.append(
                _positive_decimal(offer.offered_price, "Offered price")
            )
        except ValueError as error:
            numeric_prices.append(None)
            issues.append(
                DataIssue(
                    offer.buyer_id,
                    "offered_price",
                    str(error),
                    offer.offered_price,
                )
            )
        if _payment_method_id(offer.payment_method) is None:
            issues.append(
                DataIssue(
                    offer.buyer_id,
                    "payment_method",
                    "Payment method is missing or is not a recognized exact label or identifier.",
                    offer.payment_method,
                )
            )
        try:
            numeric_distances.append(
                _nonnegative_decimal(offer.distance, "Distance")
            )
        except ValueError as error:
            numeric_distances.append(None)
            issues.append(
                DataIssue(
                    offer.buyer_id,
                    "distance",
                    str(error),
                    offer.distance,
                )
            )

    criteria_result = _calculate_judgment_result(
        criteria_judgments,
        build_criteria_matrix,
        CRITERIA_ORDER,
        "criteria_judgments",
        issues,
    )
    payment_result = _calculate_judgment_result(
        payment_method_judgments,
        build_payment_method_matrix,
        PAYMENT_METHOD_ORDER,
        "payment_method_judgments",
        issues,
    )

    if len(offers) == 1:
        status: ComparisonStatus = "incomplete" if issues else "single_buyer"
        return ComparisonResult(
            status,
            (_buyer_evaluation(offers[0]),),
            criteria_consistency=criteria_result,
            payment_method_consistency=payment_result,
            issues=tuple(issues),
        )

    offered_price_result = None
    if all(value is not None for value in numeric_prices):
        offered_price_result = calculate_offered_price_priorities(
            numeric_prices
        )

    distance_result = None
    if all(value is not None for value in numeric_distances):
        distance_result = calculate_distance_priorities(numeric_distances)
        if not distance_result.complete:
            for index in distance_result.incomplete_indices:
                issues.append(
                    DataIssue(
                        offers[index].buyer_id,
                        "distance",
                        distance_result.issue or "Distance scoring is incomplete.",
                        offers[index].distance,
                    )
                )

    payment_result_for_buyers = None
    method_priorities = (
        payment_result.priorities
        if payment_result is not None
        and payment_result.passes_consistency
        else None
    )
    if method_priorities is not None:
        payment_result_for_buyers = calculate_payment_condition_priorities(
            tuple(offer.payment_method for offer in offers),
            method_priorities,
        )
        for index in payment_result_for_buyers.unrecognized_indices:
            if not any(
                issue.buyer_id == offers[index].buyer_id
                and issue.field == "payment_method"
                for issue in issues
            ):
                issues.append(
                    DataIssue(
                        offers[index].buyer_id,
                        "payment_method",
                        "Payment method is missing or is not a recognized exact label or identifier.",
                        offers[index].payment_method,
                    )
                )

    evaluations = _evaluations_with_local_priorities(
        offers,
        offered_price_result.priorities
        if offered_price_result is not None
        else None,
        distance_result.priorities
        if distance_result is not None and distance_result.complete
        else None,
        payment_result_for_buyers.priorities
        if payment_result_for_buyers is not None
        else None,
    )

    if not issues:
        if criteria_result is None or payment_result is None:
            raise AHPComputationError(
                "Judgment calculations did not produce required results."
            )
        if (
            offered_price_result is None
            or distance_result is None
            or payment_result_for_buyers is None
        ):
            raise AHPComputationError(
                "Complete inputs did not produce all local priorities."
            )
        evaluations = _score_and_rank(
            evaluations,
            criteria_result.priorities,
        )
        return ComparisonResult(
            "ranked",
            evaluations,
            criteria_consistency=criteria_result,
            payment_method_consistency=payment_result,
        )

    return ComparisonResult(
        "incomplete",
        tuple(
            sorted(
                evaluations,
                key=lambda buyer: (buyer.buyer_id.casefold(), buyer.buyer_id),
            )
        ),
        criteria_consistency=criteria_result,
        payment_method_consistency=payment_result,
        issues=tuple(issues),
    )


def _calculate_judgment_result(
    judgments: Judgments,
    matrix_builder,
    order: Sequence[str],
    field: str,
    issues: list[DataIssue],
) -> AHPWeightResult | None:
    try:
        matrix = matrix_builder(judgments)
        result = calculate_priority_vector(matrix, order)
    except (TypeError, ValueError, AHPComputationError) as error:
        issues.append(DataIssue(None, field, str(error)))
        return None

    if not result.passes_consistency:
        issues.append(
            DataIssue(
                None,
                field,
                (
                    f"Judgments are inconsistent (CR={result.consistency_ratio:.6f}; "
                    f"maximum allowed is {CONSISTENCY_RATIO_THRESHOLD:.2f})."
                ),
            )
        )
    return result


def _evaluations_with_local_priorities(
    offers: Sequence[BuyerOffer],
    offered_price_priorities: tuple[float, ...] | None,
    distance_priorities: tuple[float, ...] | None,
    payment_priorities: tuple[float, ...] | None,
) -> tuple[BuyerEvaluation, ...]:
    return tuple(
        BuyerEvaluation(
            buyer_id=offer.buyer_id,
            offered_price=offer.offered_price,
            distance=offer.distance,
            payment_method=offer.payment_method,
            offered_price_priority=(
                offered_price_priorities[index]
                if offered_price_priorities is not None
                else None
            ),
            distance_priority=(
                distance_priorities[index]
                if distance_priorities is not None
                else None
            ),
            payment_conditions_priority=(
                payment_priorities[index]
                if payment_priorities is not None
                else None
            ),
        )
        for index, offer in enumerate(offers)
    )


def _score_and_rank(
    evaluations: Sequence[BuyerEvaluation],
    criteria_weights: Sequence[float],
) -> tuple[BuyerEvaluation, ...]:
    if len(criteria_weights) != 3:
        raise AHPComputationError("Exactly three criteria weights are required.")
    _validate_priority_sum(tuple(criteria_weights), "Criteria")

    scored = []
    for buyer in evaluations:
        local_priorities = (
            buyer.offered_price_priority,
            buyer.distance_priority,
            buyer.payment_conditions_priority,
        )
        if any(value is None for value in local_priorities):
            raise AHPComputationError(
                "A buyer is missing a local priority during score calculation."
            )
        contributions = tuple(
            criteria_weights[index] * local_priorities[index]
            for index in range(3)
        )
        score = math.fsum(contributions)
        if not math.isfinite(score) or score < 0:
            raise AHPComputationError("An overall score is invalid.")
        scored.append(
            replace(
                buyer,
                offered_price_contribution=contributions[0],
                distance_contribution=contributions[1],
                payment_conditions_contribution=contributions[2],
                overall_score=score,
            )
        )

    score_total = math.fsum(buyer.overall_score for buyer in scored)
    if not math.isclose(
        score_total,
        1.0,
        rel_tol=0.0,
        abs_tol=SCORE_SUM_TOLERANCE,
    ):
        raise AHPComputationError(
            f"Overall scores sum to {score_total!r}, not 1."
        )

    scored.sort(
        key=lambda item: (
            -item.overall_score,
            item.buyer_id.casefold(),
            item.buyer_id,
        )
    )
    tie_groups: list[tuple[int, list[BuyerEvaluation]]] = []
    tie_anchor_score = None
    for position, buyer in enumerate(scored, start=1):
        score = buyer.overall_score
        if (
            tie_anchor_score is None
            or abs(score - tie_anchor_score) > SCORE_TIE_TOLERANCE
        ):
            tie_anchor_score = score
            tie_groups.append((position, [buyer]))
        else:
            tie_groups[-1][1].append(buyer)

    ranked: list[BuyerEvaluation] = []
    for rank, group in tie_groups:
        group.sort(key=lambda item: (item.buyer_id.casefold(), item.buyer_id))
        for buyer in group:
            ranked.append(replace(buyer, rank=rank))
    return tuple(ranked)


def _buyer_evaluation(offer: BuyerOffer) -> BuyerEvaluation:
    return BuyerEvaluation(
        buyer_id=offer.buyer_id,
        offered_price=offer.offered_price,
        distance=offer.distance,
        payment_method=offer.payment_method,
    )


def _validate_buyer_identifiers(offers: Sequence[BuyerOffer]) -> None:
    identifiers = []
    for offer in offers:
        if not isinstance(offer, BuyerOffer):
            raise TypeError("Each buyer must be a BuyerOffer.")
        if not isinstance(offer.buyer_id, str) or not offer.buyer_id.strip():
            raise ValueError("Each buyer must have a non-empty string ID.")
        identifiers.append(offer.buyer_id)
    if len(set(identifiers)) != len(identifiers):
        raise ValueError("Buyer IDs must be unique.")


def _positive_decimal_values(values: Sequence[object], field: str) -> tuple[Decimal, ...]:
    if not values:
        raise ValueError(f"At least one {field.lower()} is required.")
    parsed = tuple(_positive_decimal(value, field) for value in values)
    return parsed


def _positive_decimal(value: object, field: str) -> Decimal:
    number = _finite_decimal(value, field)
    if number <= 0:
        raise ValueError(f"{field} must be positive.")
    return number


def _nonnegative_decimal_values(
    values: Sequence[object], field: str
) -> tuple[Decimal, ...]:
    if not values:
        raise ValueError(f"At least one {field.lower()} is required.")
    return tuple(_nonnegative_decimal(value, field) for value in values)


def _nonnegative_decimal(value: object, field: str) -> Decimal:
    number = _finite_decimal(value, field)
    if number < 0:
        raise ValueError(f"{field} must not be negative.")
    return number


def _finite_decimal(value: object, field: str) -> Decimal:
    if isinstance(value, bool):
        raise ValueError(f"{field} must be a finite numeric value.")
    try:
        if isinstance(value, Decimal):
            number = value
        elif isinstance(value, int):
            number = Decimal(value)
        elif isinstance(value, Rational):
            with localcontext() as context:
                context.prec = 50
                number = (
                    Decimal(int(value.numerator))
                    / Decimal(int(value.denominator))
                )
        elif isinstance(value, Real):
            number = Decimal(str(float(value)))
        else:
            raise ValueError
    except (
        DecimalException,
        OverflowError,
        TypeError,
        ValueError,
        ZeroDivisionError,
    ) as error:
        raise ValueError(f"{field} must be a finite numeric value.") from error
    if not number.is_finite():
        raise ValueError(f"{field} must be a finite numeric value.")
    return number


def _finite_float(value: object, field: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (Real, Decimal)):
        raise ValueError(f"{field} must be a finite numeric value.")
    try:
        number = float(value)
    except (OverflowError, TypeError, ValueError) as error:
        raise ValueError(f"{field} must be a finite numeric value.") from error
    if not math.isfinite(number):
        raise ValueError(f"{field} must be a finite numeric value.")
    return number


def _finite_positive_ratio(value: Decimal) -> float:
    try:
        ratio = float(value)
    except (OverflowError, ValueError) as error:
        raise AHPComputationError(
            "A ratio-derived matrix entry is outside numeric range."
        ) from error
    if not math.isfinite(ratio) or ratio <= 0:
        raise AHPComputationError(
            "A ratio-derived matrix entry is outside numeric range."
        )
    return ratio


def _validate_priority_sum(priorities: Sequence[float], name: str) -> None:
    total = math.fsum(priorities)
    if not math.isclose(
        total,
        1.0,
        rel_tol=0.0,
        abs_tol=SCORE_SUM_TOLERANCE,
    ):
        raise AHPComputationError(
            f"{name} priorities sum to {total!r}, not 1."
        )

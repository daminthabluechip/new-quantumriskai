"""E3: error and coverage against an exact reference.

**A reference is never a number or a ready-made result.** The caller supplies a
``ReferenceProblem``: the original loss distribution, the bonds and T. Every
function here runs E2 itself and uses the freshly computed result **only if E2
marks it final** (``EVALUATED``). A bounded or not-computed result gives
``NOT_AVAILABLE`` with no accuracy numbers; its bounds are never used.

This protects E3 against hand-altered E2 results (open finding R1). It does not
prove that the supplied distribution is a correct model. "Final" is relative to
that distribution, up to floating-point rounding and E2's documented rounding
allowance.

``problem_id`` is the caller's identifier covering bonds, contract term and
model. It is only compared: **a match does not prove an identifier is correct.**

Estimators must never import this module (specification §5.4: estimators do not
see reference values).
"""

import math
from collections.abc import Sequence
from dataclasses import dataclass
from enum import Enum
from typing import Any

import numpy as np

from quantumrisk import __version__
from quantumrisk.analytics.expectation import evaluate_distribution
from quantumrisk.analytics.inputs import BondPair, LossDistribution, require_bond_pair, threshold_counts
from quantumrisk.analytics.intervals import (
    DEFAULT_CONFIDENCE_LEVEL,
    ConfidenceInterval,
    Estimand,
    IntervalStatus,
    clopper_pearson_limits,
    require_confidence_level,
)
from quantumrisk.analytics.results import ResultStatus
from quantumrisk.analytics.targets import definition_of
from quantumrisk.core import Duration, EngineValidationError, Money
from quantumrisk.core.validation import require_identifier


class AccuracyStatus(str, Enum):
    COMPUTED = "computed"
    NOT_AVAILABLE = "not_available"


@dataclass(frozen=True, eq=False)
class ReferenceProblem:
    """Inputs from which an exact reference is computed. It deliberately has no value field."""

    distribution: LossDistribution
    bonds: BondPair
    problem_id: str
    threshold: Money | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.distribution, LossDistribution):
            raise EngineValidationError(
                "distribution", f"must be a LossDistribution, got {type(self.distribution).__name__}"
            )
        require_bond_pair(self.bonds)
        require_identifier("problem_id", self.problem_id)
        threshold_counts(self.threshold, self.bonds)


@dataclass(frozen=True, slots=True)
class ReferenceLabels:
    """Taken from the report E2 produced during this call."""

    source: str
    synthetic: bool
    term: Duration
    input_hash: str


@dataclass(frozen=True, slots=True)
class ErrorReport:
    status: AccuracyStatus
    reason: str | None
    estimand: Estimand
    labels: ReferenceLabels
    count: int  # number of estimates supplied
    reference_value: float | None
    signed_errors: tuple[float, ...] | None
    absolute_errors: tuple[float, ...] | None
    relative_errors: tuple[float, ...] | None  # None when the reference is 0
    bias: float | None
    rmse: float | None
    engine_version: str = __version__


@dataclass(frozen=True, slots=True)
class CoverageReport:
    """Covering, missing and unavailable counts are always reported together."""

    status: AccuracyStatus
    reason: str | None
    estimand: Estimand
    labels: ReferenceLabels
    total: int
    reference_value: float | None
    covering: int | None
    missing: int | None
    unavailable: int | None
    rate_among_available: float | None
    rate_ci_lower: float | None  # Clopper-Pearson interval for that rate
    rate_ci_upper: float | None
    rate_confidence_level: float
    interval_confidence_level: float
    engine_version: str = __version__


def _fresh_reference(estimand: Estimand, reference: ReferenceProblem) -> tuple[float | None, str | None, ReferenceLabels]:
    """Check that the problems match, run E2 now, and return the value only if E2 marks it final."""
    if not isinstance(reference, ReferenceProblem):
        raise EngineValidationError(
            "reference",
            f"must be a ReferenceProblem (inputs only), got {type(reference).__name__}; "
            "ready-made results, reports and typed-in values are not accepted",
        )
    if estimand.bonds != reference.bonds:
        raise EngineValidationError("bonds", "the estimate and the reference use different bonds")
    if estimand.problem_id != reference.problem_id:
        raise EngineValidationError("problem_id", "the estimate and the reference have different identifiers")
    if definition_of(estimand.target).uses_threshold and estimand.threshold != reference.threshold:
        raise EngineValidationError("threshold", "the estimate and the reference use different thresholds T")

    report = evaluate_distribution(reference.distribution, reference.bonds, reference.threshold)
    labels = ReferenceLabels(report.source, report.synthetic, report.term, report.input_hash)
    result = report.result(estimand.target)
    if result.status is not ResultStatus.EVALUATED:
        detail = result.reason or "probability is missing from the distribution, so only bounds are known"
        reason = (
            f"E2 marks the freshly computed reference '{result.status.value}', not final ({detail}); "
            "only a final result may be used"
        )
        return None, reason, labels
    return result.value, None, labels


def measure_errors(estimates: Any, estimand: Estimand, reference: ReferenceProblem) -> ErrorReport:
    """Errors, bias and RMSE of estimates of one target. Amounts are in counts of the money unit."""
    if not isinstance(estimand, Estimand):
        raise EngineValidationError("estimand", "must be an Estimand")
    array = np.asarray(estimates)
    if array.dtype == np.bool_ or not (
        np.issubdtype(array.dtype, np.integer) or np.issubdtype(array.dtype, np.floating)
    ):
        raise EngineValidationError("estimates", "must be real numbers")
    if array.ndim != 1 or array.size == 0 or not np.all(np.isfinite(array)):
        raise EngineValidationError("estimates", "must be a non-empty one-dimensional array of finite values")
    values = [float(v) for v in array.tolist()]

    truth, reason, labels = _fresh_reference(estimand, reference)
    if truth is None:
        return ErrorReport(
            AccuracyStatus.NOT_AVAILABLE, reason, estimand, labels, len(values),
            None, None, None, None, None, None,
        )
    signed = tuple(v - truth for v in values)
    absolute = tuple(abs(e) for e in signed)
    relative = None if truth == 0.0 else tuple(e / abs(truth) for e in absolute)
    return ErrorReport(
        AccuracyStatus.COMPUTED, None, estimand, labels, len(values), truth, signed, absolute, relative,
        bias=math.fsum(signed) / len(signed),
        rmse=math.sqrt(math.fsum(e * e for e in signed) / len(signed)),
    )


def measure_coverage(
    intervals: Sequence[ConfidenceInterval], reference: ReferenceProblem,
    rate_confidence_level: float = DEFAULT_CONFIDENCE_LEVEL,
) -> CoverageReport:
    """How many intervals contain the exact value. Containment includes the endpoints."""
    rate_level = require_confidence_level(rate_confidence_level)
    items = tuple(intervals) if isinstance(intervals, (list, tuple)) else ()
    if not items or not all(isinstance(i, ConfidenceInterval) for i in items):
        raise EngineValidationError("intervals", "must be a non-empty list of ConfidenceInterval")
    first = items[0]
    for interval in items[1:]:
        if interval.estimand != first.estimand:
            raise EngineValidationError("intervals", "all intervals must have the same estimand")
        if interval.method is not first.method:
            raise EngineValidationError("intervals", "all intervals must use the same method")
        if interval.confidence_level != first.confidence_level:
            raise EngineValidationError("intervals", "all intervals must have the same confidence level")

    truth, reason, labels = _fresh_reference(first.estimand, reference)
    if truth is None:
        return CoverageReport(
            AccuracyStatus.NOT_AVAILABLE, reason, first.estimand, labels, len(items),
            None, None, None, None, None, None, None, rate_level, first.confidence_level,
        )
    available = [i for i in items if i.status is IntervalStatus.COMPUTED]
    covering = sum(1 for i in available if i.ci_lower <= truth <= i.ci_upper)  # type: ignore[operator]
    rate = lower = upper = None
    if available:
        rate = covering / len(available)
        lower, upper = clopper_pearson_limits(covering, len(available), rate_level)
    return CoverageReport(
        AccuracyStatus.COMPUTED, None, first.estimand, labels, len(items), truth,
        covering, len(available) - covering, len(items) - len(available), rate, lower, upper,
        rate_level, first.confidence_level,
    )

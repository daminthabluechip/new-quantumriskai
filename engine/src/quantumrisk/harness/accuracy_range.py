"""Errors against a reference known only to lie in [lower, upper].

The true value θ is unknown inside the interval, and **one θ applies to all
replicates**. So errors are reported as ranges, never as a single number unless
the reference is exact.

E3 refuses any bounded reference and is unchanged. Only the comparison tool uses
these ranges, with the protocol's rule on how narrow the reference must be.
"""

import math
from collections.abc import Sequence
from dataclasses import dataclass

from quantumrisk.core import EngineValidationError
from quantumrisk.core.validation import require_finite_float

EXACT = "exact_reference"
USABLE = "usable_range"
TOO_WIDE = "reference_too_wide"


@dataclass(frozen=True)
class ErrorRanges:
    mean_estimate: float
    bias: tuple[float, float]  # (lowest, highest) of mean - θ
    rmse: tuple[float, float]  # (smallest, largest) root mean squared error


def _bounds(lower: float, upper: float) -> tuple[float, float]:
    low = require_finite_float("reference lower", lower)
    high = require_finite_float("reference upper", upper)
    if high < low:
        raise EngineValidationError("reference", "the upper bound is below the lower bound")
    return low, high


def error_ranges(estimates: Sequence[float], lower: float, upper: float) -> ErrorRanges:
    low, high = _bounds(lower, upper)
    values = [require_finite_float("estimate", v) for v in estimates]
    if not values:
        raise EngineValidationError("estimates", "at least one is required")
    mean = math.fsum(values) / len(values)

    def rmse(theta: float) -> float:
        return math.sqrt(math.fsum((v - theta) ** 2 for v in values) / len(values))

    # RMSE(θ)² = spread² + (mean - θ)²: smallest at θ nearest the mean, largest at the farther end.
    nearest = min(max(mean, low), high)
    farthest = low if mean - low >= high - mean else high
    return ErrorRanges(mean, (mean - high, mean - low), (rmse(nearest), rmse(farthest)))


def accuracy_status(
    lower: float, upper: float, smallest_rmse: float, max_width_fraction: float, reference_is_final: bool
) -> str:
    """Whether the reference can be used, by the protocol's width rule.

    ``reference_is_final`` is E2's own status. Equal floating-point bounds do **not**
    make a bounded reference exact: its true width may be below rounding.
    """
    low, high = _bounds(lower, upper)
    width = high - low
    if reference_is_final:
        if width != 0.0:
            raise EngineValidationError("reference", "a final reference has equal bounds")
        return EXACT
    # With no measured error there is nothing to compare the width with.
    return USABLE if smallest_rmse > 0.0 and width <= max_width_fraction * smallest_rmse else TOO_WIDE


def interval_against_reference(
    interval_lower: float | None, interval_upper: float | None, lower: float, upper: float
) -> str:
    low, high = _bounds(lower, upper)
    if interval_lower is None or interval_upper is None:
        return "no_interval"
    if interval_lower <= low and high <= interval_upper:
        return "contains_all_of_reference_range"
    if interval_upper < low or interval_lower > high:
        return "outside_reference_range"
    return "overlaps_part_of_reference_range"

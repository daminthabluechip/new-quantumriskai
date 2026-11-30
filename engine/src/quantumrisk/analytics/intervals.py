"""E3: confidence intervals and repeated-run variability.

All intervals are **two-sided**. The confidence level (default 95%) is recorded
on every result. These intervals describe **sampling variability only**. They
are unrelated to E2's truncation bounds (``MetricResult.lower`` / ``upper``) and
are never combined with them. Neither covers model uncertainty.

Methods (docs/research/e3-uncertainty-implementation-plan.md §5; published
sources are listed there in §14 and were not re-read):

* Clopper-Pearson (preferred for probabilities) and Wilson, for iid yes/no trials
* Student-t for the mean of iid values, and across independent replicates
* Hoeffding, and the bounded-support "hit" interval, for values in [0, B]

An unusable case returns ``NOT_AVAILABLE`` with a reason. A zero-width interval
is never returned. Methods are never switched automatically.

**What cannot be checked here.** Independence, identical distribution, a fixed
sample size and a valid bound B are assumptions made by the caller. They are
recorded on each result.

This module may average values the caller declares independent. It draws no
random numbers and never forms importance weights.
"""

import math
from collections.abc import Sequence
from dataclasses import dataclass
from enum import Enum
from statistics import NormalDist
from typing import Any

import numpy as np
from scipy import special

from quantumrisk import __version__
from quantumrisk.analytics.expectation import largest_feasible_value
from quantumrisk.analytics.inputs import BondPair, require_bond_pair, threshold_counts
from quantumrisk.analytics.targets import QuantityKind, TargetId, definition_of
from quantumrisk.core import EngineValidationError, Money, MoneyUnit, config_hash
from quantumrisk.core.rng import MAX_ROOT_SEED
from quantumrisk.core.validation import require_finite_float, require_identifier, require_int

DEFAULT_CONFIDENCE_LEVEL = 0.95
SIDEDNESS = "two_sided"
FEW_NONZERO_LIMIT = 10  # heuristic: warn when fewer values than this are non-zero
MAX_TRIALS = 2**53

FEW_NONZERO_WARNING = (
    f"Fewer than {FEW_NONZERO_LIMIT} values are non-zero: the Student-t approximation may be poor. "
    "The limit is a rule of thumb, not a guarantee."
)
CERTAIN_ZERO_REASON = "no feasible outcome can make this target non-zero: it is certainly 0, so no sampling interval applies"


class IntervalMethod(str, Enum):
    CLOPPER_PEARSON = "clopper_pearson"
    WILSON = "wilson"
    STUDENT_T_IID = "student_t_iid"
    STUDENT_T_REPLICATE = "student_t_replicate"
    HOEFFDING = "hoeffding"
    BOUNDED_HIT = "bounded_hit"


# Preferred method for probabilities from iid unweighted trials. The caller still names the method.
PREFERRED_PROBABILITY_METHOD = IntervalMethod.CLOPPER_PEARSON


class IntervalStatus(str, Enum):
    COMPUTED = "computed"
    NOT_AVAILABLE = "not_available"


class CoverageBasis(str, Enum):
    FINITE_SAMPLE_GUARANTEE = "finite_sample_guarantee"  # given the stated assumptions
    APPROXIMATE = "approximate"


class CountKind(str, Enum):
    SAMPLES = "samples"
    REPLICATES = "replicates"


# ---------------------------------------------------------------------------
# Inputs
# ---------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Estimand:
    """What is being estimated.

    The unit and the feasible range are derived from the bonds through E2; they
    cannot be typed in. ``problem_id`` is the caller's identifier covering the
    bonds, contract term and model. E3 only checks that identifiers match: **a
    match does not prove that either identifier is correct.**
    """

    target: TargetId
    bonds: BondPair
    problem_id: str
    threshold: Money | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.target, TargetId):
            raise EngineValidationError("target", "must be a TargetId")
        require_bond_pair(self.bonds)
        require_identifier("problem_id", self.problem_id)
        if definition_of(self.target).uses_threshold:
            if self.threshold is None:
                raise EngineValidationError("threshold", f"is required for {self.target.value}")
            threshold_counts(self.threshold, self.bonds)
        elif self.threshold is not None:
            raise EngineValidationError("threshold", f"must not be given for {self.target.value}")

    @property
    def quantity(self) -> QuantityKind:
        return definition_of(self.target).quantity

    @property
    def unit(self) -> MoneyUnit | None:
        return self.bonds.unit if self.quantity is QuantityKind.MONEY_COUNTS else None

    @property
    def largest_value(self) -> int:
        """E2's s_f for this target: the largest value one unweighted observation can take."""
        counts = None if self.threshold is None else self.threshold.amount
        return largest_feasible_value(self.target, self.bonds, counts)

    @property
    def maximum(self) -> float:
        """Upper end of the feasible range [0, maximum] of the target itself."""
        return 1.0 if self.quantity is QuantityKind.PROBABILITY else float(self.largest_value)


@dataclass(frozen=True, slots=True)
class BinomialCounts:
    """Successes in a fixed number of iid unweighted yes/no trials."""

    successes: int
    trials: int

    def __post_init__(self) -> None:
        trials = require_int("trials", self.trials, minimum=1, maximum=MAX_TRIALS)
        successes = require_int("successes", self.successes, minimum=0, maximum=trials)
        object.__setattr__(self, "trials", trials)
        object.__setattr__(self, "successes", successes)


@dataclass(frozen=True, slots=True)
class IidSummary:
    """Summary of values the caller declares independent and identically distributed.

    Build with ``from_values``, or directly when summarising a stream. A result's
    ``input_hash`` covers this summary, not the raw values.
    """

    count: int
    mean: float
    sample_variance: float | None  # divisor count - 1; None when count == 1
    nonzero_count: int
    minimum: float
    maximum: float
    only_zero_or_one: bool

    def __post_init__(self) -> None:
        count = require_int("count", self.count, minimum=1, maximum=MAX_TRIALS)
        nonzero = require_int("nonzero_count", self.nonzero_count, minimum=0, maximum=count)
        minimum = require_finite_float("minimum", self.minimum, minimum=0.0)
        maximum = require_finite_float("maximum", self.maximum, minimum=minimum)
        mean = require_finite_float("mean", self.mean)
        slack = 1e-12 * max(maximum, 1.0)
        if not minimum - slack <= mean <= maximum + slack:
            raise EngineValidationError("mean", "must lie between minimum and maximum")
        if count == 1:
            if self.sample_variance is not None or minimum != maximum:
                raise EngineValidationError("sample_variance", "a single value has no variance and minimum == maximum")
        else:
            variance = require_finite_float("sample_variance", self.sample_variance, minimum=0.0)
            object.__setattr__(self, "sample_variance", variance)
        if (nonzero == 0) != (maximum == 0.0):
            raise EngineValidationError("nonzero_count", "is 0 exactly when the maximum is 0")
        if minimum > 0.0 and nonzero != count:
            raise EngineValidationError("nonzero_count", "must equal count when the minimum is above 0")
        if not isinstance(self.only_zero_or_one, bool):
            raise EngineValidationError("only_zero_or_one", "must be True or False")
        if self.only_zero_or_one and not (minimum in (0.0, 1.0) and maximum in (0.0, 1.0)):
            raise EngineValidationError("only_zero_or_one", "contradicts the minimum or maximum")
        for name, value in (("count", count), ("nonzero_count", nonzero), ("minimum", minimum),
                            ("maximum", maximum), ("mean", mean)):
            object.__setattr__(self, name, value)

    @classmethod
    def from_values(cls, values: Any) -> "IidSummary":
        """Summarise a 1-D array of finite, non-negative values declared iid."""
        array = np.asarray(values)
        if array.dtype == np.bool_ or not (
            np.issubdtype(array.dtype, np.integer) or np.issubdtype(array.dtype, np.floating)
        ):
            raise EngineValidationError("values", f"must be real numbers, got dtype {array.dtype}")
        if array.ndim != 1 or array.size == 0:
            raise EngineValidationError("values", "must be a non-empty one-dimensional array")
        data = array.astype(np.float64)
        if not np.all(np.isfinite(data)) or data.min() < 0.0:
            raise EngineValidationError("values", "must be finite and non-negative")
        count = int(data.size)
        minimum, maximum = float(data.min()), float(data.max())
        if minimum == maximum:  # constant data: avoid rounding in the mean and variance
            mean, variance = minimum, (0.0 if count > 1 else None)
        else:
            mean = min(max(math.fsum(data.tolist()) / count, minimum), maximum)
            variance = math.fsum(((data - mean) ** 2).tolist()) / (count - 1)
        return cls(
            count=count, mean=mean, sample_variance=variance, nonzero_count=int(np.count_nonzero(data)),
            minimum=minimum, maximum=maximum, only_zero_or_one=bool(np.all((data == 0.0) | (data == 1.0))),
        )


@dataclass(frozen=True, slots=True)
class BoundedCounts:
    """Counts for values in [0, B]: how many are above 0, and how many equal B."""

    nonzero: int
    at_bound: int
    trials: int

    def __post_init__(self) -> None:
        trials = require_int("trials", self.trials, minimum=1, maximum=MAX_TRIALS)
        nonzero = require_int("nonzero", self.nonzero, minimum=0, maximum=trials)
        at_bound = require_int("at_bound", self.at_bound, minimum=0, maximum=nonzero)
        for name, value in (("trials", trials), ("nonzero", nonzero), ("at_bound", at_bound)):
            object.__setattr__(self, name, value)


Stream = tuple[int, tuple[int | str, ...]]  # (root seed, stream key)


def _require_stream(stream: Any) -> Stream:
    if not isinstance(stream, (tuple, list)) or len(stream) != 2:
        raise EngineValidationError("streams", "each stream is a (root_seed, key) pair")
    root_seed = require_int("root_seed", stream[0], minimum=0, maximum=MAX_ROOT_SEED)
    key = stream[1]
    if not isinstance(key, (tuple, list)) or not key:
        raise EngineValidationError("streams", "a stream key is a non-empty tuple")
    parts: list[int | str] = []
    for part in key:
        if isinstance(part, str):
            if not part:
                raise EngineValidationError("streams", "key strings must be non-empty")
            parts.append(part)
        else:
            parts.append(require_int("stream key", part, minimum=0, maximum=2**64 - 1))
    return (root_seed, tuple(parts))


@dataclass(frozen=True, slots=True)
class ReplicateEstimates:
    """One estimate per independent, identically configured run.

    A random stream is identified by its root seed and key **together**; the pairs
    must differ. ``configuration_hashes`` (one per run, computed without the
    seed) must all be equal. Distinct streams do not prove independence.
    """

    values: tuple[float, ...]
    streams: tuple[Stream, ...]
    configuration_hashes: tuple[str, ...]

    def __post_init__(self) -> None:
        values = tuple(require_finite_float("replicate value", v) for v in self.values)
        if not values:
            raise EngineValidationError("values", "at least one replicate is required")
        streams = tuple(_require_stream(s) for s in self.streams)
        hashes = tuple(require_identifier("configuration hash", h) for h in self.configuration_hashes)
        if not len(values) == len(streams) == len(hashes):
            raise EngineValidationError("replicates", "values, streams and configuration_hashes differ in length")
        if len(set(streams)) != len(streams):
            raise EngineValidationError("streams", "two replicates use the same (root_seed, key) stream")
        if len(set(hashes)) != 1:
            raise EngineValidationError("configuration_hashes", "replicates have different configurations")
        for name, value in (("values", values), ("streams", streams), ("configuration_hashes", hashes)):
            object.__setattr__(self, name, value)


# ---------------------------------------------------------------------------
# Output
# ---------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class ConfidenceInterval:
    status: IntervalStatus
    method: IntervalMethod
    coverage_basis: CoverageBasis
    confidence_level: float
    estimand: Estimand
    estimate: float | None
    ci_lower: float | None
    ci_upper: float | None
    standard_error: float | None
    n: int
    n_kind: CountKind
    nonzero_count: int | None
    clipped_lower: bool
    clipped_upper: bool
    assumptions: tuple[str, ...]
    warnings: tuple[str, ...]
    reason: str | None
    input_hash: str
    engine_version: str = __version__
    sidedness: str = SIDEDNESS

    def __post_init__(self) -> None:
        if self.sidedness != SIDEDNESS:
            raise EngineValidationError("sidedness", "only two-sided intervals exist")
        if self.status is IntervalStatus.NOT_AVAILABLE:
            if self.ci_lower is not None or self.ci_upper is not None or not self.reason:
                raise EngineValidationError("interval", "NOT_AVAILABLE needs a reason and no limits")
            return
        if self.ci_lower is None or self.ci_upper is None:
            raise EngineValidationError("interval", "a computed interval needs both limits")
        if not 0.0 <= self.ci_lower < self.ci_upper <= self.estimand.maximum:
            raise EngineValidationError(
                "interval", f"invalid limits [{self.ci_lower}, {self.ci_upper}] (zero width is not allowed)"
            )

    @property
    def unit(self) -> MoneyUnit | None:
        return self.estimand.unit

    @property
    def width(self) -> float | None:
        if self.ci_lower is None or self.ci_upper is None:
            return None
        return self.ci_upper - self.ci_lower

    @property
    def relative_width(self) -> float | None:
        width = self.width
        if width is None or self.estimate is None or self.estimate == 0.0:
            return None
        return width / abs(self.estimate)


@dataclass(frozen=True, slots=True)
class VariabilitySummary:
    """Repeated-run variability. It is **not** a confidence interval."""

    replicates: int
    mean: float
    standard_deviation: float | None  # None for a single run
    minimum: float
    maximum: float


# ---------------------------------------------------------------------------
# Shared helpers
# ---------------------------------------------------------------------------


def require_confidence_level(level: Any) -> float:
    value = require_finite_float("confidence_level", level)
    if value > 1.0:
        raise EngineValidationError("confidence_level", f"pass a fraction such as 0.95, not a percentage ({value:g})")
    if not 0.0 < value < 1.0:
        raise EngineValidationError("confidence_level", "must be strictly between 0 and 1")
    return value


def _require_type(name: str, value: Any, expected: type) -> None:
    if not isinstance(value, expected):
        raise EngineValidationError(name, f"must be {expected.__name__}, got {type(value).__name__}")


def _build(
    method: IntervalMethod, basis: CoverageBasis, level: float, estimand: Estimand, *,
    data: object, estimate: float | None, n: int, n_kind: CountKind, nonzero_count: int | None,
    raw: tuple[float, float] | None, standard_error: float | None = None,
    assumptions: tuple[str, ...], warnings: tuple[str, ...] = (), reason: str | None = None,
    observation_bound: float | None = None,
) -> ConfidenceInterval:
    """Apply the shared rules: certain zero, clipping to the feasible range, and never zero width."""
    lower: float | None = None
    upper: float | None = None
    clipped_lower = clipped_upper = False
    if estimand.largest_value == 0:
        reason = CERTAIN_ZERO_REASON
    elif reason is None and raw is not None:
        raw_lower, raw_upper = raw
        low, high = max(raw_lower, 0.0), min(raw_upper, estimand.maximum)
        if low < high:
            lower, upper = low, high
            clipped_lower, clipped_upper = raw_lower < 0.0, raw_upper > estimand.maximum
        else:
            reason = "after trimming to the feasible range the interval has no positive width"
    status = IntervalStatus.NOT_AVAILABLE if lower is None else IntervalStatus.COMPUTED
    digest = config_hash({
        "method": method, "confidence_level": level, "estimand": estimand,
        "data": data, "observation_bound": observation_bound,
    })
    return ConfidenceInterval(
        status=status, method=method, coverage_basis=basis, confidence_level=level, estimand=estimand,
        estimate=estimate, ci_lower=lower, ci_upper=upper,
        standard_error=standard_error, n=n, n_kind=n_kind, nonzero_count=nonzero_count,
        clipped_lower=clipped_lower, clipped_upper=clipped_upper, assumptions=assumptions,
        warnings=warnings, reason=reason, input_hash=digest,
    )


def _t_quantile(degrees_of_freedom: int, alpha: float) -> float:
    """The 1 - alpha/2 quantile of Student's t, via the symmetric lower tail."""
    return -float(special.stdtrit(degrees_of_freedom, alpha / 2.0))


# ---------------------------------------------------------------------------
# Binomial methods
# ---------------------------------------------------------------------------

_BINOMIAL_ASSUMPTIONS = (
    "Trials are independent yes/no trials with one common probability.",
    "No weights, strata or quasi-Monte Carlo points; the number of trials was not chosen from the outcomes.",
)


def clopper_pearson_limits(successes: int, trials: int, confidence_level: float = DEFAULT_CONFIDENCE_LEVEL) -> tuple[float, float]:
    """Two-sided Clopper-Pearson limits for a binomial proportion."""
    counts = BinomialCounts(successes, trials)
    tail = (1.0 - require_confidence_level(confidence_level)) / 2.0
    x, n = counts.successes, counts.trials
    if x == 0:
        lower = 0.0
    elif x == n:
        lower = math.exp(math.log(tail) / n)  # tail ** (1/n)
    else:
        lower = float(special.betaincinv(x, n - x + 1, tail))
    if x == n:
        upper = 1.0
    elif x == 0:
        upper = -math.expm1(math.log(tail) / n)  # 1 - tail ** (1/n)
    else:
        upper = float(special.betainccinv(x + 1, n - x, tail))
    return lower, upper


def wilson_limits(successes: int, trials: int, confidence_level: float = DEFAULT_CONFIDENCE_LEVEL) -> tuple[float, float]:
    """Two-sided Wilson score limits. Approximate: no coverage guarantee."""
    counts = BinomialCounts(successes, trials)
    tail = (1.0 - require_confidence_level(confidence_level)) / 2.0
    x, n = counts.successes, counts.trials
    z = -NormalDist().inv_cdf(tail)
    proportion = x / n
    denominator = 1.0 + z * z / n
    centre = (proportion + z * z / (2 * n)) / denominator
    half = (z / denominator) * math.sqrt(proportion * (1.0 - proportion) / n + z * z / (4.0 * n * n))
    upper = 1.0 if x == n else centre + half
    # The two roots multiply to p^2 / denominator; using that avoids cancellation in centre - half.
    lower = 0.0 if x == 0 else proportion * proportion / (denominator * (centre + half))
    return lower, upper


def _binomial_interval(
    method: IntervalMethod, counts: BinomialCounts, estimand: Estimand, confidence_level: float
) -> ConfidenceInterval:
    level = require_confidence_level(confidence_level)
    _require_type("counts", counts, BinomialCounts)
    _require_type("estimand", estimand, Estimand)
    if estimand.quantity is not QuantityKind.PROBABILITY:
        raise EngineValidationError("estimand", "binomial methods apply to probability targets only")
    exact = method is IntervalMethod.CLOPPER_PEARSON
    limits = clopper_pearson_limits if exact else wilson_limits
    warnings = () if exact else (
        "Wilson has no coverage guarantee: for rare events actual coverage can fall to about 84% at a nominal 95%.",
    )
    return _build(
        method,
        CoverageBasis.FINITE_SAMPLE_GUARANTEE if exact else CoverageBasis.APPROXIMATE,
        level, estimand, data=counts, estimate=counts.successes / counts.trials, n=counts.trials,
        n_kind=CountKind.SAMPLES, nonzero_count=counts.successes,
        raw=limits(counts.successes, counts.trials, level),
        assumptions=_BINOMIAL_ASSUMPTIONS, warnings=warnings,
    )


def clopper_pearson_interval(
    counts: BinomialCounts, estimand: Estimand, confidence_level: float = DEFAULT_CONFIDENCE_LEVEL
) -> ConfidenceInterval:
    return _binomial_interval(IntervalMethod.CLOPPER_PEARSON, counts, estimand, confidence_level)


def wilson_interval(
    counts: BinomialCounts, estimand: Estimand, confidence_level: float = DEFAULT_CONFIDENCE_LEVEL
) -> ConfidenceInterval:
    return _binomial_interval(IntervalMethod.WILSON, counts, estimand, confidence_level)


# ---------------------------------------------------------------------------
# Student-t
# ---------------------------------------------------------------------------


def student_t_interval(
    summary: IidSummary, estimand: Estimand, confidence_level: float = DEFAULT_CONFIDENCE_LEVEL
) -> ConfidenceInterval:
    """Mean of iid values: mean -/+ t(n-1) * s / sqrt(n). Approximate."""
    level = require_confidence_level(confidence_level)
    _require_type("summary", summary, IidSummary)
    _require_type("estimand", estimand, Estimand)
    reason = None
    raw = None
    standard_error = None
    if summary.count < 2:
        reason = "at least two values are needed"
    elif summary.minimum == summary.maximum:  # not "variance == 0": rounding can hide constant data
        reason = (
            "all values are identical, so the data give no estimate of spread; "
            "a bounded-support method can be used if a bound is known"
        )
    elif estimand.quantity is QuantityKind.PROBABILITY and summary.only_zero_or_one:
        raise EngineValidationError(
            "summary", "yes/no data for a probability must use clopper_pearson_interval or wilson_interval"
        )
    else:
        assert summary.sample_variance is not None
        standard_error = math.sqrt(summary.sample_variance / summary.count)
        half = _t_quantile(summary.count - 1, 1.0 - level) * standard_error
        raw = (summary.mean - half, summary.mean + half)
    warnings = (FEW_NONZERO_WARNING,) if summary.nonzero_count < FEW_NONZERO_LIMIT else ()
    return _build(
        IntervalMethod.STUDENT_T_IID, CoverageBasis.APPROXIMATE, level, estimand, data=summary,
        estimate=summary.mean, n=summary.count, n_kind=CountKind.SAMPLES, nonzero_count=summary.nonzero_count,
        raw=raw, standard_error=standard_error, reason=reason, warnings=warnings,
        assumptions=(
            "Values are independent and identically distributed with finite variance.",
            "The sample is large enough for the skew present; heavy-tailed weights can invalidate the interval.",
        ),
    )


def _mean_and_sd(values: Sequence[float]) -> tuple[float, float | None]:
    low, high = min(values), max(values)
    if low == high:
        return low, (0.0 if len(values) > 1 else None)
    mean = min(max(math.fsum(values) / len(values), low), high)
    return mean, math.sqrt(math.fsum((v - mean) ** 2 for v in values) / (len(values) - 1))


def describe_variability(replicates: ReplicateEstimates) -> VariabilitySummary:
    _require_type("replicates", replicates, ReplicateEstimates)
    mean, sd = _mean_and_sd(replicates.values)
    return VariabilitySummary(len(replicates.values), mean, sd, min(replicates.values), max(replicates.values))


def replicate_interval(
    replicates: ReplicateEstimates, estimand: Estimand, confidence_level: float = DEFAULT_CONFIDENCE_LEVEL
) -> ConfidenceInterval:
    """Student-t across independent runs, for the mean of the replicate estimator."""
    level = require_confidence_level(confidence_level)
    _require_type("replicates", replicates, ReplicateEstimates)
    _require_type("estimand", estimand, Estimand)
    runs = len(replicates.values)
    mean, sd = _mean_and_sd(replicates.values)
    reason = None
    raw = None
    standard_error = None
    if runs < 2:
        reason = "at least two replicate runs are needed"
    elif min(replicates.values) == max(replicates.values):
        reason = "all replicate estimates are identical, so they give no estimate of spread"
    else:
        assert sd is not None
        standard_error = sd / math.sqrt(runs)
        half = _t_quantile(runs - 1, 1.0 - level) * standard_error
        raw = (mean - half, mean + half)
    return _build(
        IntervalMethod.STUDENT_T_REPLICATE, CoverageBasis.APPROXIMATE, level, estimand, data=replicates,
        estimate=mean, n=runs, n_kind=CountKind.REPLICATES,
        nonzero_count=sum(1 for v in replicates.values if v != 0.0),
        raw=raw, standard_error=standard_error, reason=reason,
        assumptions=(
            "Runs are independent and identically configured, with approximately normal estimates.",
            "The interval is for the mean of the replicate estimator. It does not include bias.",
        ),
    )


# ---------------------------------------------------------------------------
# Bounded-support methods
# ---------------------------------------------------------------------------


def _require_bound(observation_bound: Any) -> float:
    bound = require_finite_float("observation_bound", observation_bound)
    if bound <= 0.0:
        raise EngineValidationError("observation_bound", "must be positive")
    return bound


_BOUND_ASSUMPTIONS = (
    "Values are independent, identically distributed and lie in [0, B].",
    "B was fixed before looking at the data.",
)


def hoeffding_interval(
    summary: IidSummary, estimand: Estimand, observation_bound: float,
    confidence_level: float = DEFAULT_CONFIDENCE_LEVEL,
) -> ConfidenceInterval:
    """mean -/+ B * sqrt(ln(2/alpha) / (2n)). Guaranteed coverage under the assumptions."""
    level = require_confidence_level(confidence_level)
    _require_type("summary", summary, IidSummary)
    _require_type("estimand", estimand, Estimand)
    bound = _require_bound(observation_bound)
    if summary.maximum > bound:
        raise EngineValidationError("observation_bound", f"values up to {summary.maximum!r} exceed B = {bound!r}")
    half = bound * math.sqrt(math.log(2.0 / (1.0 - level)) / (2.0 * summary.count))
    return _build(
        IntervalMethod.HOEFFDING, CoverageBasis.FINITE_SAMPLE_GUARANTEE, level, estimand, data=summary,
        estimate=summary.mean, n=summary.count, n_kind=CountKind.SAMPLES, nonzero_count=summary.nonzero_count,
        raw=(summary.mean - half, summary.mean + half), observation_bound=bound, assumptions=_BOUND_ASSUMPTIONS,
    )


def bounded_hit_interval(
    counts: BoundedCounts, estimand: Estimand, observation_bound: float,
    confidence_level: float = DEFAULT_CONFIDENCE_LEVEL,
) -> ConfidenceInterval:
    """[B * CP_lower(#values == B), B * CP_upper(#values > 0)].

    Since B*1{Y=B} <= Y <= B*1{Y>0}, the mean lies between B*P(Y=B) and B*P(Y>0).
    """
    level = require_confidence_level(confidence_level)
    _require_type("counts", counts, BoundedCounts)
    _require_type("estimand", estimand, Estimand)
    bound = _require_bound(observation_bound)
    lower = bound * clopper_pearson_limits(counts.at_bound, counts.trials, level)[0]
    upper = bound * clopper_pearson_limits(counts.nonzero, counts.trials, level)[1]
    # Counts alone fix the sample mean only in the two extreme cases.
    estimate = 0.0 if counts.nonzero == 0 else (bound if counts.at_bound == counts.trials else None)
    return _build(
        IntervalMethod.BOUNDED_HIT, CoverageBasis.FINITE_SAMPLE_GUARANTEE, level, estimand, data=counts,
        estimate=estimate, n=counts.trials, n_kind=CountKind.SAMPLES, nonzero_count=counts.nonzero,
        raw=(lower, upper), observation_bound=bound, assumptions=_BOUND_ASSUMPTIONS,
    )

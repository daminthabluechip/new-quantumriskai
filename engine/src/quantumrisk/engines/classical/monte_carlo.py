"""Plain Monte Carlo for R1 to R5 (formula reference F-S1; [STD]).

``theta_hat = (1/n) * sum f(X_k)`` over independent draws ``X_k``. Unbiased.

**Candidate, synthetic models only. Not an ADB result.** An estimate is never
exact: read it together with its interval. Intervals cover sampling variability
only, not whether the model is right.

Counting: ``samples_drawn`` is recorded. Sampling never evaluates ``p(x)``, so
``probability_model_evaluations`` is 0. **What counts as a query is undecided
(MI-42); neither number is declared to be it.**

Not a manifested run: no git commit, lock hash, hardware or memory is recorded.

This module imports the E3 intervals (SciPy) and is therefore imported by its
full name. It never imports reference or accuracy code.
"""

import math
import time
from collections.abc import Sequence
from dataclasses import dataclass, field
from enum import Enum
from typing import Any

import numpy as np

from quantumrisk import __version__
from quantumrisk.analytics.inputs import BondPair, require_bond_pair, require_same_unit, threshold_counts
from quantumrisk.analytics.intervals import (
    DEFAULT_CONFIDENCE_LEVEL,
    BinomialCounts,
    ConfidenceInterval,
    Estimand,
    IidSummary,
    IntervalMethod,
    ReplicateEstimates,
    clopper_pearson_interval,
    hoeffding_interval,
    require_confidence_level,
    student_t_interval,
    wilson_interval,
)
from quantumrisk.analytics.targets import (
    MISSING_THRESHOLD_REASON,
    QuantityKind,
    TargetId,
    definition_of,
    target_values,
)
from quantumrisk.core import (
    BIT_GENERATOR,
    Duration,
    EngineValidationError,
    Money,
    ModelAccess,
    MoneyUnit,
    SeedManager,
    config_hash,
)
from quantumrisk.core.validation import require_int
from quantumrisk.engines.classical.samplers import (
    CombinedLossSampler,
    ShockLossSampler,
    TableLossSampler,
    UnitLossSampler,
    full_table_cells,
)

NAME = "monte_carlo"
BATCH_SIZE = 100_000
MAX_SAMPLES = 10**9
PROBABILITY_METHODS = (IntervalMethod.CLOPPER_PEARSON, IntervalMethod.WILSON)
AMOUNT_METHODS = (IntervalMethod.STUDENT_T_IID, IntervalMethod.HOEFFDING)


class EstimateStatus(str, Enum):
    ESTIMATED = "estimated"
    NOT_COMPUTED = "not_computed"


@dataclass(frozen=True, slots=True)
class TargetEstimate:
    target: TargetId
    status: EstimateStatus
    estimate: float | None  # amounts are in counts of the money unit
    interval: ConfidenceInterval | None  # may itself be "not available"
    hits: int | None  # probability targets: draws where the event happened
    standard_error: float | None  # s / sqrt(n); None if the draws show no spread
    reason: str | None = None


@dataclass(frozen=True, slots=True)
class EstimateResult:
    estimator: str
    targets: tuple[TargetEstimate, ...]  # always R1..R5 in order
    samples_drawn: int
    probability_model_evaluations: int
    root_seed: int
    stream_key: tuple[str, int]
    batch_size: int
    unit: MoneyUnit
    term: Duration
    source: str
    synthetic: bool
    assumptions: tuple[str, ...]
    model_status: str
    configuration_hash: str  # everything except the seed
    bit_generator: str
    numpy_version: str
    engine_version: str
    access: ModelAccess
    elapsed_seconds: float = field(compare=False)  # wall time; not reproducible

    def target(self, target: TargetId) -> TargetEstimate:
        return self.targets[list(TargetId).index(target)]


@dataclass(frozen=True)
class MonteCarloEstimator:
    """The caller names both interval methods; nothing is chosen or switched automatically."""

    probability_interval: IntervalMethod
    amount_interval: IntervalMethod
    confidence_level: float = DEFAULT_CONFIDENCE_LEVEL

    def __post_init__(self) -> None:
        # IntervalMethod is also a str, so plain text would pass a membership test and then
        # silently match no method. Require the enum itself.
        for name in ("probability_interval", "amount_interval"):
            if not isinstance(getattr(self, name), IntervalMethod):
                raise EngineValidationError(name, "must be an IntervalMethod, not text or another type")
        if self.probability_interval not in PROBABILITY_METHODS:
            raise EngineValidationError("probability_interval", "must be CLOPPER_PEARSON or WILSON")
        if self.amount_interval not in AMOUNT_METHODS:
            raise EngineValidationError("amount_interval", "must be STUDENT_T_IID or HOEFFDING")
        object.__setattr__(self, "confidence_level", require_confidence_level(self.confidence_level))

    @property
    def name(self) -> str:
        return NAME

    def estimate(
        self,
        sampler: Any,
        bonds: BondPair,
        threshold: Money | None,
        *,
        samples: int,
        root_seed: int,
        replicate: int,
        problem_id: str,
    ) -> EstimateResult:
        """One run of exactly ``samples`` draws. Pass ``threshold=None`` if T is unknown."""
        if not isinstance(sampler, (ShockLossSampler, TableLossSampler, CombinedLossSampler, UnitLossSampler)):
            raise EngineValidationError("sampler", f"must be a loss sampler, got {type(sampler).__name__}")
        require_bond_pair(bonds)
        require_same_unit("sampler", sampler.unit, bonds)
        if sorted(sampler.names) != sorted(bonds.names):
            raise EngineValidationError("names", f"{sampler.names} do not match the bonds {bonds.names}")
        counts = threshold_counts(threshold, bonds)
        n = require_int("samples", samples, minimum=1, maximum=MAX_SAMPLES)
        number = require_int("replicate", replicate, minimum=0)
        rng = SeedManager(root_seed).generator(NAME, number)
        estimands = {
            t: Estimand(t, bonds, problem_id, threshold if definition_of(t).uses_threshold else None)
            for t in TargetId
            if not (definition_of(t).uses_threshold and counts is None)
        }

        started = time.perf_counter()
        first_at = sampler.names.index(bonds.first.name)
        # Exact Python integers: no rounding or cancellation in the mean and variance.
        sums = {t: 0 for t in estimands}
        squares = {t: 0 for t in estimands}
        nonzero = {t: 0 for t in estimands}
        smallest: dict = {}
        largest: dict = {}
        drawn = 0
        while drawn < n:
            size = min(BATCH_SIZE, n - drawn)
            losses = sampler.sample(size, rng)
            first, second = losses[first_at], losses[1 - first_at]
            for values, bond in ((first, bonds.first), (second, bonds.second)):
                if values.size != size or values.min() < 0 or values.max() > bond.principal.amount:
                    raise EngineValidationError(
                        "sampler", f"losses of {bond.name!r} must lie in 0 .. {bond.principal.amount}"
                    )
            for target in estimands:
                f = target_values(target, first, second, bonds, counts).astype(np.int64)
                total = int(f.sum()) if int(f.max()) <= (2**62) // size else sum(f.tolist())
                sums[target] += total
                peak = int(f.max())
                squares[target] += (
                    int(np.dot(f, f)) if peak == 0 or peak <= (2**62) // (peak * size) else sum(v * v for v in f.tolist())
                )
                nonzero[target] += int(np.count_nonzero(f))
                smallest[target] = min(smallest.get(target, int(f.min())), int(f.min()))
                largest[target] = max(largest.get(target, peak), peak)
            drawn += size

        results = []
        for target in TargetId:
            if target not in estimands:
                results.append(TargetEstimate(
                    target, EstimateStatus.NOT_COMPUTED, None, None, None, None, MISSING_THRESHOLD_REASON
                ))
                continue
            results.append(self._summarise(
                estimands[target], n, sums[target], squares[target], nonzero[target], smallest[target],
                largest[target],
            ))
        digest = config_hash({
            "estimator": NAME, "model": sampler.model_hash, "bonds": bonds, "threshold": threshold,
            "samples": n, "batch_size": BATCH_SIZE, "problem_id": problem_id,
            "probability_interval": self.probability_interval, "amount_interval": self.amount_interval,
            "confidence_level": self.confidence_level, "engine_version": __version__,
        })
        return EstimateResult(
            estimator=NAME, targets=tuple(results), samples_drawn=drawn, probability_model_evaluations=0,
            root_seed=root_seed, stream_key=(NAME, number), batch_size=BATCH_SIZE, unit=bonds.unit,
            term=sampler.term, source=sampler.source, synthetic=sampler.synthetic,
            assumptions=sampler.assumptions, model_status="candidate", configuration_hash=digest,
            bit_generator=BIT_GENERATOR, numpy_version=np.__version__, engine_version=__version__,
            access=ModelAccess(histories_drawn=drawn, full_table_cells_read=full_table_cells(sampler)),
            elapsed_seconds=time.perf_counter() - started,
        )

    def _summarise(
        self, estimand: Estimand, n: int, total: int, square: int, nonzero: int, low: int, high: int
    ) -> TargetEstimate:
        mean = total / n
        # (n * sum x^2 - (sum x)^2) / (n (n - 1)), computed in exact integers.
        variance = None if n == 1 else (n * square - total * total) / (n * (n - 1))
        error = None if variance is None or low == high else math.sqrt(variance / n)
        if estimand.quantity is QuantityKind.PROBABILITY:
            build = clopper_pearson_interval if self.probability_interval is IntervalMethod.CLOPPER_PEARSON else wilson_interval
            interval = build(BinomialCounts(total, n), estimand, self.confidence_level)
            return TargetEstimate(estimand.target, EstimateStatus.ESTIMATED, mean, interval, total, error)
        summary = IidSummary(
            count=n, mean=mean, sample_variance=variance, nonzero_count=nonzero, minimum=float(low),
            maximum=float(high), only_zero_or_one=low in (0, 1) and high in (0, 1) and square == total,
        )
        if self.amount_interval is IntervalMethod.STUDENT_T_IID:
            interval = student_t_interval(summary, estimand, self.confidence_level)
        elif estimand.largest_value == 0:
            # The target is certainly 0; E3 reports that no interval applies.
            interval = hoeffding_interval(summary, estimand, 1.0, self.confidence_level)
        else:
            # Every loss lies within the principals, so s_f bounds each draw. Fixed before sampling.
            interval = hoeffding_interval(summary, estimand, float(estimand.largest_value), self.confidence_level)
        return TargetEstimate(estimand.target, EstimateStatus.ESTIMATED, mean, interval, None, error)


def replicate_estimates(results: Sequence[EstimateResult], target: TargetId) -> ReplicateEstimates:
    """One target's estimates from several runs, in the form E3's replicate interval takes.

    E3 rejects repeated streams and runs with different configurations.
    """
    runs = tuple(results)
    if not runs or not all(isinstance(r, EstimateResult) for r in runs):
        raise EngineValidationError("results", "must be a non-empty list of EstimateResult")
    estimates = [r.target(target) for r in runs]
    if any(e.status is not EstimateStatus.ESTIMATED for e in estimates):
        raise EngineValidationError("results", f"{target.value} was not computed in every run")
    return ReplicateEstimates(
        tuple(e.estimate for e in estimates),
        tuple((r.root_seed, r.stream_key) for r in runs),
        tuple(r.configuration_hash for r in runs),
    )

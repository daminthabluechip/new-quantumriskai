"""Scrambled Sobol estimation of R1 to R5 (formula reference F-S2, F-S3, F-U4; [STD]).

**Candidate, synthetic models only. Not an ADB result.** No claim is made that
this is more accurate than Monte Carlo.

* One scrambling gives an estimate and **no interval**. Uncertainty comes only
  from several independent scramblings (``combine_scramblings``).
* Event counts are **capped** at the caller's limits, because a Sobol point has a
  fixed number of inputs. For the supplied model, with ``eps`` the probability
  that any count exceeds its limit::

      E[capped estimate] <= true value <= E[capped estimate] + eps * s_f

  ``eps * s_f`` is reported as ``truncation_bias_bound``. The confidence interval
  does **not** include it, and the two are never added together.
* SciPy's scrambling is a linear matrix scramble with a digital shift, not Owen's
  full nested scrambling.

Evaluation counting and run manifests: as in ``monte_carlo`` (MI-42 open; not a
manifested run). This module needs SciPy and is imported by its full name. It
never imports reference or accuracy code.
"""

import time
from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Any

import numpy as np
import numpy.typing as npt
import scipy
from scipy.stats import qmc

from quantumrisk import __version__
from quantumrisk.analytics.expectation import largest_feasible_value
from quantumrisk.analytics.inputs import BondPair, require_bond_pair, require_same_unit, threshold_counts
from quantumrisk.analytics.intervals import (
    DEFAULT_CONFIDENCE_LEVEL,
    ConfidenceInterval,
    Estimand,
    ReplicateEstimates,
    replicate_interval,
    require_confidence_level,
)
from quantumrisk.analytics.targets import TargetId, definition_of, target_values
from quantumrisk.core import (
    Duration,
    EngineValidationError,
    ModelAccess,
    Money,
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
    inverse_cdf,
)
from quantumrisk.models.hazard import poisson_probability, poisson_tail

NAME = "scrambled_sobol"
BITS = 52
MAX_DIMENSION = 2000
MAX_LOG2_POINTS = 24
CHUNK_VALUES = 2**21  # inputs generated at a time (points x dimension)
MAX_COUNT_LIMIT = 2000


def _require_limits(limits: Any) -> tuple[int, int, int]:
    if not isinstance(limits, (tuple, list)) or len(limits) != 3:
        raise EngineValidationError("count_limits", "must be (own first, own second, shared)")
    return tuple(require_int("count limit", v, minimum=0, maximum=MAX_COUNT_LIMIT) for v in limits)  # type: ignore[return-value]


class LossMapping:
    """A fixed-dimension map from points in [0, 1)^d to the two bond losses (F-S2)."""

    def __init__(self, sampler: Any, count_limits: tuple[int, int, int] | None) -> None:
        if not isinstance(sampler, (ShockLossSampler, TableLossSampler, CombinedLossSampler, UnitLossSampler)):
            raise EngineValidationError("sampler", f"must be a loss sampler, got {type(sampler).__name__}")
        self._sampler = sampler
        has_counts = _has_counts(sampler)
        if has_counts and count_limits is None:
            raise EngineValidationError("count_limits", "are required for a model with random event counts")
        if not has_counts and count_limits is not None:
            raise EngineValidationError("count_limits", "this model has no event counts: pass None")
        self.count_limits = None if count_limits is None else _require_limits(count_limits)
        self.dimension = _dimension(sampler, self.count_limits)
        if self.dimension > MAX_DIMENSION:
            raise EngineValidationError("count_limits", f"need {self.dimension} inputs; the limit is {MAX_DIMENSION}")
        self.truncation_probability = _truncation(sampler, self.count_limits)
        self.layout = _layout(sampler, self.count_limits)

    def __call__(self, points: npt.NDArray[np.float64]) -> tuple[npt.NDArray[np.int64], npt.NDArray[np.int64]]:
        u = np.asarray(points, dtype=np.float64)
        if u.ndim != 2 or u.shape[1] != self.dimension:
            raise EngineValidationError("points", f"must have shape (n, {self.dimension})")
        if u.size and not (u.min() >= 0.0 and u.max() < 1.0):
            raise EngineValidationError("points", "must lie in [0, 1)")
        return _map(self._sampler, u, self.count_limits)


def _has_counts(sampler: Any) -> bool:
    if isinstance(sampler, ShockLossSampler):
        return True
    if isinstance(sampler, CombinedLossSampler):
        return _has_counts(sampler.first) or _has_counts(sampler.second)
    return False


def _dimension(sampler: Any, limits: Any) -> int:
    if isinstance(sampler, TableLossSampler):
        return 1
    if isinstance(sampler, UnitLossSampler):
        return 1 + sampler.model.state_space.ndim  # the regime, then one input per unit
    if isinstance(sampler, CombinedLossSampler):
        return _dimension(sampler.first, limits) + _dimension(sampler.second, limits)
    return 3 + sum(limits)


def _slots(limits: tuple[int, int, int]):
    """Order of the payout inputs after the three counts: event k of shared, first, second."""
    first, second, shared = limits
    column = 3
    for k in range(max(limits)):
        for kind, limit in (("shared", shared), ("first", first), ("second", second)):
            if k < limit:
                yield column, kind, k
                column += 1


def _layout(sampler: Any, limits: Any) -> tuple[str, ...]:
    if isinstance(sampler, TableLossSampler):
        return ("table cell (row-major: first bond, second bond)",)
    if isinstance(sampler, UnitLossSampler):
        return ("regime", *(f"level of {name}" for name in sampler.model.state_space.names))
    if isinstance(sampler, CombinedLossSampler):
        return _layout(sampler.first, limits) + _layout(sampler.second, limits)
    return ("count shared", "count first", "count second") + tuple(
        f"payout {kind} event {k + 1}" for _, kind, k in _slots(limits)
    )


def _truncation(sampler: Any, limits: Any) -> float:
    """P(any event count exceeds its limit), built without subtracting from 1."""
    if isinstance(sampler, (TableLossSampler, UnitLossSampler)):
        return 0.0
    if isinstance(sampler, CombinedLossSampler):
        a, b = _truncation(sampler.first, limits), _truncation(sampler.second, limits)
        return min(a + b * (1.0 - a), 1.0)
    first_mean, second_mean = sampler.model.own_means
    total = 0.0
    for mean, limit in ((first_mean, limits[0]), (second_mean, limits[1]), (sampler.model.shared_mean, limits[2])):
        total += poisson_tail(mean, limit) * (1.0 - total)
    return min(total, 1.0)


def _capped_count(mean: float, limit: int, u: npt.NDArray[np.float64]) -> npt.NDArray[np.int64]:
    """Inverse CDF of min(N, limit): all probability above the limit sits ON the limit."""
    below = np.cumsum([poisson_probability(mean, n) for n in range(limit)])
    return np.searchsorted(below, u, side="right").astype(np.int64)


def _map(sampler: Any, u: npt.NDArray[np.float64], limits: Any):
    if isinstance(sampler, TableLossSampler):
        table = sampler.state.joint.probabilities
        rows, columns = np.divmod(inverse_cdf(np.cumsum(table.ravel()), u[:, 0]), table.shape[1])
        return sampler.state.joint.axes[0][rows], sampler.state.joint.axes[1][columns]
    if isinstance(sampler, UnitLossSampler):
        regimes = sampler.model.regimes_from_uniforms(u[:, 0])
        return sampler.losses(sampler.model.levels_from_uniforms(regimes, u[:, 1:]))
    if isinstance(sampler, CombinedLossSampler):
        split = _dimension(sampler.first, limits)
        a1, a2 = _map(sampler.first, u[:, :split], limits)
        b1, b2 = _map(sampler.second, u[:, split:], limits)
        return np.minimum(a1 + b1, sampler.caps[0].amount), np.minimum(a2 + b2, sampler.caps[1].amount)

    first_mean, second_mean = sampler.model.own_means
    counts = {
        "shared": _capped_count(sampler.model.shared_mean, limits[2], u[:, 0]),
        "first": _capped_count(first_mean, limits[0], u[:, 1]),
        "second": _capped_count(second_mean, limits[1], u[:, 2]),
    }
    own = {"first": sampler.first_amount.pmf, "second": sampler.second_amount.pmf}
    cumulative = {kind: np.cumsum(pmf.probabilities) for kind, pmf in own.items()}
    joint = sampler.shared_amounts.joint
    first_at = joint.names.index(sampler.names[0])
    table = joint.probabilities if first_at == 0 else joint.probabilities.T
    first_axis, second_axis = joint.axes[first_at], joint.axes[1 - first_at]
    shared_cumulative = np.cumsum(table.ravel())

    totals = {"first": np.zeros(u.shape[0], dtype=np.int64), "second": np.zeros(u.shape[0], dtype=np.int64)}
    for column, kind, k in _slots(limits):
        happened = counts[kind] > k
        if not happened.any():
            continue
        if kind == "shared":
            rows, cols = np.divmod(inverse_cdf(shared_cumulative, u[happened, column]), table.shape[1])
            totals["first"][happened] += first_axis[rows]
            totals["second"][happened] += second_axis[cols]
        else:
            totals[kind][happened] += own[kind].support[inverse_cdf(cumulative[kind], u[happened, column])]
    return (
        np.minimum(totals["first"], sampler.caps[0].amount),
        np.minimum(totals["second"], sampler.caps[1].amount),
    )


def sobol_points(dimension: int, log2_points: int, rng: np.random.Generator):
    """Yield one scrambled Sobol set of ``2**log2_points`` points in power-of-two chunks."""
    engine = qmc.Sobol(d=dimension, scramble=True, bits=BITS, rng=rng)
    chunk = 1
    while chunk * 2 * dimension <= CHUNK_VALUES and chunk * 2 <= 2**log2_points:
        chunk *= 2
    for _ in range(2**log2_points // chunk):
        yield engine.random(chunk)


@dataclass(frozen=True, slots=True)
class ScramblingEstimate:
    target: TargetId
    estimate: float | None  # None only if T is missing; amounts are in counts of the money unit


@dataclass(frozen=True, slots=True)
class SobolRun:
    """ONE scrambling. It has no interval: combine at least two runs."""

    estimator: str
    targets: tuple[ScramblingEstimate, ...]
    samples_drawn: int
    probability_model_evaluations: int
    dimension: int
    input_layout: tuple[str, ...]
    count_limits: tuple[int, int, int] | None
    truncation_probability: float  # P(any count exceeds its limit)
    bonds: BondPair
    threshold: Money | None
    problem_id: str
    root_seed: int
    stream_key: tuple[str, int]
    unit: MoneyUnit
    term: Duration
    source: str
    synthetic: bool
    assumptions: tuple[str, ...]
    model_status: str
    configuration_hash: str  # everything except the seed
    scipy_version: str
    numpy_version: str
    engine_version: str
    access: ModelAccess
    elapsed_seconds: float = field(compare=False)

    def target(self, target: TargetId) -> ScramblingEstimate:
        return self.targets[list(TargetId).index(target)]


@dataclass(frozen=True, slots=True)
class SobolTarget:
    target: TargetId
    estimate: float | None  # mean over scramblings
    scrambling_estimates: tuple[float, ...]
    interval: ConfidenceInterval | None  # for the CAPPED estimator; excludes the bias below
    truncation_bias_bound: float | None  # true value minus the capped expectation is in [0, this]


@dataclass(frozen=True, slots=True)
class SobolResult:
    targets: tuple[SobolTarget, ...]
    scramblings: int
    points_per_scrambling: int
    samples_drawn: int
    confidence_level: float
    synthetic: bool
    model_status: str
    configuration_hash: str
    runs: tuple[SobolRun, ...]

    def target(self, target: TargetId) -> SobolTarget:
        return self.targets[list(TargetId).index(target)]


@dataclass(frozen=True)
class ScrambledSobolEstimator:
    """``count_limits`` is (own first, own second, shared), or ``None`` for a model without counts."""

    count_limits: tuple[int, int, int] | None

    def __post_init__(self) -> None:
        if self.count_limits is not None:
            object.__setattr__(self, "count_limits", _require_limits(self.count_limits))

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
    ) -> SobolRun:
        """One scrambling of exactly ``samples`` points, a power of two."""
        mapping = LossMapping(sampler, self.count_limits)
        require_bond_pair(bonds)
        require_same_unit("sampler", sampler.unit, bonds)
        if sorted(sampler.names) != sorted(bonds.names):
            raise EngineValidationError("names", f"{sampler.names} do not match the bonds {bonds.names}")
        counts = threshold_counts(threshold, bonds)
        n = require_int("samples", samples, minimum=1, maximum=2**MAX_LOG2_POINTS)
        if n & (n - 1):
            raise EngineValidationError("samples", f"must be a power of two, got {n}")
        number = require_int("replicate", replicate, minimum=0)
        Estimand(TargetId.EXPECTED_LOSS, bonds, problem_id)  # validates problem_id
        rng = SeedManager(root_seed).generator(NAME, number)
        wanted = [t for t in TargetId if not (definition_of(t).uses_threshold and counts is None)]

        started = time.perf_counter()
        first_at = sampler.names.index(bonds.first.name)
        sums = {t: 0 for t in wanted}
        drawn = 0
        for points in sobol_points(mapping.dimension, n.bit_length() - 1, rng):
            losses = mapping(points)
            first, second = losses[first_at], losses[1 - first_at]
            for values, bond in ((first, bonds.first), (second, bonds.second)):
                if values.min() < 0 or values.max() > bond.principal.amount:
                    raise EngineValidationError(
                        "sampler", f"losses of {bond.name!r} must lie in 0 .. {bond.principal.amount}"
                    )
            for target in wanted:
                f = target_values(target, first, second, bonds, counts).astype(np.int64)
                sums[target] += int(f.sum()) if int(f.max()) <= (2**62) // f.size else sum(f.tolist())
            drawn += points.shape[0]

        digest = config_hash({
            "estimator": NAME, "model": sampler.model_hash, "bonds": bonds, "threshold": threshold, "samples": n,
            "count_limits": None if self.count_limits is None else list(self.count_limits),
            "layout": list(mapping.layout), "bits": BITS, "problem_id": problem_id, "engine_version": __version__,
        })
        return SobolRun(
            estimator=NAME,
            targets=tuple(ScramblingEstimate(t, sums[t] / drawn if t in sums else None) for t in TargetId),
            samples_drawn=drawn, probability_model_evaluations=0, dimension=mapping.dimension,
            input_layout=mapping.layout, count_limits=self.count_limits,
            truncation_probability=mapping.truncation_probability, bonds=bonds, threshold=threshold,
            problem_id=problem_id, root_seed=root_seed, stream_key=(NAME, number), unit=bonds.unit,
            term=sampler.term, source=sampler.source, synthetic=sampler.synthetic,
            assumptions=sampler.assumptions, model_status="candidate", configuration_hash=digest,
            scipy_version=scipy.__version__, numpy_version=np.__version__, engine_version=__version__,
            access=ModelAccess(histories_drawn=drawn, full_table_cells_read=full_table_cells(sampler)),
            elapsed_seconds=time.perf_counter() - started,
        )


def combine_scramblings(
    runs: Sequence[SobolRun], confidence_level: float = DEFAULT_CONFIDENCE_LEVEL
) -> SobolResult:
    """Mean over at least two independent scramblings, with E3's replicate interval."""
    level = require_confidence_level(confidence_level)
    items = tuple(runs) if isinstance(runs, (list, tuple)) else ()
    if not all(isinstance(r, SobolRun) for r in items) or len(items) < 2:
        raise EngineValidationError("runs", "at least two SobolRun scramblings are required")
    first = items[0]
    streams = tuple((r.root_seed, r.stream_key) for r in items)
    hashes = tuple(r.configuration_hash for r in items)
    targets = []
    for target in TargetId:
        estimates = [r.target(target).estimate for r in items]
        if estimates[0] is None:
            # E3 still checks the streams and configurations through the other targets.
            targets.append(SobolTarget(target, None, (), None, None))
            continue
        data = ReplicateEstimates(tuple(estimates), streams, hashes)  # rejects repeats and mixed settings
        estimand = Estimand(
            target, first.bonds, first.problem_id,
            first.threshold if definition_of(target).uses_threshold else None,
        )
        interval = replicate_interval(data, estimand, level)
        counts = None if first.threshold is None else first.threshold.amount
        largest = largest_feasible_value(target, first.bonds, counts)
        targets.append(SobolTarget(
            target, interval.estimate, data.values, interval, first.truncation_probability * largest
        ))
    return SobolResult(
        tuple(targets), len(items), first.samples_drawn, sum(r.samples_drawn for r in items), level,
        first.synthetic, first.model_status, first.configuration_hash, items,
    )

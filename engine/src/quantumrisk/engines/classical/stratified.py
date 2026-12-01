"""Stratified sampling for R1 to R5 (formula reference F-S4, F-S5; [STD]).

``estimate = sum_h W_h * mean_h`` with **exact** stratum weights ``W_h``.

**Candidate, synthetic models only. Not an ADB result.** No claim is made that
this beats Monte Carlo; poor strata or a poor allocation can do worse.

One run reports the F-S4 standard error and **no interval**. Use at least two
runs (``replicates.combine_replicates``). Binomial intervals are not valid here.

Neyman allocation is chosen for ONE named target from a pilot. Pilot draws count
against the budget and are thrown away. If the pilot shows no variation in any
stratum, the allocation falls back to proportional and the result records it.

Not a manifested run. This module needs SciPy (through the E3 intervals) and is
imported by its full name. It never imports reference or accuracy code.
"""

import math
import time
from collections.abc import Sequence
from dataclasses import dataclass
from enum import Enum
from typing import Any

import numpy as np
import numpy.typing as npt

from quantumrisk import __version__
from quantumrisk.analytics.inputs import BondPair
from quantumrisk.analytics.targets import TargetId, target_values
from quantumrisk.core import EngineValidationError, ModelAccess, Money, SeedManager, config_hash
from quantumrisk.core.validation import require_int, require_int64_array
from quantumrisk.engines.classical.replicates import (
    BATCH_SIZE,
    RunTarget,
    WeightedRun,
    bond_losses,
    check_run,
)
from quantumrisk.engines.classical.samplers import (
    COUNT_KINDS,
    ShockLossSampler,
    TableLossSampler,
    UnitLossSampler,
    full_table_cells,
    inverse_cdf,
)
from quantumrisk.models.hazard import poisson_probability, poisson_tail

NAME = "stratified"
MAX_TOP = 2000
WEIGHT_SUM_TOLERANCE = 1e-12


class Allocation(str, Enum):
    PROPORTIONAL = "proportional"
    NEYMAN = "neyman"


@dataclass(frozen=True, slots=True)
class CountStrata:
    """One event count of a shock model: strata 0, 1, ..., top - 1, and "top or more" (never capped)."""

    kind: str  # "first", "second" or "shared"
    top: int

    def __post_init__(self) -> None:
        if self.kind not in COUNT_KINDS:
            raise EngineValidationError("kind", f"must be one of {COUNT_KINDS}")
        object.__setattr__(self, "top", require_int("top", self.top, minimum=1, maximum=MAX_TOP))


@dataclass(frozen=True, slots=True)
class RegimeStrata:
    """One stratum per hidden regime of a multi-unit mixture model, with the regime weights."""


@dataclass(frozen=True, eq=False)
class CellStrata:
    """Cells of a complete table grouped by an integer label per grid cell."""

    labels: npt.NDArray[np.int64]  # same shape as the table's grid

    def __post_init__(self) -> None:
        object.__setattr__(self, "labels", require_int64_array("labels", self.labels, ndim=2))


def _open_stratum_cdf(mean: float, top: int) -> npt.NDArray[np.float64] | None:
    """Cumulative distribution of N given N >= top, for counts top, top + 1, ...

    Terms are added until they no longer matter in floating point. Returns None if
    the stratum's probability is too small to represent.
    """
    terms: list[float] = []
    total = 0.0
    k = top
    while True:
        term = poisson_probability(mean, k)
        terms.append(term)
        total += term
        if k > mean and term <= 1e-18 * total:
            break
        if k > mean and total == 0.0:
            return None
        k += 1
    return np.cumsum(terms) / total if total > 0.0 else None


class _Bound:
    """Strata tied to one sampler: exact weights, names, and a draw from each stratum."""

    def __init__(self, strata: Any, sampler: Any) -> None:
        self.sampler = sampler
        if isinstance(strata, CountStrata):
            if not isinstance(sampler, ShockLossSampler):
                raise EngineValidationError("strata", "CountStrata need a ShockLossSampler")
            means = dict(zip(("first", "second"), sampler.model.own_means), shared=sampler.model.shared_mean)
            mean = means[strata.kind]
            self.kind, self.top = strata.kind, strata.top
            self.open_cdf = _open_stratum_cdf(mean, strata.top) if mean > 0.0 else None
            weights = [poisson_probability(mean, h) for h in range(strata.top)]
            weights.append(poisson_tail(mean, strata.top - 1) if self.open_cdf is not None else 0.0)
            self.names = tuple(f"{strata.kind}={h}" for h in range(strata.top)) + (f"{strata.kind}>={strata.top}",)
            self.description = {"kind": "count", "count": strata.kind, "top": strata.top}
        elif isinstance(strata, RegimeStrata):
            if not isinstance(sampler, UnitLossSampler):
                raise EngineValidationError("strata", "RegimeStrata need a UnitLossSampler")
            weights = [float(w) for w in sampler.model.weights]
            self.names = tuple(f"regime={k}" for k in range(len(weights)))
            self.description = {"kind": "regime"}
        elif isinstance(strata, CellStrata):
            if not isinstance(sampler, TableLossSampler):
                raise EngineValidationError("strata", "CellStrata need a TableLossSampler")
            table = sampler.state.joint.probabilities
            if strata.labels.shape != table.shape:
                raise EngineValidationError("labels", f"shape {strata.labels.shape} differs from the grid {table.shape}")
            self.table = table.ravel()
            flat = strata.labels.ravel()
            present = sorted(set(flat[self.table > 0].tolist()))
            self.cells = [np.flatnonzero((flat == label) & (self.table > 0)) for label in present]
            weights = [math.fsum(self.table[c].tolist()) for c in self.cells]
            self.names = tuple(f"label={label}" for label in present)
            self.description = {"kind": "cells", "labels": strata.labels}
        else:
            raise EngineValidationError("strata", "must be CountStrata or CellStrata")
        total = math.fsum(weights)
        if abs(total - 1.0) > WEIGHT_SUM_TOLERANCE:
            raise EngineValidationError("weights", f"stratum weights sum to {total!r}, not 1")
        self.weights = tuple(weights)

    def draw(self, stratum: int, count: int, rng: np.random.Generator):
        if self.description["kind"] == "regime":
            return self.sampler.losses(self.sampler.model.sample_given_regime(stratum, count, rng))
        if hasattr(self, "cells"):
            cells = self.cells[stratum]
            cumulative = np.cumsum(self.table[cells])
            chosen = cells[inverse_cdf(cumulative / cumulative[-1], rng.random(count))]
            rows, columns = np.divmod(chosen, self.sampler.state.joint.probabilities.shape[1])
            return self.sampler.state.joint.axes[0][rows], self.sampler.state.joint.axes[1][columns]
        if stratum < self.top:
            counts = np.full(count, stratum, dtype=np.int64)
        else:
            counts = self.top + inverse_cdf(self.open_cdf, rng.random(count))
        return self.sampler.draw(count, rng, fixed_counts={self.kind: counts}).losses


def allocate(total: int, scores: Sequence[float], minimum: int) -> tuple[int, ...]:
    """Split ``total`` draws: every stratum gets at least ``minimum``, the rest follows ``scores``.

    Strata whose proportional share falls below the minimum receive exactly the minimum;
    the others share what is left in proportion, rounded by largest remainder.
    """
    size = len(scores)
    if size == 0 or any(s < 0 or not math.isfinite(s) for s in scores) or math.fsum(scores) <= 0:
        raise EngineValidationError("scores", "must be non-negative with a positive sum")
    require_int("minimum", minimum, minimum=1)
    if total < size * minimum:
        raise EngineValidationError("samples", f"{total} draws cannot give {size} strata at least {minimum} each")
    result = [0] * size
    free = list(range(size))
    budget = total
    while True:
        weight = math.fsum(scores[i] for i in free)
        low = [i for i in free if weight <= 0 or budget * scores[i] / weight < minimum]
        if not low:
            break
        for i in low:
            result[i] = minimum
            budget -= minimum
        free = [i for i in free if i not in low]
        if not free:
            break
    if free:
        shares = {i: budget * scores[i] / weight for i in free}
        for i in free:
            result[i] = int(shares[i])
        left = budget - sum(result[i] for i in free)
        for i in sorted(free, key=lambda i: (result[i] - shares[i], i))[:left]:
            result[i] += 1
    else:  # every stratum sits at the minimum: give any remainder to the highest scores
        order = sorted(range(size), key=lambda i: (-scores[i], i))
        for position in range(budget):
            result[order[position % size]] += 1
    return tuple(result)


@dataclass(frozen=True, slots=True)
class StratifiedDetails:
    stratum_names: tuple[str, ...]
    weights: tuple[float, ...]
    allocation: tuple[int, ...]  # draws used in the estimate, per stratum with positive weight
    requested_allocation: Allocation
    used_allocation: Allocation
    fell_back: bool
    pilot_samples: int  # drawn, counted in the budget, and thrown away


@dataclass(frozen=True)
class StratifiedEstimator:
    """All settings are required. For PROPORTIONAL pass ``None`` for both Neyman settings."""

    strata: CountStrata | RegimeStrata | CellStrata
    allocation: Allocation
    minimum_per_stratum: int
    neyman_target: TargetId | None
    pilot_per_stratum: int | None

    def __post_init__(self) -> None:
        if not isinstance(self.strata, (CountStrata, RegimeStrata, CellStrata)):
            raise EngineValidationError("strata", "must be CountStrata or CellStrata")
        if not isinstance(self.allocation, Allocation):
            raise EngineValidationError("allocation", "must be an Allocation")
        require_int("minimum_per_stratum", self.minimum_per_stratum, minimum=2)
        if self.allocation is Allocation.NEYMAN:
            if not isinstance(self.neyman_target, TargetId):
                raise EngineValidationError("neyman_target", "Neyman allocation needs one named target")
            require_int("pilot_per_stratum", self.pilot_per_stratum, minimum=2)
        elif self.neyman_target is not None or self.pilot_per_stratum is not None:
            raise EngineValidationError("neyman_target", "proportional allocation takes None for both Neyman settings")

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
    ) -> WeightedRun:
        bound = _Bound(self.strata, sampler)
        settings = check_run(sampler, bonds, threshold, samples, replicate, problem_id)
        if self.neyman_target is not None and self.neyman_target not in settings.wanted:
            raise EngineValidationError("neyman_target", "this target needs a threshold")
        active = [h for h, w in enumerate(bound.weights) if w > 0.0]
        rng = SeedManager(root_seed).generator(NAME, settings.replicate)
        started = time.perf_counter()

        pilot_total = 0
        scores = [bound.weights[h] for h in active]
        used, fell_back = self.allocation, False
        if self.allocation is Allocation.NEYMAN:
            per_stratum = self.pilot_per_stratum
            pilot_total = per_stratum * len(active)
            if settings.samples < pilot_total + self.minimum_per_stratum * len(active):
                raise EngineValidationError("samples", "the budget cannot cover the pilot and the minimum draws")
            spreads = []
            for h in active:
                totals = self._sums(bound, h, per_stratum, rng, sampler, bonds, settings)
                total, square = totals[self.neyman_target]
                spreads.append(math.sqrt(max(per_stratum * square - total * total, 0) / (per_stratum * (per_stratum - 1))))
            neyman = [bound.weights[h] * s for h, s in zip(active, spreads)]
            if math.fsum(neyman) > 0.0:
                scores = neyman
            else:
                used, fell_back = Allocation.PROPORTIONAL, True
        counts = allocate(settings.samples - pilot_total, scores, self.minimum_per_stratum)

        parts = {t: ([], []) for t in settings.wanted}  # weighted means and weighted variances
        for h, n_h in zip(active, counts):
            totals = self._sums(bound, h, n_h, rng, sampler, bonds, settings)
            weight = bound.weights[h]
            for target in settings.wanted:
                total, square = totals[target]
                parts[target][0].append(weight * (total / n_h))
                variance = (n_h * square - total * total) / (n_h * (n_h - 1))  # exact integer numerator
                parts[target][1].append(weight * weight * variance / n_h)

        results = []
        for target in TargetId:
            if target not in parts:
                results.append(RunTarget(target, None, None, None))
                continue
            means, variances = parts[target]
            results.append(RunTarget(target, math.fsum(means), math.sqrt(math.fsum(variances)), None))
        digest = config_hash({
            "estimator": NAME, "model": sampler.model_hash, "strata": bound.description,
            "allocation": self.allocation, "minimum": self.minimum_per_stratum,
            "neyman_target": None if self.neyman_target is None else self.neyman_target,
            "pilot": self.pilot_per_stratum, "bonds": bonds, "threshold": threshold,
            "samples": settings.samples, "problem_id": problem_id, "engine_version": __version__,
        })
        details = StratifiedDetails(
            tuple(bound.names[h] for h in active), tuple(bound.weights[h] for h in active), counts,
            self.allocation, used, fell_back, pilot_total,
        )
        return WeightedRun(
            estimator=NAME, targets=tuple(results), samples_drawn=pilot_total + sum(counts),
            probability_model_evaluations=0, bonds=bonds, threshold=threshold, problem_id=problem_id,
            root_seed=root_seed, stream_key=(NAME, settings.replicate), unit=bonds.unit, term=sampler.term,
            source=sampler.source, synthetic=sampler.synthetic, assumptions=sampler.assumptions,
            model_status="candidate", configuration_hash=digest, details=details,
            access=ModelAccess(
                histories_drawn=sum(counts),
                full_table_cells_read=full_table_cells(sampler),
                stratum_weights_computed=len(bound.weights),
            ),
            training_access=ModelAccess(histories_drawn=pilot_total),
            elapsed_seconds=time.perf_counter() - started,
        )

    @staticmethod
    def _sums(bound, stratum, count, rng, sampler, bonds, settings) -> dict:
        """Exact integer sum and sum of squares of each target over ``count`` draws from one stratum."""
        totals = {t: [0, 0] for t in settings.wanted}
        drawn = 0
        while drawn < count:
            size = min(BATCH_SIZE, count - drawn)
            first, second = bond_losses(bound.draw(stratum, size, rng), sampler, bonds)
            for target in settings.wanted:
                f = target_values(target, first, second, bonds, settings.counts).astype(np.int64)
                peak = int(f.max())
                totals[target][0] += int(f.sum()) if peak <= (2**62) // size else sum(f.tolist())
                totals[target][1] += (
                    int(np.dot(f, f)) if peak == 0 or peak <= (2**62) // (peak * size)
                    else sum(v * v for v in f.tolist())
                )
            drawn += size
        return {t: tuple(v) for t, v in totals.items()}

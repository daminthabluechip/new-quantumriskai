"""Shared run types for the stratified and importance estimators (E10).

One run reports standard errors and, only where a method supports it, an
interval. Two or more independent runs give E3's replicate interval (F-U4).
"""

import math
from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Any

import numpy as np

from quantumrisk import __version__
from quantumrisk.analytics.inputs import BondPair, require_bond_pair, require_same_unit, threshold_counts
from quantumrisk.analytics.intervals import (
    DEFAULT_CONFIDENCE_LEVEL,
    ConfidenceInterval,
    Estimand,
    ReplicateEstimates,
    replicate_interval,
    require_confidence_level,
)
from quantumrisk.analytics.targets import TargetId, definition_of
from quantumrisk.core import Duration, EngineValidationError, ModelAccess, Money, MoneyUnit
from quantumrisk.core.validation import require_int

BATCH_SIZE = 100_000
MAX_SAMPLES = 10**8


@dataclass(frozen=True, slots=True)
class RunTarget:
    target: TargetId
    estimate: float | None  # None only if T is missing; amounts are in counts of the money unit
    standard_error: float | None
    interval: ConfidenceInterval | None  # None where one run supports no interval


@dataclass(frozen=True, slots=True)
class WeightedRun:
    estimator: str
    targets: tuple[RunTarget, ...]
    samples_drawn: int  # includes pilot draws
    probability_model_evaluations: int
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
    details: Any  # method-specific diagnostics
    access: ModelAccess  # inference
    training_access: ModelAccess  # pilot draws
    numpy_version: str = np.__version__
    engine_version: str = __version__
    elapsed_seconds: float = field(default=0.0, compare=False)

    def target(self, target: TargetId) -> RunTarget:
        return self.targets[list(TargetId).index(target)]


@dataclass(frozen=True, slots=True)
class ReplicatedTarget:
    target: TargetId
    estimate: float | None  # mean over runs
    run_estimates: tuple[float, ...]
    interval: ConfidenceInterval | None


@dataclass(frozen=True, slots=True)
class ReplicatedResult:
    targets: tuple[ReplicatedTarget, ...]
    replicates: int
    samples_drawn: int
    confidence_level: float
    synthetic: bool
    model_status: str
    configuration_hash: str
    runs: tuple[WeightedRun, ...]

    def target(self, target: TargetId) -> ReplicatedTarget:
        return self.targets[list(TargetId).index(target)]


@dataclass(frozen=True)
class RunSettings:
    """Validated settings common to one run."""

    samples: int
    replicate: int
    counts: int | None
    wanted: tuple[TargetId, ...]
    estimands: dict[TargetId, Estimand]


def check_run(
    sampler: Any, bonds: BondPair, threshold: Money | None, samples: Any, replicate: Any, problem_id: str
) -> RunSettings:
    require_bond_pair(bonds)
    require_same_unit("sampler", sampler.unit, bonds)
    if sorted(sampler.names) != sorted(bonds.names):
        raise EngineValidationError("names", f"{sampler.names} do not match the bonds {bonds.names}")
    counts = threshold_counts(threshold, bonds)
    n = require_int("samples", samples, minimum=1, maximum=MAX_SAMPLES)
    number = require_int("replicate", replicate, minimum=0)
    wanted = tuple(t for t in TargetId if not (definition_of(t).uses_threshold and counts is None))
    estimands = {
        t: Estimand(t, bonds, problem_id, threshold if definition_of(t).uses_threshold else None) for t in wanted
    }
    return RunSettings(n, number, counts, wanted, estimands)


def bond_losses(losses: tuple, sampler: Any, bonds: BondPair) -> tuple:
    """Losses ordered as the bonds, checked against the principals."""
    first_at = sampler.names.index(bonds.first.name)
    ordered = losses[first_at], losses[1 - first_at]
    for values, bond in zip(ordered, (bonds.first, bonds.second)):
        if values.size and (values.min() < 0 or values.max() > bond.principal.amount):
            raise EngineValidationError("sampler", f"losses of {bond.name!r} must lie in 0 .. {bond.principal.amount}")
    return ordered


def combine_replicates(runs: Sequence[WeightedRun], confidence_level: float = DEFAULT_CONFIDENCE_LEVEL) -> ReplicatedResult:
    """Mean over at least two independent, identically configured runs, with E3's replicate interval."""
    level = require_confidence_level(confidence_level)
    items = tuple(runs) if isinstance(runs, (list, tuple)) else ()
    if not all(isinstance(r, WeightedRun) for r in items) or len(items) < 2:
        raise EngineValidationError("runs", "at least two runs are required")
    first = items[0]
    streams = tuple((r.root_seed, r.stream_key) for r in items)
    hashes = tuple(r.configuration_hash for r in items)
    targets = []
    for target in TargetId:
        estimates = [r.target(target).estimate for r in items]
        if estimates[0] is None:
            targets.append(ReplicatedTarget(target, None, (), None))
            continue
        data = ReplicateEstimates(tuple(estimates), streams, hashes)  # rejects repeats and mixed settings
        estimand = Estimand(
            target, first.bonds, first.problem_id,
            first.threshold if definition_of(target).uses_threshold else None,
        )
        interval = replicate_interval(data, estimand, level)
        targets.append(ReplicatedTarget(target, math.fsum(data.values) / len(items), data.values, interval))
    return ReplicatedResult(
        tuple(targets), len(items), sum(r.samples_drawn for r in items), level, first.synthetic,
        first.model_status, first.configuration_hash, items,
    )

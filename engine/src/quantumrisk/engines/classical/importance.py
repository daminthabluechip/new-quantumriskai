"""Importance sampling for R1 to R5 (formula reference F-S6, F-S7, F-S9, F-S10; [STD]).

``estimate = (1/n) * sum f(X_k) w_k`` with ``X_k`` from the defensive mixture
``q_a = a p + (1 - a) q`` and ``w = p / q_a``. Only this **unbiased** form is
built; self-normalised weighting is not.

**Candidate, synthetic models only. Not an ADB result.** No claim is made that
this beats Monte Carlo; a poor proposal can be far worse.

The proposal is a second sampler of the same kind as the model. For a shock
model the weight uses the likelihood of the whole history, in logarithms.

* With ``a > 0``, ``w <= 1/a``, so ``f w`` lies in ``[0, s_f / a]`` and one run
  has a **guaranteed** bounded-support interval, also with no hits.
* With ``a = 0`` weights have no stated bound, and one run has no interval.
* The effective sample size is a summary only. **A good value does not show that
  a rare target is accurate.**

Not a manifested run. This module needs SciPy (through the E3 intervals) and is
imported by its full name. It never imports reference or accuracy code.
"""

import math
import time
from dataclasses import dataclass
from typing import Any

import numpy as np
import numpy.typing as npt

from quantumrisk import __version__
from quantumrisk.analytics.expectation import largest_feasible_value
from quantumrisk.analytics.inputs import BondPair
from quantumrisk.analytics.intervals import (
    DEFAULT_CONFIDENCE_LEVEL,
    BoundedCounts,
    bounded_hit_interval,
    require_confidence_level,
)
from quantumrisk.analytics.targets import TargetId, target_values
from quantumrisk.core import EngineValidationError, ModelAccess, Money, SeedManager, config_hash
from quantumrisk.core.validation import require_int, require_probability
from quantumrisk.engines.classical.replicates import (
    BATCH_SIZE,
    RunTarget,
    WeightedRun,
    bond_losses,
    check_run,
)
from quantumrisk.engines.classical.samplers import (
    ShockLossSampler,
    TableLossSampler,
    UnitLossSampler,
    full_table_cells,
    inverse_cdf,
)

NAME = "importance"
ESTIMATOR_TYPE = "unbiased"  # F-S6; the self-normalised form (F-S8) is not built


def effective_sample_size(weights: Any) -> float:
    """F-S10: ``(sum w)^2 / sum w^2``. A summary only."""
    w = np.asarray(weights, dtype=np.float64)
    if w.ndim != 1 or w.size == 0 or not np.all(np.isfinite(w)) or w.min() < 0:
        raise EngineValidationError("weights", "must be a non-empty array of finite non-negative numbers")
    square = math.fsum((w * w).tolist())
    if square == 0.0:
        raise EngineValidationError("weights", "all weights are zero")
    return math.fsum(w.tolist()) ** 2 / square


def _require_compatible(base: Any, proposal: Any) -> None:
    if type(base) is not type(proposal) or not isinstance(base, (ShockLossSampler, TableLossSampler, UnitLossSampler)):
        raise EngineValidationError("proposal", "must be the same kind of sampler as the model (shock or table)")
    if base.names != proposal.names or base.unit != proposal.unit or base.term != proposal.term:
        raise EngineValidationError("proposal", "names, unit and term must match the model")
    if isinstance(base, UnitLossSampler):
        same_payouts = base.unit_bond == proposal.unit_bond and base.caps == proposal.caps and all(
            np.array_equal(a, b) for a, b in zip(base.payouts, proposal.payouts)
        )
        if base.model.state_space.shape != proposal.model.state_space.shape or not same_payouts:
            raise EngineValidationError("proposal", "units, payouts and caps must match the model")
        pairs = [(base.model.weights, proposal.model.weights),
                 *zip(base.model.conditionals, proposal.model.conditionals)]
        # Zero exactly where the model is zero, regime by regime: then q > 0 wherever p > 0.
        if any(p.shape != q.shape or not np.array_equal(p > 0, q > 0) for p, q in pairs):
            raise EngineValidationError(
                "proposal", "needs the same regimes, with zero probability exactly where the model has zero"
            )
        return
    if isinstance(base, TableLossSampler):
        if base.state.joint.shape != proposal.state.joint.shape:
            raise EngineValidationError("proposal", "must use the same grid as the model")
        return
    if base.caps != proposal.caps:
        raise EngineValidationError("proposal", "caps must match the model")
    means = [(*s.model.own_means, s.model.shared_mean) for s in (base, proposal)]
    if any((p > 0) != (q > 0) for p, q in zip(*means)):
        raise EngineValidationError("proposal", "an event rate must be zero exactly when it is zero in the model")
    for attribute in ("first_amount", "second_amount"):
        p, q = getattr(base, attribute).pmf, getattr(proposal, attribute).pmf
        if not np.array_equal(p.support, q.support) or not np.array_equal(p.probabilities > 0, q.probabilities > 0):
            raise EngineValidationError(
                "proposal", f"{attribute} must have the same payout values, zero exactly where the model is zero"
            )
    (p, pa, pb), (q, qa, qb) = base.shared_table(), proposal.shared_table()
    if not (np.array_equal(pa, qa) and np.array_equal(pb, qb) and np.array_equal(p > 0, q > 0)):
        raise EngineValidationError(
            "proposal", "the shared payout table must have the same values, zero exactly where the model is zero"
        )


def _log_ratio(draw: Any, base: ShockLossSampler, proposal: ShockLossSampler, size: int) -> npt.NDArray[np.float64]:
    """log q(history) - log p(history) for each drawn history."""
    result = np.zeros(size)
    base_means = dict(zip(("first", "second"), base.model.own_means), shared=base.model.shared_mean)
    proposal_means = dict(zip(("first", "second"), proposal.model.own_means), shared=proposal.model.shared_mean)
    for kind, p_mean in base_means.items():
        if p_mean > 0.0:
            q_mean = proposal_means[kind]
            # Poisson: n log(mq / mp) - (mq - mp); the factorials cancel.
            result += draw.counts[kind] * math.log(q_mean / p_mean) - (q_mean - p_mean)
    tables = {
        "first": (base.first_amount.pmf.probabilities, proposal.first_amount.pmf.probabilities),
        "second": (base.second_amount.pmf.probabilities, proposal.second_amount.pmf.probabilities),
        "shared": (base.shared_table()[0].ravel(), proposal.shared_table()[0].ravel()),
    }
    for kind, (p, q) in tables.items():
        owners, chosen = draw.events[kind]
        positive = p > 0
        ratios = np.zeros(p.size)  # zero-probability entries are never drawn
        ratios[positive] = np.log(q[positive]) - np.log(p[positive])
        np.add.at(result, owners, ratios[chosen])
    return result


def _unit_draw(source: Any, count: int, rng: np.random.Generator, base: Any, proposal: Any):
    """(losses, log q/p) for states drawn from ``source``, using each whole-state probability."""
    states = source.model.sample(count, rng)
    ratio = np.log(proposal.model.probability(states)) - np.log(base.model.probability(states))
    return source.losses(states), ratio


def mixture_weights(log_ratio: npt.NDArray[np.float64], defensive_weight: float) -> npt.NDArray[np.float64]:
    """``p / (a p + (1 - a) q) = 1 / (a + (1 - a) q/p)``, from ``log(q/p)``."""
    if defensive_weight == 1.0:
        return np.ones_like(log_ratio)
    with np.errstate(over="ignore", under="ignore"):
        ratio = np.exp(log_ratio)
        if defensive_weight == 0.0:
            return np.exp(-log_ratio)
        return 1.0 / (defensive_weight + (1.0 - defensive_weight) * ratio)


@dataclass(frozen=True, slots=True)
class ImportanceDetails:
    estimator_type: str
    defensive_weight: float
    weight_bound: float | None  # 1 / a, or None if a = 0
    effective_sample_size: float  # summary only
    largest_weight: float
    mean_weight: float  # near 1 on average when the support condition holds
    proposal_hash: str
    declared_proposal_tuning_samples: int  # as declared by the caller; not checked


@dataclass(frozen=True)
class ImportanceEstimator:
    """``proposal`` is a sampler of the same kind as the model. All three settings are required."""

    proposal: ShockLossSampler | TableLossSampler | UnitLossSampler
    defensive_weight: float  # a, in [0, 1]
    proposal_tuning_samples: int  # draws the caller spent choosing the proposal
    confidence_level: float = DEFAULT_CONFIDENCE_LEVEL

    def __post_init__(self) -> None:
        if not isinstance(self.proposal, (ShockLossSampler, TableLossSampler, UnitLossSampler)):
            raise EngineValidationError("proposal", "must be a ShockLossSampler or a TableLossSampler")
        object.__setattr__(self, "defensive_weight", require_probability("defensive_weight", self.defensive_weight))
        require_int("proposal_tuning_samples", self.proposal_tuning_samples, minimum=0)
        object.__setattr__(self, "confidence_level", require_confidence_level(self.confidence_level))

    @property
    def name(self) -> str:
        return NAME

    def _check_support(self, base: TableLossSampler, bonds: BondPair, settings: Any) -> None:
        """With a = 0, the proposal must not be zero wherever f * p is non-zero, for every wanted target."""
        p = base.state.joint.probabilities
        q = self.proposal.state.joint.probabilities
        missed = (p > 0) & (q == 0)
        if not missed.any():
            return
        first_at = base.names.index(bonds.first.name)
        axes = base.state.joint.axes
        grid = [axes[0][:, np.newaxis] * np.ones((1, axes[1].size), dtype=np.int64),
                np.ones((axes[0].size, 1), dtype=np.int64) * axes[1][np.newaxis, :]]
        for target in settings.wanted:
            f = target_values(target, grid[first_at], grid[1 - first_at], bonds, settings.counts)
            if np.any(missed & (np.broadcast_to(f, p.shape) != 0)):
                raise EngineValidationError(
                    "proposal",
                    f"the proposal is zero where {target.value} needs probability (f * p is not zero there)",
                )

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
        """``sampler`` is the model p. Exactly ``samples`` draws are made from the mixture."""
        _require_compatible(sampler, self.proposal)
        settings = check_run(sampler, bonds, threshold, samples, replicate, problem_id)
        alpha = self.defensive_weight
        table_model = isinstance(sampler, TableLossSampler)
        if table_model:
            if alpha == 0.0:
                self._check_support(sampler, bonds, settings)
            p = sampler.state.joint.probabilities.ravel()
            q = self.proposal.state.joint.probabilities.ravel()
            mixture = alpha * p + (1.0 - alpha) * q
            cumulative = np.cumsum(mixture)
            cell_weights = np.divide(p, mixture, out=np.zeros_like(p), where=mixture > 0)
        rng = SeedManager(root_seed).generator(NAME, settings.replicate)
        started = time.perf_counter()

        largest = {}
        for target in settings.wanted:
            largest[target] = largest_feasible_value(target, bonds, settings.counts)
        sums = {t: [] for t in settings.wanted}
        means = {t: 0.0 for t in settings.wanted}
        squares = {t: 0.0 for t in settings.wanted}  # sum of squared deviations
        nonzero = {t: 0 for t in settings.wanted}
        at_bound = {t: 0 for t in settings.wanted}
        weight_sums, weight_squares, biggest = [], [], 0.0
        drawn = 0
        scored = 0  # histories whose probability was computed under both p and q
        while drawn < settings.samples:
            size = min(BATCH_SIZE, settings.samples - drawn)
            if table_model:
                cells = inverse_cdf(cumulative, rng.random(size))
                rows, columns = np.divmod(cells, sampler.state.joint.probabilities.shape[1])
                losses = sampler.state.joint.axes[0][rows], sampler.state.joint.axes[1][columns]
                weights = cell_weights[cells]
                scored += cells.size  # one look-up of p and of q per drawn history
            else:
                from_model = int(np.count_nonzero(rng.random(size) < alpha))
                parts = []
                for source, count in ((sampler, from_model), (self.proposal, size - from_model)):
                    if count:
                        if isinstance(source, UnitLossSampler):
                            parts.append(_unit_draw(source, count, rng, sampler, self.proposal))
                        else:
                            draw = source.draw(count, rng)
                            parts.append((draw.losses, _log_ratio(draw, sampler, self.proposal, count)))
                        scored += count
                losses = tuple(np.concatenate([part[0][i] for part in parts]) for i in range(2))
                weights = mixture_weights(np.concatenate([part[1] for part in parts]), alpha)
            first, second = bond_losses(losses, sampler, bonds)
            weight_sums.append(float(weights.sum()))
            weight_squares.append(float(np.dot(weights, weights)))
            biggest = max(biggest, float(weights.max()))
            for target in settings.wanted:
                f = target_values(target, first, second, bonds, settings.counts).astype(np.float64)
                fw = f * weights
                batch_mean = float(fw.mean())
                delta = batch_mean - means[target]
                squares[target] += float(((fw - batch_mean) ** 2).sum()) + delta * delta * drawn * size / (drawn + size)
                means[target] += delta * size / (drawn + size)
                sums[target].append(math.fsum(fw.tolist()))
                nonzero[target] += int(np.count_nonzero(fw))
                if alpha > 0.0 and largest[target] > 0:
                    at_bound[target] += int(np.count_nonzero(fw >= largest[target] / alpha))
            drawn += size

        results = []
        for target in TargetId:
            if target not in sums:
                results.append(RunTarget(target, None, None, None))
                continue
            estimate = math.fsum(sums[target]) / drawn
            error = None if drawn < 2 else math.sqrt(squares[target] / (drawn - 1) / drawn)  # F-S7
            interval = None
            if alpha > 0.0:
                # w <= 1/a, so every term f*w lies in [0, s_f / a].
                bound = max(largest[target], 1) / alpha
                interval = bounded_hit_interval(
                    BoundedCounts(nonzero[target], at_bound[target], drawn), settings.estimands[target], bound,
                    self.confidence_level,
                )
            results.append(RunTarget(target, estimate, error, interval))

        total_weight, total_square = math.fsum(weight_sums), math.fsum(weight_squares)
        details = ImportanceDetails(
            ESTIMATOR_TYPE, alpha, None if alpha == 0.0 else 1.0 / alpha,
            0.0 if total_square == 0.0 else total_weight**2 / total_square, biggest, total_weight / drawn,
            self.proposal.model_hash, self.proposal_tuning_samples,
        )
        digest = config_hash({
            "estimator": NAME, "type": ESTIMATOR_TYPE, "model": sampler.model_hash,
            "proposal": self.proposal.model_hash, "defensive_weight": alpha,
            "tuning_samples": self.proposal_tuning_samples, "bonds": bonds, "threshold": threshold,
            "samples": settings.samples, "problem_id": problem_id, "confidence_level": self.confidence_level,
            "engine_version": __version__,
        })
        return WeightedRun(
            estimator=NAME, targets=tuple(results), samples_drawn=drawn, probability_model_evaluations=0,
            bonds=bonds, threshold=threshold, problem_id=problem_id, root_seed=root_seed,
            stream_key=(NAME, settings.replicate), unit=bonds.unit, term=sampler.term,
            source=" | ".join(dict.fromkeys([sampler.source, self.proposal.source])),
            synthetic=sampler.synthetic or self.proposal.synthetic, assumptions=sampler.assumptions,
            model_status="candidate", configuration_hash=digest, details=details,
            access=ModelAccess(
                histories_drawn=drawn,
                model_probabilities_computed=scored,
                proposal_probabilities_computed=scored,
                full_table_cells_read=full_table_cells(sampler) + full_table_cells(self.proposal),
            ),
            training_access=ModelAccess(),
            elapsed_seconds=time.perf_counter() - started,
        )

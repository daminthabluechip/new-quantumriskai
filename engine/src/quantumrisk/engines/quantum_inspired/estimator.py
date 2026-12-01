"""Mode 2: the tensor train as a proposal, with unbiased reweighting.

Draws come from the defensive mixture ``a p + (1 - a) q`` with ``a > 0``, and
each term is ``f(x) p(x) / (a p(x) + (1 - a) q(x))``. The estimate is **unbiased
whatever q is**, because a > 0. A poor q still gives high variance, and the
reported standard error can then be far too small.

``p(x)`` is read only through the query counter (INFERENCE phase). Drawing from
p uses the model's generator and computes no probability. Training queries are
recorded once, on the proposal. **No quantum advantage is claimed.** Results are
not recorded runs. Never imports reference, accuracy or diagnostic code.
"""

import math
import time
from dataclasses import dataclass

import numpy as np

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
from quantumrisk.core import (
    CountingProbabilityModel,
    EngineValidationError,
    ModelAccess,
    Money,
    Phase,
    SeedManager,
    config_hash,
)
from quantumrisk.core.validation import require_finite_float
from quantumrisk.engines.classical.replicates import BATCH_SIZE, RunTarget, WeightedRun, bond_losses, check_run
from quantumrisk.engines.quantum_inspired.construction import TensorTrainProposal
from quantumrisk.engines.quantum_inspired.contraction import require_matching
from quantumrisk.engines.quantum_inspired.problem import StateLossProblem

NAME = "tensor_train"


@dataclass(frozen=True, slots=True)
class TensorTrainDetails:
    estimator_type: str
    defensive_weight: float
    weight_bound: float
    effective_sample_size: float  # a summary only; it does not show a rare target is accurate
    largest_weight: float
    mean_weight: float
    training_queries: int  # one-off, shared by every run that uses this proposal
    ranks: tuple[int, ...]
    parameter_count: int
    tilted: bool
    proposal_hash: str


@dataclass(frozen=True, eq=False)
class TensorTrainEstimator:
    """The proposal and ``defensive_weight`` in (0, 1] are required."""

    proposal: TensorTrainProposal
    defensive_weight: float
    confidence_level: float = DEFAULT_CONFIDENCE_LEVEL

    def __post_init__(self) -> None:
        if not isinstance(self.proposal, TensorTrainProposal):
            raise EngineValidationError("proposal", "must be a TensorTrainProposal")
        alpha = require_finite_float("defensive_weight", self.defensive_weight, maximum=1.0)
        if alpha <= 0.0:
            raise EngineValidationError(
                "defensive_weight", "must be above 0: q can be 0 where p is not, which would bias the estimate"
            )
        object.__setattr__(self, "defensive_weight", alpha)
        object.__setattr__(self, "confidence_level", require_confidence_level(self.confidence_level))

    @property
    def name(self) -> str:
        return NAME

    def estimate(
        self,
        sampler: StateLossProblem,
        bonds: BondPair,
        threshold: Money | None,
        *,
        samples: int,
        root_seed: int,
        replicate: int,
        problem_id: str,
    ) -> WeightedRun:
        """``sampler`` is the problem (model and payouts). Exactly ``samples`` draws from the mixture."""
        require_matching(self.proposal, sampler)
        settings = check_run(sampler, bonds, threshold, samples, replicate, problem_id)
        alpha = self.defensive_weight
        mps = self.proposal.mps
        counter = CountingProbabilityModel(sampler.model)
        rng = SeedManager(root_seed).generator(NAME, settings.replicate)
        started = time.perf_counter()

        largest = {t: largest_feasible_value(t, bonds, settings.counts) for t in settings.wanted}
        terms: dict = {t: [] for t in settings.wanted}
        nonzero = {t: 0 for t in settings.wanted}
        at_bound = {t: 0 for t in settings.wanted}
        all_weights = []
        proposal_computed = 0
        drawn = 0
        while drawn < settings.samples:
            size = min(BATCH_SIZE, settings.samples - drawn)
            from_model = int(np.count_nonzero(rng.random(size) < alpha))
            parts = []
            if from_model:
                parts.append(sampler.model.sample(from_model, rng))
            if size - from_model:
                parts.append(mps.sample(size - from_model, rng))
            states = np.vstack(parts)
            with counter.phase(Phase.INFERENCE):
                p = counter.probability(states)
            q = mps.probability(states)
            proposal_computed += q.size
            mixture = alpha * p + (1.0 - alpha) * q
            weights = np.divide(p, mixture, out=np.zeros_like(p), where=mixture > 0)
            first, second = bond_losses(sampler.losses(states), sampler, bonds)
            all_weights.append(weights)
            for target in settings.wanted:
                f = target_values(target, first, second, bonds, settings.counts).astype(np.float64)
                product = f * weights
                terms[target].append(product)
                nonzero[target] += int(np.count_nonzero(product))
                if largest[target] > 0:
                    at_bound[target] += int(np.count_nonzero(product >= largest[target] / alpha))
            drawn += size

        results = []
        for target in TargetId:
            if target not in terms:
                results.append(RunTarget(target, None, None, None))
                continue
            values = np.concatenate(terms[target])
            estimate = math.fsum(values.tolist()) / drawn
            error = None if drawn < 2 else float(values.std(ddof=1)) / math.sqrt(drawn)
            # w <= 1/a, so every term lies in [0, s_f / a]: a guaranteed interval, also with no hits.
            interval = bounded_hit_interval(
                BoundedCounts(nonzero[target], at_bound[target], drawn), settings.estimands[target],
                max(largest[target], 1) / alpha, self.confidence_level,
            )
            results.append(RunTarget(target, estimate, error, interval))

        weights = np.concatenate(all_weights)
        square = float(np.dot(weights, weights))
        queries = counter.snapshot().inference.evaluations
        details = TensorTrainDetails(
            "unbiased", alpha, 1.0 / alpha, 0.0 if square == 0.0 else float(weights.sum()) ** 2 / square,
            float(weights.max()), float(weights.mean()), self.proposal.training_queries, mps.ranks,
            mps.parameter_count, self.proposal.tilted, self.proposal.proposal_hash,
        )
        digest = config_hash({
            "estimator": NAME, "problem": sampler.model_hash, "proposal": self.proposal.proposal_hash,
            "defensive_weight": alpha, "bonds": bonds, "threshold": threshold, "samples": settings.samples,
            "problem_id": problem_id, "confidence_level": self.confidence_level, "engine_version": __version__,
        })
        return WeightedRun(
            estimator=NAME, targets=tuple(results), samples_drawn=drawn, probability_model_evaluations=queries,
            bonds=bonds, threshold=threshold, problem_id=problem_id, root_seed=root_seed,
            stream_key=(NAME, settings.replicate), unit=bonds.unit, term=sampler.term, source=sampler.source,
            synthetic=sampler.synthetic, assumptions=sampler.assumptions, model_status="candidate",
            configuration_hash=digest, details=details,
            access=ModelAccess(histories_drawn=drawn, model_probabilities_computed=queries,
                               proposal_probabilities_computed=proposal_computed),
            training_access=ModelAccess(),  # the one-off training queries are on the proposal
            elapsed_seconds=time.perf_counter() - started,
        )

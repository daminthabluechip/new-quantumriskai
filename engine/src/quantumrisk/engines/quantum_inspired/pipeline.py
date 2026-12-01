"""One complete use of the tensor-train method: build, then estimate, within one allowance.

``samples`` is the **total** allowance of the replicate: construction queries are
taken from it first (the query counter limits them to ``samples - 1``) and the
rest are draws. Every replicate builds its own tensor train from its own seed,
so construction randomness, including missed regions, is part of the spread
between replicates. Never imports reference, accuracy or diagnostic code.
"""

import dataclasses
import time
from dataclasses import dataclass

from quantumrisk import __version__
from quantumrisk.analytics.inputs import BondPair
from quantumrisk.analytics.intervals import DEFAULT_CONFIDENCE_LEVEL, require_confidence_level
from quantumrisk.core import EngineValidationError, ModelAccess, Money, SeedManager, config_hash
from quantumrisk.core.validation import require_finite_float, require_int
from quantumrisk.engines.classical.replicates import WeightedRun
from quantumrisk.engines.classical.samplers import UnitLossSampler
from quantumrisk.engines.quantum_inspired.construction import TrainingSettings, build_proposal
from quantumrisk.engines.quantum_inspired.estimator import NAME, TensorTrainEstimator
from quantumrisk.engines.quantum_inspired.problem import StateLossProblem

SEED_STREAM = "tensor_train_construction_seed"


@dataclass(frozen=True)
class TensorTrainPipeline:
    """All settings are required. Without a tilt, ``tail_boost=0.0`` and ``tail_level=None``."""

    max_rank: int
    relative_tolerance: float
    sweeps: int
    tail_boost: float
    tail_level: int | None
    defensive_weight: float
    confidence_level: float = DEFAULT_CONFIDENCE_LEVEL

    def __post_init__(self) -> None:
        self._settings(1)  # validates the construction settings
        alpha = require_finite_float("defensive_weight", self.defensive_weight, maximum=1.0)
        if alpha <= 0.0:
            raise EngineValidationError("defensive_weight", "must be above 0")
        object.__setattr__(self, "confidence_level", require_confidence_level(self.confidence_level))

    @property
    def name(self) -> str:
        return NAME

    def _settings(self, max_queries: int) -> TrainingSettings:
        return TrainingSettings(self.max_rank, self.relative_tolerance, self.sweeps, max_queries, self.tail_boost,
                                self.tail_level)

    def estimate(
        self,
        sampler: UnitLossSampler,
        bonds: BondPair,
        threshold: Money | None,
        *,
        samples: int,
        root_seed: int,
        replicate: int,
        problem_id: str,
    ) -> WeightedRun:
        """Raises ``BudgetExceededError`` if construction needs ``samples`` queries or more."""
        if not isinstance(sampler, UnitLossSampler):
            raise EngineValidationError("sampler", "the tensor train needs a multi-unit model")
        allowance = require_int("samples", samples, minimum=2)
        number = require_int("replicate", replicate, minimum=0)
        started = time.perf_counter()
        problem = StateLossProblem(
            sampler.model, sampler.names, sampler.unit, sampler.term, sampler.unit_bond, sampler.payouts,
            sampler.caps,
        )
        seed = int(SeedManager(root_seed).generator(SEED_STREAM, number).integers(0, 2**63))
        proposal = build_proposal(problem, self._settings(allowance - 1), seed)
        run = TensorTrainEstimator(proposal, self.defensive_weight, self.confidence_level).estimate(
            problem, bonds, threshold, samples=allowance - proposal.training_queries, root_seed=root_seed,
            replicate=number, problem_id=problem_id,
        )
        # The same for every replicate: each tensor train is part of the randomness, not of the settings.
        digest = config_hash({
            "estimator": NAME, "model": sampler.model_hash, "construction": self._settings(allowance - 1),
            "defensive_weight": self.defensive_weight, "bonds": bonds, "threshold": threshold,
            "allowance": allowance, "problem_id": problem_id, "confidence_level": self.confidence_level,
            "engine_version": __version__,
        })
        return dataclasses.replace(
            run, configuration_hash=digest,
            training_access=ModelAccess(model_probabilities_computed=proposal.training_queries),
            elapsed_seconds=time.perf_counter() - started,
        )

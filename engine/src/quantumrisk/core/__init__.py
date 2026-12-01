"""E1 engine core: shared types, money, randomness, counting, configuration.

Contains no hazard, dependence, payout, portfolio, estimator or risk-metric
logic, and no ADB benchmark values.
"""

from quantumrisk.core.config import DEFAULT_TOLERANCES, NumericalTolerances, canonical_json, config_hash
from quantumrisk.core.counters import (
    CounterSnapshot,
    CountingProbabilityModel,
    EvaluationLimit,
    ModelAccess,
    Phase,
    PhaseCounts,
)
from quantumrisk.core.errors import (
    BudgetExceededError,
    CounterPhaseError,
    EngineValidationError,
    QuantumRiskError,
    SeedReuseError,
    UnitMismatchError,
)
from quantumrisk.core.interfaces import Estimator, ProbabilityModel
from quantumrisk.core.money import Money, MoneyUnit, exact_sum, money_counts
from quantumrisk.core.pmf import DiscretePMF, JointPMF
from quantumrisk.core.quantities import Duration, Probability, Rate
from quantumrisk.core.rng import BIT_GENERATOR, SeedManager
from quantumrisk.core.state_space import Dimension, StateSpace

__all__ = [
    "BIT_GENERATOR",
    "DEFAULT_TOLERANCES",
    "BudgetExceededError",
    "CounterPhaseError",
    "CounterSnapshot",
    "CountingProbabilityModel",
    "Dimension",
    "DiscretePMF",
    "Duration",
    "EngineValidationError",
    "Estimator",
    "EvaluationLimit",
    "JointPMF",
    "ModelAccess",
    "Money",
    "MoneyUnit",
    "NumericalTolerances",
    "Phase",
    "PhaseCounts",
    "Probability",
    "ProbabilityModel",
    "QuantumRiskError",
    "Rate",
    "SeedManager",
    "SeedReuseError",
    "StateSpace",
    "UnitMismatchError",
    "canonical_json",
    "config_hash",
    "exact_sum",
    "money_counts",
]

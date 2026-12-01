"""Counting of probability-model evaluations.

The specification requires reporting "total probability-model evaluations"
and keeping "training costs distinct from inference/query costs" (§5.4).

What exactly counts as one *query* is not yet decided (MI-42). This counter
therefore records two raw quantities per phase, from which any agreed
definition can be computed later:

* ``calls``: number of times ``probability()`` was invoked;
* ``evaluations``: total number of states passed to it.

Rules:
* Every evaluation must happen inside an explicit phase (training or
  inference). Evaluating outside a phase raises CounterPhaseError, so cost
  can never be left unattributed.
* Counts are recorded before the wrapped model is called, so a failing call
  is still counted. The counter never under-counts.
* Counts cannot be reset.
* Optional limits are checked before evaluation; a call that would exceed a
  limit raises BudgetExceededError and is not counted or executed.
"""

from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from enum import Enum

import numpy as np
import numpy.typing as npt

from quantumrisk.core.errors import BudgetExceededError, CounterPhaseError, EngineValidationError
from quantumrisk.core.interfaces import ProbabilityModel
from quantumrisk.core.state_space import StateSpace
from quantumrisk.core.validation import require_int, require_probability_array


class Phase(str, Enum):
    TRAINING = "training"
    INFERENCE = "inference"


@dataclass(frozen=True, slots=True)
class ModelAccess:
    """Raw counts of how an estimator used a probability model.

    Reported by the sampling estimators. This is **instrumentation inside them, not a
    barrier**: unlike ``CountingProbabilityModel``, it cannot stop new code from reading
    a model without counting. Reading an event model's small per-event rate and payout
    tables is not counted. Which of these counts make a "query" is undecided (MI-42).
    """

    histories_drawn: int = 0
    model_probabilities_computed: int = 0  # whole histories whose probability under p was computed
    proposal_probabilities_computed: int = 0  # the same under a proposal q
    full_table_cells_read: int = 0  # cells of complete joint tables read as a whole
    stratum_weights_computed: int = 0

    def __add__(self, other: "ModelAccess") -> "ModelAccess":
        if not isinstance(other, ModelAccess):
            return NotImplemented
        return ModelAccess(
            self.histories_drawn + other.histories_drawn,
            self.model_probabilities_computed + other.model_probabilities_computed,
            self.proposal_probabilities_computed + other.proposal_probabilities_computed,
            self.full_table_cells_read + other.full_table_cells_read,
            self.stratum_weights_computed + other.stratum_weights_computed,
        )


@dataclass(frozen=True, slots=True)
class PhaseCounts:
    calls: int = 0
    evaluations: int = 0


@dataclass(frozen=True, slots=True)
class EvaluationLimit:
    """Optional caps for one phase. ``None`` means unlimited."""

    max_calls: int | None = None
    max_evaluations: int | None = None

    def __post_init__(self) -> None:
        if self.max_calls is not None:
            object.__setattr__(self, "max_calls", require_int("max_calls", self.max_calls, minimum=0))
        if self.max_evaluations is not None:
            object.__setattr__(
                self, "max_evaluations", require_int("max_evaluations", self.max_evaluations, minimum=0)
            )


@dataclass(frozen=True, slots=True)
class CounterSnapshot:
    training: PhaseCounts
    inference: PhaseCounts

    @property
    def total(self) -> PhaseCounts:
        return PhaseCounts(
            calls=self.training.calls + self.inference.calls,
            evaluations=self.training.evaluations + self.inference.evaluations,
        )


class CountingProbabilityModel:
    """Wraps a ProbabilityModel and counts every evaluation by phase.

    It satisfies the ProbabilityModel interface itself, so estimators receive
    the counting wrapper and never the raw model.
    """

    def __init__(self, model: ProbabilityModel, limits: dict[Phase, EvaluationLimit] | None = None) -> None:
        if not isinstance(model, ProbabilityModel):
            raise EngineValidationError("model", "must implement ProbabilityModel")
        if isinstance(model, CountingProbabilityModel):
            raise EngineValidationError("model", "is already wrapped in a counter; double counting is not allowed")
        self.__model = model
        self.__counts: dict[Phase, PhaseCounts] = {phase: PhaseCounts() for phase in Phase}
        self.__limits: dict[Phase, EvaluationLimit] = {phase: EvaluationLimit() for phase in Phase}
        for phase, limit in (limits or {}).items():
            if not isinstance(phase, Phase) or not isinstance(limit, EvaluationLimit):
                raise EngineValidationError("limits", "must map Phase to EvaluationLimit")
            self.__limits[phase] = limit
        self.__active: Phase | None = None

    @property
    def state_space(self) -> StateSpace:
        return self.__model.state_space

    @property
    def active_phase(self) -> Phase | None:
        return self.__active

    @contextmanager
    def phase(self, phase: Phase) -> Iterator["CountingProbabilityModel"]:
        """Attribute all evaluations inside the ``with`` block to ``phase``. Phases cannot be nested."""
        if not isinstance(phase, Phase):
            raise EngineValidationError("phase", "must be a Phase")
        if self.__active is not None:
            raise CounterPhaseError(f"phase {self.__active.value!r} is already active; phases cannot be nested")
        self.__active = phase
        try:
            yield self
        finally:
            self.__active = None

    def probability(self, states: npt.NDArray[np.int64]) -> npt.NDArray[np.float64]:
        phase = self.__active
        if phase is None:
            raise CounterPhaseError("probability() called outside a counting phase; use `with counter.phase(...)`")
        validated = self.state_space.validate_states(states)
        n = int(validated.shape[0])

        current = self.__counts[phase]
        updated = PhaseCounts(calls=current.calls + 1, evaluations=current.evaluations + n)
        limit = self.__limits[phase]
        if limit.max_calls is not None and updated.calls > limit.max_calls:
            raise BudgetExceededError(f"{phase.value}: call limit {limit.max_calls} would be exceeded")
        if limit.max_evaluations is not None and updated.evaluations > limit.max_evaluations:
            raise BudgetExceededError(
                f"{phase.value}: evaluation limit {limit.max_evaluations} would be exceeded "
                f"({current.evaluations} used, {n} requested)"
            )
        self.__counts[phase] = updated  # counted before the call: never under-count

        result = require_probability_array("model output", self.__model.probability(validated), ndim=1)
        if result.shape[0] != n:
            raise EngineValidationError("model output", f"expected {n} probabilities, got {result.shape[0]}")
        return result

    def snapshot(self) -> CounterSnapshot:
        return CounterSnapshot(training=self.__counts[Phase.TRAINING], inference=self.__counts[Phase.INFERENCE])

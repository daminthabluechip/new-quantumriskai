"""Interfaces shared by engine components.

The probability-model interface was added in E1, because the evaluation counter
needs it. The estimator interface was added with the first sampling estimator (E8).
Core imports no other engine package, so argument types are left general here.
"""

from typing import Any, Protocol, runtime_checkable

import numpy as np
import numpy.typing as npt

from quantumrisk.core.state_space import StateSpace


@runtime_checkable
class ProbabilityModel(Protocol):
    """A probability model over a discrete state space.

    ``probability(states)`` takes an (n, ndim) integer array of states and
    returns n probabilities. Implementations must not have side effects other
    than computation.
    """

    @property
    def state_space(self) -> StateSpace: ...

    def probability(self, states: npt.NDArray[np.int64]) -> npt.NDArray[np.float64]: ...


@runtime_checkable
class Estimator(Protocol):
    """The interface every estimator of the five targets implements.

    ``samples`` is the budget and is met exactly. All randomness comes from the
    stream identified by ``root_seed`` and ``replicate``. Estimators never import
    or receive reference values.
    """

    @property
    def name(self) -> str: ...

    def estimate(
        self,
        sampler: Any,
        bonds: Any,
        threshold: Any,
        *,
        samples: int,
        root_seed: int,
        replicate: int,
        problem_id: str,
    ) -> Any: ...

"""Interfaces shared by engine components.

Only the probability-model interface exists in E1, because the evaluation
counter needs it. Estimator and result interfaces will be added with the
components that use them (E2 onwards), so they are designed against real needs.
"""

from typing import Protocol, runtime_checkable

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

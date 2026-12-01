"""SYNTHETIC probability models over several discrete variables ("units").

Both implement E1's ``ProbabilityModel`` protocol (``state_space`` and
``probability``) and can also draw states. Drawing does not evaluate ``p(x)``.

Neither is the ADB model, which is undefined.
"""

import math
from typing import Any

import numpy as np
import numpy.typing as npt

from quantumrisk.core import EngineValidationError, StateSpace, config_hash
from quantumrisk.core.validation import readonly_copy, require_identifier, require_int, require_probability_array

SUM_TOLERANCE = 1e-12


def _distribution(name: str, values: Any, ndim: int = 1) -> npt.NDArray[np.float64]:
    array = require_probability_array(name, values, ndim=ndim)
    totals = np.atleast_1d(array.sum(axis=-1)) if ndim > 1 else np.array([math.fsum(array.tolist())])
    if np.any(np.abs(totals - 1.0) > SUM_TOLERANCE):
        raise EngineValidationError(name, "probabilities must add to 1")
    return array


def _choose(cumulative: npt.NDArray[np.float64], uniforms: npt.NDArray[np.float64]) -> npt.NDArray[np.int64]:
    """First index whose cumulative probability exceeds u; never a trailing zero-probability entry."""
    last = int(np.searchsorted(cumulative, cumulative[-1], side="left"))
    return np.minimum(np.searchsorted(cumulative, uniforms, side="right"), last).astype(np.int64)


class _Base:
    state_space: StateSpace
    source: str
    synthetic: bool
    model_hash: str

    def _labels(self, source: str, synthetic: bool) -> None:
        self.source = require_identifier("source", source)
        if not isinstance(synthetic, bool):
            raise EngineValidationError("synthetic", "must be True or False")
        self.synthetic = synthetic


class LatentMixtureModel(_Base):
    """``p(x) = sum_k w_k * prod_u c_u[k, x_u]``: units independent within each hidden regime k.

    With few regimes ``p`` has low tensor-train rank by construction. A Born machine
    fits ``sqrt(p)``, which need not have that same rank, but the model is still
    highly structured and **favours** a tensor train. Success on it says nothing
    about harder models.
    """

    def __init__(self, state_space: StateSpace, weights: Any, conditionals: Any, source: str, synthetic: bool) -> None:
        if not isinstance(state_space, StateSpace):
            raise EngineValidationError("state_space", "must be a StateSpace")
        self.state_space = state_space
        self.weights = _distribution("weights", weights)
        tables = tuple(conditionals)
        if len(tables) != state_space.ndim:
            raise EngineValidationError("conditionals", f"need one table per unit ({state_space.ndim})")
        checked = []
        for dimension, table in zip(state_space.dimensions, tables):
            array = _distribution(f"conditional of {dimension.name}", table, ndim=2)
            if array.shape != (self.weights.size, dimension.size):
                raise EngineValidationError(
                    f"conditional of {dimension.name}", f"shape must be ({self.weights.size}, {dimension.size})"
                )
            checked.append(array)
        self.conditionals = tuple(checked)
        self._labels(source, synthetic)
        self.model_hash = config_hash({
            "kind": "latent_mixture", "shape": list(state_space.shape), "names": list(state_space.names),
            "weights": self.weights, "conditionals": list(self.conditionals), "source": self.source,
            "synthetic": self.synthetic,
        })

    def probability(self, states: npt.NDArray[np.int64]) -> npt.NDArray[np.float64]:
        x = self.state_space.validate_states(states)
        terms = np.broadcast_to(self.weights, (x.shape[0], self.weights.size)).copy()
        for unit, table in enumerate(self.conditionals):
            terms *= table[:, x[:, unit]].T
        return np.minimum(terms.sum(axis=1), 1.0)

    def levels_from_uniforms(self, regimes: npt.NDArray[np.int64], uniforms: npt.NDArray[np.float64]):
        """Unit levels for given regimes, by inverting each conditional distribution at ``uniforms[:, unit]``."""
        states = np.zeros(uniforms.shape, dtype=np.int64)
        for unit, table in enumerate(self.conditionals):
            for regime in range(self.weights.size):
                chosen = regimes == regime
                states[chosen, unit] = _choose(np.cumsum(table[regime]), uniforms[chosen, unit])
        return states

    def regimes_from_uniforms(self, uniforms: npt.NDArray[np.float64]) -> npt.NDArray[np.int64]:
        return _choose(np.cumsum(self.weights), uniforms)

    def sample_given_regime(self, regime: int, count: int, rng: np.random.Generator) -> npt.NDArray[np.int64]:
        n = require_int("count", count, minimum=1)
        number = require_int("regime", regime, minimum=0, maximum=self.weights.size - 1)
        return self.levels_from_uniforms(np.full(n, number), rng.random((n, self.state_space.ndim)))

    def sample(self, count: int, rng: np.random.Generator) -> npt.NDArray[np.int64]:
        n = require_int("count", count, minimum=1)
        regimes = _choose(np.cumsum(self.weights), rng.random(n))
        states = np.zeros((n, self.state_space.ndim), dtype=np.int64)
        for unit, table in enumerate(self.conditionals):
            uniforms = rng.random(n)
            for regime in range(self.weights.size):
                chosen = regimes == regime
                states[chosen, unit] = _choose(np.cumsum(table[regime]), uniforms[chosen])
        return states


class TableStateModel(_Base):
    """An explicit probability table over the whole state space (small spaces only)."""

    def __init__(self, state_space: StateSpace, table: Any, source: str, synthetic: bool) -> None:
        if not isinstance(state_space, StateSpace):
            raise EngineValidationError("state_space", "must be a StateSpace")
        array = require_probability_array("table", table)
        if array.shape != state_space.shape:
            raise EngineValidationError("table", f"shape must be {state_space.shape}")
        if abs(math.fsum(array.ravel().tolist()) - 1.0) > SUM_TOLERANCE:
            raise EngineValidationError("table", "probabilities must add to 1")
        self.state_space = state_space
        self.table = readonly_copy(array)
        self._labels(source, synthetic)
        self.model_hash = config_hash({
            "kind": "table_state_model", "names": list(state_space.names), "table": self.table,
            "source": self.source, "synthetic": self.synthetic,
        })

    def probability(self, states: npt.NDArray[np.int64]) -> npt.NDArray[np.float64]:
        x = self.state_space.validate_states(states)
        return self.table[tuple(x.T)]

    def sample(self, count: int, rng: np.random.Generator) -> npt.NDArray[np.int64]:
        n = require_int("count", count, minimum=1)
        cells = _choose(np.cumsum(self.table.ravel()), rng.random(n))
        return np.stack(np.unravel_index(cells, self.state_space.shape), axis=1).astype(np.int64)

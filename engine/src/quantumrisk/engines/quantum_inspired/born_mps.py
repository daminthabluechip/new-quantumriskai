"""Born-machine tensor train in plain NumPy: ``q(x) = psi(x)^2 / Z``.

``psi(x) = G_1[x_1] G_2[x_2] ... G_d[x_d]`` with core ``G_k`` of shape
``(r_{k-1}, n_k, r_k)`` and ``r_0 = r_d = 1``. ``q`` is never negative.

This is a **classical** data structure; nothing here uses quantum hardware.
It has not been validated against quimb (which is not installed).
"""

from typing import Any

import numpy as np
import numpy.typing as npt

from quantumrisk.core import EngineValidationError
from quantumrisk.core.validation import readonly_copy, require_int

MAX_DENSE_STATES = 2_000_000


class BornMPS:
    def __init__(self, cores: Any) -> None:
        checked = []
        previous = 1
        for position, core in enumerate(cores):
            array = np.asarray(core, dtype=np.float64)
            if array.ndim != 3 or array.shape[0] != previous or min(array.shape) < 1 or not np.all(np.isfinite(array)):
                raise EngineValidationError("cores", f"core {position} has an invalid shape or non-finite entries")
            previous = array.shape[2]
            checked.append(readonly_copy(array))
        if not checked or previous != 1:
            raise EngineValidationError("cores", "the first and last ranks must be 1")
        self.cores = tuple(checked)
        # Right environments: R_k = sum_x G_k[x] R_{k+1} G_k[x]^T
        environments = [np.ones((1, 1))]
        for core in reversed(self.cores):
            environments.append(np.einsum("axb,bc,dxc->ad", core, environments[-1], core, optimize=True))
        self._right = tuple(reversed(environments))
        self.norm_squared = float(self._right[0][0, 0])
        if not self.norm_squared > 0.0 or not np.isfinite(self.norm_squared):
            raise EngineValidationError("cores", "the tensor train has no probability mass")

    @property
    def shape(self) -> tuple[int, ...]:
        return tuple(core.shape[1] for core in self.cores)

    @property
    def ranks(self) -> tuple[int, ...]:
        return (1, *(core.shape[2] for core in self.cores))

    @property
    def parameter_count(self) -> int:
        """sum_k r_{k-1} n_k r_k"""
        return int(sum(core.size for core in self.cores))

    def amplitude(self, states: npt.NDArray[np.int64]) -> npt.NDArray[np.float64]:
        x = np.asarray(states)
        vectors = np.ones((x.shape[0], 1))
        for position, core in enumerate(self.cores):
            vectors = np.einsum("na,anb->nb", vectors, core[:, x[:, position], :], optimize=True)
        return vectors[:, 0]

    def probability(self, states: npt.NDArray[np.int64]) -> npt.NDArray[np.float64]:
        return self.amplitude(states) ** 2 / self.norm_squared

    def sample(self, count: int, rng: np.random.Generator) -> npt.NDArray[np.int64]:
        """Exact independent draws from q, one variable at a time from its conditional distribution."""
        n = require_int("count", count, minimum=1)
        states = np.zeros((n, len(self.cores)), dtype=np.int64)
        vectors = np.ones((n, 1))
        rows = np.arange(n)
        for position, core in enumerate(self.cores):
            # candidates[n, x, b] = partial product if this variable takes level x
            candidates = np.einsum("na,axb->nxb", vectors, core, optimize=True)
            weights = np.einsum("nxb,bc,nxc->nx", candidates, self._right[position + 1], candidates, optimize=True)
            weights = np.maximum(weights, 0.0)  # non-negative in exact arithmetic
            cumulative = np.cumsum(weights, axis=1)
            thresholds = rng.random(n) * cumulative[:, -1]
            chosen = np.minimum((cumulative <= thresholds[:, None]).sum(axis=1), core.shape[1] - 1)
            states[:, position] = chosen
            vectors = candidates[rows, chosen]
            # Rescaling a row does not change its conditional probabilities; it prevents underflow.
            vectors = vectors / np.maximum(np.abs(vectors).max(axis=1, keepdims=True), np.finfo(float).tiny)
        return states

    def to_dense(self) -> npt.NDArray[np.float64]:
        """psi on every state. DIAGNOSTIC and tests only: it lists the whole state space."""
        if int(np.prod(self.shape, dtype=object)) > MAX_DENSE_STATES:
            raise EngineValidationError("to_dense", f"more than {MAX_DENSE_STATES} states")
        result = self.cores[0][0]
        for core in self.cores[1:]:
            result = np.tensordot(result, core, axes=([-1], [0]))
        return result[..., 0]

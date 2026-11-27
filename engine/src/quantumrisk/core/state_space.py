"""Discrete state spaces: named dimensions, each with a finite number of states."""

import math
from dataclasses import dataclass
from typing import Any

import numpy as np
import numpy.typing as npt

from quantumrisk.core.errors import EngineValidationError
from quantumrisk.core.validation import INT64_MAX, require_identifier, require_int, require_int64_array


@dataclass(frozen=True, slots=True)
class Dimension:
    """One discrete variable with states 0, 1, ..., size - 1."""

    name: str
    size: int

    def __post_init__(self) -> None:
        require_identifier("dimension name", self.name)
        object.__setattr__(self, "size", require_int(f"size of {self.name!r}", self.size, minimum=1))


@dataclass(frozen=True, slots=True)
class StateSpace:
    """Ordered product of dimensions. A state is a vector of per-dimension indices."""

    dimensions: tuple[Dimension, ...]

    def __post_init__(self) -> None:
        dims = tuple(self.dimensions)
        if not dims:
            raise EngineValidationError("dimensions", "at least one dimension is required")
        if not all(isinstance(d, Dimension) for d in dims):
            raise EngineValidationError("dimensions", "must all be Dimension objects")
        names = [d.name for d in dims]
        if len(set(names)) != len(names):
            raise EngineValidationError("dimensions", f"names must be unique, got {names}")
        object.__setattr__(self, "dimensions", dims)

    @property
    def ndim(self) -> int:
        return len(self.dimensions)

    @property
    def shape(self) -> tuple[int, ...]:
        return tuple(d.size for d in self.dimensions)

    @property
    def size(self) -> int:
        """Total number of states (exact Python int; may exceed int64)."""
        return math.prod(self.shape)

    @property
    def names(self) -> tuple[str, ...]:
        return tuple(d.name for d in self.dimensions)

    def validate_states(self, states: Any) -> npt.NDArray[np.int64]:
        """Return a read-only (n, ndim) int64 copy of ``states``, or raise if any index is out of range."""
        array = require_int64_array("states", states, ndim=2)
        if array.shape[1] != self.ndim:
            raise EngineValidationError("states", f"must have {self.ndim} columns, got {array.shape[1]}")
        if array.shape[0]:
            upper = np.asarray(self.shape, dtype=np.int64)
            if (array < 0).any() or (array >= upper).any():
                raise EngineValidationError("states", "contain an index outside its dimension's range")
        return array

    def flat_index(self, states: Any) -> npt.NDArray[np.int64]:
        """Row-major flat index of each state. Requires the space to fit in int64."""
        if self.size > INT64_MAX:
            raise EngineValidationError("state space", "too large for flat int64 indices")
        validated = self.validate_states(states)
        if validated.shape[0] == 0:
            return np.empty(0, dtype=np.int64)
        return np.ravel_multi_index(tuple(validated.T), self.shape).astype(np.int64)

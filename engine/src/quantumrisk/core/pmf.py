"""Discrete probability mass functions with explicit truncation (omitted) mass.

``omitted_mass`` records probability that is known to exist but is not
represented, for example after truncating an infinite count distribution.
It is carried explicitly so that every exact result can report a truncation
bound (docs/research/mathematical-requirements.md §5.3).

These are generic containers. No hazard, dependence or payout distribution is
defined here.
"""

import math
from dataclasses import dataclass, field
from typing import Any

import numpy as np
import numpy.typing as npt

from quantumrisk.core.config import DEFAULT_TOLERANCES, NumericalTolerances
from quantumrisk.core.errors import EngineValidationError
from quantumrisk.core.validation import (
    require_identifier,
    require_int64_array,
    require_probability,
    require_probability_array,
)


def _check_total(probabilities: npt.NDArray[np.float64], omitted: float, tol: NumericalTolerances) -> float:
    # math.fsum is exactly rounded, so the check does not depend on summation order.
    total = math.fsum(probabilities.ravel().tolist()) + omitted
    if abs(total - 1.0) > tol.normalisation:
        raise EngineValidationError(
            "probabilities",
            f"probabilities plus omitted mass sum to {total!r}, not 1 within {tol.normalisation}",
        )
    return total


def _strictly_increasing_support(name: str, values: Any) -> npt.NDArray[np.int64]:
    support = require_int64_array(name, values, ndim=1)
    if support.size == 0:
        raise EngineValidationError(name, "must not be empty")
    if support.size > 1 and not bool(np.all(np.diff(support) > 0)):
        raise EngineValidationError(name, "must be strictly increasing (no duplicates)")
    return support


@dataclass(frozen=True, eq=False)
class DiscretePMF:
    """Probabilities on a strictly increasing set of integer support values."""

    support: npt.NDArray[np.int64]
    probabilities: npt.NDArray[np.float64]
    omitted_mass: float = 0.0
    tolerances: NumericalTolerances = field(default=DEFAULT_TOLERANCES)

    def __post_init__(self) -> None:
        support = _strictly_increasing_support("support", self.support)
        probabilities = require_probability_array("probabilities", self.probabilities, ndim=1)
        if probabilities.shape != support.shape:
            raise EngineValidationError(
                "probabilities", f"length {probabilities.size} does not match support length {support.size}"
            )
        omitted = require_probability("omitted_mass", self.omitted_mass)
        if not isinstance(self.tolerances, NumericalTolerances):
            raise EngineValidationError("tolerances", "must be NumericalTolerances")
        _check_total(probabilities, omitted, self.tolerances)
        object.__setattr__(self, "support", support)
        object.__setattr__(self, "probabilities", probabilities)
        object.__setattr__(self, "omitted_mass", omitted)

    def __len__(self) -> int:
        return int(self.support.size)

    @property
    def represented_mass(self) -> float:
        return math.fsum(self.probabilities.tolist())

    def probability_of(self, value: int) -> float:
        """Probability of one support value (0.0 if the value is not in the support)."""
        index = int(np.searchsorted(self.support, value))
        if index < self.support.size and int(self.support[index]) == value:
            return float(self.probabilities[index])
        return 0.0


@dataclass(frozen=True, eq=False)
class JointPMF:
    """Probabilities on the product of several integer supports (one axis per variable)."""

    axes: tuple[npt.NDArray[np.int64], ...]
    probabilities: npt.NDArray[np.float64]
    names: tuple[str, ...]
    omitted_mass: float = 0.0
    tolerances: NumericalTolerances = field(default=DEFAULT_TOLERANCES)

    def __post_init__(self) -> None:
        axes = tuple(_strictly_increasing_support(f"axis {i}", a) for i, a in enumerate(self.axes))
        if not axes:
            raise EngineValidationError("axes", "at least one axis is required")
        names = tuple(require_identifier("axis name", n) for n in self.names)
        if len(names) != len(axes):
            raise EngineValidationError("names", f"expected {len(axes)} names, got {len(names)}")
        if len(set(names)) != len(names):
            raise EngineValidationError("names", "must be unique")
        probabilities = require_probability_array("probabilities", self.probabilities, ndim=len(axes))
        expected_shape = tuple(a.size for a in axes)
        if probabilities.shape != expected_shape:
            raise EngineValidationError(
                "probabilities", f"shape {probabilities.shape} does not match axes {expected_shape}"
            )
        omitted = require_probability("omitted_mass", self.omitted_mass)
        if not isinstance(self.tolerances, NumericalTolerances):
            raise EngineValidationError("tolerances", "must be NumericalTolerances")
        _check_total(probabilities, omitted, self.tolerances)
        object.__setattr__(self, "axes", axes)
        object.__setattr__(self, "names", names)
        object.__setattr__(self, "probabilities", probabilities)
        object.__setattr__(self, "omitted_mass", omitted)

    @property
    def ndim(self) -> int:
        return len(self.axes)

    @property
    def shape(self) -> tuple[int, ...]:
        return tuple(int(a.size) for a in self.axes)

    def marginal(self, name: str) -> DiscretePMF:
        """Marginal distribution of one variable. Omitted mass is carried over unchanged."""
        if name not in self.names:
            raise EngineValidationError("name", f"unknown axis {name!r}; axes are {self.names}")
        axis = self.names.index(name)
        others = tuple(i for i in range(self.ndim) if i != axis)
        summed = self.probabilities.sum(axis=others) if others else self.probabilities
        # Summation may exceed 1 by rounding only; clip that rounding, never real errors.
        return DiscretePMF(
            self.axes[axis], np.minimum(summed, 1.0), self.omitted_mass, self.tolerances
        )

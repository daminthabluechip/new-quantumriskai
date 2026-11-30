"""Validated inputs for the risk targets.

Engine validation rules (see docs/research/e2-risk-metrics-implementation-plan.md §7):

* Every bond loss must lie in ``0 .. principal``. This applies to every value on
  a distribution's grid, **including values whose probability is zero**.
* Distributions, outcomes, principals and the threshold must use an identical
  ``MoneyUnit``. Nothing is converted automatically.
* Bonds are matched to distribution axes by name, never by position.
* Every distribution carries its source, a synthetic flag and its contract term.

No principal, threshold or term value is built in. Nothing is defaulted,
imputed or repaired.
"""

from dataclasses import dataclass
from typing import Any

import numpy as np
import numpy.typing as npt

from quantumrisk.core import Duration, EngineValidationError, JointPMF, Money, MoneyUnit, UnitMismatchError
from quantumrisk.core.validation import require_identifier, require_int64_array

# Largest P1 + P2, in money counts. Up to this value every integer loss converts to
# float64 without rounding, and l1 + l2 cannot overflow int64.
MAX_TOTAL_PRINCIPAL_COUNTS = 2**53


@dataclass(frozen=True, slots=True)
class Bond:
    """One bond: a name and a strictly positive principal."""

    name: str
    principal: Money

    def __post_init__(self) -> None:
        require_identifier("bond name", self.name)
        if not isinstance(self.principal, Money):
            raise EngineValidationError("principal", f"must be Money, got {type(self.principal).__name__}")
        if self.principal.amount <= 0:
            raise EngineValidationError("principal", "must be strictly positive")


@dataclass(frozen=True, slots=True)
class BondPair:
    """Exactly two bonds. ``first`` supplies L1 and P1; ``second`` supplies L2 and P2."""

    first: Bond
    second: Bond

    def __post_init__(self) -> None:
        if not isinstance(self.first, Bond) or not isinstance(self.second, Bond):
            raise EngineValidationError("bonds", "both entries must be Bond objects")
        if self.first.name == self.second.name:
            raise EngineValidationError("bonds", f"bond names must differ, got {self.first.name!r} twice")
        if self.first.principal.unit != self.second.principal.unit:
            raise UnitMismatchError(
                f"principal units differ: {self.first.principal.unit} and {self.second.principal.unit}"
            )
        total = self.first.principal.amount + self.second.principal.amount
        if total > MAX_TOTAL_PRINCIPAL_COUNTS:
            raise EngineValidationError("principals", f"P1 + P2 = {total} counts exceeds 2**53")

    @property
    def unit(self) -> MoneyUnit:
        return self.first.principal.unit

    @property
    def names(self) -> tuple[str, str]:
        return (self.first.name, self.second.name)

    @property
    def max_loss_counts(self) -> int:
        """P1 + P2 in money counts: the largest feasible portfolio loss."""
        return self.first.principal.amount + self.second.principal.amount


@dataclass(frozen=True, eq=False)
class LossDistribution:
    """A joint distribution of the two bond losses, with its provenance.

    ``joint`` axes hold loss values as integer counts of ``unit``; its axis names
    must equal the two bond names. All fields are required.
    """

    joint: JointPMF
    unit: MoneyUnit
    term: Duration
    source: str
    synthetic: bool

    def __post_init__(self) -> None:
        if not isinstance(self.joint, JointPMF):
            raise EngineValidationError(
                "joint", f"must be a JointPMF of the two losses, got {type(self.joint).__name__}"
            )
        if self.joint.ndim != 2:
            raise EngineValidationError("joint", f"must have exactly two axes, got {self.joint.ndim}")
        if not isinstance(self.unit, MoneyUnit):
            raise EngineValidationError("unit", "must be a MoneyUnit")
        if not isinstance(self.term, Duration):
            raise EngineValidationError("term", "must be a Duration")
        require_identifier("source", self.source)
        if not isinstance(self.synthetic, bool):
            raise EngineValidationError("synthetic", "must be True or False")


@dataclass(frozen=True, eq=False)
class LossOutcomes:
    """A list of individual outcomes (for per-outcome values). Not a probability distribution."""

    names: tuple[str, str]
    losses_first: npt.NDArray[np.int64]
    losses_second: npt.NDArray[np.int64]
    unit: MoneyUnit

    def __post_init__(self) -> None:
        if isinstance(self.names, str) or len(tuple(self.names)) != 2:
            raise EngineValidationError("names", "must hold exactly two bond names")
        names = tuple(require_identifier("outcome name", n) for n in self.names)
        if names[0] == names[1]:
            raise EngineValidationError("names", "must differ")
        first = require_int64_array("losses_first", self.losses_first, ndim=1)
        second = require_int64_array("losses_second", self.losses_second, ndim=1)
        if first.size == 0:
            raise EngineValidationError("losses_first", "must not be empty")
        if first.shape != second.shape:
            raise EngineValidationError(
                "losses_second", f"length {second.size} does not match losses_first length {first.size}"
            )
        if not isinstance(self.unit, MoneyUnit):
            raise EngineValidationError("unit", "must be a MoneyUnit")
        object.__setattr__(self, "names", names)
        object.__setattr__(self, "losses_first", first)
        object.__setattr__(self, "losses_second", second)


def require_bond_pair(bonds: Any) -> BondPair:
    if not isinstance(bonds, BondPair):
        raise EngineValidationError("bonds", f"must be a BondPair, got {type(bonds).__name__}")
    return bonds


def require_same_unit(what: str, unit: MoneyUnit, bonds: BondPair) -> None:
    if unit != bonds.unit:
        raise UnitMismatchError(f"{what} unit {unit} differs from principal unit {bonds.unit}")


def match_to_bonds(names: tuple[str, ...], bonds: BondPair) -> tuple[int, int]:
    """Positions in ``names`` of the first and second bond. Names must match exactly."""
    if sorted(names) != sorted(bonds.names):
        raise EngineValidationError("names", f"{tuple(names)} do not match the bond names {bonds.names}")
    return names.index(bonds.first.name), names.index(bonds.second.name)


def require_losses_in_range(values: npt.NDArray[np.int64], bond: Bond) -> None:
    """Engine validation rule: every loss value of ``bond`` lies in 0 .. principal."""
    low, high = int(values.min()), int(values.max())
    if low < 0 or high > bond.principal.amount:
        raise EngineValidationError(
            f"losses of {bond.name!r}",
            f"must lie in 0 .. {bond.principal.amount} counts (found {low} .. {high}); "
            "this also applies to grid values with zero probability",
        )


def threshold_counts(threshold: Money | None, bonds: BondPair) -> int | None:
    """Validate the shared threshold T and return it in money counts; ``None`` means missing."""
    if threshold is None:
        return None
    if not isinstance(threshold, Money):
        raise EngineValidationError("threshold", f"must be Money or None, got {type(threshold).__name__}")
    require_same_unit("threshold", threshold.unit, bonds)
    if threshold.amount < 0:
        raise EngineValidationError("threshold", "must not be negative")
    return threshold.amount

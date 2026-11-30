"""The five risk targets: definitions and per-outcome values.

Definitions are reproduced from the product specification, section 4. For one
outcome with integer bond losses l1, l2 and portfolio loss l = l1 + l2:

==  ==========================  =================================
R1  E[L]                        l
R2  P(L1 > 0 and L2 > 0)        l1 > 0 and l2 > 0
R3  P(L > T)                    l > T              (strict)
R4  E[max(L − T, 0)]            max(l − T, 0)
R5  P(L1 = P1 and L2 = P2)      l1 == P1 and l2 == P2  (exact)
==  ==========================  =================================

All comparisons are exact integer comparisons on money counts.
R3 and R4 use the same threshold T.

Per-outcome values are **not averaged** here. How samples are averaged, and how
their uncertainty is measured, belongs to the later sampling stages.
"""

from dataclasses import dataclass
from enum import Enum
from typing import Any

import numpy as np
import numpy.typing as npt

from quantumrisk.analytics.inputs import (
    BondPair,
    LossOutcomes,
    match_to_bonds,
    require_bond_pair,
    require_losses_in_range,
    require_same_unit,
    threshold_counts,
)
from quantumrisk.core import EngineValidationError, Money, MoneyUnit
from quantumrisk.core.validation import readonly_copy

MISSING_THRESHOLD_REASON = "threshold T not supplied (MI-26)"


class TargetId(str, Enum):
    EXPECTED_LOSS = "expected_loss"
    JOINT_ATTACHMENT = "joint_attachment"
    EXCEEDANCE = "exceedance"
    STOP_LOSS = "stop_loss"
    BOTH_EXHAUSTED = "both_exhausted"


class QuantityKind(str, Enum):
    PROBABILITY = "probability"
    MONEY_COUNTS = "money_counts"  # an expected amount, in counts of a money unit


@dataclass(frozen=True, slots=True)
class TargetDefinition:
    target: TargetId
    code: str
    name: str
    definition: str  # as written in the specification, section 4
    quantity: QuantityKind
    uses_threshold: bool


TARGET_DEFINITIONS: tuple[TargetDefinition, ...] = (
    TargetDefinition(
        TargetId.EXPECTED_LOSS, "R1", "Expected principal loss", "E[L]", QuantityKind.MONEY_COUNTS, False
    ),
    TargetDefinition(
        TargetId.JOINT_ATTACHMENT, "R2", "Joint attachment probability", "P(L1 > 0 and L2 > 0)",
        QuantityKind.PROBABILITY, False,
    ),
    TargetDefinition(
        TargetId.EXCEEDANCE, "R3", "Portfolio exceedance probability", "P(L > T)", QuantityKind.PROBABILITY, True
    ),
    TargetDefinition(
        TargetId.STOP_LOSS, "R4", "Expected stop-loss", "E[max(L − T, 0)]", QuantityKind.MONEY_COUNTS, True
    ),
    TargetDefinition(
        TargetId.BOTH_EXHAUSTED, "R5", "Both bonds exhausted", "P(L1 = P1 and L2 = P2)",
        QuantityKind.PROBABILITY, False,
    ),
)

_DEFINITIONS_BY_ID = {d.target: d for d in TARGET_DEFINITIONS}


def definition_of(target: TargetId) -> TargetDefinition:
    return _DEFINITIONS_BY_ID[target]


def target_values(
    target: TargetId,
    losses_first: npt.NDArray[np.int64],
    losses_second: npt.NDArray[np.int64],
    bonds: BondPair,
    threshold: int | None,
) -> npt.NDArray[Any]:
    """f(l1, l2) for one target, with NumPy broadcasting.

    Low-level building block: the caller must already have validated that the
    losses lie in range and that ``threshold`` (in counts) is valid. Boolean
    result for probability targets, int64 for amount targets.
    """
    if target is TargetId.EXPECTED_LOSS:
        return losses_first + losses_second
    if target is TargetId.JOINT_ATTACHMENT:
        return (losses_first > 0) & (losses_second > 0)
    if target is TargetId.BOTH_EXHAUSTED:
        return (losses_first == bonds.first.principal.amount) & (losses_second == bonds.second.principal.amount)
    if target in (TargetId.EXCEEDANCE, TargetId.STOP_LOSS):
        if threshold is None:
            raise EngineValidationError("threshold", f"{target.value} cannot be evaluated: {MISSING_THRESHOLD_REASON}")
        total = losses_first + losses_second
        if target is TargetId.EXCEEDANCE:
            return total > threshold
        return np.maximum(total - threshold, 0)
    raise EngineValidationError("target", f"unknown target {target!r}")


@dataclass(frozen=True, eq=False)
class PointwiseValues:
    """Per-outcome target values. ``exceedance`` and ``stop_loss`` are None when T is missing."""

    loss: npt.NDArray[np.int64]  # R1: portfolio loss of each outcome, in counts
    joint_attachment: npt.NDArray[np.bool_]  # R2
    exceedance: npt.NDArray[np.bool_] | None  # R3
    stop_loss: npt.NDArray[np.int64] | None  # R4, in counts
    both_exhausted: npt.NDArray[np.bool_]  # R5
    unit: MoneyUnit
    threshold: Money | None
    missing_reason: str | None  # why R3 and R4 are absent, if they are

    def get(self, target: TargetId) -> npt.NDArray[Any] | None:
        return {
            TargetId.EXPECTED_LOSS: self.loss,
            TargetId.JOINT_ATTACHMENT: self.joint_attachment,
            TargetId.EXCEEDANCE: self.exceedance,
            TargetId.STOP_LOSS: self.stop_loss,
            TargetId.BOTH_EXHAUSTED: self.both_exhausted,
        }[target]


def evaluate_pointwise(outcomes: LossOutcomes, bonds: BondPair, threshold: Money | None = None) -> PointwiseValues:
    """Target values for each outcome, without probabilities or averaging."""
    bonds = require_bond_pair(bonds)
    if not isinstance(outcomes, LossOutcomes):
        raise EngineValidationError("outcomes", f"must be LossOutcomes, got {type(outcomes).__name__}")
    require_same_unit("outcomes", outcomes.unit, bonds)
    first_at, second_at = match_to_bonds(outcomes.names, bonds)
    columns = (outcomes.losses_first, outcomes.losses_second)
    first, second = columns[first_at], columns[second_at]
    require_losses_in_range(first, bonds.first)
    require_losses_in_range(second, bonds.second)
    counts = threshold_counts(threshold, bonds)

    def values(target: TargetId) -> npt.NDArray[Any]:
        return readonly_copy(target_values(target, first, second, bonds, counts))

    return PointwiseValues(
        loss=values(TargetId.EXPECTED_LOSS),
        joint_attachment=values(TargetId.JOINT_ATTACHMENT),
        exceedance=None if counts is None else values(TargetId.EXCEEDANCE),
        stop_loss=None if counts is None else values(TargetId.STOP_LOSS),
        both_exhausted=values(TargetId.BOTH_EXHAUSTED),
        unit=bonds.unit,
        threshold=threshold,
        missing_reason=MISSING_THRESHOLD_REASON if counts is None else None,
    )

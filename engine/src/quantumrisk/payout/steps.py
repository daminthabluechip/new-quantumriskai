"""Step payout of a single event (formula reference F-C1; generic form only).

No threshold, amount or boundary rule is built in. The ADB payout table is
unknown (MI-14 to MI-16).

An event with trigger value ``v`` pays the amount of the highest step whose
threshold it passes, or 0 if it passes none. Whether ``v == threshold`` passes
is set on every step and has no default.
"""

from dataclasses import dataclass
from enum import Enum
from typing import Any

import numpy as np
import numpy.typing as npt

from quantumrisk.core import EngineValidationError, Money, MoneyUnit, UnitMismatchError
from quantumrisk.core.validation import readonly_copy, require_finite_float, require_identifier

# Integers up to this size convert to float64 without rounding.
MAX_EXACT_TRIGGER = 2**53


class Inclusivity(str, Enum):
    AT_OR_ABOVE = "at_or_above"  # passes when value >= threshold
    ABOVE = "above"  # passes when value > threshold


def require_money(name: str, value: Any) -> Money:
    if not isinstance(value, Money):
        raise EngineValidationError(name, f"must be Money, got {type(value).__name__}")
    return value


def require_trigger_values(name: str, values: Any) -> npt.NDArray[np.float64]:
    """A read-only 1-D float64 copy of finite trigger values; integers must convert exactly."""
    array = np.asarray(values)
    if array.ndim != 1:
        raise EngineValidationError(name, f"must be one-dimensional, got {array.ndim} dimensions")
    if array.dtype == np.bool_ or not (
        np.issubdtype(array.dtype, np.integer) or np.issubdtype(array.dtype, np.floating)
    ):
        raise EngineValidationError(name, f"must contain real numbers, got dtype {array.dtype}")
    if np.issubdtype(array.dtype, np.integer) and array.size:
        if max(int(array.max()), -int(array.min())) > MAX_EXACT_TRIGGER:
            raise EngineValidationError(name, "integer trigger values beyond 2**53 cannot be compared exactly")
    result = array.astype(np.float64)
    if not np.all(np.isfinite(result)):
        raise EngineValidationError(name, "contains NaN or infinite values")
    return readonly_copy(result)


@dataclass(frozen=True, slots=True)
class Step:
    threshold: float
    amount: Money
    inclusivity: Inclusivity

    def __post_init__(self) -> None:
        raw = self.threshold
        if isinstance(raw, (int, np.integer)) and not isinstance(raw, bool) and abs(int(raw)) > MAX_EXACT_TRIGGER:
            raise EngineValidationError("threshold", "integer thresholds beyond 2**53 cannot be compared exactly")
        object.__setattr__(self, "threshold", require_finite_float("threshold", raw))
        if require_money("amount", self.amount).amount < 0:
            raise EngineValidationError("amount", "must not be negative")
        if not isinstance(self.inclusivity, Inclusivity):
            raise EngineValidationError("inclusivity", "must be an Inclusivity")


@dataclass(frozen=True, slots=True)
class StepSchedule:
    """Ordered steps on one trigger variable. ``trigger`` names it, for the record."""

    trigger: str
    steps: tuple[Step, ...]

    def __post_init__(self) -> None:
        require_identifier("trigger", self.trigger)
        steps = tuple(self.steps)
        if not steps or not all(isinstance(s, Step) for s in steps):
            raise EngineValidationError("steps", "must be a non-empty sequence of Step")
        for previous, step in zip(steps, steps[1:]):
            if step.amount.unit != previous.amount.unit:
                raise UnitMismatchError(f"step amounts use {previous.amount.unit} and {step.amount.unit}")
            if not step.threshold > previous.threshold:
                raise EngineValidationError("steps", "thresholds must be strictly increasing")
            if step.amount.amount < previous.amount.amount:
                raise EngineValidationError("steps", "amounts must not decrease")
        object.__setattr__(self, "steps", steps)

    @property
    def unit(self) -> MoneyUnit:
        return self.steps[0].amount.unit

    @property
    def largest_amount(self) -> int:
        return self.steps[-1].amount.amount

    def event_payouts(self, values: Any) -> npt.NDArray[np.int64]:
        """Payout of each event, in money counts."""
        data = require_trigger_values("values", values)
        passed = np.zeros(data.shape, dtype=np.int64)
        # Thresholds strictly increase, so passing a step implies passing all lower ones.
        for step in self.steps:
            if step.inclusivity is Inclusivity.AT_OR_ABOVE:
                passed += data >= step.threshold
            else:
                passed += data > step.threshold
        table = np.array([0, *(s.amount.amount for s in self.steps)], dtype=np.int64)
        return readonly_copy(table[passed])

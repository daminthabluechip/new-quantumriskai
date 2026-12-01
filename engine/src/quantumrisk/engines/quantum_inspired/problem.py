"""A probability model over units, with the payouts that turn a state into two bond losses."""

from dataclasses import dataclass, field
from typing import Any

import numpy as np
import numpy.typing as npt

from quantumrisk.core import Duration, EngineValidationError, Money, MoneyUnit, UnitMismatchError, config_hash
from quantumrisk.core.validation import require_identifier, require_int, require_int64_array

MAX_CAP = 2**52


@dataclass(frozen=True, eq=False)
class StateLossProblem:
    """``model`` supplies ``p(x)``; each unit pays one bond ``payouts[u][x_u]``; losses are added, then capped.

    The probability model must be read **only** through the query counter; the
    payout side of this object does not touch it.
    """

    model: Any
    names: tuple[str, str]
    unit: MoneyUnit
    term: Duration
    unit_bond: tuple[int, ...]  # 0 or 1 for each unit
    payouts: tuple[npt.NDArray[np.int64], ...]  # money counts per level, for each unit
    caps: tuple[Money, Money]
    source: str = field(init=False)
    synthetic: bool = field(init=False)
    assumptions: tuple[str, ...] = field(init=False)
    model_hash: str = field(init=False)

    def __post_init__(self) -> None:
        space = getattr(self.model, "state_space", None)
        if space is None or not callable(getattr(self.model, "probability", None)):
            raise EngineValidationError("model", "must be a ProbabilityModel")
        if isinstance(self.names, str) or len(tuple(self.names)) != 2 or self.names[0] == self.names[1]:
            raise EngineValidationError("names", "must hold two different bond names")
        names = tuple(require_identifier("bond name", n) for n in self.names)
        if not isinstance(self.unit, MoneyUnit) or not isinstance(self.term, Duration):
            raise EngineValidationError("unit", "a MoneyUnit and a Duration are required")
        bonds = tuple(require_int("unit_bond", b, minimum=0, maximum=1) for b in self.unit_bond)
        if len(bonds) != space.ndim or len(self.payouts) != space.ndim:
            raise EngineValidationError("unit_bond", f"one entry per unit is required ({space.ndim})")
        payouts = []
        for dimension, values in zip(space.dimensions, self.payouts):
            array = require_int64_array(f"payouts of {dimension.name}", values, ndim=1)
            if array.size != dimension.size or array.min() < 0 or array.max() > MAX_CAP:
                raise EngineValidationError(
                    f"payouts of {dimension.name}", f"need {dimension.size} values in 0 .. 2**52"
                )
            payouts.append(array)
        if len(self.caps) != 2 or not all(isinstance(c, Money) for c in self.caps):
            raise EngineValidationError("caps", "must be two Money amounts")
        if not all(c.unit == self.unit for c in self.caps):
            raise UnitMismatchError("caps must use the problem's unit")
        if not all(0 < c.amount <= MAX_CAP for c in self.caps):
            raise EngineValidationError("caps", "must be positive and at most 2**52")
        digest = config_hash({
            "kind": "state_loss_problem", "model": self.model.model_hash, "names": list(names), "unit": self.unit,
            "term": self.term, "unit_bond": list(bonds), "payouts": list(payouts), "caps": list(self.caps),
        })
        for name, value in (
            ("names", names), ("unit_bond", bonds), ("payouts", tuple(payouts)), ("caps", tuple(self.caps)),
            ("source", self.model.source), ("synthetic", self.model.synthetic),
            ("assumptions", (
                "Synthetic multi-unit model; not the ADB model.",
                "Unit payouts are added per bond and capped.",
            )),
            ("model_hash", digest),
        ):
            object.__setattr__(self, name, value)

    def losses(self, states: npt.NDArray[np.int64]) -> tuple[npt.NDArray[np.int64], npt.NDArray[np.int64]]:
        totals = [np.zeros(states.shape[0], dtype=np.int64), np.zeros(states.shape[0], dtype=np.int64)]
        for unit, (bond, values) in enumerate(zip(self.unit_bond, self.payouts)):
            # Capping after every addition gives the same result and cannot overflow.
            totals[bond] = np.minimum(totals[bond] + np.minimum(values[states[:, unit]], self.caps[bond].amount),
                                      self.caps[bond].amount)
        return totals[0], totals[1]

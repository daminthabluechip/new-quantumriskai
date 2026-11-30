"""Term payout of one cover from its event payouts, then the sub-limit (F-C2).

The real accumulation rule is unknown (gap G03, MI-17). The three rules here are
candidates that the caller must choose explicitly; none is a default and none is
claimed to be the ADB rule.

A **paying event** has a payout above 0. An event that pays nothing takes none of
the ``count`` places.

Note: ``FirstPayouts`` with unequal amounts can pay *less* when an earlier event
becomes more severe (see the E4 plan, section 4).
"""

from dataclasses import dataclass
from typing import Any

import numpy as np
import numpy.typing as npt

from quantumrisk.core import EngineValidationError
from quantumrisk.core.validation import INT64_MAX, readonly_copy, require_int, require_int64_array


@dataclass(frozen=True, slots=True)
class SumOfPayouts:
    """Every event pays."""


@dataclass(frozen=True, slots=True)
class FirstPayouts:
    """Only the first ``count`` paying events, in the order supplied, pay."""

    count: int

    def __post_init__(self) -> None:
        object.__setattr__(self, "count", require_int("count", self.count, minimum=1))


@dataclass(frozen=True, slots=True)
class LargestPayouts:
    """Only the ``count`` largest payouts pay."""

    count: int

    def __post_init__(self) -> None:
        object.__setattr__(self, "count", require_int("count", self.count, minimum=1))


AccumulationRule = SumOfPayouts | FirstPayouts | LargestPayouts


def require_rule(rule: Any) -> AccumulationRule:
    if not isinstance(rule, (SumOfPayouts, FirstPayouts, LargestPayouts)):
        raise EngineValidationError(
            "accumulation", f"must be SumOfPayouts, FirstPayouts or LargestPayouts, got {type(rule).__name__}"
        )
    return rule


def require_outcome_index(
    name: str, values: Any, n_outcomes: int
) -> npt.NDArray[np.int64]:
    index = require_int64_array(name, values, ndim=1)
    if index.size and (int(index.min()) < 0 or int(index.max()) >= n_outcomes):
        raise EngineValidationError(name, f"must lie in 0 .. {n_outcomes - 1}")
    return index


def term_payouts(
    event_payouts: Any, outcome_index: Any, n_outcomes: int, rule: AccumulationRule, sublimit: int
) -> npt.NDArray[np.int64]:
    """Payout per outcome: accumulate each outcome's events by ``rule``, then ``min(total, sublimit)``.

    Rows may be in any order; the order of rows *within* one outcome is its event order.
    Amounts are integer money counts. The result is exact, with no 64-bit wrap-around.
    """
    n = require_int("n_outcomes", n_outcomes, minimum=1)
    require_rule(rule)
    limit = require_int("sublimit", sublimit, minimum=0, maximum=INT64_MAX)
    payouts = require_int64_array("event_payouts", event_payouts, ndim=1)
    index = require_outcome_index("outcome_index", outcome_index, n)
    if payouts.shape != index.shape:
        raise EngineValidationError("outcome_index", f"has {index.size} entries for {payouts.size} payouts")
    if payouts.size and int(payouts.min()) < 0:
        raise EngineValidationError("event_payouts", "must not be negative")

    paying = payouts > 0
    amounts, owners = payouts[paying], index[paying]
    if not isinstance(rule, SumOfPayouts) and amounts.size:
        if isinstance(rule, FirstPayouts):
            order = np.argsort(owners, kind="stable")  # keeps each outcome's event order
        else:
            order = np.lexsort((-amounts, owners))  # by outcome, largest first
        amounts, owners = amounts[order], owners[order]
        positions = np.arange(owners.size)
        starts = np.maximum.accumulate(np.where(np.r_[True, owners[1:] != owners[:-1]], positions, 0))
        kept = positions - starts < rule.count
        amounts, owners = amounts[kept], owners[kept]

    if amounts.size and int(amounts.max()) > INT64_MAX // int(np.bincount(owners).max()):
        # A 64-bit sum could wrap around: add with exact Python integers.
        exact = [0] * n
        for owner, amount in zip(owners.tolist(), amounts.tolist()):
            exact[owner] += amount
        return readonly_copy(np.array([min(v, limit) for v in exact], dtype=np.int64))

    totals = np.zeros(n, dtype=np.int64)
    np.add.at(totals, owners, amounts)
    return readonly_copy(np.minimum(totals, limit))

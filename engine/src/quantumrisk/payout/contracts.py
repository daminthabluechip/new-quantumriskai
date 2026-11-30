"""Contract terms of one bond: its covers, how they combine, and its principal.

Every value is supplied by the caller. Whether cover may move between perils is
unknown (MI-20), so the combination rule is a required argument.
"""

from dataclasses import dataclass
from enum import Enum

from quantumrisk.core import Duration, EngineValidationError, Money, MoneyUnit, UnitMismatchError
from quantumrisk.core.validation import require_identifier
from quantumrisk.payout.accumulation import AccumulationRule, require_rule
from quantumrisk.payout.steps import StepSchedule, require_money

# E2 requires P1 + P2 <= 2**53 counts; each principal is limited to half of that.
MAX_PRINCIPAL_COUNTS = 2**52


class CombinationRule(str, Enum):
    # Sub-limits must add up to at most the principal. Unused cover cannot move between covers.
    SUBLIMITS_WITHIN_PRINCIPAL = "sublimits_within_principal"
    # Sub-limits may add up to more. The bond loss is min(sum of cover payouts, principal).
    TOTAL_CAPPED_AT_PRINCIPAL = "total_capped_at_principal"


@dataclass(frozen=True, slots=True)
class PerilCover:
    """One cover of a bond (for example one peril): event steps, term accumulation and sub-limit."""

    name: str
    schedule: StepSchedule
    accumulation: AccumulationRule
    sublimit: Money

    def __post_init__(self) -> None:
        require_identifier("cover name", self.name)
        if not isinstance(self.schedule, StepSchedule):
            raise EngineValidationError("schedule", "must be a StepSchedule")
        require_rule(self.accumulation)
        if require_money("sublimit", self.sublimit).amount <= 0:
            raise EngineValidationError("sublimit", "must be strictly positive")
        if self.sublimit.unit != self.schedule.unit:
            raise UnitMismatchError(f"sub-limit unit {self.sublimit.unit} differs from step unit {self.schedule.unit}")
        if self.schedule.largest_amount > self.sublimit.amount:
            raise EngineValidationError("steps", "a step amount is above the sub-limit")


@dataclass(frozen=True, slots=True)
class BondTerms:
    name: str
    principal: Money
    covers: tuple[PerilCover, ...]
    combination: CombinationRule
    term: Duration
    source: str
    synthetic: bool

    def __post_init__(self) -> None:
        require_identifier("bond name", self.name)
        principal = require_money("principal", self.principal)
        if not 0 < principal.amount <= MAX_PRINCIPAL_COUNTS:
            raise EngineValidationError("principal", "must be positive and at most 2**52 counts")
        covers = tuple(self.covers)
        if not covers or not all(isinstance(c, PerilCover) for c in covers):
            raise EngineValidationError("covers", "must be a non-empty sequence of PerilCover")
        if len({c.name for c in covers}) != len(covers):
            raise EngineValidationError("covers", "cover names must differ")
        for cover in covers:
            if cover.sublimit.unit != principal.unit:
                raise UnitMismatchError(f"cover {cover.name!r} uses {cover.sublimit.unit}, principal {principal.unit}")
            if cover.sublimit.amount > principal.amount:
                raise EngineValidationError("sublimit", f"cover {cover.name!r} has a sub-limit above the principal")
        if not isinstance(self.combination, CombinationRule):
            raise EngineValidationError("combination", "must be a CombinationRule")
        total = sum(c.sublimit.amount for c in covers)
        if self.combination is CombinationRule.SUBLIMITS_WITHIN_PRINCIPAL and total > principal.amount:
            raise EngineValidationError(
                "covers", f"sub-limits add up to {total} counts, above the principal {principal.amount}"
            )
        if not isinstance(self.term, Duration):
            raise EngineValidationError("term", "must be a Duration")
        require_identifier("source", self.source)
        if not isinstance(self.synthetic, bool):
            raise EngineValidationError("synthetic", "must be True or False")
        object.__setattr__(self, "covers", covers)

    @property
    def unit(self) -> MoneyUnit:
        return self.principal.unit

"""SYNTHETIC contracts and events for E4 tests (SYN-6). None resembles any ADB value."""

from decimal import Decimal

from quantumrisk.core import Duration, Money, MoneyUnit
from quantumrisk.payout import (
    BondTerms,
    CombinationRule,
    EventSet,
    Inclusivity,
    PerilCover,
    PerilEvents,
    Step,
    StepSchedule,
    SumOfPayouts,
)

XTS = MoneyUnit("XTS", Decimal("1"))
XTS_CENT = MoneyUnit("XTS", Decimal("0.01"))
GE, GT = Inclusivity.AT_OR_ABOVE, Inclusivity.ABOVE
TERM = Duration(1)

SYN_6_STEPS = ((5.0, 10, GE), (6.5, 25, GT), (8.0, 40, GE))


def money(amount: int, unit: MoneyUnit = XTS) -> Money:
    return Money(amount, unit)


def schedule(steps=SYN_6_STEPS, trigger: str = "synthetic-index", unit: MoneyUnit = XTS) -> StepSchedule:
    return StepSchedule(trigger, tuple(Step(t, Money(a, unit), i) for t, a, i in steps))


def cover(name: str = "alpha", steps=SYN_6_STEPS, accumulation=SumOfPayouts(), sublimit: int = 40,
          unit: MoneyUnit = XTS) -> PerilCover:
    return PerilCover(name, schedule(steps, unit=unit), accumulation, Money(sublimit, unit))


def bond(name: str = "A", covers=None, principal: int = 100,
         combination=CombinationRule.SUBLIMITS_WITHIN_PRINCIPAL, term=TERM,
         source: str = "synthetic contract", synthetic: bool = True, unit: MoneyUnit = XTS) -> BondTerms:
    return BondTerms(name, Money(principal, unit), tuple(covers or (cover(unit=unit),)), combination, term,
                     source, synthetic)


def events(rows: dict, n_outcomes: int, term=TERM, source: str = "synthetic events",
           synthetic: bool = True) -> EventSet:
    """``rows`` maps (bond, cover) to a list of (outcome, value) pairs."""
    tables = {
        key: PerilEvents([value for _, value in pairs], [outcome for outcome, _ in pairs])
        for key, pairs in rows.items()
    }
    return EventSet(tables, n_outcomes, term, source, synthetic)

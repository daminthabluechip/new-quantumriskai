"""E4: generic payout primitives and portfolio aggregation.

Contract terms and events are supplied by the caller. **No ADB payout table,
threshold, boundary rule, accumulation rule or amount is built in**, and nothing
here reproduces the ADB benchmark (gaps G02, G03, G06).

This package imports only ``quantumrisk.core``. It draws no random numbers,
holds no probabilities and averages nothing.
"""

from quantumrisk.payout.accumulation import (
    AccumulationRule,
    FirstPayouts,
    LargestPayouts,
    SumOfPayouts,
    term_payouts,
)
from quantumrisk.payout.contracts import BondTerms, CombinationRule, PerilCover
from quantumrisk.payout.events import EventSet, PerilEvents
from quantumrisk.payout.portfolio import CoverPayout, PortfolioResult, portfolio_losses
from quantumrisk.payout.steps import Inclusivity, Step, StepSchedule

__all__ = [
    "AccumulationRule",
    "BondTerms",
    "CombinationRule",
    "CoverPayout",
    "EventSet",
    "FirstPayouts",
    "Inclusivity",
    "LargestPayouts",
    "PerilCover",
    "PerilEvents",
    "PortfolioResult",
    "Step",
    "StepSchedule",
    "SumOfPayouts",
    "portfolio_losses",
    "term_payouts",
]

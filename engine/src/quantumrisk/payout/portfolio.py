"""Bond losses L1, L2 and portfolio loss L for each outcome (F-C4, F-C5).

These are per-outcome values for caller-supplied events. They are **not**
probabilities, expected losses or any risk estimate.
"""

from dataclasses import dataclass

import numpy as np
import numpy.typing as npt

from quantumrisk import __version__
from quantumrisk.core import Duration, EngineValidationError, MoneyUnit, UnitMismatchError, config_hash
from quantumrisk.core.validation import readonly_copy
from quantumrisk.payout.accumulation import term_payouts
from quantumrisk.payout.contracts import BondTerms
from quantumrisk.payout.events import EventSet


@dataclass(frozen=True, eq=False)
class CoverPayout:
    bond: str
    cover: str
    payouts: npt.NDArray[np.int64]  # term payout per outcome, after the sub-limit


@dataclass(frozen=True, eq=False)
class PortfolioResult:
    names: tuple[str, str]
    principals: tuple[int, int]
    losses_first: npt.NDArray[np.int64]
    losses_second: npt.NDArray[np.int64]
    total: npt.NDArray[np.int64]
    cover_payouts: tuple[CoverPayout, ...]
    unit: MoneyUnit
    term: Duration
    synthetic: bool  # True if any input is synthetic
    contract_sources: tuple[str, str]
    event_source: str
    input_hash: str
    engine_version: str = __version__


def portfolio_losses(first: BondTerms, second: BondTerms, events: EventSet) -> PortfolioResult:
    """Apply both bonds' terms to the events. Every cover needs its own event table."""
    for name, bond in (("first", first), ("second", second)):
        if not isinstance(bond, BondTerms):
            raise EngineValidationError(name, f"must be BondTerms, got {type(bond).__name__}")
    if not isinstance(events, EventSet):
        raise EngineValidationError("events", f"must be an EventSet, got {type(events).__name__}")
    if first.name == second.name:
        raise EngineValidationError("bonds", f"bond names must differ, got {first.name!r} twice")
    if first.unit != second.unit:
        raise UnitMismatchError(f"bond units differ: {first.unit} and {second.unit}")
    if not first.term == second.term == events.term:
        raise EngineValidationError("term", "both bonds and the events must have the same term")

    bonds = (first, second)
    expected = {(bond.name, cover.name) for bond in bonds for cover in bond.covers}
    missing, extra = expected - set(events.tables), set(events.tables) - expected
    if missing or extra:
        raise EngineValidationError(
            "tables", f"missing event tables {sorted(missing)}; tables matching no cover {sorted(extra)}"
        )

    cover_payouts: list[CoverPayout] = []
    losses: list[npt.NDArray[np.int64]] = []
    for bond in bonds:
        paid: list[npt.NDArray[np.int64]] = []
        for cover in bond.covers:
            table = events.tables[(bond.name, cover.name)]
            result = term_payouts(
                cover.schedule.event_payouts(table.values), table.outcome_index, events.n_outcomes,
                cover.accumulation, cover.sublimit.amount,
            )
            cover_payouts.append(CoverPayout(bond.name, cover.name, result))
            paid.append(result)
        # Cap after every addition: each term is at most the principal, so nothing can overflow.
        loss = np.zeros(events.n_outcomes, dtype=np.int64)
        for amount in paid:
            loss = np.minimum(loss + amount, bond.principal.amount)
        # Under SUBLIMITS_WITHIN_PRINCIPAL the sum never exceeds the principal, so the cap does nothing.
        losses.append(readonly_copy(loss))

    digest = config_hash({
        "first": first,
        "second": second,
        "events": [
            [list(key), events.tables[key].values, events.tables[key].outcome_index]
            for key in sorted(events.tables)
        ],
        "n_outcomes": events.n_outcomes,
        "term": events.term,
        "event_source": events.source,
        "events_synthetic": events.synthetic,
    })
    return PortfolioResult(
        names=(first.name, second.name),
        principals=(first.principal.amount, second.principal.amount),
        losses_first=losses[0],
        losses_second=losses[1],
        total=readonly_copy(losses[0] + losses[1]),
        cover_payouts=tuple(cover_payouts),
        unit=first.unit,
        term=events.term,
        synthetic=first.synthetic or second.synthetic or events.synthetic,
        contract_sources=(first.source, second.source),
        event_source=events.source,
        input_hash=digest,
    )

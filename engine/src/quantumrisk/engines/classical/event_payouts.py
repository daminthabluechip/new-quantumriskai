"""Per-event payout distribution from severity bins (E5) and a cover (E4).

Only **additive** covers can be used, because the exact engine adds event
payments (formula reference F-D5). Other accumulation rules are rejected.
"""

import numpy as np

from quantumrisk.core import DiscretePMF, EngineValidationError
from quantumrisk.core.validation import require_identifier
from quantumrisk.models.hazard import EventAmount, SeverityBins
from quantumrisk.models.term_state.joint_losses import money_quantity
from quantumrisk.payout import PerilCover, SumOfPayouts

_HIGHEST = float(np.finfo(np.float64).max)


def cover_event_amount(
    bins: SeverityBins, cover: PerilCover, cover_source: str, cover_synthetic: bool
) -> EventAmount:
    """Distribution of one event's payout under ``cover``.

    These probabilities belong with the event rate ``bins.total_rate``. Every bin with
    positive probability must pay a single amount, and events below the first bin
    (which the curve does not represent) must pay nothing.
    """
    if not isinstance(bins, SeverityBins):
        raise EngineValidationError("bins", f"must be SeverityBins, got {type(bins).__name__}")
    if not isinstance(cover, PerilCover):
        raise EngineValidationError("cover", f"must be a PerilCover, got {type(cover).__name__}")
    if not isinstance(cover.accumulation, SumOfPayouts):
        raise EngineValidationError(
            "accumulation",
            f"the exact engine adds event payments; {type(cover.accumulation).__name__} is not supported",
        )
    require_identifier("cover_source", cover_source)
    if not isinstance(cover_synthetic, bool):
        raise EngineValidationError("cover_synthetic", "must be True or False")

    edges = bins.lower_edges
    below = np.nextafter(edges[0], -np.inf)
    if int(cover.schedule.event_payouts([below])[0]) != 0:
        raise EngineValidationError(
            "bins", f"the cover pays for severities below the first threshold {edges[0]:g}, which the curve omits"
        )
    totals: dict[int, float] = {}
    for k, probability in enumerate(bins.probabilities.tolist()):
        if probability == 0.0:
            continue
        lower = edges[k]
        top = np.nextafter(edges[k + 1], -np.inf) if k + 1 < edges.size else _HIGHEST
        # Payouts never decrease with severity, so equal values at both ends mean a constant bin.
        at_lower, at_top = (int(v) for v in cover.schedule.event_payouts([lower, top]))
        if at_lower != at_top:
            raise EngineValidationError(
                "bins",
                f"bin {k} starting at {lower:g} pays between {at_lower} and {at_top}: split the curve at the "
                "payout threshold",
            )
        totals[at_lower] = totals.get(at_lower, 0.0) + probability
    support = sorted(totals)
    return EventAmount(
        DiscretePMF(support, [min(totals[v], 1.0) for v in support]),
        money_quantity(cover.schedule.unit),
        f"{bins.source} | {cover_source}",
        bins.synthetic or cover_synthetic,
    )

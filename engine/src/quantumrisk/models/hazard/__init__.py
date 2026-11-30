"""E5: **candidate** standard hazard tools (formula reference F-H1 to F-H8).

Standard textbook mathematics. **Not confirmed as the ADB model**; no ADB rate,
severity bin or truncation rule is contained or implied.
"""

from quantumrisk.models.hazard.compound import (
    CompoundMethod,
    CompoundResult,
    EventAmount,
    EventFrequency,
    compound_poisson_direct,
    compound_poisson_panjer,
    compound_poisson_panjer_capped,
)
from quantumrisk.models.hazard.exceedance import ExceedanceCurve, SeverityBins, severity_bins
from quantumrisk.models.hazard.poisson import (
    MAX_EVENT_COUNT,
    MAX_MEAN_COUNT,
    poisson_mean,
    poisson_probability,
    poisson_tail,
    probability_at_least_one,
    smallest_count_limit,
    truncated_poisson,
)

__all__ = [
    "MAX_EVENT_COUNT",
    "MAX_MEAN_COUNT",
    "CompoundMethod",
    "CompoundResult",
    "EventAmount",
    "EventFrequency",
    "ExceedanceCurve",
    "SeverityBins",
    "compound_poisson_direct",
    "compound_poisson_panjer",
    "compound_poisson_panjer_capped",
    "poisson_mean",
    "poisson_probability",
    "poisson_tail",
    "probability_at_least_one",
    "severity_bins",
    "smallest_count_limit",
    "truncated_poisson",
]

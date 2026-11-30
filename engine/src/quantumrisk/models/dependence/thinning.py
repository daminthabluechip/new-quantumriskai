"""Superposition and thinning of Poisson streams (formula reference F-D3; [STD])."""

import math
from typing import Any

from quantumrisk.core import EngineValidationError, Rate
from quantumrisk.core.validation import require_probability


def _require_rate(name: str, value: Any) -> Rate:
    if not isinstance(value, Rate):
        raise EngineValidationError(name, f"must be a Rate, got {type(value).__name__}")
    return value


def split_rate(rate: Rate, probability: float) -> tuple[Rate, Rate]:
    """Mark each event independently with ``probability``.

    Returns the (marked, unmarked) rates. The two streams are independent Poisson streams.
    """
    _require_rate("rate", rate)
    share = require_probability("probability", probability)
    marked = rate.value * share
    return Rate(marked, rate.period), Rate(max(rate.value - marked, 0.0), rate.period)


def superpose(*rates: Rate) -> Rate:
    """The rate of several **independent** Poisson streams taken together.

    All rates must be quoted over the same period; nothing is converted. Independence cannot be checked.
    """
    if not rates:
        raise EngineValidationError("rates", "at least one rate is required")
    for rate in rates:
        _require_rate("rates", rate)
    if any(rate.period != rates[0].period for rate in rates):
        raise EngineValidationError("rates", "all rates must have the same period")
    return Rate(math.fsum(rate.value for rate in rates), rates[0].period)

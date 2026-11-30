"""Poisson event counts (formula reference F-H1, F-H2, F-H6; [STD]).

A candidate only: whether ADB event counts are Poisson is not confirmed (MI-04).
"""

import math
from typing import Any

import numpy as np

from quantumrisk.core import DiscretePMF, Duration, EngineValidationError, Rate
from quantumrisk.core.validation import require_finite_float, require_int

MAX_MEAN_COUNT = 200.0
MAX_EVENT_COUNT = 10_000
SMALLEST_POSITIVE = math.ulp(0.0)


def require_mean(mean: Any) -> float:
    return require_finite_float("mean count", mean, minimum=0.0, maximum=MAX_MEAN_COUNT)


def require_event_count(name: str, value: Any) -> int:
    return require_int(name, value, minimum=0, maximum=MAX_EVENT_COUNT)


def poisson_mean(rate: Rate, term: Duration) -> float:
    """``lambda * tau``, with tau expressed in the rate's own period."""
    if not isinstance(rate, Rate):
        raise EngineValidationError("rate", f"must be a Rate, got {type(rate).__name__}")
    if not isinstance(term, Duration):
        raise EngineValidationError("term", f"must be a Duration, got {type(term).__name__}")
    return require_mean(rate.value * (term.years / rate.period.years))


def poisson_probability(mean: float, count: int) -> float:
    """F-H1, computed in logarithms. May underflow to 0 far from the mean."""
    m, n = require_mean(mean), require_int("count", count, minimum=0)
    if m == 0.0:
        return 1.0 if n == 0 else 0.0
    return math.exp(n * math.log(m) - m - math.lgamma(n + 1))


def probability_at_least_one(mean: float) -> float:
    """F-H2: ``1 - exp(-mean)``, accurate for tiny means."""
    return -math.expm1(-require_mean(mean))


def poisson_tail(mean: float, n_max: int) -> float:
    """F-H6: ``P(N > n_max)``.

    Above the mean the terms are added directly, with a geometric bound on the
    rest, because ``1 - sum`` would lose a small tail to rounding. A positive
    tail is never reported as 0. Accurate up to floating-point rounding.
    """
    m, top = require_mean(mean), require_event_count("n_max", n_max)
    if m == 0.0:
        return 0.0
    if top + 1 <= m:  # the tail is large here, so subtraction is safe
        return max(1.0 - math.fsum(poisson_probability(m, k) for k in range(top + 1)), SMALLEST_POSITIVE)
    k = top + 1
    term = poisson_probability(m, k)
    terms: list[float] = []
    running = 0.0
    while True:
        terms.append(term)
        running += term
        ratio = m / (k + 1)  # below 1, and later ratios are smaller still
        remainder = term * ratio / (1.0 - ratio)
        if remainder <= 1e-17 * running:
            terms.append(remainder)
            break
        k += 1
        term *= m / k
    return min(max(math.fsum(terms), SMALLEST_POSITIVE), 1.0)


def smallest_count_limit(mean: float, tolerance: float) -> int:
    """The smallest ``n_max`` whose tail is at most ``tolerance`` (which the caller must choose)."""
    m = require_mean(mean)
    limit = require_finite_float("tolerance", tolerance, maximum=1.0)
    if limit <= 0.0:
        raise EngineValidationError("tolerance", "must be positive")
    for n in range(MAX_EVENT_COUNT + 1):
        if poisson_tail(m, n) <= limit:
            return n
    raise EngineValidationError("tolerance", f"needs more than {MAX_EVENT_COUNT} events")


def truncated_poisson(mean: float, n_max: int) -> DiscretePMF:
    """Counts 0 .. n_max, with ``P(N > n_max)`` recorded as omitted mass."""
    m, top = require_mean(mean), require_event_count("n_max", n_max)
    probabilities = np.array([poisson_probability(m, k) for k in range(top + 1)])
    return DiscretePMF(np.arange(top + 1), probabilities, poisson_tail(m, top))

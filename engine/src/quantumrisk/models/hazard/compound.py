"""Compound Poisson totals ``S = Y_1 + ... + Y_N`` (formula reference F-H3, F-H4, F-H8; [STD]).

``N`` is Poisson and the ``Y_k`` are independent, identically distributed
non-negative integer amounts, independent of ``N``.

**Candidate only.** The specification says the ADB earthquake model is
"compound Poisson"; its per-event quantity, accumulation and truncation rules are
unknown (MI-05, MI-17, MI-23). Everything here assumes **additive** accumulation.

Accuracy (see the E5 plan, section 3):

* ``direct``: omitted mass is ``P(N > n_max)``. Only positive numbers are added.
* ``panjer``: omitted mass is ``1 - sum``; near floating-point precision it is not
  a rigorous upper bound.
* ``panjer_capped``: nothing is truncated, but the probability at the cap is
  ``1 - sum`` and is accurate in absolute terms only.
"""

import math
import sys
from dataclasses import dataclass
from enum import Enum
from typing import Any

import numpy as np
import numpy.typing as npt

from quantumrisk import __version__
from quantumrisk.core import DiscretePMF, Duration, EngineValidationError, Rate, config_hash
from quantumrisk.core.validation import require_identifier, require_int
from quantumrisk.models.hazard.poisson import (
    poisson_mean,
    poisson_probability,
    poisson_tail,
    require_event_count,
)
from quantumrisk.models.term_state.convolution import (
    MAX_SUPPORT_VALUE,
    cap_array,
    dense,
    from_dense,
    require_amounts,
    require_cap,
)

SUM_TOLERANCE = 1e-12
MINIMUM_DECLARED_TAIL = 4 * sys.float_info.epsilon
SMALL_CAP_PROBABILITY = 1e-10
MODEL_STATUS = "candidate"  # standard mathematics, not confirmed as the ADB model


class CompoundMethod(str, Enum):
    DIRECT = "direct"
    PANJER = "panjer"
    PANJER_CAPPED = "panjer_capped"


@dataclass(frozen=True, eq=False)
class EventFrequency:
    """A Poisson event rate over a contract term, with its provenance."""

    rate: Rate
    term: Duration
    source: str
    synthetic: bool

    def __post_init__(self) -> None:
        poisson_mean(self.rate, self.term)  # validates both and the size of the mean
        require_identifier("source", self.source)
        if not isinstance(self.synthetic, bool):
            raise EngineValidationError("synthetic", "must be True or False")

    @property
    def mean_count(self) -> float:
        return poisson_mean(self.rate, self.term)


@dataclass(frozen=True, eq=False)
class EventAmount:
    """The complete distribution of one event's non-negative integer amount."""

    pmf: DiscretePMF
    quantity: str  # what one count means, for example "payout in XTS 1"
    source: str
    synthetic: bool

    def __post_init__(self) -> None:
        require_amounts("pmf", self.pmf)
        if self.pmf.omitted_mass != 0.0 or abs(self.pmf.represented_mass - 1.0) > SUM_TOLERANCE:
            raise EngineValidationError("pmf", "the per-event distribution must be complete (sum 1, nothing omitted)")
        require_identifier("quantity", self.quantity)
        require_identifier("source", self.source)
        if not isinstance(self.synthetic, bool):
            raise EngineValidationError("synthetic", "must be True or False")


@dataclass(frozen=True, eq=False)
class CompoundResult:
    distribution: DiscretePMF  # its omitted_mass is the truncation bound
    method: CompoundMethod
    mean_count: float
    cap: int | None
    limit: int | None  # n_max for direct, s_max for panjer
    quantity: str
    term: Duration
    synthetic: bool  # True if any input is synthetic
    frequency_source: str
    amount_source: str
    warnings: tuple[str, ...]
    input_hash: str
    model_status: str = MODEL_STATUS
    engine_version: str = __version__


def _require_inputs(frequency: Any, amount: Any) -> None:
    if not isinstance(frequency, EventFrequency):
        raise EngineValidationError("frequency", f"must be an EventFrequency, got {type(frequency).__name__}")
    if not isinstance(amount, EventAmount):
        raise EngineValidationError("amount", f"must be an EventAmount, got {type(amount).__name__}")


def _result(
    distribution: DiscretePMF, method: CompoundMethod, frequency: EventFrequency, amount: EventAmount,
    cap: int | None, limit: int | None, warnings: tuple[str, ...] = (),
) -> CompoundResult:
    digest = config_hash({
        "method": method, "cap": cap, "limit": limit,
        "rate": frequency.rate, "term": frequency.term,
        "frequency_source": frequency.source, "frequency_synthetic": frequency.synthetic,
        "support": amount.pmf.support, "probabilities": amount.pmf.probabilities,
        "quantity": amount.quantity, "amount_source": amount.source, "amount_synthetic": amount.synthetic,
    })
    return CompoundResult(
        distribution, method, frequency.mean_count, cap, limit, amount.quantity, frequency.term,
        frequency.synthetic or amount.synthetic, frequency.source, amount.source, warnings, digest,
    )


def _panjer(mean: float, f: npt.NDArray[np.float64], s_max: int) -> npt.NDArray[np.float64]:
    """F-H4: g_0 = exp(-m(1 - f_0)); g_s = (m / s) * sum_{j=1..s} j f_j g_{s-j}."""
    g = np.zeros(s_max + 1)
    g[0] = math.exp(-mean * (1.0 - float(f[0])))
    weighted = np.arange(f.size) * f  # j * f_j
    for s in range(1, s_max + 1):
        top = min(s, f.size - 1)
        if top:
            g[s] = (mean / s) * float(np.dot(weighted[1 : top + 1], g[s - top : s][::-1]))
    return g


def compound_poisson_panjer(frequency: EventFrequency, amount: EventAmount, s_max: int) -> CompoundResult:
    """Totals 0 .. s_max by the Panjer recursion. Mass above s_max is recorded as omitted."""
    _require_inputs(frequency, amount)
    top = require_int("s_max", s_max, minimum=0, maximum=MAX_SUPPORT_VALUE)
    mean = frequency.mean_count
    f = dense(amount.pmf)
    g = _panjer(mean, f, top)
    shortfall = 1.0 - math.fsum(g.tolist())
    if shortfall < -SUM_TOLERANCE:
        raise EngineValidationError("recursion", f"probabilities add to more than 1 by {-shortfall:g}")
    tail_is_positive = mean > 0.0 and bool(np.any(f[1:] > 0.0))
    omitted = min(max(shortfall, MINIMUM_DECLARED_TAIL), 1.0) if tail_is_positive else 0.0
    return _result(from_dense(g, omitted), CompoundMethod.PANJER, frequency, amount, None, top)


def compound_poisson_panjer_capped(frequency: EventFrequency, amount: EventAmount, cap: int) -> CompoundResult:
    """F-H8: P(min(S, K) = s) = g_s below the cap K, and P(min(S, K) = K) = 1 - sum of those."""
    _require_inputs(frequency, amount)
    limit = require_cap(cap)
    below = _panjer(frequency.mean_count, dense(amount.pmf), limit - 1) if limit > 0 else np.zeros(0)
    at_cap = 1.0 - math.fsum(below.tolist())
    if at_cap < -SUM_TOLERANCE:
        raise EngineValidationError("recursion", f"probabilities add to more than 1 by {-at_cap:g}")
    at_cap = max(at_cap, 0.0)
    warnings = ()
    if at_cap < SMALL_CAP_PROBABILITY:
        warnings = (
            f"The probability at the cap is below {SMALL_CAP_PROBABILITY:g} and was found by subtraction: it may have "
            "few or no correct digits. Use compound_poisson_direct for small probabilities.",
        )
    distribution = from_dense(np.append(below, at_cap), 0.0)
    return _result(distribution, CompoundMethod.PANJER_CAPPED, frequency, amount, limit, None, warnings)


def compound_poisson_direct(
    frequency: EventFrequency, amount: EventAmount, n_max: int, cap: int | None
) -> CompoundResult:
    """Sum over counts 0 .. n_max of Poisson(n) times the n-fold (capped) convolution.

    ``cap`` must be given: pass ``None`` for no cap. The omitted mass is ``P(N > n_max)``.
    """
    _require_inputs(frequency, amount)
    top = require_event_count("n_max", n_max)
    limit = None if cap is None else require_cap(cap)
    single = dense(amount.pmf)
    if limit is None:
        size = top * (single.size - 1) + 1
        if size - 1 > MAX_SUPPORT_VALUE:
            raise EngineValidationError("n_max", f"the uncapped total can reach {size - 1}; use a cap or a smaller n_max")
    else:
        single = cap_array(single, limit)
        size = min(limit, top * (single.size - 1)) + 1
    mean = frequency.mean_count
    total = np.zeros(size)
    power = np.ones(1)  # distribution of the sum of zero events
    for n in range(top + 1):
        if n:
            power = np.convolve(power, single)
            if limit is not None:
                power = cap_array(power, limit)
        total[: power.size] += poisson_probability(mean, n) * power
    tail = poisson_tail(mean, top)
    return _result(from_dense(total, tail), CompoundMethod.DIRECT, frequency, amount, limit, top)

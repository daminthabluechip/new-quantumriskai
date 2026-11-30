"""SYNTHETIC hazard inputs and independent references for E5 tests. No ADB values."""

import itertools
import math
from decimal import Decimal, localcontext

from quantumrisk.core import DiscretePMF, Duration, Rate
from quantumrisk.models.hazard import EventAmount, EventFrequency

ONE_YEAR = Duration(1)

# name -> {amount: probability}
SEVERITIES = {
    "one": {1: 1.0},
    "mix": {1: 0.5, 2: 0.3, 5: 0.2},
    "with_zero": {0: 0.4, 1: 0.35, 3: 0.25},
    "gaps": {2: 0.9, 7: 0.1},
}


def frequency(mean: float, source: str = "synthetic rate", synthetic: bool = True) -> EventFrequency:
    return EventFrequency(Rate(mean, ONE_YEAR), ONE_YEAR, source, synthetic)


def amount(table, source: str = "synthetic severity", synthetic: bool = True,
           quantity: str = "synthetic units") -> EventAmount:
    if isinstance(table, str):
        table = SEVERITIES[table]
    keys = sorted(table)
    return EventAmount(DiscretePMF(keys, [table[k] for k in keys]), quantity, source, synthetic)


# ---------- independent references ----------

def decimal_poisson(mean: float, count: int, digits: int = 80) -> Decimal:
    with localcontext() as context:
        context.prec = digits
        m = Decimal(mean)
        term = (-m).exp()
        for k in range(1, count + 1):
            term = term * m / k
        return +term


def decimal_tail(mean: float, n_max: int, extra: int = 400) -> float:
    """P(N > n_max), adding the terms in 80-digit arithmetic."""
    with localcontext() as context:
        context.prec = 80
        m = Decimal(mean)
        term = decimal_poisson(mean, n_max + 1)
        total = Decimal(0)
        for k in range(n_max + 1, n_max + 1 + extra):
            total += term
            term = term * m / (k + 1)
        return float(total)


def enumerate_compound(mean: float, table: dict, n_max: int, cap: int | None = None) -> dict[int, float]:
    """Every combination of up to n_max event amounts, one by one."""
    parts: dict[int, list[float]] = {}
    for n in range(n_max + 1):
        weight = math.exp(-mean) * mean**n / math.factorial(n)
        for combo in itertools.product(table.items(), repeat=n):
            total = sum(value for value, _ in combo)
            if cap is not None:
                total = min(total, cap)
            parts.setdefault(total, []).append(weight * math.prod(p for _, p in combo))
    return {total: math.fsum(values) for total, values in parts.items()}

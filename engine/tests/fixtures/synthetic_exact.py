"""SYNTHETIC two-bond models for E7 and a brute-force reference. No ADB values."""

import itertools
import math

import numpy as np

from fixtures.synthetic_contracts import XTS
from quantumrisk.analytics import Bond, BondPair
from quantumrisk.core import DiscretePMF, Duration, JointPMF, Money, Rate
from quantumrisk.models.dependence import CommonShockModel
from quantumrisk.models.hazard import EventAmount
from quantumrisk.models.term_state.joint_losses import SharedEventAmounts, additive_shock_losses, money_quantity

NAMES = ("A", "B")
TERM = Duration(1)
QUANTITY = money_quantity(XTS)


def shock(shared: float, first: float, second: float, source="synthetic rates", synthetic=True) -> CommonShockModel:
    return CommonShockModel.from_components(
        Rate(first, TERM), Rate(second, TERM), Rate(shared, TERM), TERM, source, synthetic
    )


def paying(table: dict, source="synthetic payouts", synthetic=True, quantity=QUANTITY) -> EventAmount:
    keys = sorted(table)
    return EventAmount(DiscretePMF(keys, [table[k] for k in keys]), quantity, source, synthetic)


def linked(table: dict, names=NAMES, source="synthetic shared payouts", synthetic=True) -> SharedEventAmounts:
    """``table`` maps (payout to first name, payout to second name) to a probability."""
    first = sorted({a for a, _ in table})
    second = sorted({b for _, b in table})
    grid = np.array([[table.get((a, b), 0.0) for b in second] for a in first])
    joint = JointPMF((np.array(first), np.array(second)), grid, names)
    return SharedEventAmounts(joint, QUANTITY, source, synthetic)


def money(amount: int) -> Money:
    return Money(amount, XTS)


def bond_pair(first: int, second: int, names=NAMES) -> BondPair:
    return BondPair(Bond(names[0], money(first)), Bond(names[1], money(second)))


# name -> (means (shared, own A, own B), own A payouts, own B payouts, shared payouts, caps)
MODELS = {
    "mixed": ((0.4, 0.5, 0.3), {1: 0.6, 3: 0.4}, {2: 1.0}, {(2, 1): 0.5, (4, 4): 0.3, (0, 2): 0.2}, (7, 5)),
    "tight caps": ((0.7, 0.2, 0.9), {2: 0.5, 5: 0.5}, {1: 0.3, 4: 0.7}, {(5, 4): 0.6, (1, 0): 0.4}, (3, 4)),
    "zero payouts": ((0.3, 0.6, 0.2), {0: 0.5, 2: 0.5}, {0: 0.2, 3: 0.8}, {(0, 0): 0.4, (3, 3): 0.6}, (9, 9)),
    "no shared": ((0.0, 0.8, 0.6), {1: 0.5, 2: 0.5}, {3: 1.0}, {(1, 1): 1.0}, (4, 6)),
    "only shared": ((1.1, 0.0, 0.0), {1: 1.0}, {1: 1.0}, {(2, 3): 0.7, (1, 0): 0.3}, (5, 5)),
}


def build(name: str, limits=(3, 3, 3), **changes):
    means, own_a, own_b, shared, caps = MODELS[name]
    arguments = {
        "model": shock(*means), "names": NAMES, "first_amount": paying(own_a), "second_amount": paying(own_b),
        "shared_amounts": linked(shared), "caps": (money(caps[0]), money(caps[1])),
        "first_count_limit": limits[0], "second_count_limit": limits[1], "shared_count_limit": limits[2],
    }
    return additive_shock_losses(**{**arguments, **changes})


def poisson(mean: float, n: int) -> float:
    return math.exp(-mean) * mean**n / math.factorial(n)


def enumerate_outcomes(means, own_a: dict, own_b: dict, shared: dict, limits):
    """Yield (probability, own A payouts, own B payouts, shared payout pairs) for every possible history."""
    mu0, mu1, mu2 = means
    for n1, n2, n0 in itertools.product(*(range(limit + 1) for limit in limits)):
        weight = poisson(mu1, n1) * poisson(mu2, n2) * poisson(mu0, n0)
        if weight == 0.0:
            continue
        for first in itertools.product(own_a.items(), repeat=n1):
            p_first = weight * math.prod(p for _, p in first)
            for second in itertools.product(own_b.items(), repeat=n2):
                p_second = p_first * math.prod(p for _, p in second)
                for both in itertools.product(shared.items(), repeat=n0):
                    yield (
                        p_second * math.prod(p for _, p in both),
                        [v for v, _ in first], [v for v, _ in second], [pair for pair, _ in both],
                    )


def brute_force(name: str, limits) -> np.ndarray:
    """Joint capped loss table, adding each history's payments one by one."""
    means, own_a, own_b, shared, caps = MODELS[name]
    parts: dict = {}
    for probability, first, second, both in enumerate_outcomes(means, own_a, own_b, shared, limits):
        a = min(sum(first) + sum(x for x, _ in both), caps[0])
        b = min(sum(second) + sum(y for _, y in both), caps[1])
        parts.setdefault((a, b), []).append(probability)
    table = np.zeros((caps[0] + 1, caps[1] + 1))
    for key, values in parts.items():
        table[key] = math.fsum(values)
    return table

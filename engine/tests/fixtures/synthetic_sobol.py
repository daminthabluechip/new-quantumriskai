"""SYNTHETIC helpers for E9 tests: a count-reading model and exact capped expectations."""

import itertools
import math

from fixtures.synthetic_exact import NAMES, linked, money, paying, poisson, shock
from fixtures.synthetic_monte_carlo import PROBLEM
from quantumrisk.engines.classical.samplers import ShockLossSampler
from quantumrisk.engines.classical.sobol import ScrambledSobolEstimator, combine_scramblings


def capped_probabilities(mean: float, limit: int) -> list[float]:
    """P(min(N, limit) = n) for n = 0 .. limit: everything above the limit sits on the limit."""
    below = [poisson(mean, n) for n in range(limit)]
    return below + [1.0 - math.fsum(below)]


def capped_expectation(means, own_a: dict, own_b: dict, shared: dict, caps, limits, threshold: int, principals):
    """Exact R1..R5 of the CAPPED model, enumerating every history. ``limits`` is (A, B, shared)."""
    mu0, mu1, mu2 = means
    totals = [[] for _ in range(5)]
    counts = [capped_probabilities(m, k) for m, k in zip((mu1, mu2, mu0), limits)]
    for n1, n2, n0 in itertools.product(*(range(k + 1) for k in limits)):
        weight = counts[0][n1] * counts[1][n2] * counts[2][n0]
        for first in itertools.product(own_a.items(), repeat=n1):
            for second in itertools.product(own_b.items(), repeat=n2):
                for both in itertools.product(shared.items(), repeat=n0):
                    p = weight * math.prod(q for _, q in first) * math.prod(q for _, q in second)
                    p *= math.prod(q for _, q in both)
                    a = min(sum(v for v, _ in first) + sum(x for (x, _), _ in both), caps[0])
                    b = min(sum(v for v, _ in second) + sum(y for (_, y), _ in both), caps[1])
                    values = (a + b, int(a > 0 and b > 0), int(a + b > threshold), max(a + b - threshold, 0),
                              int(a == principals[0] and b == principals[1]))
                    for slot, value in zip(totals, values):
                        slot.append(p * value)
    return tuple(math.fsum(slot) for slot in totals)


def counting_sampler(shared: float = 0.7, first: float = 1.1, second: float = 0.4) -> ShockLossSampler:
    """Payouts are certain and distinct, so L1 = nA + 100*nS and L2 = nB + 1000*nS reveal every count."""
    one = paying({1: 1.0})
    return ShockLossSampler(shock(shared, first, second), NAMES, one, one, linked({(100, 1000): 1.0}),
                            (money(10**6), money(10**6)))


def sobol_run(sampler, bonds, threshold, limits, samples=256, root_seed=1, replicate=0, problem_id=PROBLEM):
    return ScrambledSobolEstimator(limits).estimate(
        sampler, bonds, threshold, samples=samples, root_seed=root_seed, replicate=replicate, problem_id=problem_id
    )


def sobol_result(sampler, bonds, threshold, limits, samples=256, root_seed=1, scramblings=5, level=0.95):
    return combine_scramblings(
        [sobol_run(sampler, bonds, threshold, limits, samples, root_seed, i) for i in range(scramblings)], level
    )

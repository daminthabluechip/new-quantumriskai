"""Exact coverage of the E3 intervals (test plan §5, §8, §9): enumeration, no random numbers.

Coverage = total probability of all data sets whose interval contains the true value.
"""

import math

import numpy as np
import pytest
from scipy import stats

from fixtures.synthetic_distributions import SYN_A_BONDS, bond_pair
from quantumrisk.analytics import TargetId
from quantumrisk.analytics import intervals as iv
from quantumrisk.analytics.intervals import (
    BoundedCounts,
    Estimand,
    IidSummary,
    bounded_hit_interval,
    clopper_pearson_limits,
    hoeffding_interval,
    wilson_limits,
)

LEVELS = (0.90, 0.95, 0.99)
PROB = Estimand(TargetId.JOINT_ATTACHMENT, SYN_A_BONDS, "synthetic-coverage")
P_GRID = np.concatenate([[1e-9, 1e-6, 1e-4, 1e-3], np.linspace(0.005, 0.995, 199), [0.999, 1 - 1e-6]])


def binomial_coverage(limits_by_x: np.ndarray, n: int, p: float) -> float:
    x = np.arange(len(limits_by_x))
    weights = stats.binom.pmf(x, n, p)
    inside = (limits_by_x[:, 0] <= p) & (p <= limits_by_x[:, 1])
    return float(weights[inside].sum())


def table(limits, n: int, level: float, top: int | None = None) -> np.ndarray:
    return np.array([limits(x, n, level) for x in range((n if top is None else top) + 1)])


@pytest.mark.parametrize("level", LEVELS)
@pytest.mark.parametrize("n", [1, 10, 100, 1000])
def test_clopper_pearson_never_under_covers(n: int, level: float) -> None:
    limits = table(clopper_pearson_limits, n, level)
    for p in P_GRID:
        assert binomial_coverage(limits, n, float(p)) >= level - 1e-12, p


def test_clopper_pearson_never_under_covers_for_rare_events() -> None:
    n = 10_000
    limits = table(clopper_pearson_limits, n, 0.95, top=400)  # P(X > 400) is negligible for np <= 60
    worst = min(binomial_coverage(limits, n, expected / n) for expected in np.linspace(0.02, 60, 3000))
    assert worst >= 0.95 - 1e-12


def test_wilson_low_point_for_rare_events_is_real() -> None:
    # A documented property of Wilson, not a defect: just below the one-hit lower limit.
    limits = table(wilson_limits, 1000, 0.95, top=60)
    assert binomial_coverage(limits, 1000, 0.00017654637) == pytest.approx(0.838, abs=0.001)


@pytest.mark.parametrize(
    ("expected_hits", "cp", "wilson"),
    [(0.1, 0.995, 0.905), (0.17, 0.987, 0.844), (1, 0.981, 0.920), (5, 0.980, 0.961), (10, 0.976, 0.963),
     (100, 0.956, 0.950)],
)
def test_documented_coverage_table(expected_hits: float, cp: float, wilson: float) -> None:
    n = 10_000
    p = expected_hits / n
    assert binomial_coverage(table(clopper_pearson_limits, n, 0.95, top=500), n, p) == pytest.approx(cp, abs=1e-3)
    assert binomial_coverage(table(wilson_limits, n, 0.95, top=500), n, p) == pytest.approx(wilson, abs=1e-3)


def test_no_normal_approximation_interval_is_offered() -> None:
    assert not any(word in name.lower() for name in dir(iv) for word in ("wald", "normal_interval", "clt_interval"))
    assert {m.value for m in iv.IntervalMethod} == {
        "clopper_pearson", "wilson", "student_t_iid", "student_t_replicate", "hoeffding", "bounded_hit",
    }


# ---------- bounded methods: two-valued data (values 0 or 1, B = 1) ----------

def two_valued_summary(x: int, n: int) -> IidSummary:
    mean = x / n
    variance = None if n == 1 else n * mean * (1 - mean) / (n - 1)
    return IidSummary(n, mean, variance, x, float(x == n), float(x > 0), True)


@pytest.mark.parametrize("level", LEVELS)
@pytest.mark.parametrize("n", [1, 10, 50, 500])
@pytest.mark.parametrize("method", ["hoeffding", "bounded_hit"])
def test_bounded_methods_cover_two_valued_data(method: str, n: int, level: float) -> None:
    results = [
        hoeffding_interval(two_valued_summary(x, n), PROB, 1.0, level)
        if method == "hoeffding"
        else bounded_hit_interval(BoundedCounts(x, x, n), PROB, 1.0, level)
        for x in range(n + 1)
    ]
    limits = np.array([(r.ci_lower, r.ci_upper) for r in results])
    for p in P_GRID:
        assert binomial_coverage(limits, n, float(p)) >= level - 1e-12, p


# ---------- bounded methods: three-valued data {0, B/3, B} ----------

@pytest.mark.parametrize("level", LEVELS)
@pytest.mark.parametrize("n", [1, 3, 6, 12])
@pytest.mark.parametrize("probabilities", [(0.9, 0.09, 0.01), (0.5, 0.3, 0.2), (0.05, 0.9, 0.05), (0.2, 0.1, 0.7),
                                           (0.97, 0.0, 0.03), (0.4, 0.6, 0.0)])
def test_bounded_methods_cover_three_valued_data(probabilities, n: int, level: float) -> None:
    bound = 3.0
    estimand = Estimand(TargetId.EXPECTED_LOSS, bond_pair(2, 1), "synthetic-coverage")  # range [0, 3]
    p0, p1, p2 = probabilities
    truth = p1 * 1.0 + p2 * 3.0
    covered = {"hoeffding": 0.0, "bounded_hit": 0.0}
    total = 0.0
    for k1 in range(n + 1):
        for k2 in range(n + 1 - k1):
            k0 = n - k1 - k2
            weight = math.comb(n, k1) * math.comb(n - k1, k2) * p0**k0 * p1**k1 * p2**k2
            if weight == 0.0:
                continue
            total += weight
            values = [0.0] * k0 + [1.0] * k1 + [3.0] * k2
            intervals = {
                "hoeffding": hoeffding_interval(IidSummary.from_values(values), estimand, bound, level),
                "bounded_hit": bounded_hit_interval(BoundedCounts(k1 + k2, k2, n), estimand, bound, level),
            }
            for name, interval in intervals.items():
                if interval.ci_lower - 1e-12 <= truth <= interval.ci_upper + 1e-12:
                    covered[name] += weight
    assert total == pytest.approx(1.0)
    for name, value in covered.items():
        assert value >= level - 1e-12, name


# ---------- weighted terms with a defensive mixture ----------

@pytest.mark.parametrize("n", [1, 10, 100, 1000])
def test_bounded_hit_covers_weighted_terms(n: int) -> None:
    # Synthetic: target state has p = 0.02; proposal q = 0.25 p + 0.75 q_tail. The test (not the
    # engine) forms Y = f * w; B = s_f / 0.25 = 4. Draws that hit the target give Y = w1 < B.
    p1, alpha, tail_mass = 0.02, 0.25, 0.8
    q1 = alpha * p1 + (1 - alpha) * tail_mass
    assert p1 / q1 <= 1 / alpha
    limits = [bounded_hit_interval(BoundedCounts(k, 0, n), PROB, 4.0) for k in range(n + 1)]
    weights = stats.binom.pmf(np.arange(n + 1), n, q1)
    coverage = sum(w for w, r in zip(weights, limits, strict=True) if r.ci_lower <= p1 <= r.ci_upper)
    assert coverage >= 0.95

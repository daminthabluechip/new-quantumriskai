"""Independent checks of the E3 formulas (test plan §1). SYNTHETIC inputs only.

Primary oracles work from the definitions with the standard library only.
``scipy.stats`` is a second reference; it shares some numerical code with the
``scipy.special`` functions the engine uses.
"""

import math
from decimal import Decimal, getcontext

import numpy as np
import pytest
from scipy import stats

from fixtures.synthetic_distributions import SYN_A_BONDS, bond_pair
from quantumrisk.analytics import TargetId
from quantumrisk.analytics.intervals import (
    Estimand,
    IidSummary,
    ReplicateEstimates,
    clopper_pearson_limits,
    hoeffding_interval,
    replicate_interval,
    student_t_interval,
    wilson_limits,
)

LEVELS = (0.90, 0.95, 0.99)
Z = {0.90: 1.6448536269514722, 0.95: 1.959963984540054, 0.99: 2.5758293035489004}
FULL_GRID = [(x, n) for n in (1, 2, 5, 17, 50, 200) for x in range(n + 1)]
DEFINITION_GRID = FULL_GRID + [(0, 100), (3, 100), (0, 1000), (3, 1000)]


def binomial_pmf(k: int, n: int, p: float) -> float:
    if p <= 0.0:
        return float(k == 0)
    if p >= 1.0:
        return float(k == n)
    return math.exp(
        math.lgamma(n + 1) - math.lgamma(k + 1) - math.lgamma(n - k + 1) + k * math.log(p) + (n - k) * math.log1p(-p)
    )


def cdf(x: int, n: int, p: float) -> float:
    return math.fsum(binomial_pmf(k, n, p) for k in range(x + 1))


def bisect(still_below) -> float:
    low, high = 0.0, 1.0
    for _ in range(100):
        middle = (low + high) / 2
        if still_below(middle):
            low = middle
        else:
            high = middle
    return (low + high) / 2


@pytest.mark.parametrize("level", LEVELS)
def test_clopper_pearson_solves_its_defining_tail_equations(level: float) -> None:
    tail = (1 - level) / 2
    for x, n in DEFINITION_GRID:
        # lower: P(X >= x | p) = tail ; upper: P(X <= x | p) = tail
        lower = 0.0 if x == 0 else bisect(lambda p: 1 - cdf(x - 1, n, p) < tail)
        upper = 1.0 if x == n else bisect(lambda p: cdf(x, n, p) > tail)
        got = clopper_pearson_limits(x, n, level)
        assert got[0] == pytest.approx(lower, abs=1e-12), (x, n)
        assert got[1] == pytest.approx(upper, abs=1e-12), (x, n)


@pytest.mark.parametrize("level", LEVELS)
def test_wilson_limits_satisfy_the_score_equation(level: float) -> None:
    z = Z[level]
    for x, n in FULL_GRID + [(1, 10**6), (1, 10**12), (10**6 - 1, 10**6)]:
        proportion = x / n
        for limit in wilson_limits(x, n, level):
            left = (proportion - limit) ** 2
            right = z * z * limit * (1 - limit) / n
            assert left == pytest.approx(right, rel=1e-8, abs=1e-25), (x, n, limit)
        low, high = wilson_limits(x, n, level)
        assert low <= proportion <= high


@pytest.mark.parametrize("level", LEVELS)
@pytest.mark.parametrize(("limits", "method"), [(clopper_pearson_limits, "exact"), (wilson_limits, "wilson")])
def test_binomial_limits_match_scipy_stats(limits, method: str, level: float) -> None:
    for x, n in FULL_GRID:
        reference = stats.binomtest(x, n).proportion_ci(level, method=method)
        assert limits(x, n, level) == pytest.approx((reference.low, reference.high), abs=1e-12), (x, n)


# ---------- large n, high precision ----------

def decimal_cp_x1(n: int, tail: str = "0.025") -> tuple[float, float]:
    """Clopper-Pearson limits for one success, from the definitions in 60-digit arithmetic."""
    getcontext().prec = 60
    target = Decimal(tail)

    def power(q: Decimal) -> Decimal:
        return (q.ln() * n).exp()

    def solve(still_below) -> float:
        low, high = Decimal(0), Decimal(40) / Decimal(n)
        for _ in range(170):
            middle = (low + high) / 2
            if still_below(middle):
                low = middle
            else:
                high = middle
        return float((low + high) / 2)

    lower = solve(lambda p: 1 - power(1 - p) < target)  # P(X >= 1) = tail
    upper = solve(lambda p: power(1 - p) * (1 + n * p / (1 - p)) > target)  # P(X <= 1) = tail
    return lower, upper


@pytest.mark.parametrize(("n", "relative"), [(10**5, 1e-10), (10**6, 1e-10), (10**9, 1e-7)])
def test_large_n_one_success_against_high_precision(n: int, relative: float) -> None:
    lower, upper = decimal_cp_x1(n)
    got = clopper_pearson_limits(1, n)
    assert got[0] == pytest.approx(lower, rel=relative, abs=0)
    assert got[1] == pytest.approx(upper, rel=relative, abs=0)


@pytest.mark.parametrize("n", [10**6, 10**9, 10**12])
def test_large_n_zero_hits_against_high_precision(n: int) -> None:
    getcontext().prec = 60
    exact = float(1 - (Decimal("0.025").ln() / n).exp())
    assert clopper_pearson_limits(0, n)[1] == pytest.approx(exact, rel=1e-12, abs=0)


# ---------- Student-t ----------

def t_closed_form(degrees: int, q: float) -> float:
    if degrees == 1:
        return math.tan(math.pi * (q - 0.5))
    assert degrees == 2
    return (2 * q - 1) * math.sqrt(2 / (4 * q * (1 - q)))


AMOUNT = Estimand(TargetId.EXPECTED_LOSS, bond_pair(500_000, 500_000), "synthetic-oracle")


def replicates(values) -> ReplicateEstimates:
    return ReplicateEstimates(tuple(values), tuple((1, ("o", i)) for i in range(len(values))), ("h",) * len(values))


@pytest.mark.parametrize("level", LEVELS)
@pytest.mark.parametrize("values", [[500_000.0, 500_002.0], [500_000.0, 500_001.0, 500_005.0]], ids=["1 df", "2 df"])
def test_t_quantile_against_closed_forms(values, level: float) -> None:
    n = len(values)
    mean = sum(values) / n
    se = math.sqrt(sum((v - mean) ** 2 for v in values) / (n - 1) / n)
    expected = t_closed_form(n - 1, 1 - (1 - level) / 2) * se
    for result in (replicate_interval(replicates(values), AMOUNT, level),
                   student_t_interval(IidSummary.from_values(values), AMOUNT, level)):
        assert result.standard_error == pytest.approx(se, rel=1e-12)
        assert result.width / 2 == pytest.approx(expected, rel=1e-9)  # limits near 5e5 cost a few digits


@pytest.mark.parametrize("level", LEVELS)
@pytest.mark.parametrize("n", [2, 5, 10, 100, 10_000])
def test_student_t_against_scipy_stats(n: int, level: float) -> None:
    values = np.linspace(1000.0, 2000.0, n)
    result = student_t_interval(IidSummary.from_values(values), AMOUNT, level)
    mean = float(np.mean(values))
    se = float(np.std(values, ddof=1)) / math.sqrt(n)
    low, high = stats.t.interval(level, n - 1, loc=mean, scale=se)
    assert (result.ci_lower, result.ci_upper) == pytest.approx((max(low, 0.0), high), rel=1e-12)


# ---------- constant data summarised by the textbook one-pass formula ----------

def test_cancellation_in_a_one_pass_variance_does_not_create_an_interval() -> None:
    # (sum of squares - n * mean^2) / (n - 1) loses all accuracy for constant data and need not give 0.
    residues = []
    for value in (100_000.1, 300_000.7, 654_321.3, 999_999.9):
        for n in (3, 7, 1000):
            mean = sum([value] * n) / n
            residue = max((sum([value * value] * n) - n * mean * mean) / (n - 1), 0.0)
            residues.append(residue)
            result = student_t_interval(IidSummary(n, value, residue, n, value, value, False), AMOUNT)
            assert result.ci_lower is None and "identical" in result.reason, (value, n, residue)
    assert max(residues) > 0.0  # the inputs really do contain non-zero rounding residues


# ---------- Hoeffding ----------

@pytest.mark.parametrize("level", LEVELS)
@pytest.mark.parametrize("n", [1, 10, 100, 100_000])
def test_hoeffding_half_width_solves_the_inequality(n: int, level: float) -> None:
    bound = 160.0
    estimand = Estimand(TargetId.EXPECTED_LOSS, SYN_A_BONDS, "synthetic-oracle")
    summary = IidSummary(n, 0.0, None if n == 1 else 0.0, 0, 0.0, 0.0, True)
    upper = hoeffding_interval(summary, estimand, bound, level).ci_upper
    raw_half = None
    low, high = 0.0, 100 * bound
    for _ in range(200):  # solve 2 exp(-2 n h^2 / B^2) = alpha for h
        raw_half = (low + high) / 2
        if 2 * math.exp(-2 * n * raw_half**2 / bound**2) > 1 - level:
            low = raw_half
        else:
            high = raw_half
    assert upper == pytest.approx(min(raw_half, 160.0), rel=1e-10)

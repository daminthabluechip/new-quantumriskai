"""E5 against exact, enumerated and SciPy references (test plan §1, §2). SYNTHETIC inputs."""

import itertools
import math

import numpy as np
import pytest
from scipy import stats

from fixtures.synthetic_hazard import (
    SEVERITIES,
    amount,
    decimal_poisson,
    decimal_tail,
    enumerate_compound,
    frequency,
)
from quantumrisk.analytics import Bond, BondPair, LossDistribution, ResultStatus, TargetId, evaluate_distribution
from quantumrisk.core import Duration, JointPMF, Money, MoneyUnit, DiscretePMF
from quantumrisk.models.hazard import (
    compound_poisson_direct,
    compound_poisson_panjer,
    compound_poisson_panjer_capped,
    poisson_probability,
    poisson_tail,
    probability_at_least_one,
    smallest_count_limit,
    truncated_poisson,
)
from quantumrisk.models.term_state import cap_distribution, capped_convolution

MEANS = [1e-9, 0.03, 0.5, 1.0, 3.7, 12.0, 60.0, 200.0]


def as_dense(pmf, size: int) -> np.ndarray:
    result = np.zeros(max(size, int(pmf.support[-1]) + 1))
    result[pmf.support] = pmf.probabilities
    return result[:size]


# ---------- Poisson ----------

@pytest.mark.parametrize("mean", MEANS)
def test_poisson_pmf_against_exact_decimal_and_scipy(mean: float) -> None:
    for n in sorted({0, 1, 2, 5, int(mean), int(mean) + 1, int(mean + 5 * math.sqrt(mean)) + 3}):
        got = poisson_probability(mean, n)
        assert got == pytest.approx(float(decimal_poisson(mean, n)), rel=1e-10, abs=0), n
        assert got == pytest.approx(stats.poisson.pmf(n, mean), rel=1e-10, abs=0), n


def test_mean_zero_puts_all_mass_at_zero() -> None:
    assert truncated_poisson(0.0, 3).probabilities.tolist() == [1.0, 0.0, 0.0, 0.0]
    assert truncated_poisson(0.0, 0).omitted_mass == 0.0 and poisson_tail(0.0, 5) == 0.0


@pytest.mark.parametrize("mean", [1e-18, 1e-9, 0.2, 3.0, 50.0])
def test_probability_at_least_one_is_accurate_for_tiny_means(mean: float) -> None:
    exact = float(1 - decimal_poisson(mean, 0))
    assert probability_at_least_one(mean) == pytest.approx(exact, rel=1e-14, abs=0)


@pytest.mark.parametrize(
    ("mean", "n_max"),
    [(0.5, 0), (0.5, 5), (0.5, 20), (0.5, 40), (3.0, 1), (3.0, 3), (3.0, 30), (3.0, 60), (60.0, 10), (60.0, 59),
     (60.0, 60), (60.0, 150), (200.0, 100), (200.0, 199), (200.0, 400), (1e-9, 2)],
)
def test_tail_against_high_precision_including_tiny_tails(mean: float, n_max: int) -> None:
    exact = decimal_tail(mean, n_max, extra=700)
    assert poisson_tail(mean, n_max) == pytest.approx(exact, rel=1e-10, abs=0)


def test_tiny_tails_are_far_below_rounding_and_still_positive() -> None:
    assert 0.0 < poisson_tail(0.5, 20) < 1e-24
    assert poisson_tail(0.5, 5000) > 0.0  # too small to store, yet not reported as zero


@pytest.mark.parametrize("mean", [0.1, 4.0, 90.0])
def test_tail_decreases_as_the_limit_grows(mean: float) -> None:
    tails = [poisson_tail(mean, n) for n in range(0, 150)]
    assert all(later <= earlier for earlier, later in zip(tails, tails[1:]))
    assert tails[40] == pytest.approx(stats.poisson.sf(40, mean), rel=1e-9, abs=0)


@pytest.mark.parametrize("mean", [0.0, 0.3, 7.0, 100.0, 200.0])
def test_truncated_counts_normalise_up_to_the_mean_limit(mean: float) -> None:
    for n_max in (0, int(mean), int(mean) + 80):
        pmf = truncated_poisson(mean, n_max)
        assert math.fsum([*pmf.probabilities.tolist(), pmf.omitted_mass]) == pytest.approx(1.0, abs=1e-12)


@pytest.mark.parametrize("mean", [0.5, 3.0, 40.0])
@pytest.mark.parametrize("tolerance", [0.5, 1e-6, 1e-15, 1e-30])
def test_smallest_count_limit(mean: float, tolerance: float) -> None:
    n = smallest_count_limit(mean, tolerance)
    assert decimal_tail(mean, n) <= tolerance * (1 + 1e-9)
    assert n == 0 or decimal_tail(mean, n - 1) > tolerance


# ---------- compound Poisson against event-level enumeration ----------

# Enumeration stops at 9 events, so the means must be small enough for that to be negligible.
ENUMERATION_MEANS = (0.02, 0.1, 0.2)
COMPOUND_CASES = [(m, name) for m in ENUMERATION_MEANS for name in SEVERITIES]


def test_nine_events_are_enough_for_the_enumeration_reference() -> None:
    for mean in ENUMERATION_MEANS:
        assert decimal_tail(mean, 9) < 1e-13  # well inside the 1e-12 comparison tolerance


@pytest.mark.parametrize(("mean", "name"), COMPOUND_CASES)
def test_direct_panjer_and_enumeration_agree(mean: float, name: str) -> None:
    table, n_max, size = SEVERITIES[name], 9, 15
    brute = enumerate_compound(mean, table, n_max)
    expected = np.array([brute.get(s, 0.0) for s in range(size)])
    direct = compound_poisson_direct(frequency(mean), amount(name), n_max, None).distribution
    panjer = compound_poisson_panjer(frequency(mean), amount(name), size - 1).distribution
    np.testing.assert_allclose(as_dense(direct, size), expected, rtol=0, atol=1e-12)
    np.testing.assert_allclose(as_dense(panjer, size), expected, rtol=0, atol=1e-12)


@pytest.mark.parametrize("name", SEVERITIES)
@pytest.mark.parametrize("mean", [1.5, 8.0, 40.0])
def test_direct_and_panjer_agree_for_larger_means(mean: float, name: str) -> None:
    n_max = smallest_count_limit(mean, 1e-18)
    direct = compound_poisson_direct(frequency(mean), amount(name), n_max, None).distribution
    size = min(600, direct.support.size)
    panjer = compound_poisson_panjer(frequency(mean), amount(name), size - 1).distribution
    np.testing.assert_allclose(as_dense(panjer, size), as_dense(direct, size), rtol=1e-10, atol=1e-15)


@pytest.mark.parametrize("name", SEVERITIES)
@pytest.mark.parametrize("mean", [0.3, 4.0, 25.0])
def test_compound_moments(mean: float, name: str) -> None:
    table = SEVERITIES[name]
    result = compound_poisson_panjer(frequency(mean), amount(name), 1500).distribution
    values, p = result.support.astype(float), result.probabilities
    first = math.fsum((values * p).tolist())
    second = math.fsum((values**2 * p).tolist())
    assert first == pytest.approx(mean * sum(v * q for v, q in table.items()), rel=1e-10)
    assert second - first**2 == pytest.approx(mean * sum(v * v * q for v, q in table.items()), rel=1e-9)


@pytest.mark.parametrize("k", [1, 4])
def test_constant_amount_gives_a_scaled_poisson(k: int) -> None:
    result = compound_poisson_panjer(frequency(2.5), amount({k: 1.0}), 30 * k).distribution
    for s, p in zip(result.support.tolist(), result.probabilities.tolist()):
        expected = stats.poisson.pmf(s // k, 2.5) if s % k == 0 else 0.0
        assert p == pytest.approx(expected, rel=1e-11, abs=1e-300)


def test_zero_or_one_amounts_thin_the_poisson() -> None:
    result = compound_poisson_panjer(frequency(5.0), amount({0: 0.7, 1: 0.3}), 40).distribution
    np.testing.assert_allclose(result.probabilities, stats.poisson.pmf(np.arange(41), 1.5), rtol=1e-11, atol=1e-18)


def test_no_events_or_only_zero_amounts_give_a_certain_zero_with_nothing_omitted() -> None:
    for result in (compound_poisson_panjer(frequency(0.0), amount("mix"), 4),
                   compound_poisson_panjer(frequency(3.0), amount({0: 1.0}), 4)):
        assert result.distribution.probabilities.tolist() == [1.0, 0.0, 0.0, 0.0, 0.0]
        assert result.distribution.omitted_mass == 0.0


# ---------- truncation ----------

@pytest.mark.parametrize("cap", [None, 6])
def test_direct_omitted_mass_is_the_count_tail_and_brackets_the_truth(cap) -> None:
    freq, sev = frequency(2.0), amount("mix")
    full = compound_poisson_direct(freq, sev, 40, cap).distribution
    for n_max in (0, 1, 3, 6, 10):
        part = compound_poisson_direct(freq, sev, n_max, cap).distribution
        assert part.omitted_mass == poisson_tail(2.0, n_max)
        size = part.support.size
        gap = as_dense(full, size) - as_dense(part, size)
        assert gap.min() >= -1e-14 and gap.max() <= part.omitted_mass + 1e-14


@pytest.mark.parametrize("method", ["direct", "panjer"])
def test_a_truncated_result_is_never_final_in_e2_even_with_a_tail_below_rounding(method: str) -> None:
    freq, sev = frequency(0.001), amount("one")
    result = (compound_poisson_direct(freq, sev, 12, None) if method == "direct"
              else compound_poisson_panjer(freq, sev, 12))
    pmf = result.distribution
    assert 1.0 - pmf.represented_mass <= 4 * np.finfo(float).eps  # the sum alone looks complete
    assert pmf.omitted_mass > 0.0
    unit = MoneyUnit("XTS", __import__("decimal").Decimal("1"))
    joint = JointPMF((pmf.support, np.array([0])), pmf.probabilities.reshape(-1, 1), ("A", "B"),
                     pmf.omitted_mass)
    dist = LossDistribution(joint, unit, Duration(1), source="synthetic compound", synthetic=True)
    report = evaluate_distribution(dist, BondPair(Bond("A", Money(100, unit)), Bond("B", Money(1, unit))))
    assert report.result(TargetId.EXPECTED_LOSS).status is ResultStatus.BOUNDED


# ---------- capped ----------

def pmf_of(table: dict, omitted: float = 0.0) -> DiscretePMF:
    keys = sorted(table)
    return DiscretePMF(keys, [table[k] * (1 - omitted) for k in keys], omitted)


@pytest.mark.parametrize("cap", [0, 1, 4, 6, 9, 100])
@pytest.mark.parametrize(("left", "right"), list(itertools.combinations(SEVERITIES, 2)))
def test_capped_convolution_against_enumeration_of_pairs(left: str, right: str, cap: int) -> None:
    result = capped_convolution(pmf_of(SEVERITIES[left]), pmf_of(SEVERITIES[right]), cap)
    brute: dict[int, float] = {}
    for (a, p), (b, q) in itertools.product(SEVERITIES[left].items(), SEVERITIES[right].items()):
        brute[min(a + b, cap)] = brute.get(min(a + b, cap), 0.0) + p * q
    for s in range(result.support.size):
        assert result.probability_of(s) == pytest.approx(brute.get(s, 0.0), abs=1e-14)
    assert max(brute) <= int(result.support[-1])


@pytest.mark.parametrize("cap", [1, 5, 8])
def test_capped_convolution_is_associative_and_equals_terminal_capping(cap: int) -> None:
    a, b, c = (pmf_of(SEVERITIES[n]) for n in ("mix", "with_zero", "gaps"))
    left = capped_convolution(capped_convolution(a, b, cap), c, cap)
    right = capped_convolution(a, capped_convolution(b, c, cap), cap)
    at_the_end = cap_distribution(capped_convolution(capped_convolution(a, b, 1000), c, 1000), cap)
    for other in (right, at_the_end):
        np.testing.assert_allclose(as_dense(left, cap + 1), as_dense(other, cap + 1), rtol=0, atol=1e-14)


def test_omitted_masses_combine() -> None:
    result = capped_convolution(pmf_of({1: 1.0}, 0.1), pmf_of({2: 1.0}, 0.2), 10)
    assert result.omitted_mass == pytest.approx(0.28, abs=1e-15)
    assert result.probability_of(3) == pytest.approx(0.72, abs=1e-15)
    assert cap_distribution(pmf_of({1: 0.5, 9: 0.5}, 0.25), 3).omitted_mass == 0.25


@pytest.mark.parametrize("cap", [0, 1, 4, 8])
@pytest.mark.parametrize("name", SEVERITIES)
def test_capped_direct_panjer_and_enumeration_agree(name: str, cap: int) -> None:
    mean = ENUMERATION_MEANS[-1]
    brute = enumerate_compound(mean, SEVERITIES[name], 9, cap)
    expected = np.array([brute.get(s, 0.0) for s in range(cap + 1)])
    direct = compound_poisson_direct(frequency(mean), amount(name), 9, cap).distribution
    panjer = compound_poisson_panjer_capped(frequency(mean), amount(name), cap).distribution
    np.testing.assert_allclose(as_dense(direct, cap + 1), expected, rtol=0, atol=1e-12)
    np.testing.assert_allclose(as_dense(panjer, cap + 1), expected, rtol=0, atol=1e-12)
    assert panjer.omitted_mass == 0.0


def test_a_tiny_probability_at_the_cap_is_accurate_only_by_the_direct_method() -> None:
    # Severity always 1 and cap 20: the true probability at the cap is P(N > 19), about 4e-39.
    freq, sev = frequency(0.1), amount("one")
    truth = decimal_tail(0.1, 19)
    assert truth < 1e-35
    direct = compound_poisson_direct(freq, sev, 60, 20).distribution
    assert direct.probability_of(20) == pytest.approx(truth, rel=1e-10, abs=0)
    panjer = compound_poisson_panjer_capped(freq, sev, 20)
    assert any("few or no correct digits" in w for w in panjer.warnings)
    assert panjer.distribution.probability_of(20) != pytest.approx(truth, rel=0.5, abs=0)


def test_an_ordinary_cap_probability_carries_no_warning() -> None:
    assert compound_poisson_panjer_capped(frequency(2.0), amount("mix"), 5).warnings == ()


# ---------- at the supported limit ----------

@pytest.mark.parametrize("name", SEVERITIES)
def test_all_methods_stay_normalised_and_agree_at_the_mean_limit(name: str) -> None:
    freq, sev = frequency(200.0), amount(name)
    cap = 400
    direct = compound_poisson_direct(freq, sev, 420, cap)
    panjer = compound_poisson_panjer(freq, sev, 3000)
    capped = compound_poisson_panjer_capped(freq, sev, cap)
    for result in (direct, panjer, capped):
        pmf = result.distribution
        assert math.fsum([*pmf.probabilities.tolist(), pmf.omitted_mass]) == pytest.approx(1.0, abs=1e-12)
    assert direct.distribution.omitted_mass < 1e-30
    np.testing.assert_allclose(
        as_dense(capped.distribution, cap + 1), as_dense(direct.distribution, cap + 1), rtol=0, atol=1e-12
    )

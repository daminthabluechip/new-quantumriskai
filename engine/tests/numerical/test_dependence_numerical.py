"""E6 against enumeration, closed forms and SciPy (test plan §1, §2). SYNTHETIC rates."""

import math
from decimal import Decimal, localcontext

import numpy as np
import pytest
from scipy import stats

from quantumrisk.analytics import Bond, BondPair, LossDistribution, ResultStatus, TargetId, evaluate_distribution
from quantumrisk.core import DiscretePMF, Duration, JointPMF, Money, MoneyUnit, Rate
from quantumrisk.models.dependence import (
    CommonShockModel,
    independent_joint,
    joint_counts,
    split_rate,
    superpose,
    with_shared_keeping_marginals,
    without_shared_events,
)
from quantumrisk.models.hazard import poisson_tail, truncated_poisson

TERM = Duration(1)
NAMES = ("A", "B")
# (shared, first own, second own), synthetic means
CASES = [(0.3, 0.5, 0.8), (0.0, 1.2, 0.4), (2.0, 0.0, 0.0), (0.7, 0.0, 1.1), (1.5, 0.9, 0.0), (0.001, 0.002, 0.004),
         (4.0, 3.0, 6.0)]


def model(shared: float, first: float, second: float, **labels) -> CommonShockModel:
    settings = {"source": "synthetic shock rates", "synthetic": True, **labels}
    return CommonShockModel.from_components(
        Rate(first, TERM), Rate(second, TERM), Rate(shared, TERM), TERM, **settings
    )


# ---------- reference: enumeration of (M0, M1, M2) in 80-digit arithmetic ----------

def decimal_pmf(mean: float, top: int) -> list[Decimal]:
    m = Decimal(mean)
    values = [(-m).exp()]
    for k in range(1, top + 1):
        values.append(values[-1] * m / k)
    return values


def enumerate_joint(shared: float, first: float, second: float, top: int) -> dict[tuple[int, int], Decimal]:
    """Joint probabilities for all N1, N2 built from M0, M1, M2 each up to ``top``."""
    with localcontext() as context:
        context.prec = 80
        p0, p1, p2 = (decimal_pmf(m, top) for m in (shared, first, second))
        table: dict[tuple[int, int], Decimal] = {}
        for k in range(top + 1):
            for i in range(top + 1):
                left = p0[k] * p1[i]
                for j in range(top + 1):
                    key = (k + i, k + j)
                    table[key] = table.get(key, Decimal(0)) + left * p2[j]
        return table


@pytest.fixture(scope="module")
def references():
    cache: dict = {}

    def get(case, top=45):
        if (case, top) not in cache:
            cache[(case, top)] = enumerate_joint(*case, top)
        return cache[(case, top)]

    return get


@pytest.mark.parametrize(("a_max", "b_max"), [(0, 0), (3, 3), (2, 7), (7, 2), (10, 10)])
@pytest.mark.parametrize("case", CASES, ids=str)
def test_joint_probabilities_against_enumeration(case, a_max, b_max, references) -> None:
    exact = references(case)
    table = joint_counts(model(*case), NAMES, a_max, b_max).joint.probabilities
    assert table.shape == (a_max + 1, b_max + 1)
    for a in range(a_max + 1):
        for b in range(b_max + 1):
            assert table[a, b] == pytest.approx(float(exact.get((a, b), 0)), rel=1e-10, abs=0), (a, b)


@pytest.mark.parametrize(("a_max", "b_max"), [(0, 0), (2, 7), (7, 2), (12, 12), (25, 25), (30, 8)])
@pytest.mark.parametrize("case", CASES, ids=str)
def test_omitted_mass_against_enumeration_including_tiny_values(case, a_max, b_max, references) -> None:
    exact = references(case, 70)
    with localcontext() as context:
        context.prec = 80
        outside = sum((p for (a, b), p in exact.items() if a > a_max or b > b_max), Decimal(0))
    got = joint_counts(model(*case), NAMES, a_max, b_max).joint.omitted_mass
    assert got == pytest.approx(float(outside), rel=1e-10, abs=0)


def test_tiny_omitted_mass_stays_positive_and_zero_rates_omit_nothing() -> None:
    tiny = joint_counts(model(0.001, 0.002, 0.004), NAMES, 25, 25).joint
    assert 0.0 < tiny.omitted_mass < 1e-50
    assert joint_counts(model(0.001, 0.002, 0.004), NAMES, 600, 600).joint.omitted_mass > 0.0
    assert joint_counts(model(0.0, 0.0, 0.5), NAMES, 0, 600).joint.omitted_mass > 0.0
    nothing = joint_counts(model(0.0, 0.0, 0.0), NAMES, 2, 2).joint
    assert nothing.omitted_mass == 0.0 and nothing.probabilities[0, 0] == 1.0


@pytest.mark.parametrize("case", CASES, ids=str)
def test_marginals_are_poisson_with_the_total_means(case) -> None:
    shared, first, second = case
    table = joint_counts(model(*case), NAMES, 80, 80).joint.probabilities
    counts = np.arange(30)
    np.testing.assert_allclose(table.sum(axis=1)[:30], stats.poisson.pmf(counts, shared + first), rtol=0, atol=1e-12)
    np.testing.assert_allclose(table.sum(axis=0)[:30], stats.poisson.pmf(counts, shared + second), rtol=0, atol=1e-12)


@pytest.mark.parametrize("case", CASES, ids=str)
def test_covariance_equals_the_shared_mean(case) -> None:
    result = joint_counts(model(*case), NAMES, 90, 90)
    table = result.joint.probabilities
    values = np.arange(91.0)
    mean_a, mean_b = float(table.sum(axis=1) @ values), float(table.sum(axis=0) @ values)
    covariance = float(values @ table @ values) - mean_a * mean_b
    assert covariance == pytest.approx(case[0], abs=1e-10)
    assert result.covariance == case[0]
    assert result.marginal_means == pytest.approx((case[0] + case[1], case[0] + case[2]))


@pytest.mark.parametrize("case", CASES, ids=str)
def test_closed_forms_for_zero_and_joint_occurrence(case) -> None:
    shared, first, second = case
    table = joint_counts(model(*case), NAMES, 90, 90).joint.probabilities
    none = math.exp(-(shared + first + second))
    assert table[0, 0] == pytest.approx(none, rel=1e-12)
    both = 1 - math.exp(-(shared + first)) - math.exp(-(shared + second)) + none
    assert float(table[1:, 1:].sum()) == pytest.approx(both, abs=1e-12)


@pytest.mark.parametrize(("first", "second"), [(0.5, 0.8), (3.0, 0.1), (0.0, 2.0)])
def test_without_a_shared_rate_the_joint_is_the_product(first: float, second: float) -> None:
    joint = joint_counts(model(0.0, first, second), NAMES, 12, 15).joint
    product = independent_joint(truncated_poisson(first, 12), truncated_poisson(second, 15), NAMES)
    np.testing.assert_allclose(joint.probabilities, product.probabilities, rtol=1e-12, atol=1e-300)
    assert joint.omitted_mass == pytest.approx(product.omitted_mass, rel=1e-10)


def test_with_only_shared_events_the_two_counts_are_equal() -> None:
    table = joint_counts(model(2.0, 0.0, 0.0), NAMES, 8, 8).joint.probabilities
    np.testing.assert_array_equal(table, np.diag(np.diag(table)))
    np.testing.assert_allclose(np.diag(table), stats.poisson.pmf(np.arange(9), 2.0), rtol=1e-12)


def test_normalisation_at_the_mean_limit() -> None:
    for case in [(100.0, 100.0, 100.0), (200.0, 0.0, 0.0), (0.0, 200.0, 200.0)]:
        for limit in (150, 250, 320):
            joint = joint_counts(model(*case), NAMES, limit, limit).joint
            total = math.fsum([*joint.probabilities.ravel().tolist(), joint.omitted_mass])
            assert total == pytest.approx(1.0, abs=1e-12)


# ---------- product and thinning ----------

def test_independent_product_and_combined_omitted_mass() -> None:
    first = DiscretePMF([0, 2], [0.6, 0.3], 0.1)
    second = DiscretePMF([1, 5, 9], [0.4, 0.2, 0.2], 0.2)
    joint = independent_joint(first, second, NAMES)
    np.testing.assert_allclose(joint.probabilities, [[0.24, 0.12, 0.12], [0.12, 0.06, 0.06]], rtol=1e-15)
    assert joint.omitted_mass == pytest.approx(0.28, abs=1e-15)
    assert joint.axes[1].tolist() == [1, 5, 9]


@pytest.mark.parametrize("share", [0.0, 0.25, 0.5, 0.9, 1.0])
def test_split_streams_add_back_and_match_marking_each_event(share: float) -> None:
    total = Rate(2.4, TERM)
    marked, unmarked = split_rate(total, share)
    assert marked.value == pytest.approx(2.4 * share) and marked.value + unmarked.value == pytest.approx(2.4)
    # Reference: N ~ Poisson(2.4), each event marked independently (binomial thinning).
    counts = truncated_poisson(2.4, 40)
    for a in range(5):
        for b in range(5):
            by_marking = counts.probability_of(a + b) * math.comb(a + b, a) * share**a * (1 - share) ** b
            product = (truncated_poisson(marked.value, 10).probability_of(a)
                       * truncated_poisson(unmarked.value, 10).probability_of(b))
            assert product == pytest.approx(by_marking, rel=1e-12, abs=1e-300)


def test_superposition_equals_the_distribution_of_the_sum() -> None:
    total = superpose(Rate(0.4, TERM), Rate(1.1, TERM), Rate(0.0, TERM))
    assert total.value == pytest.approx(1.5)
    first, second = truncated_poisson(0.4, 25), truncated_poisson(1.1, 25)
    for n in range(12):
        summed = sum(first.probability_of(k) * second.probability_of(n - k) for k in range(n + 1))
        assert truncated_poisson(total.value, 25).probability_of(n) == pytest.approx(summed, rel=1e-12)


# ---------- dependence changes the joint behaviour, not the marginals ----------

def as_stand_in_losses(result) -> tuple:
    """Counts used as SYNTHETIC stand-in losses, only to exercise E2. A count is not a loss."""
    unit = MoneyUnit("XTS", Decimal("1"))
    joint = result.joint
    dist = LossDistribution(
        JointPMF(joint.axes, joint.probabilities, joint.names, joint.omitted_mass), unit, TERM,
        source="synthetic counts as stand-in losses", synthetic=True,
    )
    top_a, top_b = result.limits
    return dist, BondPair(Bond("A", Money(top_a, unit)), Bond("B", Money(top_b, unit)))


def test_preserved_marginals_keep_expected_sums_while_joint_occurrence_changes() -> None:
    base = model(0.0, 1.0, 1.5)
    values = []
    for shared in (0.0, 0.25, 0.5, 0.75, 1.0):
        changed = with_shared_keeping_marginals(base, Rate(shared, TERM))
        result = joint_counts(changed, NAMES, 40, 40)
        report = evaluate_distribution(*as_stand_in_losses(result))
        table = result.joint.probabilities
        values.append((
            report.result(TargetId.EXPECTED_LOSS).lower,
            report.result(TargetId.JOINT_ATTACHMENT).lower,
            table.sum(axis=1), table.sum(axis=0),
            float(table.sum(axis=1) @ np.arange(41.0) ** 2 + table.sum(axis=0) @ np.sqrt(np.arange(41.0))),
        ))
    first = values[0]
    for expected_sum, _, marginal_a, marginal_b, mixed in values[1:]:
        assert expected_sum == pytest.approx(first[0], abs=1e-10)
        np.testing.assert_allclose(marginal_a, first[2], rtol=0, atol=1e-13)
        np.testing.assert_allclose(marginal_b, first[3], rtol=0, atol=1e-13)
        assert mixed == pytest.approx(first[4], abs=1e-10)
    both = [v[1] for v in values]
    assert all(later > earlier + 0.01 for earlier, later in zip(both, both[1:]))


def test_removing_shared_events_keeps_marginals_and_removes_covariance() -> None:
    base = model(0.6, 0.4, 0.9)
    independent = without_shared_events(base)
    assert independent.covariance == 0.0 and independent.marginal_means == pytest.approx((1.0, 1.5), rel=1e-15)
    a, b = (joint_counts(m, NAMES, 30, 30).joint.probabilities for m in (base, independent))
    np.testing.assert_allclose(a.sum(axis=1), b.sum(axis=1), rtol=0, atol=1e-13)
    assert a[0, 0] > b[0, 0]


def test_a_truncated_joint_is_bounded_in_e2() -> None:
    result = joint_counts(model(0.001, 0.001, 0.001), NAMES, 12, 12)
    assert poisson_tail(0.002, 12) > 0 and result.joint.omitted_mass > 0
    report = evaluate_distribution(*as_stand_in_losses(result))
    assert report.result(TargetId.EXPECTED_LOSS).status is ResultStatus.BOUNDED

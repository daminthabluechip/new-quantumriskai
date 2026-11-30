"""Consistency identities (E2 test plan §7). SYNTHETIC data only."""

import numpy as np
import pytest

from conftest import SEEDS
from fixtures.synthetic_distributions import (
    SYN_A_BONDS,
    SYN_B_BONDS,
    XTS,
    XTS_CENT,
    bond_pair,
    distribution,
    syn_a,
    syn_b,
)
from quantumrisk.analytics import ResultStatus, TargetId, evaluate_distribution, exceedance, stop_loss
from quantumrisk.core import Money, SeedManager

R1, R2, R3, R4, R5 = TargetId


def values(dist, bonds, t: int, unit=XTS) -> dict:
    report = evaluate_distribution(dist, bonds, Money(t, unit))
    assert all(r.status is ResultStatus.EVALUATED for r in report.results)
    return {target: report.result(target).value for target in TargetId}


def random_table(rng):
    s1 = sorted({0, 9, *map(int, rng.integers(0, 10, size=4))})
    s2 = sorted({0, 7, *map(int, rng.integers(0, 8, size=4))})
    weights = rng.random((len(s1), len(s2))) + 1e-3
    return s1, s2, weights / weights.sum()


def cases():
    yield syn_a(), SYN_A_BONDS
    for name in ("independent", "comonotone", "exclusive"):
        yield syn_b(name), SYN_B_BONDS
    for seed in SEEDS:
        s1, s2, table = random_table(SeedManager(seed).generator("e2-properties"))
        yield distribution(s1, s2, table), bond_pair(9, 7)


@pytest.mark.parametrize("index", range(len(list(cases()))))
def test_identities(index: int) -> None:
    dist, bonds = list(cases())[index]
    maximum = bonds.max_loss_counts
    thresholds = sorted({0, 1, maximum // 3, maximum // 2, maximum - 1, maximum, maximum + 3})
    previous = None
    for t in thresholds:
        v = values(dist, bonds, t)
        assert v[R5] <= v[R2] + 1e-12  # F-M7a
        if t <= maximum:
            assert v[R4] <= (maximum - t) * v[R3] + 1e-9  # F-M7b
        assert 0 <= v[R2] <= 1 and 0 <= v[R3] <= 1 and 0 <= v[R5] <= 1  # F-M7g
        assert 0 <= v[R1] <= maximum and 0 <= v[R4] <= max(maximum - t, 0) + 1e-9
        if previous is not None:
            assert v[R3] <= previous[R3] + 1e-12 and v[R4] <= previous[R4] + 1e-9  # F-M7e
        previous = v
    assert values(dist, bonds, 0)[R4] == pytest.approx(values(dist, bonds, 0)[R1], rel=1e-12)  # F-M7d


@pytest.mark.parametrize("index", range(len(list(cases()))))
def test_expected_loss_equals_sum_of_marginal_expectations(index: int) -> None:
    dist, bonds = list(cases())[index]
    marginals = [dist.joint.marginal(name) for name in bonds.names]
    expected = sum(float(np.dot(m.support, m.probabilities)) for m in marginals)
    assert values(dist, bonds, 0)[R1] == pytest.approx(expected, rel=1e-12)  # F-M7f


def test_stop_loss_is_the_sum_of_the_exceedance_curve_for_every_threshold() -> None:
    maximum = SYN_A_BONDS.max_loss_counts
    curve = [exceedance(syn_a(), SYN_A_BONDS, Money(t, XTS)).value for t in range(maximum)]
    for t in range(maximum + 1):
        expected = sum(curve[t:])
        assert stop_loss(syn_a(), SYN_A_BONDS, Money(t, XTS)).value == pytest.approx(expected, abs=1e-9)  # F-M7c


@pytest.mark.parametrize("seed", SEEDS)
def test_swapping_bond_order_leaves_results_unchanged(seed: int) -> None:
    s1, s2, table = random_table(SeedManager(seed).generator("e2-symmetry"))
    forward = values(distribution(s1, s2, table), bond_pair(9, 7), 8)
    swapped_dist = distribution(s2, s1, table.T, names=("B", "A"))
    swapped_bonds = bond_pair(7, 9, names=("B", "A"))
    backward = values(swapped_dist, swapped_bonds, 8)
    assert backward == pytest.approx(forward, rel=1e-12)


@pytest.mark.parametrize("seed", SEEDS)
def test_finer_unit_scales_amounts_only(seed: int) -> None:
    s1, s2, table = random_table(SeedManager(seed).generator("e2-units"))
    coarse = values(distribution(s1, s2, table), bond_pair(9, 7), 8)
    fine = values(
        distribution([100 * a for a in s1], [100 * b for b in s2], table, unit=XTS_CENT),
        bond_pair(900, 700, unit=XTS_CENT),
        800,
        unit=XTS_CENT,
    )
    for target in (R2, R3, R5):
        assert fine[target] == pytest.approx(coarse[target], abs=1e-12)
    for target in (R1, R4):
        assert fine[target] == pytest.approx(100 * coarse[target], rel=1e-12)


@pytest.mark.parametrize("seed", SEEDS)
def test_mixture_linearity(seed: int) -> None:
    rng = SeedManager(seed).generator("e2-mixture")
    s1, s2 = [0, 3, 9], [0, 2, 7]
    first = rng.random((3, 3))
    first /= first.sum()
    second = rng.random((3, 3))
    second /= second.sum()
    weight = float(rng.random())
    bonds = bond_pair(9, 7)
    a = values(distribution(s1, s2, first), bonds, 6)
    b = values(distribution(s1, s2, second), bonds, 6)
    mixed = values(distribution(s1, s2, weight * first + (1 - weight) * second), bonds, 6)
    for target in TargetId:
        assert mixed[target] == pytest.approx(weight * a[target] + (1 - weight) * b[target], rel=1e-10, abs=1e-12)

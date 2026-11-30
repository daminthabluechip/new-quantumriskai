"""Randomised cross-check against an independent brute-force oracle (E2 test plan §8).

The oracle below uses only plain Python loops, ``fractions.Fraction`` and
Python integers, and applies the specification's five definitions directly. It
imports nothing from ``quantumrisk.analytics``. All data are SYNTHETIC.
"""

from fractions import Fraction

import numpy as np
import pytest

from conftest import SEEDS
from fixtures.synthetic_distributions import XTS, bond_pair, distribution
from quantumrisk.analytics import (
    LossDistribution,
    LossOutcomes,
    ResultStatus,
    TargetId,
    evaluate_distribution,
    evaluate_pointwise,
)
from quantumrisk.core import Duration, JointPMF, Money, NumericalTolerances, SeedManager

TABLES_PER_SEED = 60
R1, R2, R3, R4, R5 = TargetId


def oracle(atoms: list[tuple[int, int, Fraction]], p1: int, p2: int, t: int) -> dict:
    """Brute force over (l1, l2, probability) atoms."""
    out = {"R1": Fraction(0), "R2": Fraction(0), "R3": Fraction(0), "R4": Fraction(0), "R5": Fraction(0)}
    for l1, l2, p in atoms:
        total = l1 + l2
        out["R1"] += p * total
        if l1 > 0 and l2 > 0:
            out["R2"] += p
        if total > t:
            out["R3"] += p
        if total - t > 0:
            out["R4"] += p * (total - t)
        if l1 == p1 and l2 == p2:
            out["R5"] += p
    return out


ORACLE_KEY = {R1: "R1", R2: "R2", R3: "R3", R4: "R4", R5: "R5"}
AMOUNT_TARGETS = {R1, R4}


def random_case(rng: np.random.Generator):
    p1, p2 = int(rng.integers(1, 1001)), int(rng.integers(1, 1001))

    def support(principal: int) -> list[int]:
        extra = rng.integers(0, principal + 1, size=int(rng.integers(0, 7)))
        return sorted({0, principal, *map(int, extra)})

    s1, s2 = support(p1), support(p2)
    weights = rng.integers(0, 1001, size=(len(s1), len(s2)))
    if weights.sum() == 0:
        weights[0, 0] = 1
    return p1, p2, s1, s2, weights


def thresholds_for(rng, s1, s2, p1, p2) -> list[int]:
    attained = int(s1[rng.integers(len(s1))] + s2[rng.integers(len(s2))])
    return sorted({0, attained, max(attained - 1, 0), attained + 1, p1 + p2, p1 + p2 + 5})


def tolerance_for(target: TargetId, expected: float) -> float:
    if target in AMOUNT_TARGETS:
        return max(1e-12 * abs(expected), 1e-12)
    return 1e-12


@pytest.mark.parametrize("seed", SEEDS)
def test_complete_distributions_match_oracle(seed: int) -> None:
    rng = SeedManager(seed).generator("e2-oracle-complete")
    checked = 0
    for _ in range(TABLES_PER_SEED):
        p1, p2, s1, s2, weights = random_case(rng)
        total = int(weights.sum())
        atoms = [(a, b, Fraction(int(weights[i, j]), total))
                 for i, a in enumerate(s1) for j, b in enumerate(s2)]
        dist = distribution(s1, s2, weights / total)
        bonds = bond_pair(p1, p2)
        for t in thresholds_for(rng, s1, s2, p1, p2):
            truth = oracle(atoms, p1, p2, t)
            report = evaluate_distribution(dist, bonds, Money(t, XTS))
            for target in TargetId:
                result = report.result(target)
                assert result.status is ResultStatus.EVALUATED
                expected = float(truth[ORACLE_KEY[target]])
                assert abs(result.value - expected) <= tolerance_for(target, expected), (seed, t, target)
                checked += 1
    assert checked > TABLES_PER_SEED * 5


@pytest.mark.parametrize("seed", SEEDS)
def test_truncated_distribution_bounds_contain_full_oracle_value(seed: int) -> None:
    rng = SeedManager(seed).generator("e2-oracle-truncated")
    bounded_seen = 0
    for _ in range(TABLES_PER_SEED):
        p1, p2, s1, s2, weights = random_case(rng)
        total = int(weights.sum())
        all_atoms = [(a, b, Fraction(int(weights[i, j]), total))
                     for i, a in enumerate(s1) for j, b in enumerate(s2)]
        drop = rng.random(weights.shape) < 0.35
        kept_weights = np.where(drop, 0, weights)
        omitted = float(Fraction(int(weights[drop].sum()), total))
        kept_atoms = [(a, b, Fraction(int(kept_weights[i, j]), total))
                      for i, a in enumerate(s1) for j, b in enumerate(s2)]
        dist = distribution(s1, s2, kept_weights / total, omitted=omitted)
        bonds = bond_pair(p1, p2)
        for t in thresholds_for(rng, s1, s2, p1, p2):
            truth = oracle(all_atoms, p1, p2, t)
            on_kept = oracle(kept_atoms, p1, p2, t)
            report = evaluate_distribution(dist, bonds, Money(t, XTS))
            for target in TargetId:
                result = report.result(target)
                full = float(truth[ORACLE_KEY[target]])
                tol = tolerance_for(target, full)
                assert result.lower - tol <= full <= result.upper + tol, (seed, t, target)
                kept = float(on_kept[ORACLE_KEY[target]])
                assert abs(result.lower - kept) <= tolerance_for(target, kept)
                bounded_seen += result.status is ResultStatus.BOUNDED
    assert bounded_seen > 0  # the test really exercised the bounded path


@pytest.mark.parametrize(("delta", "tolerance"), [(5e-13, 1e-12), (5e-4, 1e-3)], ids=["default", "loose"])
@pytest.mark.parametrize("seed", SEEDS)
def test_undeclared_gap_never_gives_a_wrong_final_value(seed: int, delta: float, tolerance: float) -> None:
    """H1: ``delta`` is taken from one outcome and NOT declared. Every result must still contain the
    full-distribution value, and may be final only when no feasible outcome could change it."""
    rng = SeedManager(seed).generator("e2-oracle-undeclared", int(delta * 1e13))
    checked_final = checked_bounded = 0
    for _ in range(TABLES_PER_SEED):
        p1, p2, s1, s2, weights = random_case(rng)
        total = int(weights.sum())
        full = [(a, b, Fraction(int(weights[i, j]), total)) for i, a in enumerate(s1) for j, b in enumerate(s2)]
        table = weights / total
        i, j = np.unravel_index(int(np.argmax(table)), table.shape)  # largest cell is always > delta
        table = table.copy()
        table[i, j] -= delta
        joint = JointPMF(
            (np.array(s1), np.array(s2)), table, ("A", "B"), 0.0, NumericalTolerances(tolerance)
        )
        dist = LossDistribution(joint, XTS, Duration(1.0), "synthetic oracle table", True)
        for t in thresholds_for(rng, s1, s2, p1, p2):
            truth = oracle(full, p1, p2, t)
            report = evaluate_distribution(dist, bond_pair(p1, p2), Money(t, XTS))
            for target in TargetId:
                result = report.result(target)
                expected = float(truth[ORACLE_KEY[target]])
                tol = tolerance_for(target, expected)
                assert result.lower - tol <= expected <= result.upper + tol, (seed, t, target)
                cannot_change = target in (R3, R4) and t >= p1 + p2
                if cannot_change:
                    assert (result.status, result.value) == (ResultStatus.EVALUATED, 0.0)
                    checked_final += 1
                else:
                    assert result.status is ResultStatus.BOUNDED, (seed, t, target)
                    checked_bounded += 1
    assert checked_final > 0 and checked_bounded > 0


@pytest.mark.parametrize("seed", SEEDS)
def test_pointwise_matches_oracle_atom_by_atom(seed: int) -> None:
    rng = SeedManager(seed).generator("e2-oracle-pointwise")
    for _ in range(TABLES_PER_SEED):
        p1, p2, s1, s2, weights = random_case(rng)
        pairs = [(a, b) for a in s1 for b in s2]
        t = thresholds_for(rng, s1, s2, p1, p2)[int(rng.integers(3))]
        values = evaluate_pointwise(
            LossOutcomes(("A", "B"), np.array([a for a, _ in pairs]), np.array([b for _, b in pairs]), XTS),
            bond_pair(p1, p2), Money(t, XTS),
        )
        for k, (a, b) in enumerate(pairs):
            one = oracle([(a, b, Fraction(1))], p1, p2, t)
            for target in TargetId:
                assert values.get(target)[k] == one[ORACLE_KEY[target]], (seed, a, b, t, target)

        # Probability-weighting the per-outcome values (done here, not by the engine)
        # must reproduce the distribution evaluation. `pairs` is in row-major grid order.
        table = weights / int(weights.sum())
        report = evaluate_distribution(distribution(s1, s2, table), bond_pair(p1, p2), Money(t, XTS))
        for target in TargetId:
            weighted = float(np.dot(table.ravel(), values.get(target).astype(np.float64)))
            expected = report.result(target).value
            assert abs(weighted - expected) <= max(10 * tolerance_for(target, expected), 1e-12), (seed, t, target)

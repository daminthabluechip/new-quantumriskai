"""Incomplete distributions (E2 test plan §3). SYNTHETIC data only."""

import math

import numpy as np
import pytest

from fixtures.synthetic_distributions import (
    SYN_A_BONDS,
    XTS,
    bond_pair,
    distribution,
    syn_a_without,
)
from quantumrisk.analytics import (
    LossDistribution,
    ResultStatus,
    TargetId,
    both_exhausted,
    evaluate_distribution,
    exceedance,
    expected_loss,
    joint_attachment,
    stop_loss,
)
from quantumrisk.core import Duration, EngineValidationError, JointPMF, Money, NumericalTolerances

R1, R2, R3, R4, R5 = TargetId
TRUTH = {R1: 35.6, R2: 0.20, R3: 0.10, R4: 3.9, R5: 0.04}  # SYN-A at T = 100


def close(value: float):
    return pytest.approx(value, rel=1e-12, abs=1e-12)


# (removed atom, {target: (lower, upper)}) at T = 100, hand-calculated in the test plan
CASES = [
    ((100, 60), {R1: (29.2, 35.6), R2: (0.16, 0.20), R3: (0.06, 0.10), R4: (1.5, 3.9), R5: (0.0, 0.04)}),
    ((0, 0), {R1: (35.6, 115.6), R2: (0.20, 0.70), R3: (0.10, 0.60), R4: (3.9, 33.9), R5: (0.04, 0.54)}),
    ((40, 25), {R1: (30.4, 43.2), R2: (0.12, 0.20), R3: (0.10, 0.18), R4: (3.9, 8.7), R5: (0.04, 0.12)}),
]


@pytest.mark.parametrize(("removed", "expected"), CASES, ids=["max-atom", "zero-atom", "middle-atom"])
def test_hand_calculated_bounds(removed: tuple[int, int], expected: dict) -> None:
    report = evaluate_distribution(syn_a_without(*removed), SYN_A_BONDS, Money(100, XTS))
    for target, (low, high) in expected.items():
        result = report.result(target)
        assert result.status is ResultStatus.BOUNDED, target
        assert result.lower == close(low), target
        assert result.upper == close(high), target
        assert low - 1e-12 <= TRUTH[target] <= high + 1e-12  # the true value lies inside
        with pytest.raises(EngineValidationError, match="use lower and upper"):
            _ = result.value
        assert any("not confidence intervals" in n for n in result.notes)


@pytest.mark.parametrize("removed", [case[0] for case in CASES])
def test_determined_despite_omitted_mass_at_maximum_threshold(removed: tuple[int, int]) -> None:
    report = evaluate_distribution(syn_a_without(*removed), SYN_A_BONDS, Money(160, XTS))
    for target in (R3, R4):
        result = report.result(target)
        assert result.status is ResultStatus.EVALUATED
        assert (result.lower, result.upper, result.value) == (0.0, 0.0, 0.0)
        assert result.omitted_mass_used and result.omitted_mass_used > 0
        assert any("maximum possible loss" in n for n in result.notes)
    for target in (R1, R2, R5):
        assert report.result(target).status is ResultStatus.BOUNDED


def test_zero_represented_value_is_not_reported_as_zero() -> None:
    result = both_exhausted(syn_a_without(100, 60), SYN_A_BONDS)
    assert result.status is ResultStatus.BOUNDED
    assert result.lower == 0.0 and result.upper == close(0.04)


def test_never_renormalises() -> None:
    dist = syn_a_without(0, 0)
    before = dist.joint.probabilities.copy()
    result = both_exhausted(dist, SYN_A_BONDS)
    assert result.lower == close(0.04)  # renormalising by 0.50 would give 0.08
    assert np.array_equal(dist.joint.probabilities, before)
    assert dist.joint.omitted_mass == 0.5


def test_missing_threshold_with_incomplete_distribution() -> None:
    report = evaluate_distribution(syn_a_without(40, 25), SYN_A_BONDS)
    assert report.result(R3).status is ResultStatus.NOT_COMPUTED
    assert report.result(R4).status is ResultStatus.NOT_COMPUTED
    assert report.result(R1).status is ResultStatus.BOUNDED


def test_gap_within_the_pmf_tolerance_but_beyond_rounding_is_missing_mass() -> None:
    # Changed for H1. This test used to require EVALUATED here: 5e-13 is inside the
    # JointPMF sum tolerance, but it is far more than float64 rounding.
    dist = distribution([0, 1], [0, 1], [[0.5, 0.25], [0.25 - 5e-13, 0.0]])
    report = evaluate_distribution(dist, bond_pair(1, 1), Money(0, XTS))
    assert all(r.status is ResultStatus.BOUNDED for r in report.results)
    assert all(r.omitted_mass_used == pytest.approx(5e-13, rel=1e-3) for r in report.results)


def test_larger_of_declared_and_implied_omitted_mass_is_used() -> None:
    declared, gap = 0.10, 5e-13
    dist = distribution([0, 1], [0, 1], [[0.9 - gap, 0.0], [0.0, 0.0]], omitted=declared)
    result = both_exhausted(dist, bond_pair(1, 1))
    represented = 0.9 - gap
    assert result.omitted_mass_used == 1.0 - represented
    assert result.omitted_mass_used > declared
    assert result.upper == close(1.0 - represented)


def test_everything_omitted_is_valid_but_uninformative() -> None:
    dist = distribution([0, 100], [0, 60], np.zeros((2, 2)), omitted=1.0)
    report = evaluate_distribution(dist, SYN_A_BONDS, Money(100, XTS))
    assert [(r.lower, r.upper) for r in report.results] == [(0, 160), (0, 1), (0, 1), (0, 60), (0, 1)]
    assert all(r.status is ResultStatus.BOUNDED for r in report.results)


def test_upper_bound_is_capped_at_its_limit() -> None:
    # All represented mass pays in full on both bonds, and the omitted mass is large.
    dist = distribution([100], [60], [[0.7 + 5e-13]], omitted=0.3)
    report = evaluate_distribution(dist, SYN_A_BONDS, Money(100, XTS))
    assert report.result(R1).upper <= 160.0
    assert report.result(R4).upper <= 60.0
    assert all(report.result(t).upper <= 1.0 for t in (R2, R3, R5))


def test_tiny_omitted_mass_stays_bounded_even_if_floats_coincide() -> None:
    dist = distribution([100], [60], [[1.0]], omitted=1e-300)
    result = expected_loss(dist, SYN_A_BONDS)
    assert result.lower == result.upper == 160.0
    assert result.status is ResultStatus.BOUNDED  # decided from eps, not float equality
    with pytest.raises(EngineValidationError):
        _ = result.value


def test_tiny_omitted_mass_on_small_probability_is_visible_for_rare_targets() -> None:
    dist = distribution([0, 1], [0, 1], [[1 - 2e-9, 0.0], [0.0, 1e-9]], omitted=1e-9)
    result = both_exhausted(dist, bond_pair(1, 1))
    assert result.lower == pytest.approx(1e-9, rel=1e-6)
    assert result.upper == pytest.approx(2e-9, rel=1e-6)  # the truncation is as large as the target


# ---------- H1: probability missing from the table but NOT declared as omitted ----------
# A result may be final only if the missing probability cannot change it.

HALF_ULP_OF_ONE = 2.0**-53  # spacing of float64 values just below 1


def undeclared(p_zero_loss: float, p_both_exhausted: float, tolerance: float = 1e-12) -> LossDistribution:
    """SYNTHETIC: two outcomes, (0, 0) and (100, 60), with omitted_mass = 0."""
    joint = JointPMF(
        (np.array([0, 100]), np.array([0, 60])),
        np.array([[p_zero_loss, 0.0], [0.0, p_both_exhausted]]),
        ("A", "B"),
        0.0,
        NumericalTolerances(tolerance),
    )
    return LossDistribution(joint, XTS, Duration(1.0), "synthetic H1 example", True)


UNDECLARED_CASES = {
    # name: (P(0, 0), P(100, 60), per-object tolerance)
    "loose-tolerance": (0.9991, 0.0, 1e-3),  # 9e-4 missing
    "default-tolerance": (1 - 1e-12, 1e-13, 1e-12),  # 9e-13 missing, ten times the listed R5
    "just-above-rounding": (0.5, 0.5 - 9 * HALF_ULP_OF_ONE, 1e-12),  # about 1e-15 missing
}

# target: (value of f at (100, 60), largest feasible f, single-metric function), at T = 100
PER_TARGET = {
    R1: (160.0, 160.0, lambda d, t: expected_loss(d, SYN_A_BONDS)),
    R2: (1.0, 1.0, lambda d, t: joint_attachment(d, SYN_A_BONDS)),
    R3: (1.0, 1.0, lambda d, t: exceedance(d, SYN_A_BONDS, t)),
    R4: (60.0, 60.0, lambda d, t: stop_loss(d, SYN_A_BONDS, t)),
    R5: (1.0, 1.0, lambda d, t: both_exhausted(d, SYN_A_BONDS)),
}


@pytest.mark.parametrize("target", list(TargetId), ids=lambda t: t.value)
@pytest.mark.parametrize("case", list(UNDECLARED_CASES))
def test_undeclared_missing_probability_is_never_final(case: str, target: TargetId) -> None:
    p_zero, p_worst, tolerance = UNDECLARED_CASES[case]
    dist = undeclared(p_zero, p_worst, tolerance)
    table_before = dist.joint.probabilities.copy()
    missing = 1.0 - math.fsum([p_zero, p_worst])
    value_at_worst, largest, single = PER_TARGET[target]
    threshold = Money(100, XTS)

    from_report = evaluate_distribution(dist, SYN_A_BONDS, threshold).result(target)
    for result in (from_report, single(dist, threshold)):
        assert result.status is ResultStatus.BOUNDED
        with pytest.raises(EngineValidationError, match="use lower and upper"):
            _ = result.value
        # never rescaled: the lower bound is the plain sum over the listed outcomes
        assert result.lower == pytest.approx(value_at_worst * p_worst, rel=1e-12, abs=0)
        # the upper bound allows for all missing probability on the worst outcome
        assert result.upper == pytest.approx(result.lower + missing * largest, rel=1e-12, abs=0)
        assert result.upper > result.lower
        assert result.omitted_mass_used == missing
        assert any("not declared" in note for note in result.notes)
    assert np.array_equal(dist.joint.probabilities, table_before)


@pytest.mark.parametrize("case", list(UNDECLARED_CASES))
def test_undeclared_missing_probability_that_cannot_matter_stays_final(case: str) -> None:
    # At T = P1 + P2 no feasible outcome exceeds T, so R3 and R4 cannot be changed.
    report = evaluate_distribution(undeclared(*UNDECLARED_CASES[case]), SYN_A_BONDS, Money(160, XTS))
    for target in (R3, R4):
        assert (report.result(target).status, report.result(target).value) == (ResultStatus.EVALUATED, 0.0)
    for target in (R1, R2, R5):
        assert report.result(target).status is ResultStatus.BOUNDED


@pytest.mark.parametrize("half_ulps", [0, 1, 8])
def test_gap_no_larger_than_float_rounding_is_still_final(half_ulps: int) -> None:
    # 8 half-ulps = 4 * machine epsilon, the engine's fixed rounding allowance.
    dist = undeclared(0.5, 0.5 - half_ulps * HALF_ULP_OF_ONE)
    assert 1.0 - math.fsum(dist.joint.probabilities.ravel().tolist()) == half_ulps * HALF_ULP_OF_ONE
    report = evaluate_distribution(dist, SYN_A_BONDS, Money(100, XTS))
    assert all(r.status is ResultStatus.EVALUATED and r.omitted_mass_used == 0.0 for r in report.results)


@pytest.mark.parametrize("target", list(TargetId), ids=lambda t: t.value)
@pytest.mark.parametrize(
    ("table", "omitted"),
    [
        ([[0.5, 0.25], [0.25, 0.0009]], 0.0),  # listed outcomes sum to 1.0009
        ([[0.5, 0.25], [0.25, 2e-12]], 0.0),  # just beyond the engine's 1e-12 limit
        ([[0.5, 0.25], [0.25, 0.0004]], 0.0001),  # over 1 even though some mass is declared omitted
    ],
)
def test_listed_probability_above_one_is_rejected(table: list, omitted: float, target: TargetId) -> None:
    joint = JointPMF(
        (np.array([1, 100]), np.array([1, 60])), np.array(table), ("A", "B"), omitted, NumericalTolerances(1e-3)
    )
    dist = LossDistribution(joint, XTS, Duration(1.0), "synthetic H1 example", True)
    for call in (
        lambda: PER_TARGET[target][2](dist, Money(100, XTS)),
        lambda: evaluate_distribution(dist, SYN_A_BONDS, Money(100, XTS)),
    ):
        with pytest.raises(EngineValidationError, match="more than 1"):
            call()

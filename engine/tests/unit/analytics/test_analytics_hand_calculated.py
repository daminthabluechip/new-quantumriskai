"""Hand-calculated SYNTHETIC examples (E2 test plan §1, §2, §5). None is ADB data."""

import math

import numpy as np
import pytest

from fixtures.synthetic_distributions import (
    SYN_A_BONDS,
    SYN_B_BONDS,
    XTS,
    bond_pair,
    distribution,
    syn_a,
    syn_b,
)
from quantumrisk.analytics import (
    TARGET_DEFINITIONS,
    QuantityKind,
    ResultStatus,
    TargetId,
    both_exhausted,
    evaluate_distribution,
    exceedance,
    expected_loss,
    joint_attachment,
    stop_loss,
)
from quantumrisk.analytics.expectation import _apply_limit
from quantumrisk.core import EngineValidationError, Money

R1, R2, R3, R4, R5 = TargetId


def prob(value: float):
    return pytest.approx(value, abs=1e-12, rel=0)


def amount(value: float):
    return pytest.approx(value, rel=1e-12) if value else pytest.approx(0.0, abs=1e-12)


def test_definitions_match_the_specification_text() -> None:
    assert [(d.code, d.target.value, d.definition) for d in TARGET_DEFINITIONS] == [
        ("R1", "expected_loss", "E[L]"),
        ("R2", "joint_attachment", "P(L1 > 0 and L2 > 0)"),
        ("R3", "exceedance", "P(L > T)"),
        ("R4", "stop_loss", "E[max(L − T, 0)]"),
        ("R5", "both_exhausted", "P(L1 = P1 and L2 = P2)"),
    ]
    assert [d.uses_threshold for d in TARGET_DEFINITIONS] == [False, False, True, True, False]


# ---------- SYN-A ----------

def test_syn_a_threshold_independent_targets() -> None:
    assert expected_loss(syn_a(), SYN_A_BONDS).value == amount(35.6)
    assert joint_attachment(syn_a(), SYN_A_BONDS).value == prob(0.20)
    assert both_exhausted(syn_a(), SYN_A_BONDS).value == prob(0.04)


@pytest.mark.parametrize(
    ("t", "p_exceed", "stop"),
    [
        (0, 0.50, 35.6),
        (99, 0.17, 4.07),
        (100, 0.10, 3.9),  # L = T excluded from R3 and contributes max(0, 0) to R4
        (101, 0.10, 3.8),
        (159, 0.04, 0.04),
        (160, 0.0, 0.0),
        (200, 0.0, 0.0),
    ],
)
def test_syn_a_thresholds(t: int, p_exceed: float, stop: float) -> None:
    report = evaluate_distribution(syn_a(), SYN_A_BONDS, Money(t, XTS))
    assert report.result(R1).value == amount(35.6)
    assert report.result(R2).value == prob(0.20)
    assert report.result(R3).value == prob(p_exceed)
    assert report.result(R4).value == amount(stop)
    assert report.result(R5).value == prob(0.04)
    assert all(r.status is ResultStatus.EVALUATED and r.lower == r.upper for r in report.results)
    assert exceedance(syn_a(), SYN_A_BONDS, Money(t, XTS)).value == report.result(R3).value
    assert stop_loss(syn_a(), SYN_A_BONDS, Money(t, XTS)).value == report.result(R4).value


def test_threshold_equality_is_strict() -> None:
    at_threshold = exceedance(syn_a(), SYN_A_BONDS, Money(100, XTS)).value
    one_below = exceedance(syn_a(), SYN_A_BONDS, Money(99, XTS)).value
    assert at_threshold == prob(0.10)  # P(L >= 100) would be 0.17
    assert one_below == prob(0.17)
    assert one_below - at_threshold == prob(0.07)  # exactly the mass at L = 100


def test_distribution_with_all_mass_exactly_at_threshold() -> None:
    dist = distribution([40], [60], [[1.0]])
    report = evaluate_distribution(dist, SYN_A_BONDS, Money(100, XTS))
    assert report.result(R3).value == 0.0
    assert report.result(R4).value == 0.0


def test_stop_loss_is_never_negative_below_threshold() -> None:
    dist = distribution([0, 40], [0, 25], [[0.25, 0.25], [0.25, 0.25]])
    assert stop_loss(dist, SYN_A_BONDS, Money(150, XTS)).value == 0.0  # not negative


def test_one_shared_threshold_is_recorded_on_both_results() -> None:
    t = Money(100, XTS)
    report = evaluate_distribution(syn_a(), SYN_A_BONDS, t)
    assert report.result(R3).threshold == t
    assert report.result(R4).threshold == t
    assert [report.result(x).threshold for x in (R1, R2, R5)] == [None, None, None]


def test_threshold_at_or_above_maximum_carries_a_note() -> None:
    for t in (160, 200):
        report = evaluate_distribution(syn_a(), SYN_A_BONDS, Money(t, XTS))
        assert any("maximum possible loss" in n for n in report.result(R3).notes)
        assert any("maximum possible loss" in n for n in report.result(R4).notes)
    assert evaluate_distribution(syn_a(), SYN_A_BONDS, Money(159, XTS)).result(R3).notes == ()


def test_quantities_units_and_report_labels() -> None:
    report = evaluate_distribution(syn_a(term_years=2.0), SYN_A_BONDS, Money(100, XTS))
    for result, definition in zip(report.results, TARGET_DEFINITIONS, strict=True):
        assert result.quantity is definition.quantity
        assert result.unit == (XTS if definition.quantity is QuantityKind.MONEY_COUNTS else None)
        assert result.omitted_mass_used == 0.0
    assert report.source == "synthetic test fixture"
    assert report.synthetic is True
    assert report.term.years == 2.0
    assert report.engine_version == "0.1.0"
    assert len(report.input_hash) == 64


# ---------- M1: the report's labels must be copied from the distribution ----------
# Several different values are used so that a hard-coded label cannot pass.

@pytest.mark.parametrize(
    ("synthetic", "source", "years"),
    [
        (True, "synthetic M1 source one", 0.5),
        (False, "synthetic M1 source two", 2.5),
        (False, "synthetic M1 source three", 7.0),
        (True, "synthetic M1 source four", 4.0),
    ],
)
@pytest.mark.parametrize("threshold", [None, Money(100, XTS)], ids=["no T", "T=100"])
def test_report_copies_synthetic_flag_source_and_term(synthetic: bool, source: str, years: float, threshold) -> None:
    dist = syn_a(synthetic=synthetic, source=source, term_years=years)
    report = evaluate_distribution(dist, SYN_A_BONDS, threshold)
    assert report.synthetic is synthetic
    assert report.source == source
    assert report.term == dist.term and report.term.years == years


# ---------- missing threshold ----------

def test_missing_threshold_marks_both_threshold_targets_not_computed() -> None:
    report = evaluate_distribution(syn_a(), SYN_A_BONDS)
    assert [r.target for r in report.results] == list(TargetId)
    for target in (R3, R4):
        result = report.result(target)
        assert result.status is ResultStatus.NOT_COMPUTED
        assert result.lower is None and result.upper is None and result.omitted_mass_used is None
        assert result.threshold is None
        assert "threshold T not supplied" in (result.reason or "")
        with pytest.raises(EngineValidationError, match="not available"):
            _ = result.value
    for target in (R1, R2, R5):
        assert report.result(target).status is ResultStatus.EVALUATED


def test_single_threshold_functions_without_threshold() -> None:
    for function in (exceedance, stop_loss):
        assert function(syn_a(), SYN_A_BONDS).status is ResultStatus.NOT_COMPUTED
        assert function(syn_a(), SYN_A_BONDS, None).status is ResultStatus.NOT_COMPUTED


def test_zero_threshold_is_not_treated_as_missing() -> None:
    result = exceedance(syn_a(), SYN_A_BONDS, Money(0, XTS))
    assert result.status is ResultStatus.EVALUATED and result.value == prob(0.5)


# ---------- SYN-B: same marginals, different dependence ----------

@pytest.mark.parametrize(
    ("case", "both", "r3_t10", "r4_t10", "r3_t0"),
    [
        ("independent", 0.01, 0.01, 0.1, 0.19),
        ("comonotone", 0.10, 0.10, 1.0, 0.10),
        ("exclusive", 0.0, 0.0, 0.0, 0.20),
    ],
)
def test_syn_b_dependence(case: str, both: float, r3_t10: float, r4_t10: float, r3_t0: float) -> None:
    at_10 = evaluate_distribution(syn_b(case), SYN_B_BONDS, Money(10, XTS))
    assert at_10.result(R1).value == amount(2.0)  # same in every case
    assert at_10.result(R2).value == prob(both)
    assert at_10.result(R5).value == prob(both)
    assert at_10.result(R3).value == prob(r3_t10)
    assert at_10.result(R4).value == amount(r4_t10)
    at_0 = evaluate_distribution(syn_b(case), SYN_B_BONDS, Money(0, XTS))
    assert at_0.result(R3).value == prob(r3_t0)
    assert at_0.result(R4).value == amount(2.0)


# ---------- axis order is resolved by name ----------

def test_axes_are_matched_to_bonds_by_name_not_position() -> None:
    transposed = distribution(
        (0, 25, 60), (0, 40, 100), np.array([[50, 10, 5], [10, 8, 2], [5, 6, 4]]).T / 100, names=("B", "A")
    )
    report = evaluate_distribution(transposed, SYN_A_BONDS, Money(100, XTS))
    expected = evaluate_distribution(syn_a(), SYN_A_BONDS, Money(100, XTS))
    for target in TargetId:
        assert report.result(target).value == pytest.approx(expected.result(target).value, rel=1e-12)


# ---------- SYN-E: numerical edge cases ----------

def test_rare_event_keeps_relative_accuracy() -> None:
    dist = distribution([0, 1], [0, 1], [[1 - 1e-12, 0.0], [0.0, 1e-12]])
    report = evaluate_distribution(dist, bond_pair(1, 1), Money(1, XTS))
    assert report.result(R1).value == pytest.approx(2e-12, rel=1e-12)
    for target in (R2, R3, R4, R5):
        assert report.result(target).value == pytest.approx(1e-12, rel=1e-12)


def test_sum_rounding_above_one_is_capped_within_tolerance() -> None:
    dist = distribution([1, 2], [1, 2], [[0.5, 0.25], [0.25 + 5e-13, 0.0]])
    result = joint_attachment(dist, bond_pair(2, 2))
    assert math.fsum(dist.joint.probabilities.ravel().tolist()) > 1.0
    assert result.value == 1.0


def test_limit_helper_rejects_excess_beyond_rounding() -> None:
    assert _apply_limit(0.5, 1.0, 1e-12) == 0.5
    assert _apply_limit(1.0 + 5e-13, 1.0, 1e-12) == 1.0
    with pytest.raises(EngineValidationError, match="beyond rounding"):
        _apply_limit(1.0 + 1e-9, 1.0, 1e-12)


def test_single_atom_equals_per_outcome_values() -> None:
    report = evaluate_distribution(distribution([40], [25], [[1.0]]), SYN_A_BONDS, Money(50, XTS))
    assert [r.value for r in report.results] == [65.0, 1.0, 1.0, 15.0, 0.0]


def test_extra_zero_probability_losses_have_no_effect() -> None:
    table = np.zeros((4, 3))
    table[np.ix_([0, 2, 3], [0, 1, 2])] = np.array([[50, 10, 5], [10, 8, 2], [5, 6, 4]]) / 100
    padded = distribution([0, 7, 40, 100], [0, 25, 60], table)
    a = evaluate_distribution(padded, SYN_A_BONDS, Money(100, XTS))
    b = evaluate_distribution(syn_a(), SYN_A_BONDS, Money(100, XTS))
    assert [r.value for r in a.results] == pytest.approx([r.value for r in b.results], rel=1e-12)


def test_large_amounts_at_the_limit() -> None:
    half = 2**52
    report = evaluate_distribution(distribution([half], [half], [[1.0]]), bond_pair(half, half), Money(2**53 - 1, XTS))
    assert report.result(R1).value == float(2**53)
    assert report.result(R3).value == 1.0  # L = T + 1
    assert report.result(R4).value == 1.0
    assert report.result(R5).value == 1.0


def test_large_amounts_one_unit_short_of_exhaustion() -> None:
    half = 2**52
    dist = distribution([half - 1], [half], [[1.0]])
    assert both_exhausted(dist, bond_pair(half, half)).value == 0.0


def test_many_atoms_match_closed_form() -> None:
    n = 300  # losses 0..299 on each bond, all equally likely and independent
    dist = distribution(np.arange(n), np.arange(n), np.full((n, n), 1 / n**2))
    bonds = bond_pair(n - 1, n - 1)
    report = evaluate_distribution(dist, bonds, Money(n - 1, XTS))
    assert report.result(R1).value == amount(float(n - 1))  # 2 * (n-1)/2
    assert report.result(R2).value == prob((n - 1) ** 2 / n**2)
    # P(U + V > n-1) for independent uniforms on 0..n-1 is (n-1)/(2n)
    assert report.result(R3).value == prob((n - 1) / (2 * n))
    # sum over k = 1..n-1 of k * (n - k) / n^2 = (n-1)(n+1)/(6n)
    assert report.result(R4).value == amount((n - 1) * (n + 1) / (6 * n))
    assert report.result(R5).value == prob(1 / n**2)

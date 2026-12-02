"""E3 accuracy against exact references (test plan §11). SYNTHETIC data only.

Rule under test: an exact reference comes only from inputs (distribution, bonds, T)
that E3 evaluates itself with E2, and only if E2 marks that fresh result final.
"""

import dataclasses
import inspect
import math

import numpy as np
import pytest

from fixtures.synthetic_distributions import (
    SYN_A_BONDS,
    XTS,
    bond_pair,
    distribution,
    syn_a,
    syn_a_without,
)
from quantumrisk.analytics import ResultStatus, TargetId, evaluate_distribution
from quantumrisk.analytics import accuracy as acc
from quantumrisk.analytics.results import seal_report
from quantumrisk.analytics.accuracy import AccuracyStatus, ReferenceProblem, measure_coverage, measure_errors
from quantumrisk.analytics.intervals import (
    BinomialCounts,
    Estimand,
    IidSummary,
    IntervalStatus,
    clopper_pearson_interval,
    clopper_pearson_limits,
    student_t_interval,
    wilson_interval,
)
from quantumrisk.core import EngineValidationError, Money

R1, R2, R3, R4, R5 = TargetId
PID = "synthetic-problem-1"
T100 = Money(100, XTS)


def problem(dist=None, bonds=SYN_A_BONDS, threshold=None, problem_id=PID) -> ReferenceProblem:
    return ReferenceProblem(dist if dist is not None else syn_a(), bonds, problem_id, threshold)


def est(target, bonds=SYN_A_BONDS, threshold=None, problem_id=PID) -> Estimand:
    return Estimand(target, bonds, problem_id, threshold)


UNIT_BONDS = bond_pair(2, 2)
R1_IS_ONE = distribution([1], [0], [[1.0]])  # E[L] is exactly 1
ALL_ZERO = distribution([0], [0], [[1.0]])


# ---------- hand case ----------

def test_hand_case() -> None:
    report = measure_errors([0.9, 1.0, 1.3], est(R1, UNIT_BONDS), problem(R1_IS_ONE, UNIT_BONDS))
    assert (report.status, report.reference_value, report.count) == (AccuracyStatus.COMPUTED, 1.0, 3)
    assert report.signed_errors == pytest.approx((-0.1, 0.0, 0.3), abs=1e-12)
    assert report.absolute_errors == pytest.approx((0.1, 0.0, 0.3), abs=1e-12)
    assert report.relative_errors == pytest.approx((0.1, 0.0, 0.3), abs=1e-12)
    assert report.bias == pytest.approx(0.066666667, abs=1e-9)
    assert report.rmse == pytest.approx(0.182574186, abs=1e-9)


def test_relative_error_is_absent_when_the_reference_is_zero() -> None:
    report = measure_errors([0.1, 0.2], est(R1, UNIT_BONDS), problem(ALL_ZERO, UNIT_BONDS))
    assert report.reference_value == 0.0 and report.relative_errors is None
    assert report.rmse == pytest.approx(math.sqrt((0.01 + 0.04) / 2))


@pytest.mark.parametrize(
    ("target", "threshold", "truth"),
    [(R1, None, 35.6), (R2, None, 0.20), (R3, T100, 0.10), (R4, T100, 3.9), (R5, None, 0.04)],
)
def test_all_five_targets_use_the_hand_calculated_reference(target, threshold, truth) -> None:
    report = measure_errors([truth], est(target, threshold=threshold), problem(threshold=threshold))
    assert report.reference_value == pytest.approx(truth, rel=1e-12)
    assert report.rmse == pytest.approx(0.0, abs=1e-12)


@pytest.mark.parametrize("bad", [[], [[1.0]], [float("nan")], [float("inf")], [True], ["a"]])
def test_invalid_estimates(bad) -> None:
    with pytest.raises(EngineValidationError):
        measure_errors(np.array(bad), est(R2), problem())


# ---------- only a final E2 result may be used ----------

def missing_declared():
    return syn_a_without(100, 60)


def missing_undeclared():
    table = np.array([[50, 10, 5], [10, 8, 2], [5, 6, 4]]) / 100
    table[2, 2] -= 5e-13  # H1: not declared, far beyond rounding, inside the PMF tolerance
    return distribution((0, 40, 100), (0, 25, 60), table)


@pytest.mark.parametrize("make", [missing_declared, missing_undeclared], ids=["declared", "undeclared (H1)"])
@pytest.mark.parametrize("target", list(TargetId), ids=lambda t: t.value)
def test_non_final_reference_gives_no_numbers(make, target) -> None:
    threshold = T100 if target in (R3, R4) else None
    fresh = evaluate_distribution(make(), SYN_A_BONDS, threshold).result(target)
    assert fresh.status is ResultStatus.BOUNDED
    estimand = est(target, threshold=threshold)

    errors = measure_errors([fresh.lower, 0.5], estimand, problem(make(), threshold=threshold))
    assert errors.status is AccuracyStatus.NOT_AVAILABLE and "not final" in errors.reason
    assert (errors.reference_value, errors.signed_errors, errors.absolute_errors, errors.relative_errors,
            errors.bias, errors.rmse) == (None,) * 6

    interval = student_t_interval(IidSummary.from_values([0.01, 0.02, 0.5]), estimand)
    coverage = measure_coverage([interval], problem(make(), threshold=threshold))
    assert coverage.status is AccuracyStatus.NOT_AVAILABLE and coverage.total == 1
    assert (coverage.reference_value, coverage.covering, coverage.missing, coverage.unavailable,
            coverage.rate_among_available, coverage.rate_ci_lower, coverage.rate_ci_upper) == (None,) * 7


def test_a_bounded_lower_bound_of_zero_is_not_used_as_the_answer() -> None:
    fresh = evaluate_distribution(missing_declared(), SYN_A_BONDS).result(R5)
    assert fresh.lower == 0.0 and fresh.status is ResultStatus.BOUNDED
    report = measure_errors([0.0], est(R5), problem(missing_declared()))
    assert report.status is AccuracyStatus.NOT_AVAILABLE and report.rmse is None


@pytest.mark.parametrize("target", [R3, R4])
def test_missing_mass_that_cannot_change_the_target_leaves_it_usable(target) -> None:
    t = Money(160, XTS)
    report = measure_errors([0.0], est(target, threshold=t), problem(missing_declared(), threshold=t))
    assert report.status is AccuracyStatus.COMPUTED and report.reference_value == 0.0


def test_e2_is_run_freshly_by_every_call(monkeypatch: pytest.MonkeyPatch) -> None:
    calls = []

    def spy(*args):
        calls.append(args)
        return evaluate_distribution(*args)

    monkeypatch.setattr(acc, "evaluate_distribution", spy)
    reference = problem()
    measure_errors([0.2], est(R2), reference)
    measure_errors([0.2], est(R2), reference)
    measure_coverage([clopper_pearson_interval(BinomialCounts(2, 10), est(R2))], reference)
    assert len(calls) == 3
    assert all(c[0] is reference.distribution for c in calls)


# ---------- nothing ready-made or typed in can be a reference (R1) ----------

def relabelled_result():
    bounded = evaluate_distribution(missing_declared(), SYN_A_BONDS).result(R5)
    return dataclasses.replace(bounded, status=ResultStatus.EVALUATED, upper=bounded.lower)


def forged_report():
    # Planned edit after the R1 seal (2 December 2026): replace() is now refused by the seal itself, so the
    # report is forged WITH a matching seal, which is the harder case. E3 must still refuse it as a reference.
    report = evaluate_distribution(missing_declared(), SYN_A_BONDS)
    return seal_report(
        report.results[:4] + (relabelled_result(),), report.source, report.synthetic, report.term,
        report.engine_version, report.input_hash,
    )


@pytest.mark.parametrize(
    "make",
    [relabelled_result, forged_report, lambda: evaluate_distribution(syn_a(), SYN_A_BONDS),
     lambda: evaluate_distribution(syn_a(), SYN_A_BONDS).result(R5), lambda: 0.04, lambda: (0.0, 0.04),
     lambda: None, lambda: syn_a()],
    ids=["relabelled result", "forged report", "real report", "real result", "number", "range", "none",
         "bare distribution"],
)
def test_ready_made_or_typed_references_are_rejected(make) -> None:
    reference = make()
    with pytest.raises(EngineValidationError, match="ReferenceProblem"):
        measure_errors([0.04], est(R5), reference)
    with pytest.raises(EngineValidationError, match="ReferenceProblem"):
        measure_coverage([clopper_pearson_interval(BinomialCounts(1, 10), est(R5))], reference)


def test_a_reference_problem_has_no_value_field_and_accepts_only_a_distribution() -> None:
    assert [f.name for f in dataclasses.fields(ReferenceProblem)] == [
        "distribution", "bonds", "problem_id", "threshold",
    ]
    with pytest.raises(EngineValidationError, match="LossDistribution"):
        ReferenceProblem(evaluate_distribution(syn_a(), SYN_A_BONDS), SYN_A_BONDS, PID)  # type: ignore[arg-type]
    assert list(inspect.signature(measure_errors).parameters) == ["estimates", "estimand", "reference"]
    assert list(inspect.signature(measure_coverage).parameters) == ["intervals", "reference", "rate_confidence_level"]


# ---------- labels ----------

@pytest.mark.parametrize(
    ("synthetic", "source", "years"),
    [(True, "synthetic label A", 1.0), (False, "synthetic label B", 2.5), (False, "synthetic label C", 6.0)],
)
@pytest.mark.parametrize("final", [True, False], ids=["final", "not final"])
def test_labels_come_from_the_fresh_report(synthetic, source, years, final) -> None:
    if final:
        dist = syn_a(synthetic=synthetic, source=source, term_years=years)
    else:
        dist = distribution((0, 1), (0, 1), [[0.5, 0.0], [0.0, 0.4]], omitted=0.1,
                            synthetic=synthetic, source=source, term_years=years)
    reference = problem(dist)
    expected = evaluate_distribution(dist, SYN_A_BONDS)
    errors = measure_errors([0.2], est(R2), reference)
    coverage = measure_coverage([clopper_pearson_interval(BinomialCounts(2, 10), est(R2))], reference)
    for report in (errors, coverage):
        assert report.labels.synthetic is synthetic
        assert report.labels.source == source
        assert report.labels.term.years == years
        assert report.labels.input_hash == expected.input_hash
        assert report.engine_version == "0.1.0"


# ---------- matching ----------

@pytest.mark.parametrize(
    ("estimand", "reference", "match"),
    [
        (est(R2, bond_pair(101, 60)), problem(), "different bonds"),
        (est(R2, bond_pair(100, 61)), problem(), "different bonds"),
        (est(R2, problem_id="synthetic-problem-2"), problem(), "different identifiers"),
        (est(R3, threshold=T100), problem(threshold=Money(99, XTS)), "different thresholds"),
        (est(R4, threshold=T100), problem(threshold=Money(101, XTS)), "different thresholds"),
        (est(R3, threshold=T100), problem(), "different thresholds"),
    ],
)
def test_mismatches_are_rejected(estimand, reference, match) -> None:
    with pytest.raises(EngineValidationError, match=match):
        measure_errors([0.1], estimand, reference)
    interval = student_t_interval(IidSummary.from_values([0.01, 0.5]), estimand)
    with pytest.raises(EngineValidationError, match=match):
        measure_coverage([interval], reference)


@pytest.mark.parametrize(
    "reference",
    [problem(threshold=Money(20, XTS)), problem(threshold=T100, problem_id="synthetic-problem-other")],
    ids=["another T", "another problem"],
)
def test_coverage_never_scores_intervals_against_another_problem(reference) -> None:
    # Without the check this interval would be scored, and the count would describe the wrong question.
    estimand = est(R3, threshold=T100)
    intervals_at_t100 = [clopper_pearson_interval(BinomialCounts(10, 100), estimand)] * 3
    assert measure_coverage(intervals_at_t100, problem(threshold=T100)).covering == 3
    with pytest.raises(EngineValidationError, match="different"):
        measure_coverage(intervals_at_t100, reference)


def test_threshold_in_the_reference_is_irrelevant_to_targets_without_one() -> None:
    assert measure_errors([0.2], est(R2), problem(threshold=T100)).status is AccuracyStatus.COMPUTED


def test_a_matching_identifier_does_not_prove_the_problem_is_the_same() -> None:
    # Documented limit (E3-13): two different distributions under one identifier are accepted.
    other = distribution((0, 100), (0, 60), [[0.5, 0.0], [0.0, 0.5]])
    first = measure_errors([0.2], est(R5), problem())
    second = measure_errors([0.2], est(R5), problem(other))
    assert (first.reference_value, second.reference_value) == (pytest.approx(0.04), 0.5)


# ---------- coverage ----------

def r1_interval(values, level=0.95):
    return student_t_interval(IidSummary.from_values(values), est(R1), level)


COVERS = [34.0, 35.0, 36.0, 37.0]  # near 35.6
MISSES = [79.0, 80.0, 81.0]
UNAVAILABLE = [5.0, 5.0, 5.0]


def test_three_counts_and_rate_interval() -> None:
    items = [r1_interval(COVERS)] * 3 + [r1_interval(MISSES)] * 2 + [r1_interval(UNAVAILABLE)] * 4
    report = measure_coverage(items, problem())
    assert (report.total, report.covering, report.missing, report.unavailable) == (9, 3, 2, 4)
    assert report.covering + report.missing + report.unavailable == report.total
    assert report.rate_among_available == pytest.approx(0.6)
    assert (report.rate_ci_lower, report.rate_ci_upper) == clopper_pearson_limits(3, 5)
    assert (report.rate_confidence_level, report.interval_confidence_level) == (0.95, 0.95)
    other = measure_coverage(items, problem(), 0.9)
    assert other.rate_confidence_level == 0.9
    assert (other.rate_ci_lower, other.rate_ci_upper) == clopper_pearson_limits(3, 5, 0.9)


def test_unavailable_intervals_are_never_dropped() -> None:
    items = [r1_interval(COVERS)] * 2 + [r1_interval(UNAVAILABLE)] * 18
    report = measure_coverage(items, problem())
    assert (report.total, report.covering, report.unavailable) == (20, 2, 18)


def test_no_available_interval_gives_no_rate() -> None:
    report = measure_coverage([r1_interval(UNAVAILABLE)] * 3, problem())
    assert (report.covering, report.missing, report.unavailable) == (0, 0, 3)
    assert (report.rate_among_available, report.rate_ci_lower, report.rate_ci_upper) == (None, None, None)


def test_containment_includes_both_endpoints() -> None:
    reference = problem(R1_IS_ONE, UNIT_BONDS)
    base = student_t_interval(IidSummary.from_values([0.9, 1.0, 1.1]), est(R1, UNIT_BONDS))
    at_lower = dataclasses.replace(base, ci_lower=1.0, ci_upper=1.5)
    at_upper = dataclasses.replace(base, ci_lower=0.5, ci_upper=1.0)
    just_off = dataclasses.replace(base, ci_lower=math.nextafter(1.0, 2.0), ci_upper=1.5)
    assert measure_coverage([at_lower, at_upper], reference).covering == 2
    assert measure_coverage([just_off], reference).covering == 0
    zero = clopper_pearson_interval(BinomialCounts(0, 10), est(R2, UNIT_BONDS))
    assert zero.ci_lower == 0.0
    assert measure_coverage([zero], problem(ALL_ZERO, UNIT_BONDS)).covering == 1


@pytest.mark.parametrize(
    ("other", "match"),
    [
        (lambda: clopper_pearson_interval(BinomialCounts(2, 10), est(R5)), "same estimand"),
        (lambda: clopper_pearson_interval(BinomialCounts(2, 10), est(R2, problem_id="synthetic-problem-2")),
         "same estimand"),
        (lambda: wilson_interval(BinomialCounts(2, 10), est(R2)), "same method"),
        (lambda: clopper_pearson_interval(BinomialCounts(2, 10), est(R2), 0.9), "same confidence level"),
    ],
)
def test_a_coverage_set_must_be_uniform(other, match) -> None:
    first = clopper_pearson_interval(BinomialCounts(2, 10), est(R2))
    with pytest.raises(EngineValidationError, match=match):
        measure_coverage([first, other()], problem())


@pytest.mark.parametrize("bad", [[], [0.5], "intervals", None])
def test_invalid_coverage_input(bad) -> None:
    with pytest.raises(EngineValidationError):
        measure_coverage(bad, problem())


def test_unavailable_status_values() -> None:
    assert r1_interval(UNAVAILABLE).status is IntervalStatus.NOT_AVAILABLE

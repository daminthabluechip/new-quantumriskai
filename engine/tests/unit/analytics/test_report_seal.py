"""R1: E2 results cannot be relabelled or altered unnoticed. SYNTHETIC data only."""

import dataclasses

import numpy as np
import pytest

from fixtures.synthetic_distributions import SYN_A_BONDS, XTS, bond_pair, distribution, syn_a, syn_a_without
from quantumrisk.analytics import (
    LossDistribution,
    MetricResult,
    MetricsReport,
    QuantityKind,
    ResultStatus,
    TargetId,
    check_report,
    evaluate_distribution,
)
from quantumrisk.analytics.results import report_seal, seal_report
from quantumrisk.core import Duration, EngineValidationError, JointPMF, Money

R1, R2, R3, R4, R5 = TargetId
T = Money(100, XTS)


def bounded_report() -> MetricsReport:
    return evaluate_distribution(syn_a_without(100, 60), SYN_A_BONDS, T)


def at_maximum_report() -> MetricsReport:
    """All mass on (P1, P2) except a declared 1e-3: R2 and R5 are BOUNDED with lower == upper."""
    joint = JointPMF((np.array([0, 100]), np.array([0, 60])),
                     np.array([[0.0, 0.0], [0.0, 0.999]]), ("A", "B"), omitted_mass=1e-3)
    return evaluate_distribution(LossDistribution(joint, XTS, Duration(1), "synthetic", True), SYN_A_BONDS, T)


# ---------- the seal ----------

def test_a_computed_report_is_sealed_and_verifies() -> None:
    report = evaluate_distribution(syn_a(), SYN_A_BONDS, T)
    report.verify_seal()
    assert report.seal == report_seal(
        report.results, report.source, report.synthetic, report.term, report.engine_version, report.input_hash)
    assert len(report.seal) == 64


def test_the_seal_is_the_same_for_the_same_inputs_and_different_for_different_inputs() -> None:
    first = evaluate_distribution(syn_a(), SYN_A_BONDS, T)
    assert first.seal == evaluate_distribution(syn_a(), SYN_A_BONDS, T).seal
    assert first.seal != evaluate_distribution(syn_a(), SYN_A_BONDS, Money(50, XTS)).seal
    assert first.seal != bounded_report().seal


@pytest.mark.parametrize("change", [
    {"source": "another source"}, {"synthetic": False}, {"term": Duration(2)}, {"engine_version": "9.9.9"},
    {"input_hash": "0" * 64},
])
def test_altered_labels_are_rejected(change) -> None:
    with pytest.raises(EngineValidationError, match="seal"):
        dataclasses.replace(evaluate_distribution(syn_a(), SYN_A_BONDS, T), **change)


def test_a_report_built_without_the_right_seal_is_rejected() -> None:
    report = evaluate_distribution(syn_a(), SYN_A_BONDS, T)
    with pytest.raises(EngineValidationError, match="seal"):
        MetricsReport(report.results, report.source, report.synthetic, report.term, report.engine_version,
                      report.input_hash, "0" * 64)


def test_altering_a_result_inside_a_report_is_rejected() -> None:
    report = bounded_report()
    changed = list(report.results)
    changed[0] = dataclasses.replace(changed[0], upper=changed[0].upper - 1.0)
    with pytest.raises(EngineValidationError, match="seal"):
        dataclasses.replace(report, results=tuple(changed))


def test_a_change_made_after_sealing_is_found_by_verify_seal() -> None:
    report = bounded_report()
    object.__setattr__(report, "synthetic", False)  # what a careless or hostile caller could do
    with pytest.raises(EngineValidationError, match="seal"):
        report.verify_seal()


def test_the_seal_is_not_security_a_forged_report_can_be_sealed() -> None:
    # Stated limit: anyone can seal forged results. check_report is what catches that.
    report = bounded_report()
    forged = list(report.results)
    forged[0] = dataclasses.replace(forged[0], lower=0.0, upper=0.0, omitted_mass_used=0.0, status=ResultStatus.EVALUATED)
    sealed = seal_report(tuple(forged), report.source, report.synthetic, report.term, report.engine_version,
                         report.input_hash)
    sealed.verify_seal()
    with pytest.raises(EngineValidationError, match="not what E2 computes"):
        check_report(sealed, syn_a_without(100, 60), SYN_A_BONDS, T)


# ---------- check_report: recomputation is the authority ----------

def test_check_report_accepts_the_genuine_report() -> None:
    check_report(evaluate_distribution(syn_a(), SYN_A_BONDS, T), syn_a(), SYN_A_BONDS, T)
    check_report(bounded_report(), syn_a_without(100, 60), SYN_A_BONDS, T)


def test_check_report_rejects_a_report_for_other_inputs() -> None:
    report = evaluate_distribution(syn_a(), SYN_A_BONDS, T)
    with pytest.raises(EngineValidationError, match="not what E2 computes"):
        check_report(report, syn_a_without(100, 60), SYN_A_BONDS, T)
    with pytest.raises(EngineValidationError, match="not what E2 computes"):
        check_report(report, syn_a(), SYN_A_BONDS, Money(40, XTS))
    with pytest.raises(EngineValidationError, match="not what E2 computes"):
        check_report(report, syn_a(), bond_pair(100, 61), T)


def test_check_report_names_the_targets_that_differ() -> None:
    report = bounded_report()
    forged = list(report.results)
    forged[2] = dataclasses.replace(forged[2], lower=0.0)
    sealed = seal_report(tuple(forged), report.source, report.synthetic, report.term, report.engine_version,
                         report.input_hash)
    with pytest.raises(EngineValidationError, match="exceedance"):
        check_report(sealed, syn_a_without(100, 60), SYN_A_BONDS, T)


def test_check_report_rejects_a_report_that_fails_its_own_seal() -> None:
    report = bounded_report()
    object.__setattr__(report, "source", "changed")
    with pytest.raises(EngineValidationError, match="seal"):
        check_report(report, syn_a_without(100, 60), SYN_A_BONDS, T)


def test_check_report_needs_a_report() -> None:
    with pytest.raises(EngineValidationError, match="MetricsReport"):
        check_report(bounded_report().results, syn_a(), SYN_A_BONDS, T)  # type: ignore[arg-type]


# ---------- consistency inside one result ----------

def result(**changes) -> MetricResult:
    base = dict(target=R3, status=ResultStatus.BOUNDED, quantity=QuantityKind.PROBABILITY, lower=0.1, upper=0.2,
                unit=None, threshold=T, omitted_mass_used=0.1)
    base.update(changes)
    return MetricResult(**base)


def test_a_bounded_result_cannot_be_relabelled_as_final_by_collapsing_its_bounds() -> None:
    bounded = at_maximum_report().result(R5)
    assert bounded.status is ResultStatus.BOUNDED and bounded.lower < bounded.upper
    with pytest.raises(EngineValidationError, match="exactly 0"):
        dataclasses.replace(bounded, status=ResultStatus.EVALUATED, upper=bounded.lower)


def test_a_final_result_cannot_be_relabelled_as_bounded() -> None:
    final = evaluate_distribution(syn_a(), SYN_A_BONDS, T).result(R3)
    assert final.status is ResultStatus.EVALUATED
    with pytest.raises(EngineValidationError, match="omitted probability above 0"):
        dataclasses.replace(final, status=ResultStatus.BOUNDED)


@pytest.mark.parametrize("mass", [None, -0.1, 1.5, float("nan"), True])
def test_a_computed_result_needs_a_valid_omitted_mass(mass) -> None:
    with pytest.raises(EngineValidationError, match="omitted_mass_used"):
        result(omitted_mass_used=mass)


def test_a_final_result_with_omitted_mass_must_be_exactly_zero() -> None:
    result(status=ResultStatus.EVALUATED, lower=0.0, upper=0.0, omitted_mass_used=0.2)  # a target that cannot happen
    with pytest.raises(EngineValidationError, match="exactly 0"):
        result(status=ResultStatus.EVALUATED, lower=0.1, upper=0.1, omitted_mass_used=0.2)


def test_relabelling_a_final_zero_as_bounded_is_caught_by_the_seal() -> None:
    # T is at the largest possible loss, so R3 is exactly 0 even though probability is missing.
    report = evaluate_distribution(syn_a_without(100, 60), SYN_A_BONDS, Money(160, XTS))
    final = report.result(R3)
    assert final.status is ResultStatus.EVALUATED and final.lower == final.upper == 0.0 and final.omitted_mass_used > 0
    relabelled = list(report.results)
    relabelled[2] = dataclasses.replace(final, status=ResultStatus.BOUNDED)  # a legal result on its own
    with pytest.raises(EngineValidationError, match="seal"):
        dataclasses.replace(report, results=tuple(relabelled))


def test_the_status_is_part_of_the_seal() -> None:
    report = evaluate_distribution(syn_a_without(100, 60), SYN_A_BONDS, Money(160, XTS))
    other = list(report.results)
    other[2] = dataclasses.replace(other[2], status=ResultStatus.BOUNDED)
    args = (report.source, report.synthetic, report.term, report.engine_version, report.input_hash)
    assert report_seal(tuple(other), *args) != report.seal


def test_a_bounded_result_with_no_omitted_probability_is_rejected() -> None:
    with pytest.raises(EngineValidationError, match="omitted probability above 0"):
        result(omitted_mass_used=0.0)


def test_a_tampered_seal_is_named_as_such() -> None:
    report = bounded_report()
    object.__setattr__(report, "seal", "0" * 64)
    with pytest.raises(EngineValidationError, match="seal"):
        check_report(report, syn_a_without(100, 60), SYN_A_BONDS, T)


def test_the_engine_never_produces_what_these_rules_reject() -> None:
    for distribution_ in (syn_a(), syn_a_without(100, 60), syn_a_without(0, 0)):
        for threshold in (T, Money(1000, XTS), None):
            report = evaluate_distribution(distribution_, SYN_A_BONDS, threshold)
            report.verify_seal()
            check_report(report, distribution_, SYN_A_BONDS, threshold)

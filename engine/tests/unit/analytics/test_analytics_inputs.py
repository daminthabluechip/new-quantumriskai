"""Input validation and rejection (E2 test plan §6). SYNTHETIC data only."""

import dataclasses
from decimal import Decimal

import numpy as np
import pytest

from fixtures.synthetic_distributions import (
    SOURCE,
    SYN_A_BONDS,
    XTS,
    XTS_CENT,
    bond_pair,
    distribution,
    syn_a,
    syn_a_table,
)
from quantumrisk.analytics import (
    Bond,
    BondPair,
    LossDistribution,
    LossOutcomes,
    MetricResult,
    QuantityKind,
    ResultStatus,
    TargetId,
    both_exhausted,
    evaluate_distribution,
    evaluate_pointwise,
    exceedance,
    expected_loss,
    joint_attachment,
    stop_loss,
)
from quantumrisk.core import (
    DiscretePMF,
    Duration,
    EngineValidationError,
    JointPMF,
    Money,
    MoneyUnit,
    UnitMismatchError,
)

OTHER_CURRENCY = MoneyUnit("EUR", Decimal("1"))
ALL_EVALUATORS = (expected_loss, joint_attachment, exceedance, stop_loss, both_exhausted, evaluate_distribution)


def joint(names=("A", "B"), support_a=(0, 100), support_b=(0, 60)) -> JointPMF:
    return JointPMF((np.array(support_a), np.array(support_b)), np.full((len(support_a), len(support_b)),
                    1 / (len(support_a) * len(support_b))), names)


# ---------- the loss rule (E2-4) ----------

@pytest.mark.parametrize("evaluator", ALL_EVALUATORS)
@pytest.mark.parametrize(
    ("support_a", "support_b", "bad_bond"),
    [
        ((0, 101), (0, 60), "A"),
        ((0, 100), (0, 61), "B"),
        ((-1, 100), (0, 60), "A"),
        ((0, 100), (-5, 60), "B"),
    ],
)
def test_losses_outside_range_rejected_by_every_evaluator(evaluator, support_a, support_b, bad_bond) -> None:
    dist = LossDistribution(joint(support_a=support_a, support_b=support_b), XTS, Duration(1), SOURCE, True)
    with pytest.raises(EngineValidationError, match=f"losses of '{bad_bond}'"):
        evaluator(dist, SYN_A_BONDS)


@pytest.mark.parametrize(
    ("support_a", "support_b"),
    [((0, 100, 101), (0, 60)), ((0, 100), (0, 60, 61)), ((-1, 0, 100), (0, 60)), ((0, 100), (-1, 0, 60))],
)
def test_out_of_range_values_with_zero_probability_are_still_rejected(support_a, support_b) -> None:
    table = np.zeros((len(support_a), len(support_b)))
    i, j = support_a.index(0), support_b.index(0)
    table[i, j] = 1.0  # all mass on the valid (0, 0); the offending values carry probability 0
    dist = distribution(support_a, support_b, table)
    with pytest.raises(EngineValidationError, match="zero probability"):
        evaluate_distribution(dist, SYN_A_BONDS)


def test_boundary_losses_are_accepted() -> None:
    evaluate_distribution(distribution((0, 100), (0, 60), np.full((2, 2), 0.25)), SYN_A_BONDS)


def test_swapped_principals_are_rejected() -> None:
    with pytest.raises(EngineValidationError, match="losses of 'A'"):
        evaluate_distribution(syn_a(), bond_pair(60, 100))


# ---------- distribution ----------

def test_distribution_must_be_a_two_axis_joint_pmf() -> None:
    one = JointPMF((np.array([0, 1]),), np.array([0.5, 0.5]), ("A",))
    three = JointPMF((np.array([0]), np.array([0]), np.array([0])), np.array([[[1.0]]]), ("A", "B", "C"))
    for bad in (one, three):
        with pytest.raises(EngineValidationError, match="exactly two axes"):
            LossDistribution(bad, XTS, Duration(1), SOURCE, True)
    marginals = [DiscretePMF(np.array([0, 1]), np.array([0.5, 0.5]))] * 2
    with pytest.raises(EngineValidationError, match="JointPMF"):
        LossDistribution(marginals, XTS, Duration(1), SOURCE, True)  # type: ignore[arg-type]


def test_marginals_cannot_be_passed_to_evaluators() -> None:
    with pytest.raises(EngineValidationError, match="LossDistribution"):
        evaluate_distribution(joint(), SYN_A_BONDS)  # type: ignore[arg-type]


@pytest.mark.parametrize("names", [("A", "C"), ("X", "Y")])
def test_axis_names_must_match_bond_names(names) -> None:
    dist = LossDistribution(joint(names=names), XTS, Duration(1), SOURCE, True)
    with pytest.raises(EngineValidationError, match="do not match the bond names"):
        evaluate_distribution(dist, SYN_A_BONDS)


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("term", 1.0), ("term", None), ("source", ""), ("source", " x "), ("source", None),
        ("synthetic", 1), ("synthetic", 0), ("synthetic", None), ("synthetic", "yes"),
        ("unit", "XTS"),
    ],
)
def test_provenance_fields_are_validated(field: str, value: object) -> None:
    kwargs = {"joint": joint(), "unit": XTS, "term": Duration(1), "source": SOURCE, "synthetic": True}
    kwargs[field] = value
    with pytest.raises(EngineValidationError):
        LossDistribution(**kwargs)  # type: ignore[arg-type]


@pytest.mark.parametrize("missing", ["term", "source", "synthetic", "unit", "joint"])
def test_provenance_fields_are_required(missing: str) -> None:
    kwargs = {"joint": joint(), "unit": XTS, "term": Duration(1), "source": SOURCE, "synthetic": True}
    del kwargs[missing]
    with pytest.raises(TypeError):
        LossDistribution(**kwargs)  # type: ignore[arg-type]


@pytest.mark.parametrize("table", [[[0.5, 0.2], [0.1, 0.1]], [[np.nan, 0.5], [0.25, 0.25]], [[-0.1, 0.6], [0.25, 0.25]]])
def test_invalid_probabilities_are_rejected_before_analytics(table) -> None:
    with pytest.raises(EngineValidationError):
        distribution((0, 1), (0, 1), table)


# ---------- bonds ----------

@pytest.mark.parametrize("principal", [Money(0, XTS), Money(-1, XTS), 100, 100.0, "100", None])
def test_invalid_principals(principal: object) -> None:
    with pytest.raises(EngineValidationError):
        Bond("A", principal)  # type: ignore[arg-type]


def test_bond_names_and_pair_rules() -> None:
    with pytest.raises(EngineValidationError):
        Bond("", Money(1, XTS))
    with pytest.raises(EngineValidationError, match="must differ"):
        BondPair(Bond("A", Money(1, XTS)), Bond("A", Money(2, XTS)))
    with pytest.raises(EngineValidationError):
        BondPair(Bond("A", Money(1, XTS)), None)  # type: ignore[arg-type]
    with pytest.raises(EngineValidationError):
        evaluate_distribution(syn_a(), (SYN_A_BONDS.first, SYN_A_BONDS.second))  # type: ignore[arg-type]


def test_total_principal_limit() -> None:
    bond_pair(2**52, 2**52)  # exactly 2**53 is accepted
    with pytest.raises(EngineValidationError, match="2\\*\\*53"):
        bond_pair(2**52, 2**52 + 1)


# ---------- monetary units (E2-6) ----------

@pytest.mark.parametrize("other", [OTHER_CURRENCY, XTS_CENT], ids=["other currency", "other granularity"])
def test_principal_units_must_be_identical(other: MoneyUnit) -> None:
    with pytest.raises(UnitMismatchError):
        BondPair(Bond("A", Money(100, XTS)), Bond("B", Money(60, other)))


@pytest.mark.parametrize("other", [OTHER_CURRENCY, XTS_CENT], ids=["other currency", "other granularity"])
@pytest.mark.parametrize("evaluator", ALL_EVALUATORS)
def test_distribution_unit_must_match_principals(evaluator, other: MoneyUnit) -> None:
    with pytest.raises(UnitMismatchError):
        evaluator(syn_a(unit=other), SYN_A_BONDS)


@pytest.mark.parametrize("other", [OTHER_CURRENCY, XTS_CENT], ids=["other currency", "other granularity"])
@pytest.mark.parametrize("evaluator", [exceedance, stop_loss, evaluate_distribution])
def test_threshold_unit_must_match_principals(evaluator, other: MoneyUnit) -> None:
    with pytest.raises(UnitMismatchError):
        evaluator(syn_a(), SYN_A_BONDS, Money(100, other))


def test_equivalent_amount_in_a_finer_unit_is_not_converted() -> None:
    # 100 XTS equals 10000 counts of 0.01 XTS in value, but no conversion happens.
    with pytest.raises(UnitMismatchError):
        exceedance(syn_a(), SYN_A_BONDS, Money(10_000, XTS_CENT))


def test_pointwise_units_must_match() -> None:
    outcomes = LossOutcomes(("A", "B"), np.array([1]), np.array([1]), XTS_CENT)
    with pytest.raises(UnitMismatchError):
        evaluate_pointwise(outcomes, SYN_A_BONDS)
    with pytest.raises(UnitMismatchError):
        evaluate_pointwise(
            LossOutcomes(("A", "B"), np.array([1]), np.array([1]), XTS), SYN_A_BONDS, Money(1, XTS_CENT)
        )


# ---------- threshold ----------

THRESHOLD_EVALUATORS = [exceedance, stop_loss, evaluate_distribution]


@pytest.mark.parametrize("evaluator", THRESHOLD_EVALUATORS)
@pytest.mark.parametrize("bad", [Money(-1, XTS), 100, 100.0, "100", True])
def test_invalid_thresholds(evaluator, bad: object) -> None:
    with pytest.raises(EngineValidationError):
        evaluator(syn_a(), SYN_A_BONDS, bad)


def test_invalid_pointwise_threshold() -> None:
    outcomes = LossOutcomes(("A", "B"), np.array([1]), np.array([1]), XTS)
    for bad in (Money(-1, XTS), 100):
        with pytest.raises(EngineValidationError):
            evaluate_pointwise(outcomes, SYN_A_BONDS, bad)  # type: ignore[arg-type]


# ---------- pointwise inputs ----------

@pytest.mark.parametrize(
    ("first", "second"),
    [
        ([1, 2], [1]), ([], []), ([1.0], [1]), ([True], [1]), ([[1]], [[1]]),
    ],
)
def test_invalid_outcome_arrays(first: list, second: list) -> None:
    with pytest.raises(EngineValidationError):
        LossOutcomes(("A", "B"), np.array(first), np.array(second), XTS)


@pytest.mark.parametrize("names", [("A",), ("A", "B", "C"), ("A", "A"), "AB"])
def test_invalid_outcome_names(names: object) -> None:
    with pytest.raises(EngineValidationError):
        LossOutcomes(names, np.array([1]), np.array([1]), XTS)  # type: ignore[arg-type]


def test_outcome_names_must_match_bonds() -> None:
    outcomes = LossOutcomes(("A", "C"), np.array([1]), np.array([1]), XTS)
    with pytest.raises(EngineValidationError, match="do not match"):
        evaluate_pointwise(outcomes, SYN_A_BONDS)


def test_evaluate_pointwise_requires_loss_outcomes() -> None:
    with pytest.raises(EngineValidationError, match="LossOutcomes"):
        evaluate_pointwise(syn_a(), SYN_A_BONDS)  # type: ignore[arg-type]


# ---------- result invariants ----------

def test_metric_result_rejects_inconsistent_states() -> None:
    base = dict(target=TargetId.JOINT_ATTACHMENT, quantity=QuantityKind.PROBABILITY, unit=None,
                threshold=None, omitted_mass_used=0.0)
    bad_cases = [
        dict(status=ResultStatus.NOT_COMPUTED, lower=0.0, upper=0.0, reason="x"),
        dict(status=ResultStatus.NOT_COMPUTED, lower=None, upper=None, reason=None),
        dict(status=ResultStatus.EVALUATED, lower=0.1, upper=0.2),
        dict(status=ResultStatus.BOUNDED, lower=0.3, upper=0.2),
        dict(status=ResultStatus.BOUNDED, lower=-0.1, upper=0.2),
        dict(status=ResultStatus.BOUNDED, lower=0.1, upper=1.5),
        dict(status=ResultStatus.BOUNDED, lower=None, upper=0.5),
        dict(status=ResultStatus.BOUNDED, lower=0.0, upper=float("inf")),
    ]
    for case in bad_cases:
        with pytest.raises(EngineValidationError):
            MetricResult(**base, **case)
    with pytest.raises(EngineValidationError, match="quantity"):
        MetricResult(
            target=TargetId.EXPECTED_LOSS, status=ResultStatus.EVALUATED, quantity=QuantityKind.PROBABILITY,
            lower=0.1, upper=0.1, unit=XTS, threshold=None, omitted_mass_used=0.0,
        )


def test_results_are_immutable() -> None:
    report = evaluate_distribution(syn_a(), SYN_A_BONDS)
    with pytest.raises(dataclasses.FrozenInstanceError):
        report.source = "changed"  # type: ignore[misc]
    with pytest.raises(dataclasses.FrozenInstanceError):
        report.results[0].lower = 0.0  # type: ignore[misc]


def test_report_requires_all_five_targets_in_order() -> None:
    report = evaluate_distribution(syn_a(), SYN_A_BONDS)
    with pytest.raises(EngineValidationError, match="all five"):
        dataclasses.replace(report, results=report.results[:4])
    with pytest.raises(EngineValidationError, match="all five"):
        dataclasses.replace(report, results=report.results[::-1])


def test_input_arrays_changed_afterwards_have_no_effect() -> None:
    table = syn_a_table()
    dist = distribution((0, 40, 100), (0, 25, 60), table)
    before = expected_loss(dist, SYN_A_BONDS).value
    table[:] = 0.0
    assert expected_loss(dist, SYN_A_BONDS).value == before

"""E6 feasibility, constructors, declarations, validation and labels (test plan §2). SYNTHETIC rates."""

import dataclasses
import inspect
import math

import numpy as np
import pytest

from quantumrisk.core import Duration, EngineValidationError, Rate
from quantumrisk.models.dependence import (
    CommonShockModel,
    DependenceChange,
    independent_joint,
    joint_counts,
    marginals_match,
    split_rate,
    superpose,
    with_shared_keeping_marginals,
    without_shared_events,
)
from quantumrisk.models.hazard import truncated_poisson

TERM = Duration(3)
YEAR = Duration(1)
NAMES = ("A", "B")


def r(value: float, period: Duration = YEAR) -> Rate:
    return Rate(value, period)


def totals(first=0.5, second=0.8, shared=0.2, term=TERM, source="synthetic", synthetic=True):
    return CommonShockModel.from_marginals(r(first), r(second), r(shared), term, source, synthetic)


def parts(first=0.3, second=0.6, shared=0.2, term=TERM, source="synthetic", synthetic=True):
    return CommonShockModel.from_components(r(first), r(second), r(shared), term, source, synthetic)


# ---------- constructors and feasibility ----------

def test_both_constructors_describe_the_same_model() -> None:
    a, b = totals(), parts()
    assert a.own_means == pytest.approx(b.own_means, rel=1e-14)
    assert a.shared_mean == b.shared_mean == pytest.approx(0.6)
    assert a.marginal_means == pytest.approx((1.5, 2.4), rel=1e-14)
    assert b.own_means == pytest.approx((0.9, 1.8))
    assert marginals_match(a, b)


def test_rates_over_different_periods_are_converted() -> None:
    model = CommonShockModel.from_marginals(r(2.0, Duration(4)), r(1.0), r(0.5, Duration(5)), TERM, "s", True)
    assert model.shared_mean == pytest.approx(0.3)
    assert model.marginal_means == pytest.approx((1.5, 3.0))


@pytest.mark.parametrize(("first", "second", "who"), [(0.1, 0.8, "first"), (0.8, 0.1, "second"), (0.0, 0.0, "first")])
def test_a_shared_rate_above_a_country_total_is_rejected_naming_it(first, second, who: str) -> None:
    with pytest.raises(EngineValidationError, match=f"{who} country"):
        totals(first, second, 0.2)


@pytest.mark.parametrize("position", ["first", "second"])
def test_shared_equal_to_a_total_is_accepted_and_one_float_step_above_is_not(position: str) -> None:
    values = {"first": 0.5, "second": 0.5}
    values[position] = 0.2
    model = totals(**values, shared=0.2)
    assert model.own_means[0 if position == "first" else 1] == 0.0
    values[position] = math.nextafter(0.2, 0.0)
    with pytest.raises(EngineValidationError, match="infeasible"):
        totals(**values, shared=0.2, term=YEAR)


@pytest.mark.parametrize(
    "build",
    [lambda: parts(first=-0.1), lambda: parts(shared=-0.1), lambda: totals(shared=float("nan")),
     lambda: parts(term=3), lambda: parts(source=""), lambda: parts(synthetic="yes"),
     lambda: CommonShockModel.from_components(0.3, r(1), r(0), TERM, "s", True),
     lambda: CommonShockModel.from_marginals(r(1), 1.0, r(0), TERM, "s", True),
     lambda: parts(first=60.0, shared=10.0),  # total 210 over 3 years: above the supported mean
     lambda: joint_counts(None, NAMES, 1, 1),
     lambda: joint_counts(parts(), "AB", 1, 1), lambda: joint_counts(parts(), ("A",), 1, 1),
     lambda: joint_counts(parts(), ("A", "A"), 1, 1),
     lambda: joint_counts(parts(), NAMES, -1, 1), lambda: joint_counts(parts(), NAMES, 1, 601),
     lambda: joint_counts(parts(), NAMES, 1.0, 1),
     lambda: independent_joint([1.0], truncated_poisson(1, 3), NAMES),
     lambda: independent_joint(truncated_poisson(1, 3), truncated_poisson(1, 3), ("A",)),
     lambda: split_rate(1.0, 0.5), lambda: split_rate(r(1), 1.1), lambda: split_rate(r(1), -0.1),
     lambda: superpose(), lambda: superpose(r(1), 2.0), lambda: superpose(r(1), r(1, TERM)),
     lambda: without_shared_events("model"), lambda: marginals_match(parts(), None)],
)
def test_invalid_inputs(build) -> None:
    with pytest.raises(EngineValidationError):
        build()


def test_limits_and_declarations_have_no_default() -> None:
    for owner, names in [(joint_counts, ("names", "first_limit", "second_limit")),
                         (DependenceChange, ("preserves_marginals",)),
                         (CommonShockModel.from_marginals, ("shared", "synthetic")),
                         (CommonShockModel.from_components, ("shared", "synthetic"))]:
        for name in names:
            assert inspect.signature(owner).parameters[name].default is inspect.Parameter.empty, name


def test_there_is_no_constructor_with_an_ambiguous_rate_meaning() -> None:
    public = {n for n in vars(CommonShockModel) if n.startswith("from_")}
    assert public == {"from_components", "from_marginals"}
    assert list(inspect.signature(CommonShockModel.from_marginals).parameters)[:2] == ["first_total", "second_total"]
    assert list(inspect.signature(CommonShockModel.from_components).parameters)[:2] == ["first_own", "second_own"]


# ---------- declarations ----------

def test_a_true_declaration_is_accepted() -> None:
    base = totals()
    kept = with_shared_keeping_marginals(base, r(0.4))
    assert DependenceChange(base, kept, True).preserves_marginals is True
    raised = parts(shared=0.4)  # adds shared events on top: totals change
    assert DependenceChange(base, raised, False).preserves_marginals is False


@pytest.mark.parametrize("declared", [True, False])
def test_a_false_declaration_is_rejected(declared: bool) -> None:
    base = totals()
    changed = parts(shared=0.4) if declared else with_shared_keeping_marginals(base, r(0.4))
    with pytest.raises(EngineValidationError, match="declared"):
        DependenceChange(base, changed, declared)


@pytest.mark.parametrize(
    "other", [totals(first=0.5000001), totals(second=0.8000001), totals(term=Duration(2)),
              totals(first=0.8, second=0.5)],
    ids=["first mean", "second mean", "term", "swapped"],
)
def test_marginals_do_not_match(other) -> None:
    assert not marginals_match(totals(), other)
    with pytest.raises(EngineValidationError):
        DependenceChange(totals(), other, True)


@pytest.mark.parametrize("shared", [0.0, 0.1, 0.5])
def test_changing_the_shared_rate_keeps_both_totals(shared: float) -> None:
    changed = with_shared_keeping_marginals(totals(), r(shared))
    assert changed.marginal_means == pytest.approx(totals().marginal_means, rel=1e-14)
    assert changed.shared_mean == pytest.approx(3 * shared)
    assert (changed.source, changed.synthetic) == ("synthetic", True)


def test_keeping_marginals_still_enforces_feasibility() -> None:
    with pytest.raises(EngineValidationError, match="infeasible"):
        with_shared_keeping_marginals(totals(), r(0.51))


# ---------- labels, hash, immutability ----------

@pytest.mark.parametrize("synthetic", [True, False])
def test_labels_are_copied_to_the_result(synthetic: bool) -> None:
    result = joint_counts(parts(source=f"rates {synthetic}", synthetic=synthetic), ("north", "south"), 4, 6)
    assert (result.synthetic, result.source, result.term) == (synthetic, f"rates {synthetic}", TERM)
    assert (result.model_status, result.engine_version, result.limits) == ("candidate", "0.1.0", (4, 6))
    assert result.joint.names == ("north", "south") and result.joint.shape == (5, 7)


def test_input_hash_changes_with_every_input() -> None:
    base = joint_counts(parts(), NAMES, 4, 4).input_hash
    assert base == joint_counts(parts(), NAMES, 4, 4).input_hash
    variants = [
        joint_counts(parts(first=0.31), NAMES, 4, 4), joint_counts(parts(second=0.61), NAMES, 4, 4),
        joint_counts(parts(shared=0.21), NAMES, 4, 4), joint_counts(parts(term=Duration(2)), NAMES, 4, 4),
        joint_counts(parts(source="x"), NAMES, 4, 4), joint_counts(parts(synthetic=False), NAMES, 4, 4),
        joint_counts(parts(), ("B", "A"), 4, 4), joint_counts(parts(), NAMES, 5, 4),
        joint_counts(parts(), NAMES, 4, 5),
    ]
    hashes = [v.input_hash for v in variants]
    assert len({base, *hashes}) == len(hashes) + 1


def test_results_are_immutable() -> None:
    result = joint_counts(parts(), NAMES, 3, 3)
    with pytest.raises(ValueError):
        result.joint.probabilities[0, 0] = 0.5
    with pytest.raises(dataclasses.FrozenInstanceError):
        result.synthetic = False  # type: ignore[misc]
    with pytest.raises(dataclasses.FrozenInstanceError):
        parts().source = "x"  # type: ignore[misc]


def test_first_and_second_limits_belong_to_their_own_country() -> None:
    result = joint_counts(parts(first=0.0, second=2.0, shared=0.0), NAMES, 1, 9)
    table = result.joint.probabilities
    assert table.shape == (2, 10)
    np.testing.assert_array_equal(table[1], np.zeros(10))  # the first country never has an event
    assert table[0, 6] > 0


@pytest.mark.parametrize("share", [0.0, 0.1, 0.8, 1.0])
def test_the_two_parts_of_a_split_superpose_back_to_the_original(share: float) -> None:
    marked, unmarked = split_rate(r(5.0), share)
    assert superpose(marked, unmarked).value == pytest.approx(5.0, rel=1e-15)
    assert unmarked.value == pytest.approx(5.0 * (1 - share), rel=1e-14, abs=1e-15)


@pytest.mark.parametrize("build", [totals, parts], ids=["from totals", "from components"])
def test_removing_shared_events_moves_them_into_each_countrys_own_rate(build) -> None:
    base = build()
    independent = without_shared_events(base)
    assert independent.shared_mean == 0.0
    assert independent.own_means == pytest.approx(base.marginal_means, rel=1e-14)
    assert DependenceChange(base, independent, True).changed is independent

"""E7 validation and labels (test plan §2). SYNTHETIC models."""

import dataclasses
import inspect

import numpy as np
import pytest

from fixtures.synthetic_contracts import GE, GT, XTS, XTS_CENT, cover, money as contract_money
from fixtures.synthetic_exact import (
    MODELS,
    NAMES,
    TERM,
    bond_pair,
    build,
    linked,
    money,
    paying,
    shock,
)
from quantumrisk.core import Duration, EngineValidationError, JointPMF, Money, UnitMismatchError
from quantumrisk.engines.classical import cover_event_amount, exact_evaluate
from quantumrisk.models.hazard import ExceedanceCurve, severity_bins
from quantumrisk.models.term_state.joint_losses import (
    SharedEventAmounts,
    add_independent_losses,
    additive_shock_losses,
    money_quantity,
    term_state_from_joint,
)
from quantumrisk.payout import FirstPayouts, LargestPayouts, SumOfPayouts

BAD = (EngineValidationError, UnitMismatchError)


def table(omitted=0.0, names=NAMES, axes=((0, 1), (0, 1))) -> JointPMF:
    probabilities = np.full((2, 2), (1 - omitted) / 4)
    return JointPMF((np.array(axes[0]), np.array(axes[1])), probabilities, names, omitted)


def state(**changes):
    settings = {"unit": XTS, "term": TERM, "source": "synthetic block", "synthetic": True, **changes}
    return term_state_from_joint(table(), **settings)


# ---------- term-state inputs ----------

@pytest.mark.parametrize(
    "changes",
    [{"model": None}, {"names": ("A",)}, {"names": ("A", "A")}, {"names": ("A", "C")},
     {"first_amount": paying({1: 1.0}).pmf}, {"shared_amounts": paying({1: 1.0})},
     {"first_amount": paying({1: 1.0}, quantity="synthetic severity")},
     {"second_amount": paying({1: 1.0}, quantity=money_quantity(XTS_CENT))},
     {"caps": (money(5),)}, {"caps": (5, 5)}, {"caps": (money(5), Money(5, XTS_CENT))},
     {"caps": (Money(5, XTS_CENT), Money(5, XTS_CENT))}, {"caps": (money(0), money(5))},
     {"caps": (money(600), money(600))}, {"caps": (money(100_001), money(1))},
     {"first_count_limit": -1}, {"second_count_limit": 2.0}, {"shared_count_limit": 10_001}],
)
def test_invalid_term_state_inputs(changes) -> None:
    with pytest.raises(BAD):
        build("mixed", **changes)


def test_a_computation_that_is_too_large_is_refused() -> None:
    wide = {(a, b): 1 / 400 for a in range(20) for b in range(20)}
    with pytest.raises(EngineValidationError, match="too large"):
        additive_shock_losses(shock(1, 1, 1), NAMES, paying({1: 1.0}), paying({1: 1.0}), linked(wide),
                              (money(400), money(400)), 1, 1, 10_000)


def test_limits_threshold_and_shared_payouts_have_no_default() -> None:
    for function in (additive_shock_losses, add_independent_losses, term_state_from_joint, exact_evaluate,
                     cover_event_amount):
        for name, parameter in inspect.signature(function).parameters.items():
            assert parameter.default is inspect.Parameter.empty, (function.__name__, name)


@pytest.mark.parametrize(
    "build_it",
    [lambda: SharedEventAmounts(table(0.1), "q", "s", True),
     lambda: SharedEventAmounts(table(axes=((-1, 0), (0, 1))), "q", "s", True),
     lambda: SharedEventAmounts([1.0], "q", "s", True),
     lambda: SharedEventAmounts(table(), "", "s", True),
     lambda: SharedEventAmounts(table(), "q", "", True),
     lambda: SharedEventAmounts(table(), "q", "s", 1),
     lambda: SharedEventAmounts.independent(paying({1: 1.0}), paying({1: 1.0}, quantity="other"), NAMES),
     lambda: SharedEventAmounts.independent(paying({1: 1.0}), None, NAMES),
     lambda: SharedEventAmounts.same_payout(None, NAMES),
     lambda: state(term=1), lambda: state(source=""), lambda: state(synthetic="no"), lambda: state(unit="XTS"),
     lambda: term_state_from_joint([1.0], XTS, TERM, "s", True),
     lambda: add_independent_losses(state(), None, (money(2), money(2))),
     lambda: add_independent_losses(state(), state(term=Duration(2)), (money(2), money(2))),
     lambda: add_independent_losses(state(), state(unit=XTS_CENT), (money(2), money(2))),
     lambda: add_independent_losses(state(), term_state_from_joint(table(names=("B", "A")), XTS, TERM, "s", True),
                                    (money(2), money(2))),
     lambda: exact_evaluate(state().joint, bond_pair(1, 1), None),
     lambda: exact_evaluate(state(), bond_pair(1, 1, ("A", "C")), None),
     lambda: exact_evaluate(state(), bond_pair(1, 1), 1)],
)
def test_invalid_inputs(build_it) -> None:
    with pytest.raises(BAD):
        build_it()


def test_a_cap_above_a_bonds_principal_is_rejected_and_one_below_is_allowed() -> None:
    with pytest.raises(EngineValidationError, match="losses of"):
        exact_evaluate(build("mixed"), bond_pair(6, 5), None)
    result = exact_evaluate(build("mixed"), bond_pair(8, 5), None)  # A's cover stops at 7
    from quantumrisk.analytics import TargetId

    assert result.report.result(TargetId.BOTH_EXHAUSTED).lower == 0.0


def test_shared_payouts_are_matched_to_bonds_by_name() -> None:
    forward = build("mixed", shared_amounts=linked({(2, 1): 0.5, (4, 4): 0.3, (0, 2): 0.2}))
    reversed_table = linked({(1, 2): 0.5, (4, 4): 0.3, (2, 0): 0.2}, names=("B", "A"))
    backward = build("mixed", shared_amounts=reversed_table)
    np.testing.assert_allclose(forward.joint.probabilities, backward.joint.probabilities, rtol=0, atol=1e-15)


# ---------- payouts from bins ----------

def bins(thresholds=(5.0, 6.0, 8.0), rates=(1.0, 0.4, 0.1), synthetic=True):
    return severity_bins(ExceedanceCurve(thresholds, rates, TERM, "synthetic curve", synthetic))


def amount(steps, accumulation=SumOfPayouts(), the_bins=None):
    each = cover("quake", steps, accumulation, 50)
    return cover_event_amount(the_bins or bins(), each, "synthetic cover", True)


@pytest.mark.parametrize("rule", [FirstPayouts(1), LargestPayouts(2)], ids=repr)
def test_non_additive_covers_are_rejected(rule) -> None:
    with pytest.raises(EngineValidationError, match="not supported"):
        amount(((5.0, 3, GE),), rule)


@pytest.mark.parametrize("steps", [((7.0, 3, GE),), ((5.0, 3, GE), (9.5, 9, GE)), ((5.0, 3, GT),),
                                   ((6.0, 3, GT),)], ids=["inside bin", "inside last bin", "above at edge", "above at 6"])
def test_a_payout_threshold_inside_a_bin_is_rejected(steps) -> None:
    with pytest.raises(EngineValidationError, match="split the curve"):
        amount(steps)


@pytest.mark.parametrize("steps", [((4.0, 3, GE),), ((4.99, 3, GE), (6.0, 5, GE))])
def test_paying_below_the_first_bin_is_rejected(steps) -> None:
    with pytest.raises(EngineValidationError, match="below the first threshold"):
        amount(steps)


def test_thresholds_on_bin_edges_are_accepted() -> None:
    result = amount(((5.0, 1, GE), (6.0, 3, GE), (8.0, 9, GE)))
    assert result.pmf.support.tolist() == [1, 3, 9]
    assert result.pmf.probabilities.tolist() == pytest.approx([0.6, 0.3, 0.1])
    assert result.quantity == money_quantity(XTS)


def test_bins_with_no_probability_may_straddle_a_threshold() -> None:
    result = amount(((5.0, 1, GE), (7.0, 3, GE)), the_bins=bins(rates=(1.0, 0.4, 0.4)))  # bin [6, 8) is empty
    assert result.pmf.support.tolist() == [1, 3]


@pytest.mark.parametrize(
    "arguments",
    [(None, None, "s", True), (bins(), None, "s", True), (bins(), cover(), "", True), (bins(), cover(), "s", 1)],
)
def test_invalid_payout_bridge_inputs(arguments) -> None:
    with pytest.raises(BAD):
        cover_event_amount(*arguments)


@pytest.mark.parametrize("flags", [(True, True), (True, False), (False, True), (False, False)])
def test_a_bridged_payout_is_synthetic_if_either_input_is(flags) -> None:
    each = cover("quake", ((5.0, 3, GE),), SumOfPayouts(), 50)
    assert cover_event_amount(bins(synthetic=flags[0]), each, "s", flags[1]).synthetic is any(flags)


# ---------- labels, hash, immutability ----------

@pytest.mark.parametrize("which", ["model", "first_amount", "second_amount", "shared_amounts", None])
def test_synthetic_if_any_input_is_synthetic(which) -> None:
    means, own_a, own_b, shared, _ = MODELS["mixed"]
    inputs = {
        "model": shock(*means, synthetic=which == "model"),
        "first_amount": paying(own_a, synthetic=which == "first_amount"),
        "second_amount": paying(own_b, synthetic=which == "second_amount"),
        "shared_amounts": linked(shared, synthetic=which == "shared_amounts"),
    }
    result = exact_evaluate(build("mixed", **inputs), bond_pair(7, 5), None)
    expected = which is not None
    assert (result.synthetic, result.report.synthetic, result.distribution.synthetic) == (expected,) * 3


def test_sources_term_status_and_assumptions_are_carried() -> None:
    means, own_a, own_b, shared, _ = MODELS["mixed"]
    changed = build("mixed", model=shock(*means, source="rates label"), first_amount=paying(own_a, source="a label"),
                    second_amount=paying(own_b, source="b label"), shared_amounts=linked(shared, source="s label"))
    result = exact_evaluate(changed, bond_pair(7, 5), money(3))
    for label in ("rates label", "a label", "b label", "s label"):
        assert label in result.report.source
    assert (result.model_status, result.engine_version, result.report.term) == ("candidate", "0.1.0", TERM)
    assert any("candidate" in text for text in result.assumptions)
    assert result.term_state_hash == changed.input_hash


def test_hashes_change_with_every_input() -> None:
    means, own_a, own_b, shared, caps = MODELS["mixed"]
    base = build("mixed").input_hash
    assert base == build("mixed").input_hash
    variants = [
        build("mixed", model=shock(0.41, 0.5, 0.3)), build("mixed", model=shock(0.4, 0.51, 0.3)),
        build("mixed", model=shock(*means, source="x")), build("mixed", model=shock(*means, synthetic=False)),
        build("mixed", first_amount=paying({1: 0.5, 3: 0.5})), build("mixed", second_amount=paying({3: 1.0})),
        build("mixed", shared_amounts=linked({(2, 1): 0.4, (4, 4): 0.4, (0, 2): 0.2})),
        build("mixed", shared_amounts=linked(shared, source="x")),
        build("mixed", caps=(money(8), money(5))), build("mixed", limits=(4, 3, 3)),
        build("mixed", limits=(3, 4, 3)), build("mixed", limits=(3, 3, 4)),
    ]
    hashes = [v.input_hash for v in variants]
    assert len({base, *hashes}) == len(hashes) + 1


def test_evaluation_hash_depends_on_threshold_and_principals() -> None:
    term_state = build("mixed")
    hashes = {exact_evaluate(term_state, bonds, t).input_hash
              for bonds in (bond_pair(7, 5), bond_pair(8, 5)) for t in (None, money(3), money(4))}
    assert len(hashes) == 6


def test_results_are_immutable() -> None:
    result = exact_evaluate(build("mixed"), bond_pair(7, 5), money(3))
    for array in (result.total_loss_probabilities, result.exceedance_lower, result.exceedance_upper,
                  result.distribution.joint.probabilities):
        with pytest.raises(ValueError):
            array[0] = 0.5
    with pytest.raises(dataclasses.FrozenInstanceError):
        result.synthetic = False  # type: ignore[misc]

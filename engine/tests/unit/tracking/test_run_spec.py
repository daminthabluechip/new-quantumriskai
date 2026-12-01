"""Run specification: strict, no defaults, synthetic only; recorded results equal direct engine calls."""

import copy

import pytest

from fixtures.synthetic_run_specs import METHODS, combined_model, shock_model, spec, table_model
from quantumrisk.analytics import Bond, BondPair, TargetId
from quantumrisk.core import Duration, EngineValidationError, Money, MoneyUnit, QuantumRiskError, Rate, DiscretePMF
from quantumrisk.tracking.execute import execute
from quantumrisk.tracking.spec import parse_spec


def run(data: dict) -> dict:
    return execute(parse_spec(data))


def nested_objects(value, path=()):
    """Every JSON object inside the specification, with its path."""
    if isinstance(value, dict):
        yield path, value
        for key, child in value.items():
            yield from nested_objects(child, (*path, key))


def at(data, path):
    for key in path:
        data = data[key]
    return data


SPECS = {
    "exact": spec("exact"), "monte_carlo": spec("monte_carlo"), "scrambled_sobol": spec("scrambled_sobol"),
    "stratified": spec("stratified"), "importance": spec("importance"),
    "table": spec("monte_carlo", table_model()),
    "cells": spec("stratified", table_model(), method={
        "type": "stratified", "strata": {"kind": "cells", "labels": [[0, 0, 0], [0, 10, 1], [10, 0, 1], [10, 10, 2]]},
        "allocation": "proportional", "minimum_per_stratum": 2, "neyman_target": None, "pilot_per_stratum": None,
        "confidence_level": 0.95}),
    "combined": spec("monte_carlo", combined_model()),
    "combined exact": spec("exact", combined_model()),
}


@pytest.mark.parametrize("name", SPECS)
def test_every_method_and_model_type_runs(name: str) -> None:
    output = run(SPECS[name])
    assert output["labels"]["synthetic"] is True and output["labels"]["model_status"] == "candidate"
    assert output["results"]["kind"] == ("exact" if "exact" in name else "sampling")


@pytest.mark.parametrize("name", SPECS)
def test_every_missing_and_every_extra_key_is_rejected_at_every_level(name: str) -> None:
    original = SPECS[name]
    checked = 0
    for path, node in nested_objects(original):
        for key in list(node):
            broken = copy.deepcopy(original)
            del at(broken, path)[key]
            with pytest.raises(QuantumRiskError):
                run(broken)
            checked += 1
        broken = copy.deepcopy(original)
        at(broken, path)["surprise"] = 1
        with pytest.raises(QuantumRiskError):
            run(broken)
    assert checked > 15


@pytest.mark.parametrize("where", ["model", "combined first", "combined second", "proposal"])
@pytest.mark.parametrize("value", [False, 0, "true", None, 1])
def test_only_synthetic_inputs_are_accepted(where: str, value) -> None:
    if where == "model":
        data = spec()
        data["model"]["synthetic"] = value
    elif where == "proposal":
        data = spec("importance")
        data["method"]["proposal"]["synthetic"] = value
    else:
        data = spec("monte_carlo", combined_model())
        data["model"][where.split()[1]]["synthetic"] = value
    with pytest.raises(EngineValidationError, match="only synthetic"):
        run(data)


@pytest.mark.parametrize(
    "change",
    [lambda d: d.update(schema_version=2), lambda d: d.update(title=""), lambda d: d.update(problem_id=" x"),
     lambda d: d["unit"].update(value=1.0), lambda d: d.update(threshold=1.5),
     lambda d: d["bonds"].pop(), lambda d: d["bonds"][0].update(principal=10.0),
     lambda d: d["model"].update(type="other"), lambda d: d["model"].update(licence=""),
     lambda d: d["model"].update(first_payouts=[[5.0, 1.0]]), lambda d: d["model"].update(caps=[10]),
     lambda d: d["model"].update(shared_payouts=[[5, 5, 0.5], [5, 5, 0.5]]),
     lambda d: d["method"].update(type="magic"), lambda d: d["method"].update(confidence_level=95),
     lambda d: d["method"].update(probability_interval="clopper-pearson"),
     lambda d: d["budget"].update(samples=0), lambda d: d["budget"].update(replicates=0),
     lambda d: d.update(root_seed=None), lambda d: d.update(parent_experiment="")],
)
def test_wrong_values_are_rejected(change) -> None:
    data = spec()
    change(data)
    with pytest.raises(QuantumRiskError):
        run(data)


@pytest.mark.parametrize("method", ["scrambled_sobol", "stratified"])
def test_methods_without_a_single_run_interval_need_two_replicates(method: str) -> None:
    data = spec(method)
    data["budget"]["replicates"] = 1
    with pytest.raises(EngineValidationError, match="replicates"):
        parse_spec(data)


@pytest.mark.parametrize("changes", [{"budget": {"samples": 1, "replicates": 1}}, {"root_seed": 1}])
def test_the_exact_method_takes_no_budget_or_seed(changes) -> None:
    with pytest.raises(EngineValidationError, match="exact"):
        parse_spec(spec("exact", **changes))


@pytest.mark.parametrize(
    "labels", [[[0, 0, 0]], [[0, 0, 0], [0, 10, 1], [10, 0, 1], [10, 10, 2], [10, 10, 2]], [[0, 11, 0]]]
)
def test_cell_labels_must_cover_the_table_exactly(labels) -> None:
    data = copy.deepcopy(SPECS["cells"])
    data["method"]["strata"]["labels"] = labels
    with pytest.raises(EngineValidationError, match="label|cell"):
        run(data)


def test_a_single_run_has_no_combined_result() -> None:
    data = spec()
    data["budget"]["replicates"] = 1
    combined = run(data)["results"]["combined"]
    assert combined["status"] == "not_available" and combined["targets"] == []


# ---------- recorded results equal calling the engine directly ----------

def direct_objects():
    """The same model as ``shock_model()``, built by hand with the engine API."""
    from quantumrisk.core import JointPMF
    from quantumrisk.engines.classical.samplers import ShockLossSampler
    from quantumrisk.models.dependence import CommonShockModel
    from quantumrisk.models.hazard import EventAmount
    from quantumrisk.models.term_state.joint_losses import SharedEventAmounts, money_quantity
    import numpy as np

    unit = MoneyUnit("XTS", "1")
    term, label = Duration(1), "synthetic shock model"
    amounts = [EventAmount(DiscretePMF(s, p), money_quantity(unit), label, True)
               for s, p in (([5], [1.0]), ([5, 7], [0.5, 0.5]))]
    shared = SharedEventAmounts(
        JointPMF((np.array([5, 10]), np.array([5, 10])), np.array([[0.6, 0.0], [0.0, 0.4]]), ("A", "B")),
        money_quantity(unit), label, True)

    def sampler(shared_rate=0.1, source=label):
        model = CommonShockModel.from_components(Rate(0.2, term), Rate(0.3, term), Rate(shared_rate, term), term,
                                                 source, True)
        own = [EventAmount(a.pmf, a.quantity, source, True) for a in amounts]
        pair = SharedEventAmounts(shared.joint, shared.quantity, source, True)
        return ShockLossSampler(model, ("A", "B"), *own, pair, (Money(10, unit), Money(10, unit)))

    bonds = BondPair(Bond("A", Money(10, unit)), Bond("B", Money(10, unit)))
    return sampler, bonds, Money(10, unit)


def direct_estimator(method: str, sampler_factory):
    from quantumrisk.analytics.intervals import IntervalMethod
    from quantumrisk.engines.classical.importance import ImportanceEstimator
    from quantumrisk.engines.classical.monte_carlo import MonteCarloEstimator
    from quantumrisk.engines.classical.sobol import ScrambledSobolEstimator
    from quantumrisk.engines.classical.stratified import Allocation, CountStrata, StratifiedEstimator

    return {
        "monte_carlo": lambda: MonteCarloEstimator(IntervalMethod.WILSON, IntervalMethod.HOEFFDING, 0.9),
        "scrambled_sobol": lambda: ScrambledSobolEstimator((4, 4, 4)),
        "stratified": lambda: StratifiedEstimator(CountStrata("shared", 2), Allocation.NEYMAN, 5,
                                                  TargetId.EXPECTED_LOSS, 20),
        "importance": lambda: ImportanceEstimator(sampler_factory(0.5, "synthetic proposal"), 0.25, 123, 0.95),
    }[method]()


@pytest.mark.parametrize("method", [m for m in METHODS if m != "exact"])
def test_recorded_estimates_equal_direct_engine_calls_for_every_replicate(method: str) -> None:
    factory, bonds, threshold = direct_objects()
    estimator = direct_estimator(method, factory)
    recorded = run(spec(method))["results"]["runs"]
    assert len(recorded) == 3
    for number, entry in enumerate(recorded):
        direct = estimator.estimate(factory(), bonds, threshold, samples=256, root_seed=7, replicate=number,
                                    problem_id="synthetic-run")
        assert entry["stream_key"] == [method, number]
        assert [t["estimate"] for t in entry["targets"]] == [t.estimate for t in direct.targets], number
        assert entry["configuration_hash"] == direct.configuration_hash


@pytest.mark.parametrize("method", [m for m in METHODS if m != "exact"])
def test_combined_results_use_the_named_level_and_the_replicate_interval(method: str) -> None:
    combined = run(spec(method))["results"]["combined"]
    assert combined["status"] == "computed" and len(combined["targets"]) == 5
    runs = run(spec(method))["results"]["runs"]
    for index, row in enumerate(combined["targets"]):
        values = [r["targets"][index]["estimate"] for r in runs]
        assert row["estimate"] == pytest.approx(sum(values) / 3, rel=1e-13)
        assert row["interval"]["method"] == "student_t_replicate"
        assert row["interval"]["confidence_level"] == METHODS[method]["confidence_level"]
    if method == "scrambled_sobol":
        assert combined["targets"][0]["truncation_bias_bound"] > 0


def test_recorded_exact_results_equal_the_exact_engine() -> None:
    from quantumrisk.engines.classical import exact_evaluate
    from quantumrisk.models.term_state.joint_losses import additive_shock_losses

    factory, bonds, threshold = direct_objects()
    s = factory()
    state = additive_shock_losses(s.model, s.names, s.first_amount, s.second_amount, s.shared_amounts, s.caps, 8, 8, 8)
    direct = exact_evaluate(state, bonds, threshold)
    recorded = run(spec("exact"))["results"]
    assert recorded["truncation_bound"] == direct.truncation_bound
    for row, result in zip(recorded["targets"], direct.report.results):
        assert (row["status"], row["lower"], row["upper"]) == (result.status.value, result.lower, result.upper)


def test_counts_separate_pilot_and_declared_tuning_draws() -> None:
    stratified = run(spec("stratified"))["counts"]
    assert stratified["pilot_samples"] == 3 * 3 * 20 and stratified["samples_drawn"] == 3 * 256
    importance = run(spec("importance"))["counts"]
    assert importance["declared_proposal_tuning_samples"] == 123 and importance["pilot_samples"] == 0
    for counts in (stratified, importance):
        assert counts["query_definition"].startswith("undecided")
        assert counts["probability_model_evaluations"] == 0

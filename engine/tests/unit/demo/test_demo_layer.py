"""The demo layer: recorded runs summarised against the exact answer. SYNTHETIC data only."""

import math
import os
import re
import stat

import pytest

from fixtures import synthetic_tensor_train as syn
from fixtures.synthetic_units import method, units_model
from quantumrisk.analytics.targets import TargetId
from quantumrisk.core import EngineValidationError
from quantumrisk.demo import (
    DEMO_PARENT,
    MAX_REPLICATES,
    MAX_SAMPLES,
    list_runs,
    record_demo_run,
    reference_run_id,
    require_run_id,
    summarise_run,
)
from quantumrisk.tracking.manifest import record_run
from fixtures.synthetic_units import spec as plain_spec

SCENARIO = {
    "unit": {"currency": "XTS", "value": "1"}, "threshold": syn.THRESHOLD, "model": units_model(),
    "bonds": [{"name": "A", "principal": 7}, {"name": "B", "principal": 5}],
}


def mc(**changes) -> dict:
    return {**method("monte_carlo", **changes), "confidence_level": 0.95}


@pytest.fixture(scope="module")
def recorded(tmp_path_factory):
    folder = tmp_path_factory.mktemp("demo-runs")
    run_id = record_demo_run(SCENARIO, mc(), "plain Monte Carlo", 512, 4, 5, folder)
    return folder, run_id


def exact_values() -> dict:
    return {t.value: syn.oracle_target(t, syn.exact_probabilities()) for t in TargetId}


def test_a_summary_has_the_five_targets_in_order_with_the_exact_answer(recorded) -> None:
    folder, run_id = recorded
    summary = summarise_run(run_id, folder)
    assert [t["key"] for t in summary["targets"]] == [t.value for t in TargetId]
    for target in summary["targets"]:
        reference = target["reference"]
        assert reference["status"] == "evaluated"
        assert reference["lower"] == reference["upper"] == pytest.approx(exact_values()[target["key"]], abs=1e-12)


def test_bias_and_error_are_worked_out_from_the_replicate_estimates(recorded) -> None:
    folder, run_id = recorded
    for target in summarise_run(run_id, folder)["targets"]:
        exact, estimates = target["reference"]["lower"], target["replicate_estimates"]
        assert len(estimates) == 4
        assert target["bias"] == pytest.approx(sum(estimates) / 4 - exact, abs=1e-12)
        assert target["rmse"] == pytest.approx(math.sqrt(sum((e - exact) ** 2 for e in estimates) / 4), abs=1e-12)
        assert target["estimate"] == pytest.approx(sum(estimates) / 4, abs=1e-12)


def test_the_run_is_described_as_it_was_requested(recorded) -> None:
    folder, run_id = recorded
    summary = summarise_run(run_id, folder)
    assert re.fullmatch(r"\d{8}T\d{6}Z-[0-9a-f]{12}", summary["run_id"]) and summary["run_id"] == run_id
    assert (summary["samples_per_replicate"], summary["replicates"], summary["seed"]) == (512, 4, 5)
    assert summary["method"]["type"] == "monte_carlo" and summary["threshold"] == syn.THRESHOLD
    assert summary["cost"]["simulations_drawn"] == 4 * 512 and summary["cost"]["wall_seconds"] > 0
    assert summary["verified"] is True and len(summary["manifest_sha256"]) == 64


def test_the_labels_are_always_present(recorded) -> None:
    folder, run_id = recorded
    summary = summarise_run(run_id, folder)
    assert summary["synthetic"] is True and summary["model_status"] == "candidate"
    assert summary["use"] == "Decision support only. Not a guaranteed payout."
    assert summary["assumptions"] and summary["data_sources"] == ["synthetic units test model"]
    assert summary["engine_version"]


def test_every_interval_is_compared_with_the_exact_answer(recorded) -> None:
    folder, run_id = recorded
    allowed = {"contains_all_of_reference_range", "outside_reference_range", "overlaps_part_of_reference_range",
               "no_interval"}
    for target in summarise_run(run_id, folder)["targets"]:
        assert target["interval_vs_reference"] in allowed
        low, high = target["interval"]["lower"], target["interval"]["upper"]
        exact = target["reference"]["lower"]
        assert (target["interval_vs_reference"] == "contains_all_of_reference_range") == (low <= exact <= high)


def test_the_exact_reference_is_recorded_once_and_reused(recorded) -> None:
    folder, run_id = recorded
    first = reference_run_id(SCENARIO, folder)
    summarise_run(run_id, folder)
    record_demo_run(SCENARIO, mc(), "again", 256, 2, 6, folder)
    assert reference_run_id(SCENARIO, folder) == first
    exact_runs = [p for p in folder.iterdir() if '"exact"' in (p / "manifest.json").read_text(encoding="utf-8")]
    assert len(exact_runs) == 1


def test_the_list_shows_estimation_runs_newest_first_and_hides_the_reference(recorded) -> None:
    folder, run_id = recorded
    summarise_run(run_id, folder)
    rows = list_runs(folder)
    assert [r["run_id"] for r in rows] == sorted((r["run_id"] for r in rows), reverse=True)
    assert run_id in {r["run_id"] for r in rows} and {r["method"] for r in rows} <= {"monte_carlo"}
    assert all(r["verified"] and r["synthetic"] for r in rows)


def test_runs_that_are_not_demo_runs_are_not_listed(tmp_path) -> None:
    other = plain_spec("monte_carlo", samples=64, replicates=2)  # parent_experiment is None
    record_run(other, tmp_path)
    assert list_runs(tmp_path) == []
    assert DEMO_PARENT == "synthetic demo"


def test_an_altered_record_is_listed_as_unverified_and_never_summarised(tmp_path) -> None:
    run_id = record_demo_run(SCENARIO, mc(), "to be altered", 128, 2, 1, tmp_path)
    summarise_run(run_id, tmp_path)
    path = tmp_path / run_id / "manifest.json"
    os.chmod(path, stat.S_IREAD | stat.S_IWRITE)
    text = path.read_text(encoding="utf-8")
    assert "128" in text
    path.write_text(text.replace("128", "129", 1), encoding="utf-8")  # a careless edit of the record
    row = next(r for r in list_runs(tmp_path) if r["run_id"] == run_id)
    assert row == {"run_id": run_id, "verified": False}
    with pytest.raises(EngineValidationError):
        summarise_run(run_id, tmp_path)


def test_the_tensor_train_is_a_method_too(tmp_path) -> None:
    settings = {**method("tensor_train"), "confidence_level": 0.95}
    run_id = record_demo_run(SCENARIO, settings, "tensor train", 2048, 2, 3, tmp_path)
    summary = summarise_run(run_id, tmp_path)
    assert summary["method"]["type"] == "tensor_train" and summary["cost"]["training_queries"] > 0
    assert summary["cost"]["probability_queries"] >= summary["cost"]["training_queries"]


@pytest.mark.parametrize("changes", [
    {"samples": 0}, {"samples": MAX_SAMPLES + 1}, {"replicates": 1}, {"replicates": MAX_REPLICATES + 1},
    {"seed": -1}, {"samples": 1.5}, {"replicates": True},
])
def test_limits_are_enforced_before_anything_runs(tmp_path, changes) -> None:
    arguments = dict(samples=64, replicates=2, seed=1) | changes
    with pytest.raises(EngineValidationError):
        record_demo_run(SCENARIO, mc(), "x", arguments["samples"], arguments["replicates"], arguments["seed"], tmp_path)
    assert list(tmp_path.iterdir()) == []


def test_the_exact_method_and_bad_scenarios_are_refused(tmp_path) -> None:
    with pytest.raises(EngineValidationError, match="exact reference"):
        record_demo_run(SCENARIO, {"type": "exact", "count_limits": None}, "x", 64, 2, 1, tmp_path)
    for bad in ({}, {**SCENARIO, "extra": 1}, {k: v for k, v in SCENARIO.items() if k != "model"}):
        with pytest.raises(EngineValidationError, match="scenario"):
            record_demo_run(bad, mc(), "x", 64, 2, 1, tmp_path)


@pytest.mark.parametrize("bad", ["", "abc", "../x", "20261201T054623Z-ee761b4b1f0", "20261201T054623Z-EE761B4B1F05",
                                 "20261201T054623Z-ee761b4b1f05/..", None, 7])
def test_run_ids_must_have_the_fixed_shape(bad) -> None:
    with pytest.raises(EngineValidationError, match="run id"):
        require_run_id(bad)
    with pytest.raises(EngineValidationError, match="run id"):
        summarise_run(bad, ".")


def test_an_unknown_run_is_an_error_not_a_crash(tmp_path) -> None:
    with pytest.raises(EngineValidationError):
        summarise_run("20261201T054623Z-ee761b4b1f05", tmp_path)


def test_a_path_trick_is_refused_before_any_file_is_read(tmp_path) -> None:
    runs, other = tmp_path / "runs", tmp_path / "other"
    runs.mkdir()
    run_id = record_demo_run(SCENARIO, mc(), "outside", 128, 2, 1, other)  # a real record, but not in the runs folder
    assert summarise_run(run_id, other)["run_id"] == run_id
    with pytest.raises(EngineValidationError, match="run id"):
        summarise_run(f"../other/{run_id}", runs)

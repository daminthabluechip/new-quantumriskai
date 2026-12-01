"""Run records and comparisons for the multi-unit model, on the small test model only."""

import json

import pytest

from conftest import ENGINE_ROOT
from fixtures import synthetic_tensor_train as syn
from fixtures.synthetic_comparison import protocol
from fixtures.synthetic_units import METHODS, spec, study
from quantumrisk.analytics.targets import TargetId
from quantumrisk.harness.compare import compare, load_report, render_table
from quantumrisk.harness.protocol import parse_study
from quantumrisk.tracking import manifest as records


def test_the_exact_record_matches_the_oracle(tmp_path) -> None:
    manifest = records.load_manifest(records.record_run(spec("exact"), tmp_path))
    for row, target in zip(manifest["results"]["targets"], TargetId):
        expected = syn.oracle_target(target, syn.exact_probabilities())
        assert row["lower"] == pytest.approx(expected, abs=1e-12)
        assert row["upper"] == pytest.approx(expected, abs=1e-12)


@pytest.mark.parametrize("kind", METHODS)
def test_every_method_can_be_recorded_and_replayed(kind, tmp_path) -> None:
    path = records.record_run(spec(kind), tmp_path)
    report = records.replay(path)
    assert report.identical_results, report.first_difference


def test_the_tensor_train_record_shows_training_cost(tmp_path) -> None:
    manifest = records.load_manifest(records.record_run(spec("tensor_train", samples=800), tmp_path))
    training, inference = manifest["cost"]["training"], manifest["cost"]["inference"]
    queries = training["model_access"]["model_probabilities_computed"]
    assert queries == training["probability_model_evaluations"] > 0
    assert inference["samples_drawn"] == inference["probability_model_evaluations"]
    assert queries + inference["samples_drawn"] == 3 * 800
    assert inference["probability_model_calls"] is None
    assert sum(r["details"]["training_queries"] for r in manifest["results"]["runs"]) == queries


def test_training_evaluations_in_the_record_equal_the_sum_of_the_runs(tmp_path) -> None:
    manifest = records.load_manifest(records.record_run(spec("tensor_train", samples=640, replicates=4, seed=11),
                                                        tmp_path))
    total = sum(r["details"]["training_queries"] for r in manifest["results"]["runs"])
    assert total > 0 and manifest["cost"]["training"]["probability_model_evaluations"] == total
    classical = records.load_manifest(records.record_run(spec("monte_carlo"), tmp_path))
    assert classical["cost"]["training"]["probability_model_evaluations"] == 0


def test_the_comparison_charges_training_and_reports_what_could_not_run(tmp_path) -> None:
    rules = protocol(budgets={"simulations": [32, 1024], "wall_seconds": []}, wall_time_match_range=None,
                     calibration_samples=None, replicates=4)
    path = compare(rules, study(), tmp_path, None)
    report = load_report(path)
    entries = {(e["method"], e["budget"]["value"]): e for e in report["entries"]}
    small, large = entries[("tensor train", 32)], entries[("tensor train", 1024)]
    assert small["status"] == "failed" and "BudgetExceeded" in small["reason"]
    assert large["status"] == "run" and large["samples_per_replicate"] == 1024
    training = large["access"]["training"]["model_probabilities_computed"]
    assert training + large["mean_draws_per_replicate"] * 4 == 4 * 1024
    assert entries[("plain monte carlo".replace("plain ", ""), 1024)]["mean_draws_per_replicate"] == 1024
    assert any("CLASSICAL" in note for note in report["notes"])
    assert not any("No quantum or quantum-inspired method is included" in note for note in report["notes"])
    assert "sims/run" in render_table(report)


def test_the_pre_registered_study_file_is_valid_and_unchanged() -> None:
    # Format check only: this test must never run the study.
    data = json.loads((ENGINE_ROOT / "examples" / "comparison_study_units_v1.json").read_text(encoding="utf-8"))
    parsed = parse_study(data)
    assert parsed.labels == ("plain monte carlo", "scrambled sobol", "stratified proportional",
                             "stratified neyman", "importance", "tensor train")
    settings = {m["label"]: m["settings"] for m in data["methods"]}
    assert settings["tensor train"] == {"type": "tensor_train", "max_rank": 4, "relative_tolerance": 1e-12,
                                        "sweeps": 1, "tail_boost": 0.0, "tail_level": None, "defensive_weight": 0.1}
    assert settings["importance"]["defensive_weight"] == 0.1
    assert settings["importance"]["proposal"]["weights"] == [0.3, 0.3, 0.4]
    assert data["model"]["weights"] == [0.95, 0.035, 0.015] and data["threshold"] == 18

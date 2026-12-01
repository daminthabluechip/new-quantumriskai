"""One real small comparison, checked against the run records it was built from. SYNTHETIC."""

import copy
import getpass
import json
import math
import os
import platform
import stat
from pathlib import Path

import pytest

from conftest import ENGINE_ROOT
from fixtures.synthetic_comparison import protocol, study
from quantumrisk.core import EngineValidationError
from quantumrisk.harness import compare as harness
from quantumrisk.harness.__main__ import main
from quantumrisk.harness.protocol import CALIBRATION_SEED_OFFSET
from quantumrisk.tracking import environment, manifest as records


@pytest.fixture(scope="module")
def comparison(tmp_path_factory) -> dict:
    calls: list = []

    def recording(specification, directory, *arguments):
        calls.append(copy.deepcopy(specification))
        return records.record_run(specification, directory, *arguments)

    folder = tmp_path_factory.mktemp("comparisons")
    path = harness.compare(protocol(), study(), folder, None, record=recording)
    return {"path": path, "report": harness.load_report(path), "calls": calls}


def entry(report: dict, method: str, kind: str, value) -> dict:
    return next(e for e in report["entries"]
                if e["method"] == method and e["budget"] == {"type": kind, "value": value})


def manifest_of(comparison: dict, run_id: str) -> dict:
    return records.load_manifest(comparison["path"].parent / "runs" / run_id)


def test_every_method_and_budget_is_listed_including_those_not_run(comparison) -> None:
    report = comparison["report"]
    assert len(report["entries"]) == 5 * 3
    not_run = {(e["method"], e["budget"]["value"]): e["reason"] for e in report["entries"]
               if e["status"] != "run" and e["budget"]["type"] == "simulations"}
    assert set(not_run) == {("sobol", 100), ("costly tuning", 64), ("costly tuning", 100)}
    assert "power of two" in not_run[("sobol", 100)] and "tuning" in not_run[("costly tuning", 64)]
    for item in report["entries"]:
        if item["status"] != "run":
            assert item["run_id"] is None and item["targets"] is None and item["reason"]


def test_equal_simulations_include_pilot_and_declared_tuning(comparison) -> None:
    report = comparison["report"]
    for method, samples, tuning in [("plain", 100, 0), ("strata", 100, 0), ("weighted", 70, 30)]:
        item = entry(report, method, "simulations", 100)
        assert (item["samples_per_replicate"], item["charged_tuning_samples_per_replicate"]) == (samples, tuning)
        stored = manifest_of(comparison, item["run_id"])
        assert stored["method"]["budget"] == {"samples": samples, "replicates": 3}
        drawn = item["access"]["training"]["histories_drawn"] + item["access"]["inference"]["histories_drawn"]
        assert drawn == samples * 3


def test_queries_are_reported_per_replicate_under_the_draft_definition(comparison) -> None:
    report = comparison["report"]
    assert entry(report, "plain", "simulations", 100)["queries_per_replicate"] == 0
    weighted = entry(report, "weighted", "simulations", 100)
    assert weighted["queries_per_replicate"] == 2 * 70
    assert weighted["access"]["inference"]["model_probabilities_computed"] == 3 * 70


def test_estimates_and_errors_come_from_the_run_records(comparison) -> None:
    report = comparison["report"]
    reference = {r["target"]: r for r in report["reference"]["targets"]}
    for item in report["entries"]:
        if item["status"] != "run":
            continue
        stored = manifest_of(comparison, item["run_id"])
        assert stored["manifest_sha256"] == item["manifest_sha256"]
        assert [t["target"] for t in item["targets"]] == list(reference)
        for position, target in enumerate(item["targets"]):
            estimates = [r["targets"][position]["estimate"] for r in stored["results"]["runs"]]
            low, high = reference[target["target"]]["lower"], reference[target["target"]]["upper"]
            mean = sum(estimates) / 3
            assert target["mean_estimate"] == pytest.approx(mean, rel=1e-12)
            nearest = min(max(mean, low), high)
            smallest = math.sqrt(sum((v - nearest) ** 2 for v in estimates) / 3)
            assert target["rmse_range"][0] == pytest.approx(smallest, rel=1e-9, abs=1e-15)
            assert target["rmse_range"][1] >= target["rmse_range"][0]


def test_a_bounded_reference_is_never_called_exact(comparison) -> None:
    report = comparison["report"]
    assert {r["status"] for r in report["reference"]["targets"]} == {"bounded"}
    statuses = {t["accuracy_status"] for e in report["entries"] if e["targets"] for t in e["targets"]}
    assert "exact_reference" not in statuses and "usable_range" in statuses


def test_the_reference_is_recorded_last_and_no_method_receives_it(comparison) -> None:
    calls = comparison["calls"]
    assert [c["method"]["type"] for c in calls].count("exact") == 1 and calls[-1]["method"]["type"] == "exact"
    for call in calls[:-1]:
        assert "reference" not in json.dumps(call).lower()
    stored = manifest_of(comparison, comparison["report"]["reference"]["run_id"])
    assert stored["results"]["targets"] == comparison["report"]["reference"]["targets"]


def test_equal_time_uses_two_recorded_calibrations_with_other_seeds(comparison) -> None:
    calls = comparison["calls"]
    seeds = {"calibration": set(), "main": set()}
    for call in calls[:-1]:
        seeds["calibration" if call["title"].startswith("calibration") else "main"].add(call["root_seed"])
    assert seeds["main"] == {5}
    assert seeds["calibration"] == {5 + CALIBRATION_SEED_OFFSET + 1, 5 + CALIBRATION_SEED_OFFSET + 2}
    for item in comparison["report"]["entries"]:
        if item["budget"]["type"] == "wall_seconds" and item["status"] == "run":
            assert len(item["calibration_run_ids"]) == 2
            second = manifest_of(comparison, item["calibration_run_ids"][1])
            rate = second["cost"]["wall_seconds"] / 2 / second["method"]["budget"]["samples"]
            expected = harness.samples_for_wall_budget(
                next(m for m in study()["methods"] if m["label"] == item["method"])["settings"], 0.05, rate)
            assert item["samples_per_replicate"] == expected
            used = item["wall_seconds_per_replicate"] / 0.05
            assert item["fraction_of_wall_budget_used"] == pytest.approx(used)
            assert item["time_matched"] is (0.8 <= item["fraction_of_wall_budget_used"] <= 1.25)
            if item["method"] == "sobol":
                assert expected & (expected - 1) == 0
        else:
            assert item["fraction_of_wall_budget_used"] is None and item["time_matched"] is None


def test_the_report_is_labelled_exploratory_and_ranks_nothing(comparison) -> None:
    report = comparison["report"]
    assert report["label"].startswith("EXPLORATORY") and report["protocol"]["status"] == "draft"
    assert report["synthetic"] is True

    def keys(value):
        if isinstance(value, dict):
            for key, child in value.items():
                yield key.lower()
                yield from keys(child)
        elif isinstance(value, list):
            for child in value:
                yield from keys(child)

    assert not any(word in key for key in keys(report) for word in ("rank", "winner", "best", "score", "advantage"))
    table = harness.render_table(report)
    assert table.startswith("EXPLORATORY") and "NOT_RUN" in table and "No ranking or winner" in table


def test_no_user_machine_or_path_appears_in_a_report(comparison) -> None:
    text = comparison["path"].read_text(encoding="utf-8").replace("\\\\", "\\").lower()
    for value in (getpass.getuser(), str(Path.home()), platform.node(), str(ENGINE_ROOT.parent)):
        assert len(value) <= 2 or value.lower() not in text


def test_the_report_is_read_only(comparison) -> None:
    assert not comparison["path"].stat().st_mode & stat.S_IWRITE


def rewrite(comparison, change, recompute: bool, tmp_path: Path) -> Path:
    data = json.loads(comparison["path"].read_text(encoding="utf-8"))
    change(data)
    if recompute:
        del data["report_sha256"]
        data["report_sha256"] = environment.sha256_json(data)
    target = comparison["path"].parent / f"altered-{tmp_path.name}.json"
    target.write_text(json.dumps(data), encoding="utf-8")
    return target


@pytest.mark.parametrize("change", [lambda d: d.update(label="Approved"),
                                    lambda d: d["entries"][0]["targets"][0].update(mean_estimate=0.0)])
def test_an_edited_report_is_detected(comparison, tmp_path, change) -> None:
    with pytest.raises(EngineValidationError, match="has been changed"):
        harness.load_report(rewrite(comparison, change, False, tmp_path))


def test_a_report_pointing_to_a_different_record_is_detected_even_with_a_new_hash(comparison, tmp_path) -> None:
    def swap(data):
        data["reference"]["manifest_sha256"] = data["entries"][0]["manifest_sha256"]

    with pytest.raises(EngineValidationError, match="not the one"):
        harness.load_report(rewrite(comparison, swap, True, tmp_path))


def test_the_verify_command(comparison, tmp_path, capsys) -> None:
    assert main(["verify", str(comparison["path"])]) == 0
    assert "EXPLORATORY" in capsys.readouterr().out
    bad = rewrite(comparison, lambda d: d.update(label="x"), False, tmp_path)
    assert main(["verify", str(bad)]) == 2


def test_approved_rules_outside_the_repository_cannot_be_used(tmp_path: Path) -> None:
    rules = protocol(status="approved", approval={"date": "2026-12-01", "note": "synthetic"})
    path = tmp_path / "rules.json"
    path.write_text(json.dumps(rules), encoding="utf-8")
    with pytest.raises(EngineValidationError, match="inside the repository"):
        harness.compare(rules, study(), tmp_path / "out", path)
    with pytest.raises(EngineValidationError, match="file path"):
        harness.compare(rules, study(), tmp_path / "out", None)
    assert not (tmp_path / "out").exists()


def test_a_method_that_fails_while_running_is_listed_not_dropped(tmp_path: Path) -> None:
    rules = protocol(budgets={"simulations": [8], "wall_seconds": []}, calibration_samples=None,
                     wall_time_match_range=None)
    methods = [m for m in study()["methods"] if m["label"] in ("plain", "strata")]
    report = harness.load_report(harness.compare(rules, study(methods=methods), tmp_path, None))
    assert [(e["method"], e["status"]) for e in report["entries"]] == [("plain", "run"), ("strata", "failed")]
    assert "at least" in report["entries"][1]["reason"]

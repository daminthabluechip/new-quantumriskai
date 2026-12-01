"""Comparison rules and study: strict, nothing defaulted; approved rules must be committed. SYNTHETIC."""

import copy
import json
import subprocess
from pathlib import Path

import pytest

from conftest import ENGINE_ROOT
from fixtures.synthetic_comparison import protocol, study
from quantumrisk.core import EngineValidationError, QuantumRiskError
from quantumrisk.harness.compare import _NotRun, samples_for_simulation_budget, samples_for_wall_budget
from quantumrisk.harness.protocol import parse_protocol, parse_study, require_committed_rules, run_specification

APPROVAL = {"date": "2026-12-01", "note": "synthetic test approval"}


def test_a_draft_and_an_approved_protocol_parse() -> None:
    assert parse_protocol(protocol()).status == "draft"
    assert parse_protocol(protocol(status="approved", approval=APPROVAL)).status == "approved"


@pytest.mark.parametrize("key", sorted(protocol()))
def test_every_rule_is_required(key: str) -> None:
    data = protocol()
    del data[key]
    with pytest.raises(EngineValidationError, match="missing"):
        parse_protocol(data)


@pytest.mark.parametrize(
    "changes",
    [{"extra": 1}, {"status": "final"}, {"approval": APPROVAL}, {"status": "approved"},
     {"status": "approved", "approval": {"date": "1 Dec", "note": "x"}},
     {"status": "approved", "approval": {"date": "2026-12-01", "note": ""}},
     {"status": "approved", "approval": {"date": "2026-12-01"}},
     {"query_definition": "calls"}, {"tuning_rule": "free"}, {"budgets": {"simulations": [], "wall_seconds": []}},
     {"budgets": {"simulations": [64]}}, {"budgets": {"simulations": [0], "wall_seconds": []}},
     {"budgets": {"simulations": [64, 64], "wall_seconds": []}},
     {"budgets": {"simulations": [], "wall_seconds": [0]}}, {"budgets": {"simulations": [], "wall_seconds": [-1]}},
     {"calibration_samples": None}, {"replicates": 1}, {"root_seed": -1}, {"max_reference_width_fraction": 0},
     {"confidence_level": 95}, {"schema_version": 2}],
)
def test_wrong_rules_are_rejected(changes) -> None:
    with pytest.raises(QuantumRiskError):
        parse_protocol(protocol(**changes))


def test_without_wall_budgets_calibration_must_be_null() -> None:
    budgets = {"simulations": [64], "wall_seconds": []}
    parse_protocol(protocol(budgets=budgets, calibration_samples=None, wall_time_match_range=None))
    with pytest.raises(EngineValidationError, match="null"):
        parse_protocol(protocol(budgets=budgets, wall_time_match_range=None))
    with pytest.raises(EngineValidationError, match="null"):
        parse_protocol(protocol(budgets=budgets, calibration_samples=None))


@pytest.mark.parametrize("value", [None, [0.8], [0, 1.25], [1.1, 1.25], [0.8, 0.9], "wide", [0.8, float("inf")]])
def test_a_time_match_range_is_required_with_time_budgets_and_must_contain_one(value) -> None:
    with pytest.raises(QuantumRiskError):
        parse_protocol(protocol(wall_time_match_range=value))


@pytest.mark.parametrize(("used", "matched"), [(0.79, False), (0.8, True), (1.0, True), (1.25, True), (1.26, False)])
def test_time_matching_includes_the_ends_of_the_range(used: float, matched: bool) -> None:
    rules = parse_protocol(protocol())
    low, high = rules.wall_time_match_range
    assert (low <= used <= high) is matched


@pytest.mark.parametrize(
    "change",
    [lambda d: d.pop("reference"), lambda d: d.update(extra=1), lambda d: d.update(methods=[]),
     lambda d: d["methods"][0].update(label=d["methods"][1]["label"]),
     lambda d: d["methods"][0]["settings"].update(confidence_level=0.95),
     lambda d: d["methods"][0]["settings"].pop("amount_interval"),
     lambda d: d["methods"][0]["settings"].update(type="exact"), lambda d: d["reference"].update(extra=1),
     lambda d: d["model"].update(synthetic=False)],
)
def test_wrong_studies_are_rejected(change) -> None:
    data = study()
    change(data)
    with pytest.raises(QuantumRiskError):
        parse_study(data)


def test_a_method_specification_takes_the_level_from_the_protocol_and_holds_no_reference() -> None:
    parsed = parse_study(study())
    specification = run_specification(parsed, parsed.data["methods"][0]["settings"], "t", 64, 3, 5, 0.9)
    assert specification["method"]["confidence_level"] == 0.9
    assert "reference" not in json.dumps(specification) and "count_limits" not in json.dumps(specification)


@pytest.mark.parametrize("name", ["comparison_protocol_DRAFT.json", "comparison_study_case_a.json"])
def test_the_draft_and_study_examples_are_valid(name: str) -> None:
    data = json.loads((ENGINE_ROOT / "examples" / name).read_text(encoding="utf-8"))
    if "protocol" in name:
        assert parse_protocol(data).status == "draft" and data["approval"] is None
    else:
        parse_study(data)


def test_the_approved_version_1_rules_are_unchanged() -> None:
    # Approved 2 December 2026. Changing any value needs new rules and a new approval, not an edit here.
    rules = parse_protocol(json.loads((ENGINE_ROOT / "examples" / "comparison_protocol_v1.json").read_text("utf-8")))
    assert rules.status == "approved" and rules.data["approval"]["date"] == "2026-12-02"
    assert rules.simulation_budgets == (4096, 16384, 65536) and rules.wall_budgets == (0.25, 1.0)
    assert rules.wall_time_match_range == (0.8, 1.25) and rules.replicates == 100 and rules.root_seed == 2000
    assert rules.calibration_samples == 16384
    assert rules.max_reference_width_fraction == 0.01 and rules.confidence_level == 0.95


# ---------- approved rules must be fixed before the results ----------

def git(repository: Path, *arguments: str) -> None:
    subprocess.run(["git", "-C", str(repository), "-c", "user.name=t", "-c", "user.email=t@example.invalid",
                    *arguments], capture_output=True, check=True)


@pytest.fixture
def repository(tmp_path: Path) -> Path:
    root = tmp_path / "repo"
    root.mkdir()
    git(root, "init", "-q")
    (root / "rules.json").write_text("{}", encoding="utf-8")
    (root / "code.txt").write_text("one", encoding="utf-8")
    git(root, "add", "-A")
    git(root, "commit", "-q", "-m", "x")
    return root


def test_committed_unchanged_rules_in_a_clean_tree_are_accepted(repository: Path) -> None:
    require_committed_rules(repository / "rules.json", repository)


def test_rules_that_were_never_committed_are_refused(repository: Path) -> None:
    (repository / "new_rules.json").write_text("{}", encoding="utf-8")
    with pytest.raises(EngineValidationError, match="must be committed"):
        require_committed_rules(repository / "new_rules.json", repository)


@pytest.mark.parametrize("name", ["rules.json", "code.txt"], ids=["rules edited", "code edited"])
def test_any_uncommitted_change_is_refused(repository: Path, name: str) -> None:
    (repository / name).write_text("changed", encoding="utf-8")
    with pytest.raises(EngineValidationError, match="uncommitted"):
        require_committed_rules(repository / "rules.json", repository)


def test_rules_outside_the_repository_are_refused(repository: Path, tmp_path: Path) -> None:
    outside = tmp_path / "rules.json"
    outside.write_text("{}", encoding="utf-8")
    with pytest.raises(EngineValidationError, match="inside the repository"):
        require_committed_rules(outside, repository)


# ---------- budgets ----------

SETTINGS = {entry["label"]: entry["settings"] for entry in study()["methods"]}


@pytest.mark.parametrize(("label", "budget", "expected"), [
    ("plain", 100, 100), ("sobol", 64, 64), ("strata", 100, 100), ("weighted", 100, 70), ("weighted", 31, 1),
    ("costly tuning", 101, 1),
])
def test_equal_simulations_charge_declared_tuning(label: str, budget: int, expected: int) -> None:
    assert samples_for_simulation_budget(SETTINGS[label], budget) == expected


@pytest.mark.parametrize(("label", "budget"), [("sobol", 100), ("weighted", 30), ("weighted", 29),
                                               ("costly tuning", 64), ("costly tuning", 100)])
def test_a_budget_that_cannot_be_met_is_never_silently_changed(label: str, budget: int) -> None:
    with pytest.raises(_NotRun):
        samples_for_simulation_budget(SETTINGS[label], budget)


@pytest.mark.parametrize(("label", "seconds", "rate", "expected"), [
    ("plain", 1.0, 0.001, 1000), ("sobol", 1.0, 0.001, 512), ("weighted", 1.0, 0.001, 970),
    ("sobol", 1.0, 1 / 1024, 1024), ("plain", 0.5, 0.001, 500),
])
def test_equal_time_converts_the_calibrated_rate_to_draws(label, seconds, rate, expected) -> None:
    assert samples_for_wall_budget(SETTINGS[label], seconds, rate) == expected


def test_equal_time_with_nothing_left_after_tuning_is_not_run() -> None:
    with pytest.raises(_NotRun):
        samples_for_wall_budget(SETTINGS["weighted"], 0.03, 0.001)

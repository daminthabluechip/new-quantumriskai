"""The comparison with a deliberately WIDE reference, and what must stay separate. SYNTHETIC.

A narrow reference hides mistakes: using one point of it looks the same as using the range.
Here the exact engine is cut off after one event of each kind, so the reference is wide.
"""

import copy

import pytest

from fixtures.synthetic_comparison import protocol, study
from quantumrisk.harness import compare as harness
from quantumrisk.harness.protocol import CALIBRATION_SEED_OFFSET
from quantumrisk.tracking import manifest as records


def plain_only():
    return [m for m in study()["methods"] if m["label"] == "plain"]


@pytest.fixture(scope="module")
def wide(tmp_path_factory) -> dict:
    rules = protocol(budgets={"simulations": [400], "wall_seconds": []}, calibration_samples=None,
                     wall_time_match_range=None)
    data = study(methods=plain_only(), reference={"count_limits": [0, 0, 0]})
    return harness.load_report(harness.compare(rules, data, tmp_path_factory.mktemp("wide"), None))


def test_errors_against_a_wide_reference_are_ranges_spanning_its_whole_width(wide) -> None:
    reference = {r["target"]: r for r in wide["reference"]["targets"]}
    for target in wide["entries"][0]["targets"]:
        low, high = reference[target["target"]]["lower"], reference[target["target"]]["upper"]
        assert high - low > 0.01, target["target"]  # the reference really is wide
        assert target["bias_range"][1] - target["bias_range"][0] == pytest.approx(high - low, rel=1e-12)
        assert target["bias_range"] == pytest.approx(
            [target["mean_estimate"] - high, target["mean_estimate"] - low], rel=1e-12)
        assert target["rmse_range"][1] > target["rmse_range"][0]


def test_a_wide_reference_is_marked_too_wide_for_accuracy_claims(wide) -> None:
    assert {t["accuracy_status"] for t in wide["entries"][0]["targets"]} == {"reference_too_wide"}
    assert "reference_too_wide" in harness.render_table(wide)


def test_no_interval_is_said_to_contain_a_reference_range_it_only_overlaps(wide) -> None:
    reference = {r["target"]: r for r in wide["reference"]["targets"]}
    for target in wide["entries"][0]["targets"]:
        interval = target["interval"]
        low, high = reference[target["target"]]["lower"], reference[target["target"]]["upper"]
        contains = interval["lower"] <= low and high <= interval["upper"]
        assert (target["interval_against_reference"] == "contains_all_of_reference_range") is contains
    assert any(t["interval_against_reference"] != "contains_all_of_reference_range"
               for t in wide["entries"][0]["targets"])


@pytest.mark.parametrize(("width", "status"), [(0.0, "usable_range"), (1e-6, "usable_range"),
                                               (50.0, "reference_too_wide")])
def test_assessing_an_entry_uses_both_ends_of_the_reference(width: float, status: str) -> None:
    entry = {"raw_targets": [{"target": "expected_loss", "estimates": [4.0, 6.0], "interval": None,
                              "truncation_bias_bound": None}]}
    reference = {"expected_loss": {"status": "bounded", "lower": 5.0, "upper": 5.0 + width}}
    harness._assess(entry, reference, 0.01)
    result = entry["targets"][0]
    assert result["bias_range"] == [pytest.approx(-width), pytest.approx(0.0)]
    assert result["accuracy_status"] == status
    assert result["rmse_range"][0] == pytest.approx(1.0)


def test_no_stored_calibration_run_shares_a_seed_with_a_stored_main_run(tmp_path) -> None:
    rules = protocol(budgets={"simulations": [], "wall_seconds": [0.05]})
    path = harness.compare(rules, study(methods=plain_only()), tmp_path, None)
    report = harness.load_report(path)
    item = report["entries"][0]
    seeds = [records.load_manifest(path.parent / "runs" / run_id)["randomness"]["root_seed"]
             for run_id in item["calibration_run_ids"]]
    main_seed = records.load_manifest(path.parent / "runs" / item["run_id"])["randomness"]["root_seed"]
    assert main_seed == 5 and main_seed not in seeds and len(set(seeds)) == 2
    assert all(seed >= CALIBRATION_SEED_OFFSET for seed in seeds)

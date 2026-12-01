"""Comparison rules version 1, section 5, on hand-written reports (made-up numbers)."""

import pytest

from quantumrisk.core import EngineValidationError
from quantumrisk.harness.criterion import NOT_SHOWN, SHOWN, evaluate_criterion, render_criterion

R3, R5 = "exceedance", "both_exhausted"


def entry(method, kind, value, ranges, **changes):
    candidate = method == "tt"
    data = {
        "method": method, "method_type": "tensor_train" if candidate else "monte_carlo",
        "budget": {"type": kind, "value": value}, "status": "run", "reason": None,
        "time_matched": True if kind == "wall_seconds" else None,
        "samples_per_replicate": 1000, "mean_draws_per_replicate": 600.0 if candidate else 1000.0,
        "access": {"training": {"model_probabilities_computed": 4000 if candidate else 0}},
        "targets": [{"target": t, "rmse_range": list(r), "accuracy_status": "exact_reference"}
                    for t, r in zip((R3, R5), ranges)],
    }
    data.update(changes)
    return data


def report(entries, status="approved", methods=("tt", "mc", "other")):
    return {
        "protocol": {"status": status, "content": {"replicates": 10}},
        "study": {"content": {"methods": [
            {"label": m, "settings": {"type": "tensor_train" if m.startswith("tt") else "monte_carlo"}}
            for m in methods]}},
        "entries": entries,
    }


def passing(**tt_changes):
    return [
        entry("tt", "simulations", 1000, [(1.0, 1.0), (2.0, 2.0)], **tt_changes),
        entry("mc", "simulations", 1000, [(2.0, 2.5), (4.0, 4.5)]),
        entry("other", "simulations", 1000, [(3.0, 3.0), (9.0, 9.0)]),
        entry("tt", "wall_seconds", 1.0, [(1.0, 2.0), (2.0, 4.0)]),
        entry("mc", "wall_seconds", 1.0, [(2.0, 2.5), (4.0, 4.5)]),
    ]


def test_exactly_half_and_exactly_equal_time_pass() -> None:
    result = evaluate_criterion(report(passing()))
    assert result["conclusion"] == SHOWN
    assert [c["ratio"] for c in result["simulation_comparisons"]] == [0.5, 0.5]
    assert result["condition_2_not_worse_at_matched_time"] is True
    assert "passed" in render_criterion(result)


@pytest.mark.parametrize("ranges", [[(1.0, 1.001), (2.0, 2.0)], [(1.0, 1.0), (2.0, 2.001)]])
def test_either_target_just_above_half_fails(ranges) -> None:
    entries = passing()
    entries[0] = entry("tt", "simulations", 1000, ranges)
    result = evaluate_criterion(report(entries))
    assert result["conclusion"] == NOT_SHOWN and not result["condition_1_half_rmse_at_equal_simulations"]


def test_the_best_classical_method_is_chosen_per_target() -> None:
    entries = passing()
    entries[2] = entry("other", "simulations", 1000, [(3.0, 3.0), (3.0, 9.0)])
    result = evaluate_criterion(report(entries))
    chosen = {c["target"]: c["best_classical_method"] for c in result["simulation_comparisons"]}
    assert chosen == {R3: "mc", R5: "other"} and result["conclusion"] == NOT_SHOWN


def test_one_failing_budget_fails_condition_1() -> None:
    entries = passing() + [entry("tt", "simulations", 4000, [(1.0, 1.9), (1.0, 1.0)]),
                           entry("mc", "simulations", 4000, [(2.0, 2.0), (4.0, 4.0)])]
    assert evaluate_criterion(report(entries))["conclusion"] == NOT_SHOWN


def test_worse_at_matched_time_fails() -> None:
    entries = passing()
    entries[3] = entry("tt", "wall_seconds", 1.0, [(1.0, 2.01), (2.0, 4.0)])
    result = evaluate_criterion(report(entries))
    assert result["condition_2_not_worse_at_matched_time"] is False and result["conclusion"] == NOT_SHOWN


@pytest.mark.parametrize("which", [3, 4])
def test_an_unmatched_time_pair_cannot_be_checked(which) -> None:
    entries = passing()
    entries[which]["time_matched"] = False
    result = evaluate_criterion(report(entries))
    assert result["condition_2_not_worse_at_matched_time"] is None
    assert result["time_budgets_without_a_matched_pair"] == [1.0] and result["conclusion"] == SHOWN


def test_an_unmatched_tensor_train_is_not_compared_even_if_it_is_worse() -> None:
    entries = passing()
    entries[3] = entry("tt", "wall_seconds", 1.0, [(9.0, 9.0), (9.0, 9.0)], time_matched=False)
    result = evaluate_criterion(report(entries))
    assert result["time_comparisons"] == [] and result["condition_2_not_worse_at_matched_time"] is None
    assert result["conclusion"] == SHOWN


def test_a_time_failure_is_named_in_the_text_and_the_conclusion() -> None:
    entries = passing()
    entries[3] = entry("tt", "wall_seconds", 1.0, [(1.0, 2.01), (2.0, 4.0)])
    result = evaluate_criterion(report(entries))
    text = render_criterion(result)
    assert "seconds=1.0 exceedance" in text and "FAILED" in text and text.endswith(NOT_SHOWN)


def test_a_budget_it_could_not_run_is_listed_and_running_none_fails() -> None:
    missed = {"status": "failed", "reason": "too few"}
    entries = passing() + [entry("tt", "simulations", 100, [(0, 0), (0, 0)], **missed),
                           entry("mc", "simulations", 100, [(2.0, 2.0), (4.0, 4.0)])]
    result = evaluate_criterion(report(entries))
    assert result["conclusion"] == SHOWN
    assert result["budgets_the_tensor_train_could_not_run"][0]["reason"] == "too few"
    assert "could not run" in render_criterion(result)
    only = [entry("tt", "simulations", 1000, [(0, 0), (0, 0)], **missed), passing()[1]]
    assert evaluate_criterion(report(only))["conclusion"] == NOT_SHOWN


def test_no_training_queries_at_all_fails() -> None:
    changes = {"access": {"training": {"model_probabilities_computed": 0}}, "mean_draws_per_replicate": 1000.0}
    result = evaluate_criterion(report(passing(**changes)))
    assert not result["condition_3_training_charged"] and result["conclusion"] == NOT_SHOWN


def test_draws_that_do_not_add_up_to_the_allowance_fail() -> None:
    result = evaluate_criterion(report(passing(mean_draws_per_replicate=601.0)))
    assert not result["condition_3_training_charged"] and result["conclusion"] == NOT_SHOWN


def test_a_tensor_train_reference_that_is_too_wide_fails() -> None:
    entries = passing()
    entries[0]["targets"][1]["accuracy_status"] = "reference_too_wide"
    result = evaluate_criterion(report(entries))
    assert not result["condition_4_references_usable"] and result["conclusion"] == NOT_SHOWN


def test_a_classical_reference_that_is_too_wide_fails() -> None:
    entries = passing()
    entries[1]["targets"][0]["accuracy_status"] = "reference_too_wide"
    result = evaluate_criterion(report(entries))
    assert not result["condition_4_references_usable"] and result["conclusion"] == NOT_SHOWN


def test_both_kinds_of_usable_reference_are_accepted() -> None:
    entries = passing()
    entries[1]["targets"][0]["accuracy_status"] = "usable_range"
    assert evaluate_criterion(report(entries))["condition_4_references_usable"] is True


def test_draft_rules_are_marked_exploratory() -> None:
    assert evaluate_criterion(report(passing(), status="draft"))["conclusion"].startswith("EXPLORATORY")


@pytest.mark.parametrize("methods", [("mc",), ("tt", "tt2", "mc")])
def test_there_must_be_exactly_one_candidate(methods) -> None:
    with pytest.raises(EngineValidationError):
        evaluate_criterion(report(passing(), methods=methods))

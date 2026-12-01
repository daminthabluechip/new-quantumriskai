"""The go/no-go criterion of comparison rules version 1, section 5, applied to a report.

The readings of the rule text were fixed before the study was run
(docs/research/tensor-train-comparison-plan.md, section 5). Every comparison is
conservative: the tensor train's **largest** RMSE value against the **smallest**
value of the best classical method.

This applies a rule written in advance. It does not rank methods, and passing is
**never** evidence of quantum advantage or of value on real data.
"""

from quantumrisk.core import EngineValidationError
from quantumrisk.harness.protocol import TENSOR_TRAIN

# R3 and R5, and the fraction of the best classical RMSE the tensor train must reach at equal simulations.
TARGETS = ("exceedance", "both_exhausted")
SIMULATION_FRACTION = 0.5
USABLE_STATUSES = ("exact_reference", "usable_range")

SHOWN = "credible value shown on this synthetic study (not evidence of quantum advantage or of value on real data)"
NOT_SHOWN = "no credible value shown on this study"


def _row(entry: dict, target: str) -> dict:
    return next(t for t in entry["targets"] if t["target"] == target)


def _compare(candidate: dict, classical: list[dict], target: str, fraction: float) -> dict:
    best = min(classical, key=lambda e: _row(e, target)["rmse_range"][0])
    ours = _row(candidate, target)["rmse_range"][1]
    theirs = _row(best, target)["rmse_range"][0]
    return {
        "budget": candidate["budget"]["value"], "target": target, "tensor_train_largest_rmse": ours,
        "best_classical_method": best["method"], "best_classical_smallest_rmse": theirs,
        "ratio": None if theirs == 0 else ours / theirs, "passed": bool(ours <= fraction * theirs),
    }


def evaluate_criterion(report: dict) -> dict:
    """The study must contain exactly one tensor-train method: the candidate cannot be chosen afterwards."""
    content = report["study"]["content"]["methods"]
    candidates = [m["label"] for m in content if m["settings"]["type"] == TENSOR_TRAIN]
    if len(candidates) != 1:
        raise EngineValidationError("report", f"needs exactly one tensor-train method, found {len(candidates)}")
    label = candidates[0]
    ours = [e for e in report["entries"] if e["method"] == label]
    classical = [e for e in report["entries"] if e["method_type"] != TENSOR_TRAIN and e["status"] == "run"]

    def at(kind: str, value, matched_only: bool = False) -> list[dict]:
        return [e for e in classical if e["budget"] == {"type": kind, "value": value}
                and (not matched_only or e["time_matched"])]

    simulation, could_not_run, timed, unmatched, used = [], [], [], [], []
    for entry in ours:
        kind, value = entry["budget"]["type"], entry["budget"]["value"]
        if entry["status"] != "run":
            could_not_run.append({"budget": entry["budget"], "reason": entry["reason"]})
            continue
        if kind == "simulations":
            others = at(kind, value)
            if not others:
                raise EngineValidationError("report", f"no classical method ran at {value} simulations")
            simulation += [_compare(entry, others, t, SIMULATION_FRACTION) for t in TARGETS]
        else:
            others = at(kind, value, matched_only=True)
            if not entry["time_matched"] or not others:
                unmatched.append(value)
                continue
            timed += [_compare(entry, others, t, 1.0) for t in TARGETS]
        used += [entry, *others]

    first = bool(simulation) and all(c["passed"] for c in simulation)
    second = all(c["passed"] for c in timed) if timed else None  # None: no matched pair, so it cannot be checked
    charged = [e for e in ours if e["status"] == "run"]
    replicates = report["protocol"]["content"]["replicates"]
    third = bool(charged) and all(
        e["access"]["training"]["model_probabilities_computed"] > 0
        and e["access"]["training"]["model_probabilities_computed"] + e["mean_draws_per_replicate"] * replicates
        == e["samples_per_replicate"] * replicates
        for e in charged
    )
    fourth = bool(used) and all(_row(e, t)["accuracy_status"] in USABLE_STATUSES for e in used for t in TARGETS)
    shown = first and second is not False and third and fourth
    conclusion = SHOWN if shown else NOT_SHOWN
    if report["protocol"]["status"] != "approved":
        conclusion = f"EXPLORATORY (draft rules): {conclusion}"
    return {
        "tensor_train": label, "protocol_status": report["protocol"]["status"],
        "condition_1_half_rmse_at_equal_simulations": first, "condition_2_not_worse_at_matched_time": second,
        "condition_3_training_charged": third, "condition_4_references_usable": fourth,
        "simulation_comparisons": simulation, "time_comparisons": timed,
        "time_budgets_without_a_matched_pair": unmatched, "budgets_the_tensor_train_could_not_run": could_not_run,
        "conclusion": conclusion,
    }


def render_criterion(result: dict) -> str:
    words = {True: "passed", False: "FAILED", None: "could not be checked (no time-matched pair)"}
    lines = [f"Comparison rules version 1, section 5, for {result['tensor_train']!r}"]
    for key in ("condition_1_half_rmse_at_equal_simulations", "condition_2_not_worse_at_matched_time",
                "condition_3_training_charged", "condition_4_references_usable"):
        lines.append(f"  {key}: {words[result[key]]}")
    for kind, name in (("simulation_comparisons", "simulations"), ("time_comparisons", "seconds")):
        for c in result[kind]:
            ratio = "n/a" if c["ratio"] is None else f"{c['ratio']:.3g}"
            lines.append(
                f"  {name}={c['budget']} {c['target']}: tensor train {c['tensor_train_largest_rmse']:.4g}, best "
                f"classical {c['best_classical_smallest_rmse']:.4g} ({c['best_classical_method']}), ratio {ratio}: "
                f"{'passed' if c['passed'] else 'FAILED'}"
            )
    for value in result["time_budgets_without_a_matched_pair"]:
        lines.append(f"  {value} s: no time-matched pair")
    for item in result["budgets_the_tensor_train_could_not_run"]:
        lines.append(f"  could not run {item['budget']['type']}={item['budget']['value']}: {item['reason']}")
    lines.append(f"Conclusion: {result['conclusion']}")
    return "\n".join(lines)

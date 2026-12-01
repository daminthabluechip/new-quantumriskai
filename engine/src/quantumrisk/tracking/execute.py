"""Run a specification and turn the engine's results into plain JSON.

No reference values are loaded and no error against a reference is computed.
"""

import time
from typing import Any

from quantumrisk.analytics.targets import TargetId
from quantumrisk.core import BIT_GENERATOR, ModelAccess
from quantumrisk.tracking.spec import RunSpec, build_estimator, build_sampler, build_term_state

QUERY_DEFINITION = "undecided (MI-42): raw counts only"


def _interval(interval: Any) -> dict | None:
    if interval is None:
        return None
    return {
        "status": interval.status.value, "method": interval.method.value,
        "confidence_level": interval.confidence_level, "lower": interval.ci_lower, "upper": interval.ci_upper,
        "reason": interval.reason, "warnings": list(interval.warnings),
    }


def execute(spec: RunSpec) -> dict:
    """The run's results, randomness, cost counts and labels. Timings are kept apart from results.

    Engine libraries are loaded **before** timing starts, so the times describe the
    calculation (building the model, the runs and combining them), not library loading.
    """
    _load_engine(spec.method)
    started_wall, started_cpu = time.perf_counter(), time.process_time()
    output = _exact(spec) if spec.method == "exact" else _sampling(spec)
    output["timing"] = {
        "wall_seconds": time.perf_counter() - started_wall, "cpu_seconds": time.process_time() - started_cpu,
    }
    return output


def _load_engine(method: str) -> None:
    import importlib

    modules = ["quantumrisk.engines.classical", "quantumrisk.engines.classical.samplers",
               "quantumrisk.models.term_state.joint_losses", "quantumrisk.models.dependence"]
    if method != "exact":
        modules += [f"quantumrisk.engines.classical.{name}" for name in
                    ("monte_carlo", "sobol", "stratified", "importance", "replicates")]
    if method == "tensor_train":
        modules.append("quantumrisk.engines.quantum_inspired.pipeline")
    modules += ["quantumrisk.models.state_models", "quantumrisk.models.term_state.unit_losses"]
    for name in modules:
        importlib.import_module(name)


def _exact(spec: RunSpec) -> dict:
    from quantumrisk.engines.classical.exact import exact_evaluate

    state = build_term_state(spec.data["model"], spec.unit, spec.data["method"]["count_limits"])
    result = exact_evaluate(state, spec.bonds, spec.threshold)
    targets = [
        {"target": r.target.value, "status": r.status.value, "lower": r.lower, "upper": r.upper}
        for r in result.report.results
    ]
    return {
        "results": {
            "kind": "exact", "targets": targets, "truncation_bound": result.truncation_bound,
            "note": "Bounds come from truncation. They are not confidence intervals.",
        },
        "randomness": {"root_seed": None, "bit_generator": None, "streams": []},
        "counts": {
            "samples_drawn": 0, "probability_model_calls": 0, "probability_model_evaluations": 0,
            "pilot_samples": 0, "declared_proposal_tuning_samples": 0, "query_definition": QUERY_DEFINITION,
            # The exact engine builds the whole joint distribution; it draws nothing.
            "access": {"training": _plain(ModelAccess()),
                       "inference": _plain(ModelAccess(full_table_cells_read=int(state.joint.probabilities.size)))},
        },
        "labels": {"synthetic": result.synthetic, "model_status": result.model_status,
                   "assumptions": list(result.assumptions)},
    }


def _sampling(spec: RunSpec) -> dict:
    sampler = build_sampler(spec.data["model"], spec.unit)
    estimator, level = build_estimator(spec.data["method"], sampler, spec.unit)
    runs = [
        estimator.estimate(
            sampler, spec.bonds, spec.threshold, samples=spec.samples, root_seed=spec.root_seed,
            replicate=number, problem_id=spec.data["problem_id"],
        )
        for number in range(spec.replicates)
    ]
    per_run = []
    for run in runs:
        rows = []
        for item in run.targets:
            interval = getattr(item, "interval", None)
            rows.append({
                "target": item.target.value, "estimate": item.estimate,
                "standard_error": getattr(item, "standard_error", None), "interval": _interval(interval),
            })
        entry: dict = {"stream_key": list(run.stream_key), "samples_drawn": run.samples_drawn,
                       "configuration_hash": run.configuration_hash, "targets": rows}
        for name in ("truncation_probability", "dimension"):
            if hasattr(run, name):
                entry[name] = getattr(run, name)
        details = getattr(run, "details", None)
        if details is not None:
            entry["details"] = _plain(details)
        per_run.append(entry)

    pilot = sum(getattr(getattr(r, "details", None), "pilot_samples", 0) for r in runs)
    tuning = spec.data["method"].get("proposal_tuning_samples", 0)
    return {
        "results": {
            "kind": "sampling", "runs": per_run, "combined": _combine(spec, runs, level),
            "note": "Intervals cover sampling variability only, not whether the model is right.",
        },
        "randomness": {
            "root_seed": spec.root_seed, "bit_generator": BIT_GENERATOR,
            "streams": [list(r.stream_key) for r in runs],
        },
        "counts": {
            "samples_drawn": sum(r.samples_drawn for r in runs),
            # The tensor train reads p through the ProbabilityModel interface; its calls are not kept.
            "probability_model_calls": None if spec.method == "tensor_train" else 0,
            "training_probability_model_evaluations": (
                sum(r.training_access.model_probabilities_computed for r in runs)
                if spec.method == "tensor_train" else 0
            ),
            "probability_model_evaluations": sum(r.probability_model_evaluations for r in runs),
            "pilot_samples": pilot, "declared_proposal_tuning_samples": tuning,
            "query_definition": QUERY_DEFINITION,
            "access": {
                "training": _plain(sum((getattr(r, "training_access", ModelAccess()) for r in runs), ModelAccess())),
                "inference": _plain(sum((r.access for r in runs), ModelAccess())),
            },
        },
        "labels": {"synthetic": any(r.synthetic for r in runs), "model_status": runs[0].model_status,
                   "assumptions": list(runs[0].assumptions)},
    }


def _combine(spec: RunSpec, runs: list, level: float) -> dict:
    """Combined results over the runs, with E3's replicate interval."""
    if len(runs) < 2:
        return {"status": "not_available", "reason": "one run only; see the per-run intervals", "targets": []}
    rows = []
    if spec.method == "monte_carlo":
        from quantumrisk.analytics.intervals import Estimand, replicate_interval
        from quantumrisk.analytics.targets import definition_of
        from quantumrisk.engines.classical.monte_carlo import replicate_estimates

        for target in TargetId:
            if runs[0].target(target).estimate is None:
                rows.append({"target": target.value, "estimate": None, "interval": None})
                continue
            estimand = Estimand(target, spec.bonds, spec.data["problem_id"],
                                spec.threshold if definition_of(target).uses_threshold else None)
            interval = replicate_interval(replicate_estimates(runs, target), estimand, level)
            rows.append({"target": target.value, "estimate": interval.estimate, "interval": _interval(interval)})
        return {"status": "computed", "reason": None, "targets": rows}
    if spec.method == "scrambled_sobol":
        from quantumrisk.engines.classical.sobol import combine_scramblings

        combined = combine_scramblings(runs, level)
    else:
        from quantumrisk.engines.classical.replicates import combine_replicates

        combined = combine_replicates(runs, level)
    for item in combined.targets:
        row = {"target": item.target.value, "estimate": item.estimate, "interval": _interval(item.interval)}
        if hasattr(item, "truncation_bias_bound"):
            row["truncation_bias_bound"] = item.truncation_bias_bound
        rows.append(row)
    return {"status": "computed", "reason": None, "targets": rows}


def _plain(value: Any) -> Any:
    """Dataclass diagnostics as JSON values."""
    import dataclasses
    from enum import Enum

    if isinstance(value, Enum):
        return value.value
    if dataclasses.is_dataclass(value):
        return {f.name: _plain(getattr(value, f.name)) for f in dataclasses.fields(value)}
    if isinstance(value, (list, tuple)):
        return [_plain(v) for v in value]
    return value

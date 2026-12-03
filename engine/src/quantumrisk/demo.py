"""Demo layer: record synthetic runs and summarise them against the exact answer.

A thin layer over run records (``tracking``) and the error ranges of the comparison
tool. It holds no new mathematics and no web code. Only **synthetic** scenarios are
accepted (run records enforce that). Nothing here is the ADB model.

* Every run is recorded with ``record_run``, so it has a manifest with fingerprints.
* The exact reference is itself a recorded run, found or created once per scenario.
* A record whose fingerprints no longer match is **never summarised**: listing shows
  it as unverified and summarising raises.
* No ranking is produced.
"""

import re
from pathlib import Path
from typing import Any

from quantumrisk.core import EngineValidationError
from quantumrisk.core.validation import require_int
from quantumrisk.harness.accuracy_range import error_ranges, interval_against_reference
from quantumrisk.tracking import environment
from quantumrisk.tracking.manifest import MANIFEST_NAME, load_manifest, record_run

DEMO_PARENT = "synthetic demo"
DEMO_PROBLEM_ID = "synthetic-demo"
RUN_ID_PATTERN = re.compile(r"^\d{8}T\d{6}Z-[0-9a-f]{12}$")
MAX_SAMPLES = 65_536
MAX_REPLICATES = 20
SCENARIO_KEYS = ("unit", "bonds", "threshold", "model")


def _check_scenario(scenario: Any) -> dict:
    if not isinstance(scenario, dict) or set(scenario) != set(SCENARIO_KEYS):
        raise EngineValidationError("scenario", f"must hold exactly {SCENARIO_KEYS}")
    return scenario


def require_run_id(run_id: Any) -> str:
    """A run id has a fixed shape, so it can never name another path."""
    if not isinstance(run_id, str) or not RUN_ID_PATTERN.fullmatch(run_id):
        raise EngineValidationError("run_id", "is not a valid run id")
    return run_id


def _specification(scenario: dict, method: dict, title: str, samples: int | None, replicates: int | None,
                   seed: int | None) -> dict:
    return {
        "schema_version": 1, "title": title, "parent_experiment": DEMO_PARENT, "problem_id": DEMO_PROBLEM_ID,
        "unit": scenario["unit"], "model": scenario["model"], "bonds": scenario["bonds"],
        "threshold": scenario["threshold"], "method": method,
        "budget": None if samples is None else {"samples": samples, "replicates": replicates}, "root_seed": seed,
    }


def record_demo_run(scenario: dict, method: dict, label: str, samples: int, replicates: int, seed: int,
                    runs_directory: Path) -> str:
    """Run one method on the scenario and record it. Returns the run id."""
    scenario = _check_scenario(scenario)
    if method.get("type") == "exact":
        raise EngineValidationError("method", "the exact reference is recorded by the demo layer itself")
    n = require_int("samples", samples, minimum=1, maximum=MAX_SAMPLES)
    r = require_int("replicates", replicates, minimum=2, maximum=MAX_REPLICATES)
    s = require_int("seed", seed, minimum=0, maximum=2**32)
    specification = _specification(scenario, method, f"demo: {label}", n, r, s)
    return record_run(specification, Path(runs_directory)).parent.name


def _manifests(runs_directory: Path):
    """(run id, manifest or None if it fails verification) for every demo-looking folder."""
    root = Path(runs_directory)
    if not root.is_dir():
        return
    for folder in sorted(root.iterdir()):
        if not (folder / MANIFEST_NAME).is_file() or not RUN_ID_PATTERN.fullmatch(folder.name):
            continue
        try:
            manifest = load_manifest(folder)
        except EngineValidationError:
            yield folder.name, None
            continue
        if manifest["configuration"]["specification"]["parent_experiment"] == DEMO_PARENT:
            yield folder.name, manifest


def reference_run_id(scenario: dict, runs_directory: Path) -> str:
    """The recorded exact run for this scenario: reused if it exists, otherwise recorded now."""
    scenario = _check_scenario(scenario)
    wanted = environment.sha256_json(scenario["model"])
    for run_id, manifest in _manifests(runs_directory):
        if (manifest is not None and manifest["method"]["settings"]["type"] == "exact"
                and manifest["inputs"]["model_sha256"] == wanted
                and manifest["configuration"]["specification"]["threshold"] == scenario["threshold"]
                and manifest["configuration"]["specification"]["bonds"] == scenario["bonds"]):
            return run_id
    exact = {"type": "exact", "count_limits": None}
    specification = _specification(scenario, exact, "demo reference: exact engine", None, None, None)
    return record_run(specification, Path(runs_directory)).parent.name


def reference_summary(scenario: dict, runs_directory: Path) -> dict:
    """The exact answers for the scenario (a recorded exact run, found or created)."""
    run_id = reference_run_id(scenario, runs_directory)
    manifest = load_manifest(Path(runs_directory) / run_id)
    return {
        "run_id": run_id, "manifest_sha256": manifest["manifest_sha256"],
        "targets": [
            {key: row[key] for key in ("target", "status", "lower", "upper")}
            for row in manifest["results"]["targets"]
        ],
        "truncation_bound": manifest["results"]["truncation_bound"],
        "synthetic": manifest["labels"]["synthetic"], "use": manifest["labels"]["use"],
    }


def _scenario_of(manifest: dict) -> dict:
    spec = manifest["configuration"]["specification"]
    return {key: spec[key] for key in SCENARIO_KEYS}


def _cost(manifest: dict) -> dict:
    cost = manifest["cost"]
    training, inference = cost["training"]["model_access"], cost["inference"]["model_access"]
    queries = sum(
        part["model_probabilities_computed"] + part["proposal_probabilities_computed"]
        for part in (training, inference)
    )
    return {
        "wall_seconds": cost["wall_seconds"], "peak_memory_bytes": cost["peak_memory_bytes"],
        "simulations_drawn": cost["inference"]["samples_drawn"],
        "probability_queries": queries,
        "training_queries": training["model_probabilities_computed"],
    }


def _interval(row: dict) -> dict | None:
    interval = row.get("interval")
    if not interval or interval.get("lower") is None:
        return None
    return {key: interval[key] for key in ("lower", "upper", "confidence_level", "method")}


def summarise_run(run_id: str, runs_directory: Path) -> dict:
    """The run's estimates against the exact answer. Raises if the record fails verification."""
    require_run_id(run_id)
    manifest = load_manifest(Path(runs_directory) / run_id)  # raises if altered
    if manifest["configuration"]["specification"]["parent_experiment"] != DEMO_PARENT:
        raise EngineValidationError("run_id", "is not a demo run")
    if manifest["method"]["settings"]["type"] == "exact":
        raise EngineValidationError("run_id", "is the exact reference, not an estimation run")
    reference_id = reference_run_id(_scenario_of(manifest), runs_directory)
    reference = load_manifest(Path(runs_directory) / reference_id)
    exact = {row["target"]: row for row in reference["results"]["targets"]}
    runs = manifest["results"]["runs"]
    targets = []
    for position, row in enumerate(manifest["results"]["combined"]["targets"]):
        name = row["target"]
        bounds = exact[name]
        estimates = [r["targets"][position]["estimate"] for r in runs]
        item: dict[str, Any] = {
            "key": name, "estimate": row["estimate"], "interval": _interval(row), "replicate_estimates": estimates,
            "reference": {"status": bounds["status"], "lower": bounds["lower"], "upper": bounds["upper"]},
            "bias": None, "rmse": None, "interval_vs_reference": None,
        }
        if bounds["status"] != "not_computed" and None not in estimates:
            ranges = error_ranges(estimates, bounds["lower"], bounds["upper"])
            if bounds["status"] == "evaluated":  # one exact value: errors are single numbers
                item["bias"], item["rmse"] = ranges.bias[0], ranges.rmse[0]
            item["interval_vs_reference"] = interval_against_reference(
                *(((row.get("interval") or {}).get("lower"), (row.get("interval") or {}).get("upper"))),
                bounds["lower"], bounds["upper"],
            )
        targets.append(item)
    spec, labels = manifest["configuration"]["specification"], manifest["labels"]
    return {
        "run_id": run_id, "reference_run_id": reference_id, "created_utc": manifest["identity"]["created_utc"],
        "title": spec["title"], "method": spec["method"], "samples_per_replicate": spec["budget"]["samples"],
        "replicates": spec["budget"]["replicates"], "seed": spec["root_seed"], "threshold": spec["threshold"],
        "unit": spec["unit"], "targets": targets, "cost": _cost(manifest),
        "verified": True, "manifest_sha256": manifest["manifest_sha256"],
        "reference_manifest_sha256": reference["manifest_sha256"], "commit": manifest["code"]["commit"],
        "uncommitted_changes": manifest["code"]["uncommitted_changes"],
        "synthetic": labels["synthetic"], "model_status": labels["model_status"],
        "assumptions": labels["assumptions"], "data_sources": labels["data_sources"],
        "engine_version": labels["engine_version"], "use": labels["use"],
    }


def list_runs(runs_directory: Path) -> list[dict]:
    """Recorded estimation runs, newest first. A record that fails verification is listed as such."""
    rows = []
    for run_id, manifest in _manifests(runs_directory):
        if manifest is None:
            rows.append({"run_id": run_id, "verified": False})
            continue
        spec = manifest["configuration"]["specification"]
        if spec["method"]["type"] == "exact":
            continue
        rows.append({
            "run_id": run_id, "verified": True, "created_utc": manifest["identity"]["created_utc"],
            "method": spec["method"]["type"], "samples_per_replicate": spec["budget"]["samples"],
            "replicates": spec["budget"]["replicates"], "seed": spec["root_seed"],
            "wall_seconds": manifest["cost"]["wall_seconds"], "synthetic": manifest["labels"]["synthetic"],
            "manifest_sha256": manifest["manifest_sha256"],
        })
    return sorted(rows, key=lambda row: row["run_id"], reverse=True)

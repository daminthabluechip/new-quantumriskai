"""Record, check and replay run manifests.

A run folder is never overwritten and the manifest is set read-only.
``manifest_sha256`` detects careless or accidental changes. **It is not
security**: anyone can edit the file and recompute it.
"""

import json
import os
import stat
import subprocess
import sys
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from quantumrisk.core import EngineValidationError
from quantumrisk.tracking import environment
from quantumrisk.tracking.spec import leaf_models, parse_spec

MANIFEST_VERSION = 2  # 2 added model access counts
READABLE_VERSIONS = (1, 2)
MANIFEST_NAME = "manifest.json"
DECISION_SUPPORT_LABEL = "Decision support only. Not a guaranteed payout."
REFERENCE_ERROR = {
    "status": "not_computed",
    "reason": "No reference is loaded during a run, and accuracy against bounded references is undecided.",
}
WORKER_THREADS = {name: "1" for name in environment.THREAD_VARIABLES}
DEFAULT_TIMEOUT_SECONDS = 3600

# Required fields. A dotted name is a field inside a group.
REQUIRED = (
    "manifest_version", "identity.run_id", "identity.created_utc", "identity.title",
    "configuration.specification", "configuration.sha256",
    "inputs.model_sha256", "inputs.models",
    "code.commit", "code.uncommitted_changes", "code.source_fingerprint", "code.package_version",
    "code.requirement_file_hashes", "code.installed_packages", "code.installed_packages_hash", "code.lock_note",
    "method.settings", "method.budget",
    "randomness.streams",
    "hardware.cpu", "hardware.physical_cores", "hardware.logical_processors", "hardware.total_memory_bytes",
    "hardware.gpu", "hardware.operating_system", "hardware.python_version", "hardware.thread_settings",
    "cost.wall_seconds", "cost.cpu_seconds", "cost.peak_memory_bytes", "cost.peak_memory_before_bytes",
    "cost.training", "cost.inference", "cost.training.model_access", "cost.inference.model_access",
    "results.kind", "reference_error.status",
    "labels.engine_version", "labels.model_status", "labels.assumptions", "labels.data_sources",
    "labels.synthetic", "labels.use",
)
# Fields added in version 2; records written before it do not have them.
SINCE_VERSION_2 = ("cost.training.model_access", "cost.inference.model_access")
# These must be present but may be null.
NULLABLE = ("identity.parent_experiment", "code.lock_file", "method.budget", "randomness.root_seed",
            "randomness.bit_generator",
            "hardware.physical_cores", "hardware.total_memory_bytes")  # not every system reports these


def run_worker(specification: dict, timeout: float = DEFAULT_TIMEOUT_SECONDS) -> dict:
    """Run the specification in a fresh Python process with one linear-algebra thread."""
    code = (
        "import sys; sys.path.insert(0, sys.argv[1]);"
        "from quantumrisk.tracking.worker import main; main()"
    )
    completed = subprocess.run(
        [sys.executable, "-I", "-c", code, str(environment.SOURCE_ROOT)],
        input=json.dumps(specification, allow_nan=False), capture_output=True, text=True, timeout=timeout,
        env={**os.environ, **WORKER_THREADS},
    )
    if completed.returncode != 0:
        last = (completed.stderr.strip().splitlines() or ["no error output"])[-1]
        raise EngineValidationError("run", f"the run failed: {last}")
    return json.loads(completed.stdout.strip().splitlines()[-1])


def _manifest_hash(manifest: dict) -> str:
    return environment.sha256_json({k: v for k, v in manifest.items() if k != "manifest_sha256"})


def record_run(specification: dict, runs_directory: Path, timeout: float = DEFAULT_TIMEOUT_SECONDS) -> Path:
    """Run the specification and write its manifest. Nothing is written if anything fails."""
    spec = parse_spec(specification)
    # Read the code identity BEFORE running, so it describes what the run process loads.
    code = environment.code_identity()
    created = datetime.now(timezone.utc)
    output = run_worker(spec.data, timeout)
    if environment.source_fingerprint() != code["source_fingerprint"]:
        raise EngineValidationError("code", "the engine source changed during the run; nothing was recorded")

    models = leaf_models(spec.data["model"])
    if "proposal" in spec.data["method"]:
        models = models + leaf_models(spec.data["method"]["proposal"])
    counts = output["counts"]
    run_id = f"{created.strftime('%Y%m%dT%H%M%SZ')}-{uuid.uuid4().hex[:12]}"
    manifest = {
        "manifest_version": MANIFEST_VERSION,
        "identity": {
            "run_id": run_id, "created_utc": created.isoformat(), "title": spec.data["title"],
            "parent_experiment": spec.data["parent_experiment"],
        },
        "configuration": {"specification": spec.data, "sha256": environment.sha256_json(spec.data)},
        "inputs": {
            "model_sha256": environment.sha256_json(spec.data["model"]),
            "models": [{k: m[k] for k in ("type", "source", "licence", "synthetic")} for m in models],
        },
        "code": code,
        "method": {"settings": spec.data["method"], "budget": spec.data["budget"]},
        "randomness": output["randomness"],
        "hardware": {**environment.hardware(), "thread_settings": output["thread_settings"]},
        "cost": {
            **{k: output["timing"][k] for k in ("wall_seconds", "cpu_seconds")},
            "peak_memory_bytes": output["memory"]["peak_bytes"],
            "peak_memory_before_bytes": output["memory"]["peak_bytes_before_calculation"],
            "memory_note": "Peak working set of the run process, including Python and its libraries.",
            "time_note": "Calculation time after the engine libraries were loaded. Excludes process start-up.",
            "training": {
                "pilot_samples": counts["pilot_samples"],
                "declared_proposal_tuning_samples": counts["declared_proposal_tuning_samples"],
                "probability_model_evaluations": counts.get("training_probability_model_evaluations", 0),
                "seconds": None,
                "model_access": counts["access"]["training"],
                "note": "Not timed separately; pilot draws are inside the run time.",
            },
            "inference": {
                "samples_drawn": counts["samples_drawn"],
                "probability_model_calls": counts["probability_model_calls"],
                "probability_model_evaluations": counts["probability_model_evaluations"],
                "query_definition": counts["query_definition"],
                "model_access": counts["access"]["inference"],
                "access_note": (
                    "probability_model_evaluations counts states evaluated through the ProbabilityModel "
                    "interface only (the classical samplers do not use it). See model_access, which the "
                    "estimators report themselves."
                ),
            },
        },
        "results": output["results"],
        "reference_error": REFERENCE_ERROR,
        "labels": {
            "engine_version": code["package_version"], **output["labels"],
            "data_sources": sorted({m["source"] for m in models}), "use": DECISION_SUPPORT_LABEL,
        },
    }
    manifest["manifest_sha256"] = _manifest_hash(manifest)
    check_complete(manifest)
    text = json.dumps(manifest, indent=2, sort_keys=True, allow_nan=False) + "\n"

    folder = Path(runs_directory) / run_id
    folder.mkdir(parents=True, exist_ok=False)  # never reuse a run folder
    path = folder / MANIFEST_NAME
    with open(path, "x", encoding="utf-8", newline="\n") as handle:
        handle.write(text)
    os.chmod(path, stat.S_IREAD)
    return path


def check_complete(manifest: Any) -> None:
    """Every required field is present, and null only where that is allowed."""
    if not isinstance(manifest, dict):
        raise EngineValidationError("manifest", "must be a JSON object")
    version = manifest.get("manifest_version")
    if "manifest_version" in manifest and version not in READABLE_VERSIONS:
        raise EngineValidationError("manifest", f"unknown manifest version {version!r}")
    skipped = SINCE_VERSION_2 if version == 1 else ()
    problems = []
    for name in dict.fromkeys((*REQUIRED, *NULLABLE)):
        if name in skipped:
            continue
        node: Any = manifest
        for part in name.split("."):
            if not isinstance(node, dict) or part not in node:
                problems.append(f"{name} is missing")
                break
            node = node[part]
        else:
            if node is None and name not in NULLABLE:
                problems.append(f"{name} is empty")
    if problems:
        raise EngineValidationError("manifest", "; ".join(problems))


def load_manifest(path: Path) -> dict:
    """Read a manifest and check its completeness and fingerprints."""
    target = Path(path)
    if target.is_dir():
        target = target / MANIFEST_NAME
    try:
        manifest = json.loads(target.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise EngineValidationError("manifest", f"cannot be read ({type(error).__name__})") from error
    check_complete(manifest)
    if manifest.get("manifest_sha256") != _manifest_hash(manifest):
        raise EngineValidationError("manifest", "its contents do not match manifest_sha256: it has been changed")
    specification = manifest["configuration"]["specification"]
    if manifest["configuration"]["sha256"] != environment.sha256_json(specification):
        raise EngineValidationError("manifest", "the configuration does not match its fingerprint")
    if manifest["inputs"]["model_sha256"] != environment.sha256_json(specification["model"]):
        raise EngineValidationError("manifest", "the inputs do not match their fingerprint")
    return manifest


@dataclass(frozen=True)
class ReplayReport:
    run_id: str
    identical_results: bool
    first_difference: str | None
    environment_differences: tuple[str, ...]


def first_difference(first: Any, second: Any, where: str = "results") -> str | None:
    """Where two JSON values first differ, comparing numbers exactly; ``None`` if they are identical."""
    if type(first) is not type(second):
        return where
    if isinstance(first, dict):
        if set(first) != set(second):
            return where
        for key in sorted(first):
            found = first_difference(first[key], second[key], f"{where}.{key}")
            if found:
                return found
        return None
    if isinstance(first, list):
        if len(first) != len(second):
            return where
        for index, (a, b) in enumerate(zip(first, second)):
            found = first_difference(a, b, f"{where}[{index}]")
            if found:
                return found
        return None
    return None if first == second else where


def replay(path: Path, timeout: float = DEFAULT_TIMEOUT_SECONDS) -> ReplayReport:
    """Rerun a stored specification and compare the results exactly."""
    manifest = load_manifest(path)
    code, machine = environment.code_identity(), environment.hardware()
    differences = []
    for key in ("source_fingerprint", "commit", "uncommitted_changes", "installed_packages_hash"):
        if manifest["code"][key] != code[key]:
            differences.append(f"code.{key}")
    for key in ("cpu", "python_version", "operating_system"):
        if manifest["hardware"][key] != machine[key]:
            differences.append(f"hardware.{key}")
    output = run_worker(manifest["configuration"]["specification"], timeout)
    difference = first_difference(manifest["results"], output["results"])
    return ReplayReport(manifest["identity"]["run_id"], difference is None, difference, tuple(differences))

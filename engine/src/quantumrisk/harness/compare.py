"""Run every method of a study at every budget of a protocol, as recorded runs.

* Each method and budget is one **recorded run** in its own process.
* The exact reference is recorded **after** all method runs. No method receives it.
* A method that cannot meet a budget is listed as not run, with the reason.
  Budgets are never silently changed.
* **No ranking and no winner is produced.**

Only synthetic inputs are accepted (as for run records).
"""

import json
import math
import os
import stat
import uuid
from collections.abc import Callable
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from quantumrisk.core import EngineValidationError, ModelAccess, QuantumRiskError
from quantumrisk.harness.accuracy_range import accuracy_status, error_ranges, interval_against_reference
from quantumrisk.harness.protocol import (
    CALIBRATION_SEED_OFFSET,
    Protocol,
    TENSOR_TRAIN,
    Study,
    parse_protocol,
    parse_study,
    require_committed_rules,
    run_specification,
)
from quantumrisk.tracking import environment, manifest as records

REPORT_VERSION = 1
REPORT_NAME = "report.json"
MAX_SAMPLES = 10**8
SAMPLES_LIMIT_SOBOL = 2**24
LABELS = {
    "draft": "EXPLORATORY: the comparison rules are a DRAFT. This is not evidence for any claim.",
    "approved": "Run under an approved protocol on synthetic models only. Not evidence about ADB or any real portfolio.",
}
NOTES = (
    "No ranking or winner is produced.",
    "Equal time is approximate: only entries inside the protocol's time range are marked as matched.",
    "Equal-query matching is not done: simulations or wall time are matched, and queries are reported.",
    "Access counts are reported by the estimators themselves.",
    "A caller's proposal-tuning cost is only what the caller declared; it is not checked.",
)
NO_QUANTUM = "No quantum or quantum-inspired method is included; nothing here is evidence of quantum advantage."
WITH_TENSOR_TRAIN = (
    "The tensor train is a CLASSICAL, quantum-inspired method. No quantum hardware is used, and nothing here is "
    "evidence of quantum advantage.",
    "For the tensor train, 'sims/run' is the total allowance: construction queries come out of it first.",
)


class _NotRun(Exception):
    """A method cannot meet a budget under the rules; the reason is reported."""


def charged_tuning(settings: dict) -> int:
    return settings.get("proposal_tuning_samples", 0)


def samples_for_simulation_budget(settings: dict, budget: int) -> int:
    """Draws per replicate when every method gets ``budget`` simulations, tuning included."""
    tuning = charged_tuning(settings)
    samples = budget - tuning
    if samples < 1:
        raise _NotRun(f"the declared tuning of {tuning} draws leaves nothing of the budget of {budget}")
    if settings["type"] == "scrambled_sobol" and samples & (samples - 1):
        raise _NotRun(f"scrambled Sobol needs a power of two; the budget leaves {samples} draws")
    if samples > MAX_SAMPLES:
        raise _NotRun(f"{samples} draws exceed the supported maximum")
    return samples


def samples_for_wall_budget(settings: dict, seconds: float, seconds_per_draw: float) -> int:
    """Draws per replicate that fit ``seconds`` at the calibrated rate, after charging declared tuning."""
    affordable = math.floor(seconds / seconds_per_draw) - charged_tuning(settings)
    if affordable < 1:
        raise _NotRun(f"at the calibrated rate no draws fit into {seconds} s after charging tuning")
    limit = SAMPLES_LIMIT_SOBOL if settings["type"] == "scrambled_sobol" else MAX_SAMPLES
    affordable = min(affordable, limit)
    if settings["type"] == "scrambled_sobol":
        return 2 ** (affordable.bit_length() - 1)  # the largest power of two that fits
    return affordable


def _reference_targets(manifest: dict) -> dict:
    return {row["target"]: row for row in manifest["results"]["targets"]}


class _Session:
    def __init__(self, protocol: Protocol, study: Study, folder: Path, record: Callable) -> None:
        self.protocol, self.study, self.folder, self.record = protocol, study, folder, record

    def run(self, settings: dict, title: str, samples, replicates, seed) -> tuple[dict, str]:
        specification = run_specification(
            self.study, settings, title, samples, replicates, seed, self.protocol.confidence_level
        )
        path = self.record(specification, self.folder / "runs")
        return records.load_manifest(path), path.parent.name

    def calibrate(self, label: str, settings: dict, samples: int, step: int) -> tuple[float, str]:
        """Seconds per draw (setup included) from a recorded calibration run with its own seed.

        Its results are never used.
        """
        manifest, run_id = self.run(
            settings, f"calibration {step}: {label}", samples, 2,
            self.protocol.root_seed + CALIBRATION_SEED_OFFSET + step,
        )
        seconds_per_replicate = manifest["cost"]["wall_seconds"] / 2
        return seconds_per_replicate / samples, run_id

    def wall_samples(self, label: str, settings: dict, seconds: float, first: tuple[float, str]) -> tuple[int, list]:
        """Two-step calibration: predict a size from the first run, then measure again at that size."""
        rate, first_id = first
        predicted = samples_for_wall_budget(settings, seconds, rate)
        rate, second_id = self.calibrate(label, settings, predicted, 2)
        return samples_for_wall_budget(settings, seconds, rate), [first_id, second_id]

    def entry(self, label: str, settings: dict, kind: str, budget, calibration) -> dict:
        entry: dict = {
            "method": label, "method_type": settings["type"], "budget": {"type": kind, "value": budget},
            "status": "not_run", "reason": None, "run_id": None, "manifest_sha256": None,
            "samples_per_replicate": None, "charged_tuning_samples_per_replicate": charged_tuning(settings),
            "calibration_run_ids": [], "fraction_of_wall_budget_used": None, "time_matched": None, "access": None,
            "queries_per_replicate": None, "wall_seconds_per_replicate": None, "mean_draws_per_replicate": None,
            "peak_memory_bytes": None, "raw_targets": None,
        }
        try:
            if kind == "simulations":
                samples = samples_for_simulation_budget(settings, budget)
            else:
                if isinstance(calibration, str):
                    raise _NotRun(f"calibration failed: {calibration}")
                samples, entry["calibration_run_ids"] = self.wall_samples(label, settings, budget, calibration)
            manifest, run_id = self.run(
                settings, f"{label}: {kind} {budget}", samples, self.protocol.replicates, self.protocol.root_seed
            )
        except _NotRun as reason:
            entry["reason"] = str(reason)
            return entry
        except QuantumRiskError as error:
            entry["status"], entry["reason"] = "failed", str(error)
            return entry
        cost = manifest["cost"]
        access = {phase: cost[phase]["model_access"] for phase in ("training", "inference")}
        total = ModelAccess(**access["training"]) + ModelAccess(**access["inference"])
        if kind == "wall_seconds":
            low, high = self.protocol.wall_time_match_range
            used = cost["wall_seconds"] / self.protocol.replicates / budget
            entry["time_matched"] = bool(low <= used <= high)  # the protocol's range, ends included
        results = manifest["results"]
        combined = {row["target"]: row for row in results["combined"]["targets"]}
        entry.update(
            status="run", run_id=run_id, manifest_sha256=manifest["manifest_sha256"],
            samples_per_replicate=samples, access=access,
            mean_draws_per_replicate=cost["inference"]["samples_drawn"] / self.protocol.replicates,
            # The protocol's query definition: histories whose probability was computed, counted for each
            # model, averaged over the replicates. ("access" holds the totals over all replicates.)
            queries_per_replicate=(
                total.model_probabilities_computed + total.proposal_probabilities_computed
            ) / self.protocol.replicates,
            wall_seconds_per_replicate=cost["wall_seconds"] / self.protocol.replicates,
            # Reported, never enforced: no tolerance for "equal time" has been decided.
            fraction_of_wall_budget_used=(
                cost["wall_seconds"] / self.protocol.replicates / budget if kind == "wall_seconds" else None
            ),
            peak_memory_bytes=cost["peak_memory_bytes"],
            raw_targets=[
                {
                    "target": target, "estimates": [r["targets"][position]["estimate"] for r in results["runs"]],
                    "interval": row["interval"], "truncation_bias_bound": row.get("truncation_bias_bound"),
                }
                for position, (target, row) in enumerate(combined.items())
            ],
        )
        return entry


def _assess(entry: dict, reference: dict, fraction: float) -> None:
    """Add accuracy against the reference to a finished entry."""
    raw = entry.pop("raw_targets")
    if raw is None:
        entry["targets"] = None
        return
    # Order by the reference's targets so every entry lists R1..R5 identically.
    by_name = {row["target"]: row for row in raw}
    targets = []
    for name, bounds in reference.items():
        row = by_name[name]
        if bounds["status"] == "not_computed" or row["estimates"][0] is None:
            targets.append({"target": name, "accuracy_status": "not_computed"})
            continue
        lower, upper = bounds["lower"], bounds["upper"]
        ranges = error_ranges(row["estimates"], lower, upper)
        interval = row["interval"]
        limits = (interval["lower"], interval["upper"]) if interval else (None, None)
        targets.append({
            "target": name, "mean_estimate": ranges.mean_estimate, "interval": interval,
            "interval_against_reference": interval_against_reference(*limits, lower, upper),
            "bias_range": list(ranges.bias), "rmse_range": list(ranges.rmse),
            "accuracy_status": accuracy_status(
                lower, upper, ranges.rmse[0], fraction, bounds["status"] == "evaluated"
            ),
            "truncation_bias_bound": row["truncation_bias_bound"],
        })
    entry["targets"] = targets


def compare(
    protocol_data: Any, study_data: Any, output_directory: Path, protocol_path: Path | None,
    record: Callable = records.record_run,
) -> Path:
    """Run the comparison and write the report. ``protocol_path`` is required for approved rules."""
    protocol = parse_protocol(protocol_data)
    study = parse_study(study_data)
    if protocol.status == "approved":
        if protocol_path is None:
            raise EngineValidationError("protocol", "an approved protocol needs its file path to be checked")
        require_committed_rules(protocol_path)
        if json.loads(Path(protocol_path).read_text(encoding="utf-8")) != protocol.data:
            raise EngineValidationError("protocol", "the rules given differ from the committed file")

    created = datetime.now(timezone.utc)
    identifier = f"{created.strftime('%Y%m%dT%H%M%SZ')}-{uuid.uuid4().hex[:12]}"
    folder = Path(output_directory) / identifier
    folder.mkdir(parents=True, exist_ok=False)
    session = _Session(protocol, study, folder, record)

    entries = []
    for item in study.data["methods"]:
        label, settings = item["label"], item["settings"]
        calibration: Any = None
        if protocol.wall_budgets:
            try:
                calibration = session.calibrate(label, settings, protocol.calibration_samples, 1)
            except QuantumRiskError as error:
                calibration = str(error)
        for budget in protocol.simulation_budgets:
            entries.append(session.entry(label, settings, "simulations", budget, None))
        for seconds in protocol.wall_budgets:
            entries.append(session.entry(label, settings, "wall_seconds", seconds, calibration))

    # The reference is computed only now, after every method has finished.
    exact = {"type": "exact", "count_limits": study.data["reference"]["count_limits"]}
    reference_manifest, reference_id = session.run(exact, "reference: exact engine", None, None, None)
    reference = _reference_targets(reference_manifest)
    for entry in entries:
        _assess(entry, reference, protocol.max_reference_width_fraction)

    report = {
        "report_version": REPORT_VERSION,
        "identity": {"report_id": identifier, "created_utc": created.isoformat(), "title": study.data["title"]},
        "label": LABELS[protocol.status],
        "notes": list(NOTES) + (
            list(WITH_TENSOR_TRAIN) if any(m["settings"]["type"] == TENSOR_TRAIN for m in study.data["methods"])
            else [NO_QUANTUM]
        ),
        "protocol": {"status": protocol.status, "content": protocol.data,
                     "sha256": environment.sha256_json(protocol.data)},
        "study": {"content": study.data, "sha256": environment.sha256_json(study.data)},
        "synthetic": True,
        "reference": {
            "run_id": reference_id, "manifest_sha256": reference_manifest["manifest_sha256"],
            "targets": list(reference.values()),
            "note": "Exact for the supplied candidate model only; bounds come from truncation.",
        },
        "entries": entries,
    }
    report["report_sha256"] = environment.sha256_json(report)
    path = folder / REPORT_NAME
    with open(path, "x", encoding="utf-8", newline="\n") as handle:
        handle.write(json.dumps(report, indent=2, sort_keys=True, allow_nan=False) + "\n")
    os.chmod(path, stat.S_IREAD)
    return path


def load_report(path: Path) -> dict:
    """Check a report's fingerprint and every run record it refers to."""
    target = Path(path)
    if target.is_dir():
        target = target / REPORT_NAME
    try:
        report = json.loads(target.read_text(encoding="utf-8"))
        stored = report.pop("report_sha256")
    except (OSError, ValueError, KeyError, AttributeError) as error:
        raise EngineValidationError("report", f"cannot be read ({type(error).__name__})") from error
    if environment.sha256_json(report) != stored:
        raise EngineValidationError("report", "its contents do not match report_sha256: it has been changed")
    report["report_sha256"] = stored
    referenced = [(report["reference"]["run_id"], report["reference"]["manifest_sha256"])]
    referenced += [(e["run_id"], e["manifest_sha256"]) for e in report["entries"] if e["run_id"]]
    for run_id, digest in referenced:
        if records.load_manifest(target.parent / "runs" / run_id)["manifest_sha256"] != digest:
            raise EngineValidationError("report", f"run record {run_id} is not the one the report was built from")
    return report


def render_table(report: dict) -> str:
    """A plain-text comparison table. It does not rank anything."""
    lines = [report["label"], ""]
    reference = {row["target"]: row for row in report["reference"]["targets"]}
    for name, bounds in reference.items():
        if bounds["status"] == "not_computed":
            continue
        lines.append(f"{name}   reference [{bounds['lower']:.6g}, {bounds['upper']:.6g}]")
        lines.append(f"  {'method':<22}{'budget':<22}{'sims/run':>10}{'queries/run':>12}{'s/run':>9}"
                     f"{'mean':>11}{'RMSE range':>24}  status")
        for entry in report["entries"]:
            budget = f"{entry['budget']['type']}={entry['budget']['value']}"
            if entry["status"] != "run":
                lines.append(f"  {entry['method']:<22}{budget:<22}{entry['status'].upper()}: {entry['reason']}")
                continue
            row = next(t for t in entry["targets"] if t["target"] == name)
            rmse = f"[{row['rmse_range'][0]:.3g}, {row['rmse_range'][1]:.3g}]"
            lines.append(
                f"  {entry['method']:<22}{budget:<22}{entry['samples_per_replicate']:>10}{entry['queries_per_replicate']:>12.0f}"
                f"{entry['wall_seconds_per_replicate']:>9.4f}{row['mean_estimate']:>11.6g}{rmse:>24}"
                f"  {row['accuracy_status']}"
            )
            used = entry["fraction_of_wall_budget_used"]
            if used is not None:
                matched = "matched" if entry["time_matched"] else "NOT MATCHED: do not compare by time"
                lines[-1] += f"  (used {used:.0%} of the time budget; {matched})"
        lines.append("")
    lines.extend(report["notes"])
    return "\n".join(lines)

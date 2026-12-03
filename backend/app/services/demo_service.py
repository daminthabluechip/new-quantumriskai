"""The demonstration: runs of the engine on a made-up model, recorded and summarised.

This module describes and forwards; it holds no risk mathematics. The engine records every run
(``quantumrisk.demo``) and works out the errors. The model and the methods' settings come from
``app/demo/demo_model.json``, which is labelled synthetic.
"""

import json
import threading
from pathlib import Path
from typing import Any

from app.services import engine_service  # noqa: F401  (puts the engine on the import path)
from quantumrisk.core import QuantumRiskError  # noqa: E402
from quantumrisk.demo import (  # noqa: E402
    list_runs,
    record_demo_run,
    reference_summary,
    require_run_id,
    summarise_run,
)

from app.core.errors import AppError  # noqa: E402
from app.schemas.demo import (  # noqa: E402
    CostOut,
    DemoModelOut,
    IntervalOut,
    MethodOut,
    ReferenceOut,
    ReferenceTargetOut,
    RegimeOut,
    RunRequest,
    RunRowOut,
    RunSummaryOut,
    TargetSummaryOut,
)

CONFIG: dict[str, Any] = json.loads((Path(__file__).resolve().parents[1] / "demo" / "demo_model.json").read_text(encoding="utf-8"))
SCENARIO = CONFIG["scenario"]
METHODS = CONFIG["methods"]
NOT_INCLUDED = [
    "The ADB benchmark or any real data",
    "Reviewer approval, user accounts and a database",
    "PDF generation on the server (use your browser's print dialog)",
    "Equal-query comparison between methods",
]


# A public deployment runs on a very small server, so it offers less work and keeps a limited number of records.
PUBLIC_BUDGETS = [4096, 16384]
PUBLIC_REPLICATES_MAX = 10
PUBLIC_STORED_RUNS = 50
_run_lock = threading.Lock()  # one run at a time


def _limits(public: bool) -> tuple[list[int], int]:
    if public:
        return PUBLIC_BUDGETS, PUBLIC_REPLICATES_MAX
    return CONFIG["budgets"], CONFIG["replicates"]["max"]


def _unit_text() -> str:
    return f"{SCENARIO['unit']['value']} {SCENARIO['unit']['currency']}"


def model_description(public: bool = False) -> DemoModelOut:
    model = SCENARIO["model"]
    budgets, replicates_max = _limits(public)
    return DemoModelOut(
        title=CONFIG["title"], description=CONFIG["description"], synthetic=CONFIG["synthetic"], unit=_unit_text(),
        bonds=SCENARIO["bonds"], threshold=SCENARIO["threshold"], term_years=model["term_years"],
        exposures=len(model["payouts"]), exposure_levels=CONFIG["levels"]["payouts"], loss_caps=model["caps"],
        regimes=[RegimeOut(**r) for r in CONFIG["regimes"]],
        methods=[MethodOut(key=k, label=v["label"], plain=v["plain"], kind=v["kind"]) for k, v in METHODS.items()],
        budgets=budgets, replicates_min=CONFIG["replicates"]["min"],
        replicates_max=replicates_max, replicates_default=CONFIG["replicates"]["default"],
        default_seed=CONFIG["default_seed"], not_included=NOT_INCLUDED,
    )


def _engine_error(error: QuantumRiskError) -> AppError:
    return AppError(422, "invalid_demo_run", str(error))


def reference(runs_directory: Path) -> ReferenceOut:
    try:
        summary = reference_summary(SCENARIO, runs_directory)
    except QuantumRiskError as error:
        raise _engine_error(error) from error
    labels = engine_service.target_labels()
    return ReferenceOut(
        run_id=summary["run_id"], manifest_sha256=summary["manifest_sha256"],
        targets=[
            ReferenceTargetOut(
                key=row["target"], **labels[row["target"]], status=row["status"], lower=row["lower"], upper=row["upper"]
            )
            for row in summary["targets"]
        ],
        truncation_bound=summary["truncation_bound"], synthetic=summary["synthetic"], use=summary["use"],
    )


def _to_out(summary: dict) -> RunSummaryOut:
    labels = engine_service.target_labels()
    key = summary["method"]["type"]
    targets = []
    for row in summary["targets"]:
        interval = row["interval"]
        targets.append(TargetSummaryOut(
            key=row["key"], **labels[row["key"]], estimate=row["estimate"],
            interval=None if interval is None else IntervalOut(**interval),
            replicate_estimates=row["replicate_estimates"], reference_status=row["reference"]["status"],
            reference_lower=row["reference"]["lower"], reference_upper=row["reference"]["upper"],
            bias=row["bias"], rmse=row["rmse"], interval_vs_reference=row["interval_vs_reference"],
        ))
    return RunSummaryOut(
        run_id=summary["run_id"], reference_run_id=summary["reference_run_id"], created_utc=summary["created_utc"],
        title=summary["title"], method_key=key, method_label=METHODS[key]["label"],
        samples_per_replicate=summary["samples_per_replicate"], replicates=summary["replicates"],
        seed=summary["seed"], threshold=summary["threshold"], unit=_unit_text(), targets=targets,
        cost=CostOut(**summary["cost"]), verified=summary["verified"], manifest_sha256=summary["manifest_sha256"],
        reference_manifest_sha256=summary["reference_manifest_sha256"], commit=summary["commit"],
        uncommitted_changes=summary["uncommitted_changes"], synthetic=summary["synthetic"],
        model_status=summary["model_status"], assumptions=summary["assumptions"],
        data_sources=summary["data_sources"], engine_version=summary["engine_version"], use=summary["use"],
    )


def start_run(request: RunRequest, runs_directory: Path, public: bool = False) -> RunSummaryOut:
    """Run a method on the demo model, record it and summarise it.

    Raises ``AppError``: 422 if it cannot run, 429 if another run is in progress or no more runs can be stored.
    """
    budgets, replicates_max = _limits(public)
    if request.samples not in budgets:
        raise AppError(422, "invalid_demo_run", f"samples must be one of {budgets}")
    if not CONFIG["replicates"]["min"] <= request.replicates <= replicates_max:
        raise AppError(422, "invalid_demo_run", "replicates are outside the range the demo offers")
    if not _run_lock.acquire(blocking=False):
        raise AppError(429, "demo_busy", "Another test is running. Please try again in a minute.")
    try:
        if public and len(list_runs(runs_directory)) >= PUBLIC_STORED_RUNS:
            raise AppError(429, "demo_full", "This server cannot store more tests until it restarts.")
        return _record(request, runs_directory)
    finally:
        _run_lock.release()


def _record(request: RunRequest, runs_directory: Path) -> RunSummaryOut:
    method = METHODS[request.method]
    try:
        run_id = record_demo_run(
            SCENARIO, method["settings"], method["label"], request.samples, request.replicates, request.seed,
            runs_directory,
        )
        return _to_out(summarise_run(run_id, runs_directory))
    except QuantumRiskError as error:
        raise _engine_error(error) from error


def get_run(run_id: str, runs_directory: Path) -> RunSummaryOut:
    try:
        require_run_id(run_id)
    except QuantumRiskError as error:
        raise AppError(404, "not_found", "No such run.") from error
    if not (Path(runs_directory) / run_id / "manifest.json").is_file():
        raise AppError(404, "not_found", "No such run.")
    try:
        return _to_out(summarise_run(run_id, runs_directory))
    except QuantumRiskError as error:
        raise AppError(
            409, "record_failed_verification",
            "This run's record no longer matches its fingerprints, so its numbers are not shown.",
        ) from error


def runs(runs_directory: Path) -> list[RunRowOut]:
    rows = []
    for row in list_runs(runs_directory):
        if not row["verified"]:
            rows.append(RunRowOut(run_id=row["run_id"], verified=False))
            continue
        key = row["method"]
        rows.append(RunRowOut(**{**row, "method": None}, method_key=key, method_label=METHODS[key]["label"]))
    return rows

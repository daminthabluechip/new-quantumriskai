"""The comparison rules (protocol) and the study they are applied to.

**The tool decides no rule.** Every rule is read from the protocol file and
nothing is defaulted. A protocol is ``draft`` or ``approved``. A report made
under a draft is exploratory and is not evidence for any claim.

An approved protocol must be committed and unchanged, with no uncommitted
changes anywhere, so that the rules are fixed before the results. Only the
developer may mark a protocol approved; the code cannot check who did.
"""

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from quantumrisk.core import EngineValidationError
from quantumrisk.core.validation import require_finite_float, require_identifier, require_int
from quantumrisk.tracking.environment import REPOSITORY_ROOT, _git, git_state
from quantumrisk.tracking.spec import METHOD_KEYS, parse_spec, require_keys

SCHEMA_VERSION = 1
# The only definitions implemented. A protocol must name them explicitly.
QUERY_DEFINITION = "histories_whose_probability_is_computed_each_model_counted_separately"
TUNING_RULE = "declared_tuning_draws_charged_to_every_replicate"
PROTOCOL_KEYS = ("schema_version", "title", "status", "approval", "query_definition", "tuning_rule", "budgets",
                 "wall_time_match_range", "replicates", "calibration_samples", "root_seed",
                 "max_reference_width_fraction", "confidence_level")
STUDY_KEYS = ("schema_version", "title", "problem_id", "unit", "model", "bonds", "threshold", "reference",
              "methods")
SAMPLING_METHODS = ("monte_carlo", "scrambled_sobol", "stratified", "importance", "tensor_train")
# The quantum-inspired (classical) method; for it a budget is the total allowance, training included.
TENSOR_TRAIN = "tensor_train"
MAX_SEED = 2**63
# Calibration runs use streams that no main run uses.
CALIBRATION_SEED_OFFSET = 2**64


@dataclass(frozen=True)
class Protocol:
    data: dict
    status: str
    simulation_budgets: tuple[int, ...]
    wall_budgets: tuple[float, ...]
    replicates: int
    calibration_samples: int | None
    root_seed: int
    max_reference_width_fraction: float
    confidence_level: float
    wall_time_match_range: tuple[float, float] | None


def parse_protocol(data: Any) -> Protocol:
    require_keys("protocol", data, PROTOCOL_KEYS)
    if data["schema_version"] != SCHEMA_VERSION:
        raise EngineValidationError("protocol.schema_version", f"must be {SCHEMA_VERSION}")
    require_identifier("protocol.title", data["title"])
    status = data["status"]
    if status not in ("draft", "approved"):
        raise EngineValidationError("protocol.status", "must be 'draft' or 'approved'")
    if status == "draft":
        if data["approval"] is not None:
            raise EngineValidationError("protocol.approval", "a draft has no approval: write null")
    else:
        approval = require_keys("protocol.approval", data["approval"], ("date", "note"))
        if not isinstance(approval["date"], str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", approval["date"]):
            raise EngineValidationError("protocol.approval.date", "must be written as YYYY-MM-DD")
        require_identifier("protocol.approval.note", approval["note"])
    for key, only in (("query_definition", QUERY_DEFINITION), ("tuning_rule", TUNING_RULE)):
        if data[key] != only:
            raise EngineValidationError(f"protocol.{key}", f"only {only!r} is implemented")

    budgets = require_keys("protocol.budgets", data["budgets"], ("simulations", "wall_seconds"))
    for key in budgets:
        if not isinstance(budgets[key], list):
            raise EngineValidationError(f"protocol.budgets.{key}", "must be a list (empty if not used)")
    simulations = tuple(require_int("simulation budget", v, minimum=1) for v in budgets["simulations"])
    wall = tuple(require_finite_float("wall-time budget", v) for v in budgets["wall_seconds"])
    if any(v <= 0 for v in wall):
        raise EngineValidationError("protocol.budgets.wall_seconds", "must be positive")
    if not simulations and not wall:
        raise EngineValidationError("protocol.budgets", "at least one budget is required")
    if len(set(simulations)) != len(simulations) or len(set(wall)) != len(wall):
        raise EngineValidationError("protocol.budgets", "a budget is listed twice")

    calibration = data["calibration_samples"]
    if wall:
        calibration = require_int("protocol.calibration_samples", calibration, minimum=2)
    elif calibration is not None:
        raise EngineValidationError("protocol.calibration_samples", "write null without wall-time budgets")
    match = data["wall_time_match_range"]
    if wall:
        if not isinstance(match, list) or len(match) != 2:
            raise EngineValidationError("protocol.wall_time_match_range", "must be [lowest, highest] fraction used")
        low, high = (require_finite_float("protocol.wall_time_match_range", v) for v in match)
        if not 0.0 < low <= 1.0 <= high:
            raise EngineValidationError("protocol.wall_time_match_range", "must satisfy 0 < lowest <= 1 <= highest")
        match = (low, high)
    elif match is not None:
        raise EngineValidationError("protocol.wall_time_match_range", "write null without wall-time budgets")
    fraction = require_finite_float("protocol.max_reference_width_fraction", data["max_reference_width_fraction"])
    if fraction <= 0:
        raise EngineValidationError("protocol.max_reference_width_fraction", "must be positive")
    level = require_finite_float("protocol.confidence_level", data["confidence_level"])
    if not 0.0 < level < 1.0:
        raise EngineValidationError("protocol.confidence_level", "must be a fraction between 0 and 1")
    return Protocol(
        data, status, simulations, wall,
        require_int("protocol.replicates", data["replicates"], minimum=2, maximum=10_000), calibration,
        require_int("protocol.root_seed", data["root_seed"], minimum=0, maximum=MAX_SEED), fraction, level, match,
    )


def require_committed_rules(path: Path, repository: Path = REPOSITORY_ROOT) -> None:
    """For approved rules: the file is committed, unchanged, and the working tree is clean."""
    try:
        relative = Path(path).resolve().relative_to(Path(repository).resolve()).as_posix()
    except ValueError as error:
        raise EngineValidationError("protocol", "an approved protocol file must be inside the repository") from error
    try:
        _git(repository, "ls-files", "--error-unmatch", relative)
    except EngineValidationError as error:
        raise EngineValidationError("protocol", "an approved protocol file must be committed") from error
    if git_state(repository)["uncommitted_changes"]:
        raise EngineValidationError(
            "protocol", "an approved comparison needs no uncommitted changes, including to the protocol file"
        )


@dataclass(frozen=True)
class Study:
    data: dict
    labels: tuple[str, ...]


def run_specification(study: Study, settings: dict, title: str, samples: int | None, replicates: int | None,
                      seed: int | None, level: float) -> dict:
    """A run-record specification for one method of a study. It never contains reference data."""
    method = dict(settings)
    if method["type"] != "exact":
        method["confidence_level"] = level
    return {
        "schema_version": 1, "title": title, "parent_experiment": study.data["title"],
        "problem_id": study.data["problem_id"], "unit": study.data["unit"], "model": study.data["model"],
        "bonds": study.data["bonds"], "threshold": study.data["threshold"], "method": method,
        "budget": None if samples is None else {"samples": samples, "replicates": replicates},
        "root_seed": seed,
    }


def parse_study(data: Any) -> Study:
    require_keys("study", data, STUDY_KEYS)
    if data["schema_version"] != SCHEMA_VERSION:
        raise EngineValidationError("study.schema_version", f"must be {SCHEMA_VERSION}")
    require_identifier("study.title", data["title"])
    require_keys("study.reference", data["reference"], ("count_limits",))
    if not isinstance(data["methods"], list) or not data["methods"]:
        raise EngineValidationError("study.methods", "must be a non-empty list")
    labels = []
    study = Study(data, ())
    for entry in data["methods"]:
        require_keys("study method", entry, ("label", "settings"))
        labels.append(require_identifier("method label", entry["label"]))
        settings = entry["settings"]
        kind = settings.get("type") if isinstance(settings, dict) else None
        if kind not in SAMPLING_METHODS:
            raise EngineValidationError("study method type", f"must be one of {SAMPLING_METHODS}")
        # The confidence level is a comparison rule: it comes from the protocol, not the method.
        require_keys(f"settings of {entry['label']}", settings,
                     tuple(k for k in METHOD_KEYS[kind] if k != "confidence_level"))
        parse_spec(run_specification(study, settings, "check", 2, 2, 0, 0.95))
    if len(set(labels)) != len(labels):
        raise EngineValidationError("study.methods", "method labels must differ")
    exact = {"type": "exact", "count_limits": data["reference"]["count_limits"]}
    parse_spec(run_specification(study, exact, "check", None, None, None, 0.95))
    return Study(data, tuple(labels))

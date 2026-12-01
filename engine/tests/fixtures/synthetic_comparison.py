"""SYNTHETIC comparison rules and study for harness tests. Small, so that runs are quick."""

import copy

from fixtures.synthetic_run_specs import METHODS, shock_model, spec
from quantumrisk.harness.protocol import QUERY_DEFINITION, TUNING_RULE


def protocol(**changes) -> dict:
    data = {
        "schema_version": 1, "title": "synthetic test rules", "status": "draft", "approval": None,
        "query_definition": QUERY_DEFINITION, "tuning_rule": TUNING_RULE,
        "budgets": {"simulations": [64, 100], "wall_seconds": [0.05]}, "wall_time_match_range": [0.8, 1.25], "replicates": 3, "calibration_samples": 64,
        "root_seed": 5, "max_reference_width_fraction": 0.01, "confidence_level": 0.9,
    }
    data.update(changes)
    return data


def _settings(kind: str, **changes) -> dict:
    settings = copy.deepcopy(METHODS[kind])
    del settings["confidence_level"]  # a comparison rule: it comes from the protocol
    settings.update(changes)
    return settings


def study(**changes) -> dict:
    base = spec("monte_carlo", shock_model())
    stratified = _settings("stratified", allocation="proportional", neyman_target=None, pilot_per_stratum=None)
    data = {
        "schema_version": 1, "title": "synthetic test study", "problem_id": "synthetic-run",
        "unit": base["unit"], "model": base["model"], "bonds": base["bonds"], "threshold": base["threshold"],
        "reference": {"count_limits": [10, 10, 10]},
        "methods": [
            {"label": "plain", "settings": _settings("monte_carlo")},
            {"label": "sobol", "settings": _settings("scrambled_sobol")},
            {"label": "strata", "settings": stratified},
            {"label": "weighted", "settings": _settings("importance", proposal_tuning_samples=30)},
            {"label": "costly tuning", "settings": _settings("importance", proposal_tuning_samples=100)},
        ],
    }
    data.update(changes)
    return data

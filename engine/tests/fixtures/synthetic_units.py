"""The small SYNTHETIC tensor-train test model, written as run-record input.

This is NOT the model of the pre-registered comparison study, which tests never run.
"""

import copy

from fixtures import synthetic_tensor_train as syn


def units_model(source: str = "synthetic units test model", weights=syn.WEIGHTS) -> dict:
    return {
        "type": "units", "term_years": 3, "source": source, "licence": "synthetic", "synthetic": True,
        "names": ["A", "B"], "weights": list(weights),
        "conditionals": [[list(row) for row in table] for table in syn.CONDITIONALS],
        "unit_bond": list(syn.UNIT_BOND), "payouts": [list(p) for p in syn.PAYOUTS], "caps": list(syn.CAPS),
    }


METHODS = {
    "monte_carlo": {"type": "monte_carlo", "probability_interval": "clopper_pearson",
                    "amount_interval": "student_t_iid"},
    "scrambled_sobol": {"type": "scrambled_sobol", "count_limits": None},
    "stratified": {"type": "stratified", "strata": {"kind": "regime"}, "allocation": "neyman",
                   "minimum_per_stratum": 2, "neyman_target": "exceedance", "pilot_per_stratum": 16},
    "importance": {"type": "importance", "proposal": units_model("synthetic proposal", (0.4, 0.6)),
                   "defensive_weight": 0.1, "proposal_tuning_samples": 0},
    "tensor_train": {"type": "tensor_train", "max_rank": 2, "relative_tolerance": 1e-12, "sweeps": 1,
                     "tail_boost": 0.0, "tail_level": None, "defensive_weight": 0.1},
}


def method(kind: str, **changes) -> dict:
    settings = copy.deepcopy(METHODS[kind])
    settings.update(changes)
    return settings


def study() -> dict:
    return {
        "schema_version": 1, "title": "synthetic units test study", "problem_id": "synthetic-units-test",
        "unit": {"currency": "XTS", "value": "1"}, "model": units_model(),
        "bonds": [{"name": "A", "principal": 7}, {"name": "B", "principal": 5}], "threshold": syn.THRESHOLD,
        "reference": {"count_limits": None},
        "methods": [{"label": kind.replace("_", " "), "settings": method(kind)} for kind in METHODS],
    }


def spec(kind: str, samples: int | None = 512, replicates: int | None = 3, seed: int | None = 7, **changes) -> dict:
    exact = kind == "exact"
    base = study()
    settings = {"type": "exact", "count_limits": None} if exact else {**method(kind), "confidence_level": 0.95}
    data = {
        "schema_version": 1, "title": f"synthetic units {kind}", "parent_experiment": None,
        "problem_id": base["problem_id"], "unit": base["unit"], "model": base["model"], "bonds": base["bonds"],
        "threshold": base["threshold"], "method": settings,
        "budget": None if exact else {"samples": samples, "replicates": replicates},
        "root_seed": None if exact else seed,
    }
    data.update(changes)
    return data

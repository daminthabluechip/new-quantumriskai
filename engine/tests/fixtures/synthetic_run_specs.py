"""SYNTHETIC run specifications for the tracking tests."""

import copy

RATES = {name: {"value": value, "period_years": 1}
         for name, value in (("first_own", 0.2), ("second_own", 0.3), ("shared", 0.1))}


def shock_model(source: str = "synthetic shock model", shared_rate: float = 0.1) -> dict:
    rates = copy.deepcopy(RATES)
    rates["shared"]["value"] = shared_rate
    return {
        "type": "shock", "term_years": 1, "source": source, "licence": "synthetic", "synthetic": True,
        "names": ["A", "B"], "rates": rates, "first_payouts": [[5, 1.0]], "second_payouts": [[5, 0.5], [7, 0.5]],
        "shared_payouts": [[5, 5, 0.6], [10, 10, 0.4]], "caps": [10, 10],
    }


def table_model(source: str = "synthetic table") -> dict:
    return {
        "type": "table", "term_years": 1, "source": source, "licence": "synthetic", "synthetic": True,
        "names": ["A", "B"], "cells": [[0, 0, 0.7], [0, 10, 0.1], [10, 0, 0.1], [10, 10, 0.1]],
    }


def combined_model() -> dict:
    return {"type": "combined", "first": shock_model(), "second": table_model(), "caps": [10, 10]}


METHODS = {
    "exact": {"type": "exact", "count_limits": [8, 8, 8]},
    "monte_carlo": {"type": "monte_carlo", "probability_interval": "wilson", "amount_interval": "hoeffding",
                    "confidence_level": 0.9},
    "scrambled_sobol": {"type": "scrambled_sobol", "count_limits": [4, 4, 4], "confidence_level": 0.95},
    "stratified": {"type": "stratified", "strata": {"kind": "count", "count": "shared", "top": 2},
                   "allocation": "neyman", "minimum_per_stratum": 5, "neyman_target": "expected_loss",
                   "pilot_per_stratum": 20, "confidence_level": 0.95},
    "importance": {"type": "importance", "proposal": shock_model("synthetic proposal", 0.5),
                   "defensive_weight": 0.25, "proposal_tuning_samples": 123, "confidence_level": 0.95},
}


def spec(kind: str = "monte_carlo", model: dict | None = None, **changes) -> dict:
    exact = kind == "exact"
    data = {
        "schema_version": 1, "title": f"synthetic {kind}", "parent_experiment": None,
        "problem_id": "synthetic-run", "unit": {"currency": "XTS", "value": "1"},
        "model": copy.deepcopy(model if model is not None else shock_model()),
        "bonds": [{"name": "A", "principal": 10}, {"name": "B", "principal": 10}], "threshold": 10,
        "method": copy.deepcopy(METHODS[kind]),
        "budget": None if exact else {"samples": 256, "replicates": 3}, "root_seed": None if exact else 7,
    }
    data.update(changes)
    return data

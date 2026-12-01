"""Strict JSON run specification.

Every key is required and unknown keys are rejected, at every level. Nothing is
defaulted: a setting that is not needed is written as ``null`` explicitly.

Only **synthetic** inputs are accepted: a manifest copies the input data, and how
restricted data may be stored is unknown (MI-39).
"""

from dataclasses import dataclass
from typing import Any

import numpy as np

from quantumrisk.analytics.inputs import Bond, BondPair
from quantumrisk.analytics.targets import TargetId
from quantumrisk.core import (
    DiscretePMF,
    Duration,
    EngineValidationError,
    JointPMF,
    Money,
    MoneyUnit,
    Rate,
)
from quantumrisk.core.validation import require_identifier, require_int

SCHEMA_VERSION = 1
METHODS = ("exact", "monte_carlo", "scrambled_sobol", "stratified", "importance", "tensor_train")
MODEL_TYPES = ("shock", "table", "combined", "units")
MAX_REPLICATES = 10_000

TOP_KEYS = ("schema_version", "title", "parent_experiment", "problem_id", "unit", "model", "bonds",
            "threshold", "method", "budget", "root_seed")
LEAF_KEYS = ("type", "term_years", "source", "licence", "synthetic", "names")
MODEL_KEYS = {
    "shock": (*LEAF_KEYS, "rates", "first_payouts", "second_payouts", "shared_payouts", "caps"),
    "table": (*LEAF_KEYS, "cells"),
    "combined": ("type", "first", "second", "caps"),
    "units": (*LEAF_KEYS, "weights", "conditionals", "unit_bond", "payouts", "caps"),
}
METHOD_KEYS = {
    "exact": ("type", "count_limits"),
    "monte_carlo": ("type", "probability_interval", "amount_interval", "confidence_level"),
    "scrambled_sobol": ("type", "count_limits", "confidence_level"),
    "stratified": ("type", "strata", "allocation", "minimum_per_stratum", "neyman_target",
                   "pilot_per_stratum", "confidence_level"),
    "importance": ("type", "proposal", "defensive_weight", "proposal_tuning_samples", "confidence_level"),
    "tensor_train": ("type", "max_rank", "relative_tolerance", "sweeps", "tail_boost", "tail_level",
                     "defensive_weight", "confidence_level"),
}


def require_keys(where: str, value: Any, keys: tuple[str, ...]) -> dict:
    if not isinstance(value, dict):
        raise EngineValidationError(where, "must be a JSON object")
    missing, extra = sorted(set(keys) - set(value)), sorted(set(value) - set(keys))
    if missing or extra:
        raise EngineValidationError(where, f"missing keys {missing}; unknown keys {extra}")
    return value


def _require_list(where: str, value: Any, length: int | None = None) -> list:
    if not isinstance(value, list) or (length is not None and len(value) != length):
        raise EngineValidationError(where, f"must be a list{'' if length is None else f' of {length}'}")
    return value


def _unit(value: Any) -> MoneyUnit:
    data = require_keys("unit", value, ("currency", "value"))
    if not isinstance(data["value"], str):
        raise EngineValidationError("unit.value", "must be written as a decimal string")
    return MoneyUnit(data["currency"], data["value"])


def _money(where: str, amount: Any, unit: MoneyUnit) -> Money:
    return Money(require_int(where, amount), unit)


def _caps(where: str, value: Any, unit: MoneyUnit) -> tuple[Money, Money]:
    first, second = _require_list(where, value, 2)
    return _money(where, first, unit), _money(where, second, unit)


@dataclass(frozen=True)
class LeafLabels:
    source: str
    licence: str
    synthetic: bool


def leaf_models(model: dict) -> list[dict]:
    """The shock and table models inside ``model``, in order."""
    if model.get("type") == "combined":
        return leaf_models(model["first"]) + leaf_models(model["second"])
    return [model]


def _check_model_shape(where: str, model: Any) -> None:
    kind = model.get("type") if isinstance(model, dict) else None
    if kind not in MODEL_TYPES:
        raise EngineValidationError(f"{where}.type", f"must be one of {MODEL_TYPES}")
    require_keys(where, model, MODEL_KEYS[kind])
    if kind == "combined":
        _check_model_shape(f"{where}.first", model["first"])
        _check_model_shape(f"{where}.second", model["second"])
        return
    require_identifier(f"{where}.source", model["source"])
    require_identifier(f"{where}.licence", model["licence"])
    if model["synthetic"] is not True:
        raise EngineValidationError(
            f"{where}.synthetic",
            "only synthetic inputs can be recorded: a manifest copies the data, and the rules for "
            "restricted data are unknown (MI-39)",
        )


def _pmf(where: str, rows: Any) -> DiscretePMF:
    pairs = [_require_list(where, row, 2) for row in _require_list(where, rows)]
    return DiscretePMF(np.array([require_int(where, a) for a, _ in pairs]), [p for _, p in pairs])


def _joint(where: str, rows: Any, names: tuple[str, str]) -> JointPMF:
    """A joint table from [first amount, second amount, probability] rows."""
    triples = [_require_list(where, row, 3) for row in _require_list(where, rows)]
    cells: dict[tuple[int, int], float] = {}
    for a, b, p in triples:
        key = (require_int(where, a), require_int(where, b))
        if key in cells:
            raise EngineValidationError(where, f"cell {key} is listed twice")
        cells[key] = p
    first, second = sorted({a for a, _ in cells}), sorted({b for _, b in cells})
    table = np.array([[cells.get((a, b), 0.0) for b in second] for a in first], dtype=np.float64)
    return JointPMF((np.array(first), np.array(second)), table, names)


def _names(where: str, value: Any) -> tuple[str, str]:
    first, second = _require_list(where, value, 2)
    return first, second


def build_sampler(model: dict, unit: MoneyUnit):
    """The loss sampler for a model section."""
    from quantumrisk.engines.classical.samplers import CombinedLossSampler, ShockLossSampler, TableLossSampler

    if model["type"] == "combined":
        return CombinedLossSampler(
            build_sampler(model["first"], unit), build_sampler(model["second"], unit),
            _caps("model.caps", model["caps"], unit),
        )
    if model["type"] == "table":
        return TableLossSampler(build_term_state(model, unit, None))
    if model["type"] == "units":
        return _unit_sampler(model, unit)
    names = _names("model.names", model["names"])
    shock_model, first, second, shared = _shock_parts(model, unit, names)
    return ShockLossSampler(shock_model, names, first, second, shared, _caps("model.caps", model["caps"], unit))


def _unit_sampler(model: dict, unit: MoneyUnit):
    from quantumrisk.core import Dimension, StateSpace
    from quantumrisk.engines.classical.samplers import UnitLossSampler
    from quantumrisk.models.state_models import LatentMixtureModel

    tables = _require_list("model.conditionals", model["conditionals"])
    payouts = _require_list("model.payouts", model["payouts"], len(tables))
    for row in payouts:
        for amount in _require_list("model.payouts", row):
            require_int("model.payouts", amount, minimum=0)
    space = StateSpace(tuple(Dimension(f"u{i}", len(row)) for i, row in enumerate(payouts)))
    mixture = LatentMixtureModel(space, model["weights"], [np.array(t) for t in tables], model["source"], True)
    return UnitLossSampler(
        mixture, _names("model.names", model["names"]), unit, Duration(model["term_years"]),
        tuple(_require_list("model.unit_bond", model["unit_bond"], len(tables))),
        tuple(np.array(row, dtype=np.int64) for row in payouts), _caps("model.caps", model["caps"], unit),
    )


def _shock_parts(model: dict, unit: MoneyUnit, names: tuple[str, str]):
    from quantumrisk.models.dependence import CommonShockModel
    from quantumrisk.models.hazard import EventAmount
    from quantumrisk.models.term_state.joint_losses import SharedEventAmounts, money_quantity

    term = Duration(model["term_years"])
    rates = require_keys("model.rates", model["rates"], ("first_own", "second_own", "shared"))
    parsed = {}
    for key, value in rates.items():
        data = require_keys(f"model.rates.{key}", value, ("value", "period_years"))
        parsed[key] = Rate(data["value"], Duration(data["period_years"]))
    shock_model = CommonShockModel.from_components(
        parsed["first_own"], parsed["second_own"], parsed["shared"], term, model["source"], True
    )
    quantity = money_quantity(unit)
    first, second = (
        EventAmount(_pmf(f"model.{key}", model[key]), quantity, model["source"], True)
        for key in ("first_payouts", "second_payouts")
    )
    shared = SharedEventAmounts(
        _joint("model.shared_payouts", model["shared_payouts"], names), quantity, model["source"], True
    )
    return shock_model, first, second, shared


def build_term_state(model: dict, unit: MoneyUnit, count_limits: Any):
    """The joint loss distribution for the exact engine (or for sampling a complete table)."""
    from quantumrisk.models.term_state.joint_losses import (
        add_independent_losses,
        additive_shock_losses,
        term_state_from_joint,
    )

    if model["type"] == "table":
        names = _names("model.names", model["names"])
        joint = _joint("model.cells", model["cells"], names)
        return term_state_from_joint(joint, unit, Duration(model["term_years"]), model["source"], True)
    if model["type"] == "units":
        from quantumrisk.models.term_state.unit_losses import unit_mixture_term_state

        sampler = _unit_sampler(model, unit)
        return unit_mixture_term_state(
            sampler.model, sampler.unit_bond, sampler.payouts, tuple(c.amount for c in sampler.caps),
            sampler.names, unit, sampler.term,
        )
    if model["type"] == "combined":
        return add_independent_losses(
            build_term_state(model["first"], unit, count_limits),
            build_term_state(model["second"], unit, count_limits), _caps("model.caps", model["caps"], unit),
        )
    if count_limits is None:
        raise EngineValidationError("method.count_limits", "are required for a model with event counts")
    names = _names("model.names", model["names"])
    shock_model, first, second, shared = _shock_parts(model, unit, names)
    limits = _require_list("method.count_limits", count_limits, 3)
    return additive_shock_losses(
        shock_model, names, first, second, shared, _caps("model.caps", model["caps"], unit), *limits
    )


def build_estimator(method: dict, sampler, unit: MoneyUnit):
    """(estimator, confidence level) for a sampling method section."""
    from quantumrisk.analytics.intervals import IntervalMethod, require_confidence_level
    from quantumrisk.engines.classical.importance import ImportanceEstimator
    from quantumrisk.engines.classical.monte_carlo import MonteCarloEstimator
    from quantumrisk.engines.classical.samplers import TableLossSampler
    from quantumrisk.engines.classical.sobol import ScrambledSobolEstimator
    from quantumrisk.engines.classical.stratified import (
        Allocation,
        CellStrata,
        CountStrata,
        RegimeStrata,
        StratifiedEstimator,
    )

    kind = method["type"]
    level = require_confidence_level(method["confidence_level"])
    if kind == "monte_carlo":
        return MonteCarloEstimator(
            _enum("method.probability_interval", IntervalMethod, method["probability_interval"]),
            _enum("method.amount_interval", IntervalMethod, method["amount_interval"]), level,
        ), level
    if kind == "tensor_train":
        from quantumrisk.engines.quantum_inspired.pipeline import TensorTrainPipeline

        return TensorTrainPipeline(
            method["max_rank"], method["relative_tolerance"], method["sweeps"], method["tail_boost"],
            method["tail_level"], method["defensive_weight"], level,
        ), level
    if kind == "scrambled_sobol":
        limits = method["count_limits"]
        if limits is not None:
            limits = tuple(_require_list("method.count_limits", limits, 3))
        return ScrambledSobolEstimator(limits), level
    if kind == "importance":
        _check_model_shape("method.proposal", method["proposal"])
        return ImportanceEstimator(
            build_sampler(method["proposal"], unit), method["defensive_weight"],
            method["proposal_tuning_samples"], level,
        ), level

    strata_data = method["strata"]
    if isinstance(strata_data, dict) and strata_data.get("kind") == "regime":
        require_keys("method.strata", strata_data, ("kind",))
        strata = RegimeStrata()
    elif isinstance(strata_data, dict) and strata_data.get("kind") == "count":
        require_keys("method.strata", strata_data, ("kind", "count", "top"))
        strata = CountStrata(strata_data["count"], strata_data["top"])
    elif isinstance(strata_data, dict) and strata_data.get("kind") == "cells":
        require_keys("method.strata", strata_data, ("kind", "labels"))
        if not isinstance(sampler, TableLossSampler):
            raise EngineValidationError("method.strata", "cell strata need a table model")
        strata = CellStrata(_labels(strata_data["labels"], sampler))
    else:
        raise EngineValidationError("method.strata.kind", "must be 'count', 'cells' or 'regime'")
    target = method["neyman_target"]
    return StratifiedEstimator(
        strata, _enum("method.allocation", Allocation, method["allocation"]), method["minimum_per_stratum"],
        None if target is None else _enum("method.neyman_target", TargetId, target),
        method["pilot_per_stratum"],
    ), level


def _labels(rows: Any, sampler) -> np.ndarray:
    """[first loss, second loss, label] rows. Every cell with probability must be labelled."""
    table = sampler.state.joint.probabilities
    labels = np.zeros(table.shape, dtype=np.int64)
    seen = np.zeros(table.shape, dtype=bool)
    for row in _require_list("method.strata.labels", rows):
        a, b, label = (require_int("method.strata.labels", v) for v in _require_list("label row", row, 3))
        if not (0 <= a < table.shape[0] and 0 <= b < table.shape[1]) or seen[a, b]:
            raise EngineValidationError("method.strata.labels", f"cell ({a}, {b}) is outside the table or repeated")
        labels[a, b], seen[a, b] = label, True
    if np.any((table > 0) & ~seen):
        raise EngineValidationError("method.strata.labels", "every cell with probability needs a label")
    return labels


def _enum(where: str, enum_type, value: Any):
    for member in enum_type:
        if isinstance(value, str) and value == member.value:
            return member
    raise EngineValidationError(where, f"must be one of {[m.value for m in enum_type]}")


@dataclass(frozen=True)
class RunSpec:
    data: dict  # the validated specification, unchanged
    unit: MoneyUnit
    bonds: BondPair
    threshold: Money | None
    method: str
    samples: int | None
    replicates: int | None
    root_seed: int | None


def parse_spec(data: Any) -> RunSpec:
    """Validate the whole specification. Model contents are validated again when built."""
    require_keys("specification", data, TOP_KEYS)
    if data["schema_version"] != SCHEMA_VERSION:
        raise EngineValidationError("schema_version", f"must be {SCHEMA_VERSION}")
    require_identifier("title", data["title"])
    if data["parent_experiment"] is not None:
        require_identifier("parent_experiment", data["parent_experiment"])
    require_identifier("problem_id", data["problem_id"])
    unit = _unit(data["unit"])
    _check_model_shape("model", data["model"])

    first, second = (require_keys("bonds", b, ("name", "principal"))
                     for b in _require_list("bonds", data["bonds"], 2))
    bonds = BondPair(*(Bond(b["name"], _money("bonds.principal", b["principal"], unit)) for b in (first, second)))
    threshold = None if data["threshold"] is None else _money("threshold", data["threshold"], unit)

    method = data["method"]
    kind = method.get("type") if isinstance(method, dict) else None
    if kind not in METHODS:
        raise EngineValidationError("method.type", f"must be one of {METHODS}")
    require_keys("method", method, METHOD_KEYS[kind])
    if kind == "exact":
        if data["budget"] is not None or data["root_seed"] is not None:
            raise EngineValidationError("budget", "the exact method takes null for budget and root_seed")
        return RunSpec(data, unit, bonds, threshold, kind, None, None, None)
    budget = require_keys("budget", data["budget"], ("samples", "replicates"))
    samples = require_int("budget.samples", budget["samples"], minimum=1)
    if kind == "tensor_train" and data["model"]["type"] != "units":
        raise EngineValidationError("method", "the tensor train needs a model of type 'units'")
    minimum = 2 if kind in ("scrambled_sobol", "stratified", "tensor_train") else 1
    replicates = require_int("budget.replicates", budget["replicates"], minimum=minimum, maximum=MAX_REPLICATES)
    seed = require_int("root_seed", data["root_seed"], minimum=0)
    return RunSpec(data, unit, bonds, threshold, kind, samples, replicates, seed)

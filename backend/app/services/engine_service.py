"""The one place where the backend uses the risk engine.

The backend imports only the engine's public packages (``quantumrisk.core`` and
``quantumrisk.analytics``). It never accepts a result from a client: it builds the
inputs, lets the engine compute, checks the report against those inputs (R1) and
then describes it. This module contains no risk mathematics.
"""

import sys
from pathlib import Path

ENGINE_SOURCE = Path(__file__).resolve().parents[3] / "engine" / "src"
try:
    import quantumrisk  # noqa: F401
except ImportError:  # the engine has no installed package yet (plan B-6)
    sys.path.insert(0, str(ENGINE_SOURCE))
    import quantumrisk  # noqa: F401

import numpy as np  # noqa: E402
from quantumrisk import __version__ as ENGINE_VERSION  # noqa: E402
from quantumrisk.analytics import (  # noqa: E402
    TARGET_DEFINITIONS,
    Bond,
    BondPair,
    LossDistribution,
    ResultStatus,
    check_report,
    evaluate_distribution,
)
from quantumrisk.core import Duration, JointPMF, Money, MoneyUnit, QuantumRiskError  # noqa: E402

from app.core.errors import AppError  # noqa: E402
from app.schemas.engine import (  # noqa: E402
    EvaluateRequest,
    EvaluateResponse,
    ExampleResponse,
    TargetResultOut,
)

# The engine works on a full first-by-second grid, so its size is limited (a small server has little memory).
MAX_GRID_CELLS = 250_000
USE_LABEL = "Decision support only. Not a guaranteed payout."
BOUNDS_NOTE = (
    "Lower and upper are truncation bounds from probability that the distribution does not list. "
    "They are not confidence intervals. A bounded result has no single value."
)
ASSUMPTIONS = [
    "Evaluated on the supplied joint loss distribution exactly as given; probabilities are never rescaled.",
    "The distribution is the caller's synthetic input. It is not the ADB model and was not compared with any ADB value.",
    "Amounts are in whole counts of the stated unit.",
]


def target_labels() -> dict[str, dict]:
    """Code, name, definition and kind of each risk target, from the engine's own definitions."""
    return {
        d.target.value: {"code": d.code, "name": d.name, "definition": d.definition, "quantity": d.quantity.value}
        for d in TARGET_DEFINITIONS
    }


def engine_available() -> bool:
    return True  # the import above succeeded, or this module could not be loaded


def _invalid(message: str) -> AppError:
    return AppError(422, "invalid_engine_input", message)


def _build(request: EvaluateRequest) -> tuple[LossDistribution, BondPair, Money | None]:
    unit = MoneyUnit(request.unit.currency, request.unit.value)
    bonds = BondPair(*(Bond(b.name, Money(b.principal, unit)) for b in request.bonds))
    first = sorted({c.first_loss for c in request.cells})
    second = sorted({c.second_loss for c in request.cells})
    if len(first) * len(second) > MAX_GRID_CELLS:
        raise _invalid(
            f"too many different loss amounts: {len(first)} for the first bond times {len(second)} for the second "
            f"is more than {MAX_GRID_CELLS}"
        )
    table = np.zeros((len(first), len(second)))
    seen: set[tuple[int, int]] = set()
    for cell in request.cells:
        key = (cell.first_loss, cell.second_loss)
        if key in seen:
            raise _invalid(f"the cell ({key[0]}, {key[1]}) is listed twice")
        seen.add(key)
        table[first.index(key[0]), second.index(key[1])] = cell.probability
    joint = JointPMF(
        (np.array(first, dtype=np.int64), np.array(second, dtype=np.int64)), table,
        (bonds.first.name, bonds.second.name), omitted_mass=request.omitted_mass,
    )
    distribution = LossDistribution(joint, unit, Duration(request.term_years), request.source, True)
    threshold = None if request.threshold is None else Money(request.threshold, unit)
    return distribution, bonds, threshold


def evaluate(request: EvaluateRequest) -> EvaluateResponse:
    """The five targets for the supplied distribution. Raises ``AppError`` (422) for invalid input."""
    try:
        distribution, bonds, threshold = _build(request)
        report = evaluate_distribution(distribution, bonds, threshold)
        check_report(report, distribution, bonds, threshold)  # R1: never present an unchecked report
    except QuantumRiskError as error:
        raise _invalid(str(error)) from error

    results = []
    for result, definition in zip(report.results, TARGET_DEFINITIONS, strict=True):
        results.append(TargetResultOut(
            key=definition.target.value, code=definition.code, name=definition.name,
            definition=definition.definition, quantity=result.quantity.value, status=result.status.value,
            value=result.value if result.status is ResultStatus.EVALUATED else None,
            lower=result.lower, upper=result.upper,
            unit=None if result.unit is None else str(result.unit),
            omitted_mass_used=result.omitted_mass_used, reason=result.reason, notes=list(result.notes),
        ))
    return EvaluateResponse(
        model_version=report.engine_version, source=report.source, synthetic=report.synthetic,
        term_years=request.term_years, unit=str(distribution.unit), threshold=request.threshold,
        input_hash=report.input_hash, seal=report.seal, results=results, assumptions=list(ASSUMPTIONS),
        bounds_note=BOUNDS_NOTE, use=USE_LABEL,
    )


def example() -> ExampleResponse:
    """A small made-up distribution: two bonds of 10 units, losses of 0 or 10 each."""
    request = EvaluateRequest.model_validate({
        "unit": {"currency": "XTS", "value": "1"}, "term_years": 1,
        "bonds": [{"name": "A", "principal": 10}, {"name": "B", "principal": 10}], "threshold": 10,
        "cells": [
            {"first_loss": 0, "second_loss": 0, "probability": 0.81},
            {"first_loss": 0, "second_loss": 10, "probability": 0.09},
            {"first_loss": 10, "second_loss": 0, "probability": 0.09},
            {"first_loss": 10, "second_loss": 10, "probability": 0.01},
        ],
        "omitted_mass": 0.0, "source": "synthetic worked example", "synthetic": True,
    })
    return ExampleResponse(
        description=(
            "A made-up distribution of two independent bonds, each losing all 10 units with probability 0.1. "
            "It is not the ADB model."
        ),
        request=request, response=evaluate(request),
    )

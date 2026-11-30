"""Exact evaluation of a joint term state (formula reference F-E1; engine plan C5).

"Exact" means: exact for the represented outcomes of the **supplied candidate
model**, up to floating-point rounding. When event counts were truncated, only
bounds are known. **This is not an ADB reference** (MI-22, MI-23, MI-28).

The five targets are computed by E2. This engine draws no samples and calls no
``ProbabilityModel``, so it records no evaluation counts (MI-42 is open).
Estimators must never import reference values; this module imports none.
"""

from dataclasses import dataclass

import numpy as np
import numpy.typing as npt

from quantumrisk import __version__
from quantumrisk.analytics.expectation import evaluate_distribution
from quantumrisk.analytics.inputs import BondPair, LossDistribution
from quantumrisk.analytics.results import MetricsReport
from quantumrisk.analytics.targets import TargetId
from quantumrisk.core import EngineValidationError, Money, config_hash
from quantumrisk.core.validation import readonly_copy
from quantumrisk.models.term_state.joint_losses import TermState


@dataclass(frozen=True, eq=False)
class ExactResult:
    report: MetricsReport  # R1 to R5 from E2: evaluated, bounded or not computed
    distribution: LossDistribution  # the joint loss distribution that was evaluated
    total_loss_probabilities: npt.NDArray[np.float64]  # index t: represented P(L = t)
    exceedance_lower: npt.NDArray[np.float64]  # index t: bounds on P(L > t)
    exceedance_upper: npt.NDArray[np.float64]
    truncation_bound: float  # probability not represented
    synthetic: bool
    model_status: str
    assumptions: tuple[str, ...]
    term_state_hash: str
    input_hash: str
    engine_version: str = __version__


def exact_evaluate(term_state: TermState, bonds: BondPair, threshold: Money | None) -> ExactResult:
    """Evaluate all targets. ``threshold`` (T for R3 and R4) must be given; pass ``None`` if unknown."""
    if not isinstance(term_state, TermState):
        raise EngineValidationError("term_state", f"must be a TermState, got {type(term_state).__name__}")
    distribution = LossDistribution(
        term_state.joint, term_state.unit, term_state.term, source=term_state.source,
        synthetic=term_state.synthetic,
    )
    report = evaluate_distribution(distribution, bonds, threshold)  # validates bonds, units and ranges
    missing = report.result(TargetId.EXPECTED_LOSS).omitted_mass_used
    assert missing is not None  # R1 needs no threshold, so it is always computed

    table = term_state.joint.probabilities
    first, second = term_state.joint.axes
    totals = (first[:, np.newaxis] + second[np.newaxis, :]).ravel()
    by_total = np.bincount(totals, weights=table.ravel(), minlength=int(first[-1] + second[-1]) + 1)
    # P(L > t) = sum of P(L = s) for s > t, adding from the largest loss downwards.
    above = np.append(np.cumsum(by_total[::-1])[::-1][1:], 0.0)
    lower = np.minimum(above, 1.0)
    # Missing probability can be above t only while t is below the largest feasible loss P1 + P2.
    feasible = np.arange(lower.size) < bonds.max_loss_counts
    upper = np.where(feasible, np.minimum(lower + missing, 1.0), lower)

    digest = config_hash({"term_state": term_state.input_hash, "evaluation": report.input_hash})
    return ExactResult(
        report, distribution, readonly_copy(by_total), readonly_copy(lower), readonly_copy(upper), missing,
        term_state.synthetic, term_state.model_status, term_state.assumptions, term_state.input_hash, digest,
    )

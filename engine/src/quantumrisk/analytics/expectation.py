"""Evaluation of the five targets on a finite joint loss distribution.

Method (generic mathematics, not prescribed by the specification):
``theta = sum_k p_k * f(l1_k, l2_k)`` over the represented outcomes, with the
per-outcome functions of ``analytics.targets`` and ``math.fsum`` summation.

Incomplete distributions (declared omitted mass w, or a table summing to less than 1)
-----------------------------------------------------------------------------------
Probabilities are **never rescaled or normalised**. Every f is non-negative, so
with v the sum over represented outcomes and s_f the largest f over all
feasible outcomes (0 <= L_i <= P_i):

    v <= theta <= v + eps * s_f

where, with gap = 1 - (sum of the listed probabilities),

    eps = 0                       if w == 0 and gap <= 4 * machine epsilon
    eps = min(1, max(w, gap))     otherwise

**Any probability not listed in the table is missing, whether or not it was
declared in w.** The only exception is a gap no larger than a small fixed
float64 rounding allowance (4 * machine epsilon, about 8.9e-16). It does not
depend on the tolerance the JointPMF was built with, which may be looser.
Limit: an undeclared gap inside that allowance cannot be told apart from
rounding. A caller who knows probability is missing must declare it; any
positive w, however small, is honoured.

Listed probabilities that sum to more than 1 by more than the engine's default
tolerance (1e-12) are rejected rather than capped.

The result is EVALUATED only if the missing mass cannot change the answer
(eps == 0 or s_f == 0); otherwise it is BOUNDED. The status is decided from eps
and s_f, not by comparing floating-point bounds.

The bounds hold only if (1) each listed probability does not exceed the true
probability of that outcome and (2) every unlisted outcome is feasible. These
cannot be verified here. The bounds are exact-arithmetic statements; they do
not enclose floating-point rounding, and the gap itself is only known to about
1e-16.
"""

import math
from dataclasses import dataclass

import numpy as np
import numpy.typing as npt

from quantumrisk import __version__
from quantumrisk.analytics.inputs import (
    BondPair,
    LossDistribution,
    match_to_bonds,
    require_bond_pair,
    require_losses_in_range,
    require_same_unit,
    threshold_counts,
)
from quantumrisk.analytics.results import MetricResult, MetricsReport, ResultStatus, seal_report
from quantumrisk.analytics.targets import (
    MISSING_THRESHOLD_REASON,
    QuantityKind,
    TargetId,
    definition_of,
    target_values,
)
from quantumrisk.core import DEFAULT_TOLERANCES, EngineValidationError, Money, config_hash

BOUND_CONDITIONS_NOTE = (
    "Bounds assume: listed probabilities do not exceed the true ones, and unlisted outcomes are "
    "feasible. They are not confidence intervals."
)
THRESHOLD_AT_MAXIMUM_NOTE = (
    "Threshold is at or above the maximum possible loss P1 + P2: the value is 0 for every feasible outcome."
)
UNDECLARED_GAP_NOTE = (
    "The listed probabilities sum to less than 1 by more than was declared as omitted mass. "
    "The part that was not declared is treated as missing."
)
# Largest shortfall (or excess over a limit) put down to float64 rounding alone.
_ROUNDING_SLACK = 4 * float(np.finfo(np.float64).eps)
# Largest excess over 1 accepted in the listed probabilities. Fixed here on purpose:
# a JointPMF's own tolerance can be set as loose as 1e-3.
_MAX_EXCESS = DEFAULT_TOLERANCES.normalisation


@dataclass(frozen=True, eq=False)
class _Prepared:
    """A validated distribution with axis 0 = first bond and axis 1 = second bond."""

    losses_first: npt.NDArray[np.int64]  # shape (n, 1)
    losses_second: npt.NDArray[np.int64]  # shape (1, m)
    probabilities: npt.NDArray[np.float64]  # shape (n, m)
    epsilon: float
    undeclared_gap: bool  # the table falls short of 1 by more than the declared omitted mass


def _prepare(distribution: LossDistribution, bonds: BondPair) -> _Prepared:
    if not isinstance(distribution, LossDistribution):
        raise EngineValidationError(
            "distribution", f"must be a LossDistribution, got {type(distribution).__name__}"
        )
    require_same_unit("distribution", distribution.unit, bonds)
    joint = distribution.joint
    first_at, second_at = match_to_bonds(joint.names, bonds)
    first_axis, second_axis = joint.axes[first_at], joint.axes[second_at]
    require_losses_in_range(first_axis, bonds.first)
    require_losses_in_range(second_axis, bonds.second)
    probabilities = joint.probabilities if first_at == 0 else joint.probabilities.T

    # The table itself is the evidence of what is missing; a declared omitted mass of 0
    # does not prove completeness. Probabilities are only summed, never rescaled.
    represented = math.fsum(probabilities.ravel().tolist())
    if represented - 1.0 > _MAX_EXCESS:
        raise EngineValidationError(
            "probabilities",
            f"the listed probabilities sum to {represented!r}, which is more than 1 beyond {_MAX_EXCESS}",
        )
    omitted = joint.omitted_mass
    gap = 1.0 - represented  # exact for sums near 1; negative if the sum is slightly above 1
    if omitted == 0.0 and gap <= _ROUNDING_SLACK:
        epsilon = 0.0
    else:
        epsilon = min(1.0, max(omitted, gap))
    return _Prepared(
        losses_first=first_axis[:, np.newaxis],
        losses_second=second_axis[np.newaxis, :],
        probabilities=probabilities,
        epsilon=epsilon,
        undeclared_gap=gap - omitted > _ROUNDING_SLACK,
    )


def _apply_limit(value: float, limit: float, slack: float) -> float:
    """Return ``value`` capped at ``limit``; raise if it exceeds the limit by more than ``slack``."""
    if value <= limit:
        return value
    if value - limit <= slack:
        return limit
    raise EngineValidationError("result", f"value {value!r} exceeds its limit {limit!r} beyond rounding")


def largest_feasible_value(target: TargetId, bonds: BondPair, threshold: int | None) -> int:
    """s_f: the largest f over all outcomes with 0 <= L_i <= P_i.

    Amounts are in money counts; probability targets give 1, or 0 for R3 when no
    feasible outcome exceeds T. ``threshold`` is T in counts, already validated.

    Precondition: for R3 and R4 pass the threshold. With ``None`` for those two
    targets the return value (1) is not meaningful.
    """
    maximum = bonds.max_loss_counts
    if target is TargetId.EXPECTED_LOSS:
        return maximum
    if target is TargetId.EXCEEDANCE and threshold is not None:
        return 1 if threshold < maximum else 0
    if target is TargetId.STOP_LOSS and threshold is not None:
        return max(maximum - threshold, 0)
    return 1


def _evaluate_target(
    target: TargetId, prepared: _Prepared, bonds: BondPair, threshold: Money | None, counts: int | None
) -> MetricResult:
    definition = definition_of(target)
    is_amount = definition.quantity is QuantityKind.MONEY_COUNTS
    unit = bonds.unit if is_amount else None

    if definition.uses_threshold and counts is None:
        return MetricResult(
            target=target, status=ResultStatus.NOT_COMPUTED, quantity=definition.quantity,
            lower=None, upper=None, unit=unit, threshold=None, omitted_mass_used=None,
            reason=MISSING_THRESHOLD_REASON,
        )

    values = target_values(target, prepared.losses_first, prepared.losses_second, bonds, counts)
    values = np.broadcast_to(values, prepared.probabilities.shape)
    if is_amount:
        # Losses are <= 2**53, so the float64 conversion is exact.
        terms = prepared.probabilities * values.astype(np.float64)
        represented = math.fsum(terms.ravel().tolist())
    else:
        represented = math.fsum(prepared.probabilities[values].tolist())

    largest = largest_feasible_value(target, bonds, counts)
    limit = float(largest) if is_amount else 1.0
    slack = (_MAX_EXCESS + _ROUNDING_SLACK) * (limit if is_amount else 1.0)
    lower = _apply_limit(represented, limit, slack)

    determined = prepared.epsilon == 0.0 or largest == 0
    if determined:
        upper, status = lower, ResultStatus.EVALUATED
    else:
        upper = max(lower, min(lower + prepared.epsilon * float(largest), limit))
        status = ResultStatus.BOUNDED

    notes: list[str] = []
    if definition.uses_threshold and counts is not None and counts >= bonds.max_loss_counts:
        notes.append(THRESHOLD_AT_MAXIMUM_NOTE)
    if status is ResultStatus.BOUNDED:
        notes.append(BOUND_CONDITIONS_NOTE)
        if prepared.undeclared_gap:
            notes.append(UNDECLARED_GAP_NOTE)

    return MetricResult(
        target=target, status=status, quantity=definition.quantity, lower=lower, upper=upper, unit=unit,
        threshold=threshold if definition.uses_threshold else None,
        omitted_mass_used=prepared.epsilon, notes=tuple(notes),
    )


def _single(target: TargetId, distribution: LossDistribution, bonds: BondPair, threshold: Money | None) -> MetricResult:
    bonds = require_bond_pair(bonds)
    counts = threshold_counts(threshold, bonds)
    return _evaluate_target(target, _prepare(distribution, bonds), bonds, threshold, counts)


def expected_loss(distribution: LossDistribution, bonds: BondPair) -> MetricResult:
    """R1: E[L]."""
    return _single(TargetId.EXPECTED_LOSS, distribution, bonds, None)


def joint_attachment(distribution: LossDistribution, bonds: BondPair) -> MetricResult:
    """R2: P(L1 > 0 and L2 > 0)."""
    return _single(TargetId.JOINT_ATTACHMENT, distribution, bonds, None)


def exceedance(distribution: LossDistribution, bonds: BondPair, threshold: Money | None = None) -> MetricResult:
    """R3: P(L > T), strict. NOT_COMPUTED if T is missing."""
    return _single(TargetId.EXCEEDANCE, distribution, bonds, threshold)


def stop_loss(distribution: LossDistribution, bonds: BondPair, threshold: Money | None = None) -> MetricResult:
    """R4: E[max(L - T, 0)]. NOT_COMPUTED if T is missing."""
    return _single(TargetId.STOP_LOSS, distribution, bonds, threshold)


def both_exhausted(distribution: LossDistribution, bonds: BondPair) -> MetricResult:
    """R5: P(L1 = P1 and L2 = P2), exact integer equality."""
    return _single(TargetId.BOTH_EXHAUSTED, distribution, bonds, None)


def evaluate_distribution(
    distribution: LossDistribution, bonds: BondPair, threshold: Money | None = None
) -> MetricsReport:
    """All five targets, using one shared threshold T for R3 and R4."""
    bonds = require_bond_pair(bonds)
    counts = threshold_counts(threshold, bonds)
    prepared = _prepare(distribution, bonds)
    return seal_report(
        tuple(_evaluate_target(t, prepared, bonds, threshold, counts) for t in TargetId),
        distribution.source,
        distribution.synthetic,
        distribution.term,
        __version__,
        config_hash({"distribution": distribution, "bonds": bonds, "threshold": threshold}),
    )


def check_report(
    report: MetricsReport, distribution: LossDistribution, bonds: BondPair, threshold: Money | None = None
) -> None:
    """Raise unless ``report`` is exactly what E2 computes from these inputs (R1).

    Recomputes from the inputs, so it does not rely on the seal. Use it wherever a report
    reaches code that did not just compute it.
    """
    if not isinstance(report, MetricsReport):
        raise EngineValidationError("report", f"must be a MetricsReport, got {type(report).__name__}")
    report.verify_seal()
    fresh = evaluate_distribution(distribution, bonds, threshold)
    if report != fresh:
        differing = [r.target.value for r, f in zip(report.results, fresh.results) if r != f]
        where = ", ".join(differing) if differing else "its labels or hashes"
        raise EngineValidationError("report", f"is not what E2 computes from these inputs: differs in {where}")

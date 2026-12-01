"""DIAGNOSTIC ONLY: how close q is to p, found by **listing every state**.

This costs as much as the exact answer, so nothing here is an efficiency result.
It computes reference values from the model: **no estimator or construction code
may import this module.** It reads the model directly, outside the query counter,
because it is not part of the method.
"""

from dataclasses import dataclass

import numpy as np

from quantumrisk.analytics.inputs import BondPair, threshold_counts
from quantumrisk.analytics.targets import QuantityKind, TargetId, definition_of, target_values
from quantumrisk.core import EngineValidationError, Money
from quantumrisk.engines.quantum_inspired.construction import TensorTrainProposal
from quantumrisk.engines.quantum_inspired.contraction import require_matching
from quantumrisk.engines.quantum_inspired.problem import StateLossProblem

LABEL = "DIAGNOSTIC: full enumeration of every state. Not an efficiency result."
MAX_STATES = 2_000_000


@dataclass(frozen=True, slots=True)
class TargetFidelity:
    target: TargetId
    under_model: float
    under_approximation: float
    relative_error: float | None  # None when the model value is 0


@dataclass(frozen=True, slots=True)
class FidelityReport:
    states: int
    training_queries: int
    queries_per_state: float
    cost_exceeds_enumeration: bool  # construction used at least as many queries as there are states
    parameter_count: int
    ranks: tuple[int, ...]
    total_variation: float
    kl_divergence: float  # of p from q; infinite if q is 0 somewhere p is not
    probability_missed: float  # model probability on states where q is exactly 0
    tail_level: int
    tail_probability_under_model: float
    tail_probability_under_approximation: float
    targets: tuple[TargetFidelity, ...]
    label: str = LABEL


def fidelity(
    proposal: TensorTrainProposal, problem: StateLossProblem, bonds: BondPair, threshold: Money, tail_level: int
) -> FidelityReport:
    require_matching(proposal, problem)
    counts = threshold_counts(threshold, bonds)
    if counts is None:
        raise EngineValidationError("threshold", "is required")
    if proposal.tilted:
        raise EngineValidationError("proposal", "a tilted proposal is not meant to approximate p")
    shape = problem.model.state_space.shape
    total = problem.model.state_space.size
    if total > MAX_STATES:
        raise EngineValidationError("diagnostic", f"{total} states exceed {MAX_STATES}")
    states = np.stack(np.unravel_index(np.arange(total), shape), axis=1).astype(np.int64)
    p = problem.model.probability(states)
    q = proposal.mps.to_dense().ravel() ** 2 / proposal.mps.norm_squared
    losses = problem.losses(states)
    first_at = problem.names.index(bonds.first.name)
    first, second = losses[first_at], losses[1 - first_at]
    support = p > 0
    divergence = float("inf") if np.any(q[support] == 0) else max(0.0, float(np.sum(p[support] * np.log(p[support] / q[support]))))
    tail = first + second >= tail_level
    rows = []
    for target in TargetId:
        f = target_values(target, first, second, bonds, counts)
        if definition_of(target).quantity is QuantityKind.PROBABILITY:
            f = f.astype(np.float64)
        under_p, under_q = float(np.dot(p, f)), float(np.dot(q, f))
        rows.append(TargetFidelity(target, under_p, under_q,
                                   None if under_p == 0 else abs(under_q - under_p) / abs(under_p)))
    return FidelityReport(
        total, proposal.training_queries, proposal.training_queries / total,
        proposal.training_queries >= total, proposal.mps.parameter_count, proposal.mps.ranks,
        0.5 * float(np.sum(np.abs(p - q))), divergence, float(np.sum(p[q == 0])), tail_level,
        float(np.sum(p[tail])), float(np.sum(q[tail])), tuple(rows),
    )

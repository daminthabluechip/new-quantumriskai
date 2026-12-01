"""Mode 1: direct contraction. The five targets **of the approximation q**.

The distribution of (L1, L2) under q is obtained by contracting the tensor train
while carrying the running capped losses, without listing states. It is exact
for q up to rounding, and **says nothing certain about p**: it is biased by the
approximation, with no error bound and no confidence interval.

The result deliberately is not an E2 report, so it can never be taken for an
exact reference of the model.
"""

from dataclasses import dataclass

import numpy as np
import numpy.typing as npt

from quantumrisk.analytics.inputs import BondPair, require_bond_pair, require_same_unit, threshold_counts
from quantumrisk.analytics.targets import QuantityKind, TargetId, definition_of, target_values
from quantumrisk.core import EngineValidationError, Money
from quantumrisk.engines.quantum_inspired.construction import TensorTrainProposal
from quantumrisk.engines.quantum_inspired.problem import StateLossProblem

MAX_LOSS_STATES = 20_000
MAX_WORK = 2_000_000_000
WARNING = (
    "Targets of the tensor-train APPROXIMATION q, not of the model p: biased, with no error bound "
    "and no confidence interval."
)


def require_matching(proposal: TensorTrainProposal, problem: StateLossProblem) -> None:
    if not isinstance(proposal, TensorTrainProposal) or not isinstance(problem, StateLossProblem):
        raise EngineValidationError("proposal", "a TensorTrainProposal and its StateLossProblem are required")
    if proposal.problem_hash != problem.model_hash:
        raise EngineValidationError("proposal", "was built for a different problem")


def approximate_loss_distribution(proposal: TensorTrainProposal, problem: StateLossProblem) -> npt.NDArray[np.float64]:
    """Table of q(L1 = a, L2 = b) for a, b up to the caps."""
    require_matching(proposal, problem)
    first_cap, second_cap = (c.amount for c in problem.caps)
    states = (first_cap + 1) * (second_cap + 1)
    if states > MAX_LOSS_STATES:
        raise EngineValidationError("caps", f"{states} loss states exceed {MAX_LOSS_STATES}; use a coarser unit")
    mps = proposal.mps
    largest_rank = max(mps.ranks)
    if states * sum(mps.shape) * largest_rank**3 > MAX_WORK:
        raise EngineValidationError("proposal", "this contraction is too large")
    grid_first, grid_second = np.divmod(np.arange(states), second_cap + 1)
    environment = np.zeros((states, 1, 1))  # environment[loss state] = left environment
    environment[0, 0, 0] = 1.0
    for position, core in enumerate(mps.cores):
        bond, payouts = problem.unit_bond[position], problem.payouts[position]
        following = np.zeros((states, core.shape[2], core.shape[2]))
        for level in range(core.shape[1]):
            slice_ = core[:, level, :]
            moved = np.einsum("ac,sab,bd->scd", slice_, environment, slice_, optimize=True)
            paid = min(int(payouts[level]), problem.caps[bond].amount)
            first = np.minimum(grid_first + paid, first_cap) if bond == 0 else grid_first
            second = np.minimum(grid_second + paid, second_cap) if bond == 1 else grid_second
            np.add.at(following, first * (second_cap + 1) + second, moved)
        environment = following
    table = environment[:, 0, 0].reshape(first_cap + 1, second_cap + 1) / mps.norm_squared
    return np.maximum(table, 0.0)


@dataclass(frozen=True, slots=True)
class ApproximateTarget:
    target: TargetId
    approximate_value: float | None  # None only if T is missing; amounts are in money counts


@dataclass(frozen=True, slots=True)
class DirectContraction:
    targets: tuple[ApproximateTarget, ...]
    training_queries: int
    ranks: tuple[int, ...]
    parameter_count: int
    proposal_hash: str
    synthetic: bool
    source: str
    model_status: str = "candidate"
    warning: str = WARNING


def direct_contraction(
    proposal: TensorTrainProposal, problem: StateLossProblem, bonds: BondPair, threshold: Money | None
) -> DirectContraction:
    require_matching(proposal, problem)
    if proposal.tilted:
        raise EngineValidationError("proposal", "a tilted proposal does not approximate p: use it only with reweighting")
    require_bond_pair(bonds)
    require_same_unit("problem", problem.unit, bonds)
    if sorted(problem.names) != sorted(bonds.names):
        raise EngineValidationError("names", f"{problem.names} do not match the bonds {bonds.names}")
    counts = threshold_counts(threshold, bonds)
    table = approximate_loss_distribution(proposal, problem)
    losses = [np.arange(table.shape[0])[:, None], np.arange(table.shape[1])[None, :]]
    first_at = problem.names.index(bonds.first.name)
    for axis, bond in ((first_at, bonds.first), (1 - first_at, bonds.second)):
        if problem.caps[axis].amount > bond.principal.amount:
            raise EngineValidationError("caps", f"the cap of {bond.name!r} is above its principal")
    results = []
    for target in TargetId:
        if definition_of(target).uses_threshold and counts is None:
            results.append(ApproximateTarget(target, None))
            continue
        values = np.broadcast_to(
            target_values(target, losses[first_at], losses[1 - first_at], bonds, counts), table.shape
        )
        is_amount = definition_of(target).quantity is QuantityKind.MONEY_COUNTS
        value = float(np.sum(table * values)) if is_amount else float(np.sum(table[values]))
        results.append(ApproximateTarget(target, value))
    return DirectContraction(
        tuple(results), proposal.training_queries, proposal.mps.ranks, proposal.mps.parameter_count,
        proposal.proposal_hash, problem.synthetic, problem.source,
    )

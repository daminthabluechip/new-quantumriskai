"""Exact joint distribution of the two bond losses of a SYNTHETIC multi-unit mixture model.

Within one hidden regime the units are independent, and each unit pays exactly
one bond, so the two bond losses are independent given the regime:

    P(L1 = a, L2 = b) = sum_k w_k P(L1 = a | k) P(L2 = b | k)

Each conditional distribution is a capped convolution over that bond's units.
No state is listed. **This works only for this model family; it is not a general
method and not the ADB model.**
"""

import math
from collections.abc import Sequence
from typing import Any

import numpy as np

from quantumrisk.core import Duration, EngineValidationError, JointPMF, MoneyUnit
from quantumrisk.models.state_models import LatentMixtureModel
from quantumrisk.models.term_state.joint_losses import TermState, term_state_from_joint


def unit_mixture_term_state(
    model: LatentMixtureModel, unit_bond: Sequence[int], payouts: Sequence[Any], caps: tuple[int, int],
    names: tuple[str, str], unit: MoneyUnit, term: Duration,
) -> TermState:
    """``unit_bond[u]`` is 0 or 1; ``payouts[u][level]`` and ``caps`` are money counts."""
    if not isinstance(model, LatentMixtureModel):
        raise EngineValidationError("model", "the exact distribution needs a LatentMixtureModel")
    units = model.state_space.ndim
    if len(unit_bond) != units or len(payouts) != units or any(b not in (0, 1) for b in unit_bond):
        raise EngineValidationError("unit_bond", "needs 0 or 1, and one payout list, for every unit")
    if any(len(p) != size or min(p) < 0 for p, size in zip(payouts, model.state_space.shape)):
        raise EngineValidationError("payouts", "need one non-negative amount per level")
    table = np.zeros((caps[0] + 1, caps[1] + 1))
    for regime, weight in enumerate(model.weights):
        totals = [np.zeros(caps[0] + 1), np.zeros(caps[1] + 1)]
        totals[0][0] = totals[1][0] = 1.0
        for position, (bond, amounts) in enumerate(zip(unit_bond, payouts)):
            cap = caps[bond]
            added = np.zeros(cap + 1)
            for level, amount in enumerate(amounts):
                probability = model.conditionals[position][regime, level]
                targets = np.minimum(np.arange(cap + 1) + min(int(amount), cap), cap)
                np.add.at(added, targets, totals[bond] * probability)
            totals[bond] = added
        table += weight * np.outer(totals[0], totals[1])
    # The inputs add to 1 only up to rounding; nothing is rescaled.
    excess = math.fsum(table.ravel().tolist()) - 1.0
    if abs(excess) > 1e-9:
        raise EngineValidationError("model", f"the distribution adds to 1 + {excess!r}")
    joint = JointPMF((np.arange(caps[0] + 1), np.arange(caps[1] + 1)), table, names)
    return term_state_from_joint(joint, unit, term, model.source, model.synthetic)

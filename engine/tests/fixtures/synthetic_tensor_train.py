"""SYNTHETIC multi-unit problems for the tensor-train tests, with an oracle that lists every state.

The oracle uses plain Python and does not call the engine's probability, loss or target code.
"""

import itertools

import numpy as np

from fixtures.synthetic_contracts import XTS
from quantumrisk.analytics import Bond, BondPair
from quantumrisk.analytics.targets import TargetId
from quantumrisk.core import Dimension, Duration, Money, StateSpace
from quantumrisk.engines.quantum_inspired.construction import TrainingSettings, build_proposal
from quantumrisk.engines.quantum_inspired.problem import StateLossProblem
from quantumrisk.models.state_models import LatentMixtureModel, TableStateModel

SIZES = (3, 2, 3, 2)
UNIT_BOND = (0, 1, 0, 1)
PAYOUTS = ((0, 2, 5), (0, 3), (0, 1, 4), (0, 4))
CAPS = (7, 5)
THRESHOLD = 6
WEIGHTS = (0.9, 0.1)
CONDITIONALS = (
    ((0.95, 0.04, 0.01), (0.40, 0.35, 0.25)),
    ((0.97, 0.03), (0.50, 0.50)),
    ((0.90, 0.07, 0.03), (0.30, 0.40, 0.30)),
    ((0.98, 0.02), (0.60, 0.40)),
)
STATES = tuple(itertools.product(*(range(n) for n in SIZES)))
PROBLEM = "synthetic-tensor-train"


def space() -> StateSpace:
    return StateSpace(tuple(Dimension(f"u{i}", n) for i, n in enumerate(SIZES)))


def money(amount: int) -> Money:
    return Money(amount, XTS)


def bonds() -> BondPair:
    return BondPair(Bond("A", money(CAPS[0])), Bond("B", money(CAPS[1])))


def mixture() -> LatentMixtureModel:
    return LatentMixtureModel(space(), WEIGHTS, [np.array(c) for c in CONDITIONALS], "synthetic mixture", True)


def random_table(seed: int = 3) -> TableStateModel:
    table = np.random.default_rng(seed).random(SIZES) ** 4
    return TableStateModel(space(), table / table.sum(), "synthetic random table", True)


def independent_model() -> LatentMixtureModel:
    return LatentMixtureModel(
        space(), [1.0], [np.array([c[0]]) for c in CONDITIONALS], "synthetic independent", True
    )


def problem(model=None, **changes) -> StateLossProblem:
    arguments = dict(
        model=mixture() if model is None else model, names=("A", "B"), unit=XTS, term=Duration(3),
        unit_bond=UNIT_BOND, payouts=tuple(np.array(p) for p in PAYOUTS),
        caps=(money(CAPS[0]), money(CAPS[1])),
    )
    arguments.update(changes)
    return StateLossProblem(**arguments)


def settings(max_rank=8, **changes) -> TrainingSettings:
    arguments = dict(max_rank=max_rank, relative_tolerance=1e-12, sweeps=2, max_queries=10**6,
                     tail_boost=0.0, tail_level=None)
    arguments.update(changes)
    return TrainingSettings(**arguments)


def proposal(prob=None, max_rank=8, seed=11, **changes):
    return build_proposal(problem() if prob is None else prob, settings(max_rank, **changes), seed)


# ------------------------------------------------------------------ oracle

def oracle_mixture_probability(state) -> float:
    total = 0.0
    for regime, weight in enumerate(WEIGHTS):
        term = weight
        for unit, level in enumerate(state):
            term *= CONDITIONALS[unit][regime][level]
        total += term
    return total


def oracle_losses(state) -> tuple[int, int]:
    totals = [0, 0]
    for unit, level in enumerate(state):
        totals[UNIT_BOND[unit]] += PAYOUTS[unit][level]
    return min(totals[0], CAPS[0]), min(totals[1], CAPS[1])


def oracle_value(target: TargetId, state) -> int:
    first, second = oracle_losses(state)
    if target is TargetId.EXPECTED_LOSS:
        return first + second
    if target is TargetId.JOINT_ATTACHMENT:
        return int(first > 0 and second > 0)
    if target is TargetId.EXCEEDANCE:
        return int(first + second > THRESHOLD)
    if target is TargetId.STOP_LOSS:
        return max(first + second - THRESHOLD, 0)
    return int(first == CAPS[0] and second == CAPS[1])


def oracle_target(target: TargetId, probabilities) -> float:
    """sum over states of weight * f; ``probabilities`` follows the order of STATES."""
    return float(sum(p * oracle_value(target, s) for s, p in zip(STATES, probabilities)))


def exact_probabilities() -> np.ndarray:
    return np.array([oracle_mixture_probability(s) for s in STATES])


def dense_q(prop) -> np.ndarray:
    """q on every state, by multiplying the cores in a plain loop."""
    values = []
    for state in STATES:
        matrix = np.eye(1)
        for core, level in zip(prop.mps.cores, state):
            matrix = matrix @ core[:, level, :]
        values.append(float(matrix[0, 0]) ** 2)
    values = np.array(values)
    return values / values.sum()


class SpyModel:
    """Exposes only the ProbabilityModel surface and sampling, and records every use itself."""

    def __init__(self, inner=None) -> None:
        self._inner = mixture() if inner is None else inner
        self.state_space = self._inner.state_space
        self.source, self.synthetic, self.model_hash = (
            self._inner.source, self._inner.synthetic, self._inner.model_hash)
        self.evaluations = 0
        self.calls = 0
        self.asked: list = []
        self.sampled = 0

    def probability(self, states):
        self.calls += 1
        self.evaluations += states.shape[0]
        self.asked.append(np.array(states))
        return self._inner.probability(states)

    def sample(self, count, rng):
        self.sampled += count
        return self._inner.sample(count, rng)

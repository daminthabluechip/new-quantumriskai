"""SYNTHETIC strata, proposals and run helpers for E10 tests."""

import numpy as np

from fixtures.synthetic_exact import NAMES, linked, money, paying, shock
from fixtures.synthetic_monte_carlo import PROBLEM, mixed_sampler, syn_2, syn_5, table_sampler
from quantumrisk.engines.classical.importance import ImportanceEstimator
from quantumrisk.engines.classical.samplers import ShockLossSampler
from quantumrisk.engines.classical.stratified import Allocation, CellStrata, StratifiedEstimator

PROPORTIONAL, NEYMAN = Allocation.PROPORTIONAL, Allocation.NEYMAN


def syn_2_strata() -> CellStrata:
    """Three strata by the first bond's loss: 0, 40 and 100. The grid is indexed by loss."""
    labels = np.zeros((101, 61), dtype=np.int64)
    labels[40], labels[100] = 1, 2
    return CellStrata(labels)


def stratified(strata, allocation=PROPORTIONAL, minimum=2, target=None, pilot=None) -> StratifiedEstimator:
    return StratifiedEstimator(strata, allocation, minimum, target, pilot)


def syn_5_proposal():
    """A tilted table that draws the rare cells far more often."""
    return table_sampler([0, 100], [0, 100], [[0.4, 0.2], [0.2, 0.2]], source="synthetic proposal")


def case_b_proposal() -> ShockLossSampler:
    """Case B with more frequent events, shared ones most of all."""
    each = paying({5: 1.0})
    return ShockLossSampler(shock(0.6, 0.4, 0.5), NAMES, each, each, linked({(5, 5): 1.0}), (money(10), money(10)))


def mixed_proposal(**changes) -> ShockLossSampler:
    """A different rate and payout mix with the same payout values as the "mixed" model."""
    settings = {
        "model": shock(0.9, 0.8, 0.6), "first_amount": paying({1: 0.3, 3: 0.7}),
        "shared_amounts": linked({(2, 1): 0.2, (4, 4): 0.6, (0, 2): 0.2}), **changes,
    }
    return mixed_sampler(**settings)


def importance(proposal, alpha=0.25, tuning=0, level=0.95) -> ImportanceEstimator:
    return ImportanceEstimator(proposal, alpha, tuning, level)


def run(estimator, sampler, bonds, threshold, samples=1000, root_seed=1, replicate=0, problem_id=PROBLEM):
    return estimator.estimate(
        sampler, bonds, threshold, samples=samples, root_seed=root_seed, replicate=replicate, problem_id=problem_id
    )

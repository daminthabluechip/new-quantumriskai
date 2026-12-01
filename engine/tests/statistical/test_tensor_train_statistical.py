"""Statistical tests with seeds and limits fixed in the test plan before the code was run.

The limits are PROPOSED, NOT APPROVED (MI-48). No seed or limit is changed to make a test pass.
"""

import math

import numpy as np
import pytest
from scipy.stats import binom

from fixtures import synthetic_tensor_train as syn
from quantumrisk.analytics.targets import TargetId
from quantumrisk.engines.quantum_inspired.estimator import TensorTrainEstimator

THRESHOLD = syn.money(syn.THRESHOLD)
PROPOSALS = {
    "good": {},
    "poor": {"max_rank": 1},
    "tilted": {"tail_boost": 50.0, "tail_level": 8},
}


@pytest.mark.parametrize("kind", PROPOSALS)
def test_the_reweighted_estimator_is_unbiased(kind) -> None:
    prop = syn.proposal(**PROPOSALS[kind])
    estimator = TensorTrainEstimator(prop, 0.25)
    prob, bonds = syn.problem(), syn.bonds()
    runs = [
        estimator.estimate(prob, bonds, THRESHOLD, samples=4_000, root_seed=20261241, replicate=i,
                           problem_id=syn.PROBLEM)
        for i in range(200)
    ]
    for target in TargetId:
        exact = syn.oracle_target(target, syn.exact_probabilities())
        values = np.array([r.target(target).estimate for r in runs])
        spread = values.std(ddof=1)
        if spread == 0:
            assert values.mean() == pytest.approx(exact, abs=1e-12)
        else:
            t = (values.mean() - exact) / (spread / math.sqrt(len(values)))
            assert abs(t) <= 4, (kind, target.value, t)


def test_the_guaranteed_interval_covers_with_a_poor_proposal() -> None:
    estimator = TensorTrainEstimator(syn.proposal(max_rank=1), 0.25)
    prob, bonds = syn.problem(), syn.bonds()
    exact = {t: syn.oracle_target(t, syn.exact_probabilities()) for t in TargetId}
    covered = {t: 0 for t in TargetId}
    trials = 1_000
    for i in range(trials):
        result = estimator.estimate(prob, bonds, THRESHOLD, samples=2_000, root_seed=20261242, replicate=i,
                                    problem_id=syn.PROBLEM)
        for target in TargetId:
            interval = result.target(target).interval
            covered[target] += interval.ci_lower <= exact[target] <= interval.ci_upper
    floor = int(binom.ppf(1e-4, trials, 0.95))
    assert all(count >= floor for count in covered.values()), covered


def test_draws_from_q_match_q() -> None:
    prop = syn.proposal(syn.problem(syn.random_table()), max_rank=3)
    count = 1_000_000
    draws = prop.mps.sample(count, np.random.default_rng(20261243))
    observed = np.bincount(np.ravel_multi_index(tuple(draws.T), syn.SIZES), minlength=len(syn.STATES))
    q = syn.dense_q(prop)
    low = binom.ppf(2.9e-7, count, q)
    high = binom.isf(2.9e-7, count, q)
    assert np.all((observed >= low) & (observed <= high))

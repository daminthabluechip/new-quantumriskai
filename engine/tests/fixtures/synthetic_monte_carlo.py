"""SYNTHETIC models for E8 tests, with their exact references. References are used by tests only."""

import numpy as np

from fixtures.synthetic_contracts import XTS
from fixtures.synthetic_exact import NAMES, TERM, bond_pair, linked, money, paying, shock
from quantumrisk.analytics.intervals import IntervalMethod
from quantumrisk.core import JointPMF
from quantumrisk.engines.classical.monte_carlo import MonteCarloEstimator
from quantumrisk.engines.classical.samplers import ShockLossSampler, TableLossSampler
from quantumrisk.models.term_state.joint_losses import term_state_from_joint

PROBLEM = "synthetic-e8"
CP, WILSON = IntervalMethod.CLOPPER_PEARSON, IntervalMethod.WILSON
STUDENT, HOEFFDING = IntervalMethod.STUDENT_T_IID, IntervalMethod.HOEFFDING


def table_sampler(first_axis, second_axis, table, source="synthetic table", synthetic=True) -> TableLossSampler:
    joint = JointPMF((np.array(first_axis), np.array(second_axis)), np.array(table), NAMES)
    return TableLossSampler(term_state_from_joint(joint, XTS, TERM, source, synthetic))


def syn_1():
    sampler = table_sampler([0, 100], [0, 100], np.outer([0.9, 0.1], [0.8, 0.2]))
    return sampler, bond_pair(100, 100), money(100), (30.0, 0.02, 0.02, 2.0, 0.02)


def syn_2():
    table = np.array([[50, 10, 5], [10, 8, 2], [5, 6, 4]]) / 100
    sampler = table_sampler([0, 40, 100], [0, 25, 60], table)
    return sampler, bond_pair(100, 60), money(100), (35.6, 0.20, 0.10, 3.9, 0.04)


def syn_5():
    sampler = table_sampler([0, 100], [0, 100], np.outer([0.99, 0.01], [0.99, 0.01]))
    return sampler, bond_pair(100, 100), money(100), (2.0, 1e-4, 1e-4, 0.01, 1e-4)


def case_b_sampler() -> ShockLossSampler:
    """E7 worked example, case B: shared events, every event pays 5, principals 10."""
    each = paying({5: 1.0})
    return ShockLossSampler(shock(0.1, 0.2, 0.3), NAMES, each, each, linked({(5, 5): 1.0}), (money(10), money(10)))


def mixed_sampler(**changes) -> ShockLossSampler:
    """Same inputs as the E7 "mixed" model: linked shared payouts."""
    arguments = {
        "model": shock(0.4, 0.5, 0.3), "names": NAMES, "first_amount": paying({1: 0.6, 3: 0.4}),
        "second_amount": paying({2: 1.0}), "shared_amounts": linked({(2, 1): 0.5, (4, 4): 0.3, (0, 2): 0.2}),
        "caps": (money(7), money(5)),
    }
    return ShockLossSampler(**{**arguments, **changes})


def estimator(probability=CP, amount=STUDENT, level=0.95) -> MonteCarloEstimator:
    return MonteCarloEstimator(probability, amount, level)


def run(sampler, bonds, threshold, samples=1000, root_seed=1, replicate=0, problem_id=PROBLEM, **settings):
    return estimator(**settings).estimate(
        sampler, bonds, threshold, samples=samples, root_seed=root_seed, replicate=replicate, problem_id=problem_id
    )

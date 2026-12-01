"""E10 statistical tests. SYNTHETIC models only.

Seeds and limits were written into the E10 test plan BEFORE these tests were first run.
They are NOT approved. The variance-agreement range is new and proposed in that plan.
**Do not change a seed or a limit to make a test pass.** Investigate and report.
"""

import math

import numpy as np
import pytest
from scipy import stats

from fixtures.synthetic_e10 import (
    NEYMAN,
    case_b_proposal,
    importance,
    run,
    stratified,
    syn_2_strata,
    syn_5_proposal,
)
from fixtures.synthetic_monte_carlo import syn_2, syn_5
from quantumrisk.analytics import TargetId
from quantumrisk.analytics.intervals import IntervalStatus
from quantumrisk.engines.classical.replicates import combine_replicates
from quantumrisk.engines.classical.stratified import CountStrata
from test_monte_carlo_statistical import case_b

pytestmark = pytest.mark.slow

R1, R2, R3, R4, R5 = TargetId
SEED_BIAS, SEED_GUARANTEED, SEED_REPLICATE, SEED_VARIANCE = 20261221, 20261222, 20261223, 20261224
RUNS, Z_LIMIT = 200, 4.0
VARIANCE_RANGE = (0.70, 1.40)


def case(name: str):
    """(estimator, sampler, bonds, threshold, exact values, draws per run)"""
    if name.startswith("SYN-2"):
        sampler, bonds, threshold, exact = syn_2()
        estimator = stratified(syn_2_strata()) if name.endswith("proportional") else stratified(
            syn_2_strata(), NEYMAN, 2, R4, 200)
        return estimator, sampler, bonds, threshold, exact, 5000
    if name.startswith("case B stratified"):
        sampler, bonds, threshold, exact = case_b()
        strata = CountStrata("shared", 3)
        estimator = stratified(strata) if name.endswith("proportional") else stratified(strata, NEYMAN, 2, R5, 500)
        return estimator, sampler, bonds, threshold, exact, 10_000
    if name.startswith("SYN-5"):
        sampler, bonds, threshold, exact = syn_5()
        alpha = 0.1 if name.endswith("0.1") else 0.0
        return importance(syn_5_proposal(), alpha), sampler, bonds, threshold, exact, 5000
    sampler, bonds, threshold, exact = case_b()
    return importance(case_b_proposal(), 0.25), sampler, bonds, threshold, exact, 10_000


CASES = ["SYN-2 proportional", "SYN-2 neyman", "case B stratified proportional", "case B stratified neyman",
         "SYN-5 alpha 0.1", "SYN-5 alpha 0", "case B importance"]


@pytest.mark.parametrize("name", CASES)
def test_unbiasedness(name: str) -> None:
    estimator, sampler, bonds, threshold, exact, draws = case(name)
    runs = [run(estimator, sampler, bonds, threshold, draws, SEED_BIAS, i) for i in range(RUNS)]
    failures = []
    for target, truth in zip(TargetId, exact):
        values = np.array([r.target(target).estimate for r in runs])
        if values.min() == values.max():
            print(f"{name} {target.value}: all runs identical ({values[0]!r})")
            if abs(values[0] - truth) > 1e-12:
                failures.append((target.value, "constant and wrong", values[0], truth))
            continue
        t = (values.mean() - truth) / (values.std(ddof=1) / math.sqrt(RUNS))
        print(f"{name} {target.value}: t = {t:+.3f}")
        if abs(t) > Z_LIMIT:
            failures.append((target.value, t))
    assert not failures, failures


@pytest.mark.parametrize("name", ["SYN-2 proportional", "case B stratified proportional", "SYN-5 alpha 0.1",
                                  "case B importance"])
def test_formula_standard_errors_agree_with_the_spread_of_the_estimates(name: str) -> None:
    estimator, sampler, bonds, threshold, _, draws = case(name)
    runs = [run(estimator, sampler, bonds, threshold, draws, SEED_VARIANCE, i) for i in range(RUNS)]
    failures = []
    for target in TargetId:
        values = np.array([r.target(target).estimate for r in runs])
        observed = values.var(ddof=1)
        if observed == 0.0:
            print(f"{name} {target.value}: no spread")
            assert all(r.target(target).standard_error == 0.0 for r in runs), target
            continue
        ratio = float(np.mean([r.target(target).standard_error ** 2 for r in runs]) / observed)
        print(f"{name} {target.value}: formula / observed = {ratio:.3f}")
        if not VARIANCE_RANGE[0] <= ratio <= VARIANCE_RANGE[1]:
            failures.append((target.value, ratio))
    assert not failures, failures


def test_coverage_of_the_guaranteed_importance_interval() -> None:
    sampler, bonds, threshold, exact = syn_5()
    estimator = importance(syn_5_proposal(), 0.1)
    runs = 2000
    minimum = int(stats.binom.ppf(1e-4, runs, 0.95))
    covering = {t: 0 for t in TargetId}
    for index in range(runs):
        result = run(estimator, sampler, bonds, threshold, 1000, SEED_GUARANTEED, index)
        for target, truth in zip(TargetId, exact):
            interval = result.target(target).interval
            assert interval.status is IntervalStatus.COMPUTED
            covering[target] += interval.ci_lower <= truth <= interval.ci_upper
    for target, count in covering.items():
        print(f"guaranteed {target.value}: {count} of {runs} (minimum {minimum})")
        assert count >= minimum, (target.value, count)


@pytest.mark.parametrize(
    ("name", "targets"), [("case B stratified proportional", (R1, R2)), ("case B importance", (R1, R2, R5))],
    ids=["stratified", "importance"],
)
def test_coverage_of_the_replicate_interval(name: str, targets) -> None:
    estimator, sampler, bonds, threshold, exact, _ = case(name)
    sets, per_set, draws = 1000, 10, 2000
    probabilities = {R1: 1 - math.exp(-0.6), R2: exact[1], R5: exact[4]}  # chance that a draw's term is non-zero
    assert all(draws * probabilities[t] >= 10 for t in targets)
    minimum = int(stats.binom.ppf(1e-4, sets, 0.94))  # nominal 0.95 with a stated slack of 0.01
    truth = dict(zip(TargetId, exact))
    covering = {t: 0 for t in targets}
    for index in range(sets):
        runs = [run(estimator, sampler, bonds, threshold, draws, SEED_REPLICATE, index * per_set + k)
                for k in range(per_set)]
        result = combine_replicates(runs)
        for target in targets:
            interval = result.target(target).interval
            assert interval.status is IntervalStatus.COMPUTED
            covering[target] += interval.ci_lower <= truth[target] <= interval.ci_upper
    for target, count in covering.items():
        print(f"replicate {name} {target.value}: {count} of {sets} (minimum {minimum})")
        assert count >= minimum, (target.value, count)

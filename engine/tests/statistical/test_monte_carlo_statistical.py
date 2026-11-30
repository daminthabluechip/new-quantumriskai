"""E8 statistical tests. SYNTHETIC models only.

Seeds and limits were written into the E8 test plan BEFORE these tests were first run.
They are the engine test plan's PROPOSED limits and are NOT approved (MI-48).
**Do not change a seed or a limit to make a test pass.** Investigate and report.
"""

import math

import numpy as np
import pytest
from scipy import stats

from fixtures.synthetic_exact import bond_pair, money
from fixtures.synthetic_monte_carlo import (
    CP,
    HOEFFDING,
    PROBLEM,
    STUDENT,
    WILSON,
    case_b_sampler,
    estimator,
    run,
    syn_1,
    syn_2,
    syn_5,
)
from quantumrisk.analytics import TargetId
from quantumrisk.analytics.intervals import IntervalStatus
from quantumrisk.engines.classical import exact_evaluate
from quantumrisk.models.term_state.joint_losses import additive_shock_losses
from fixtures.synthetic_exact import NAMES, linked, paying, shock

pytestmark = pytest.mark.slow

R1, R2, R3, R4, R5 = TargetId
SEED_BIAS, SEED_COVERAGE, SEED_APPROXIMATE, SEED_SCALING = 20261201, 20261202, 20261203, 20261204
REPLICATES, PER_REPLICATE, Z_LIMIT = 200, 20_000, 4.0
INTERVALS = 2000


def case_b():
    """References come from the E7 exact engine, whose bounds are far narrower than any sampling error."""
    each = paying({5: 1.0})
    state = additive_shock_losses(shock(0.1, 0.2, 0.3), NAMES, each, each, linked({(5, 5): 1.0}),
                                  (money(10), money(10)), 25, 25, 25)
    report = exact_evaluate(state, bond_pair(10, 10), money(10)).report
    assert all(r.upper - r.lower < 1e-14 for r in report.results)
    return case_b_sampler(), bond_pair(10, 10), money(10), tuple(r.lower for r in report.results)


@pytest.mark.parametrize("model", [syn_1, syn_2, syn_5, case_b], ids=["SYN-1", "SYN-2", "SYN-5", "case B"])
def test_unbiasedness_of_all_five_targets(model) -> None:
    sampler, bonds, threshold, exact = model()
    mc = estimator()
    runs = [mc.estimate(sampler, bonds, threshold, samples=PER_REPLICATE, root_seed=SEED_BIAS, replicate=i,
                        problem_id=PROBLEM) for i in range(REPLICATES)]
    failures = []
    for target, truth in zip(TargetId, exact):
        values = np.array([r.target(target).estimate for r in runs])
        spread = values.std(ddof=1)
        assert spread > 0, target
        t = (values.mean() - truth) / (spread / math.sqrt(REPLICATES))
        print(f"{model.__name__} {target.value}: t = {t:+.3f}")
        if abs(t) > Z_LIMIT:
            failures.append((target.value, t))
    assert not failures, failures


def covering_counts(model, samples, targets, seed, **settings) -> dict:
    sampler, bonds, threshold, exact = model()
    mc = estimator(**settings)
    truth = dict(zip(TargetId, exact))
    counts = {t: 0 for t in targets}
    for index in range(INTERVALS):
        result = mc.estimate(sampler, bonds, threshold, samples=samples, root_seed=seed, replicate=index,
                             problem_id=PROBLEM)
        for target in targets:
            interval = result.target(target).interval
            assert interval.status is IntervalStatus.COMPUTED  # an unavailable interval would count as a failure
            counts[target] += interval.ci_lower <= truth[target] <= interval.ci_upper
    return counts


@pytest.mark.parametrize(
    ("model", "samples", "targets"),
    [(syn_2, 500, (R1, R2, R3, R4, R5)), (syn_5, 2000, (R2, R5))],
    ids=["SYN-2", "SYN-5 rare"],
)
def test_coverage_of_guaranteed_methods(model, samples, targets) -> None:
    minimum = int(stats.binom.ppf(1e-4, INTERVALS, 0.95))
    counts = covering_counts(model, samples, targets, SEED_COVERAGE, probability=CP, amount=HOEFFDING)
    for target, covering in counts.items():
        print(f"guaranteed {model.__name__} {target.value}: {covering} of {INTERVALS} (minimum {minimum})")
        assert covering >= minimum, (target.value, covering)


def test_coverage_of_approximate_methods_where_they_are_expected_to_hold() -> None:
    samples = 500
    for probability in (0.20, 0.10, 0.04):  # the probabilities behind R2, R3 (and R4) and R5 on SYN-2
        assert samples * probability * (1 - probability) >= 10
    minimum = int(stats.binom.ppf(1e-4, INTERVALS, 0.94))  # nominal 0.95 with a stated slack of 0.01
    counts = covering_counts(syn_2, samples, (R1, R2, R3, R4, R5), SEED_APPROXIMATE,
                             probability=WILSON, amount=STUDENT)
    for target, covering in counts.items():
        print(f"approximate {target.value}: {covering} of {INTERVALS} (minimum {minimum})")
        assert covering >= minimum, (target.value, covering)


def test_error_falls_as_one_over_the_square_root_of_the_samples() -> None:
    sampler, bonds, threshold, exact = syn_2()
    sizes = (100, 400, 1600, 6400)
    mc = estimator()
    errors = []
    for position, n in enumerate(sizes):
        values = [mc.estimate(sampler, bonds, threshold, samples=n, root_seed=SEED_SCALING,
                              replicate=1000 * position + i, problem_id=PROBLEM).target(R1).estimate
                  for i in range(200)]
        errors.append(math.sqrt(np.mean((np.array(values) - exact[0]) ** 2)))
    slope = np.polyfit(np.log(sizes), np.log(errors), 1)[0]
    print(f"log-log slope: {slope:.3f}")
    assert -0.6 <= slope <= -0.4


def test_zero_hits_on_a_rare_target_give_a_bound_not_a_zero_width() -> None:
    sampler, bonds, threshold, _ = syn_5()
    result = run(sampler, bonds, threshold, samples=100, root_seed=SEED_COVERAGE, replicate=999_999)
    rare = result.target(R5)
    assert rare.hits == 0 and rare.estimate == 0.0 and rare.standard_error is None
    assert rare.interval.ci_lower == 0.0 and rare.interval.ci_upper == pytest.approx(1 - 0.025 ** (1 / 100))

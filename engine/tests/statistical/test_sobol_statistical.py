"""E9 statistical tests. SYNTHETIC models only.

Seeds and limits were written into the E9 test plan BEFORE these tests were first run.
They are the engine test plan's PROPOSED limits and are NOT explicitly approved (MI-48).
**Do not change a seed or a limit to make a test pass.** Investigate and report.
"""

import math

import numpy as np
import pytest
from scipy import stats

from fixtures.synthetic_exact import MODELS, bond_pair, money
from fixtures.synthetic_monte_carlo import mixed_sampler, syn_1, syn_2, syn_5
from fixtures.synthetic_sobol import capped_expectation, sobol_run
from quantumrisk.analytics import TargetId
from quantumrisk.analytics.intervals import IntervalStatus
from quantumrisk.engines.classical.sobol import combine_scramblings
from test_monte_carlo_statistical import case_b

pytestmark = pytest.mark.slow

R1, R2, R3, R4, R5 = TargetId
SEED_BIAS, SEED_COVERAGE = 20261211, 20261212
SCRAMBLINGS, POINTS, Z_LIMIT = 200, 2**10, 4.0
CASE_B_LIMITS = (14, 14, 14)


def check_unbiased(label, sampler, bonds, threshold, limits, exact) -> None:
    runs = [sobol_run(sampler, bonds, threshold, limits, POINTS, SEED_BIAS, i) for i in range(SCRAMBLINGS)]
    failures = []
    for target, truth in zip(TargetId, exact):
        values = np.array([r.target(target).estimate for r in runs])
        spread = values.std(ddof=1)
        if values.min() == values.max():
            print(f"{label} {target.value}: all scramblings identical ({values[0]!r})")
            if abs(values[0] - truth) > 1e-12:
                failures.append((target.value, "constant and wrong", values[0], truth))
            continue
        t = (values.mean() - truth) / (spread / math.sqrt(SCRAMBLINGS))
        print(f"{label} {target.value}: t = {t:+.3f}")
        if abs(t) > Z_LIMIT:
            failures.append((target.value, t))
    assert not failures, failures


@pytest.mark.parametrize("model", [syn_1, syn_2, syn_5], ids=["SYN-1", "SYN-2", "SYN-5"])
def test_unbiasedness_on_complete_tables(model) -> None:
    sampler, bonds, threshold, exact = model()
    check_unbiased(model.__name__, sampler, bonds, threshold, None, exact)


def test_unbiasedness_on_the_shared_event_model() -> None:
    sampler, bonds, threshold, exact = case_b()
    runs = sobol_run(sampler, bonds, threshold, CASE_B_LIMITS, 2, SEED_BIAS, 10_000)
    assert runs.truncation_probability < 1e-14  # capping is negligible at these limits
    check_unbiased("case B", sampler, bonds, threshold, CASE_B_LIMITS, exact)


def test_unbiasedness_for_the_capped_model_when_capping_matters() -> None:
    means, own_a, own_b, shared, caps = MODELS["mixed"]
    limits = (1, 1, 1)
    exact = capped_expectation(means, own_a, own_b, shared, caps, limits, 4, caps)
    check_unbiased("mixed capped at 1", mixed_sampler(), bond_pair(*caps), money(4), limits, exact)


def test_student_t_coverage_over_independent_scrambling_sets() -> None:
    sampler, bonds, threshold, exact = case_b()
    sets, per_set, points = 1000, 10, 2**8
    for probability in (exact[1], exact[2]):  # how often R2 is non-zero, and R4 (non-zero exactly when R3 occurs)
        assert points * probability >= 10
    minimum = int(stats.binom.ppf(1e-4, sets, 0.94))  # nominal 0.95 with a stated slack of 0.01
    truth = dict(zip(TargetId, exact))
    covering = {t: 0 for t in (R1, R2, R4)}
    for index in range(sets):
        runs = [sobol_run(sampler, bonds, threshold, CASE_B_LIMITS, points, SEED_COVERAGE, index * per_set + k)
                for k in range(per_set)]
        result = combine_scramblings(runs)
        for target in covering:
            interval = result.target(target).interval
            assert interval.status is IntervalStatus.COMPUTED
            covering[target] += interval.ci_lower <= truth[target] <= interval.ci_upper
    for target, count in covering.items():
        print(f"coverage {target.value}: {count} of {sets} (minimum {minimum})")
        assert count >= minimum, (target.value, count)

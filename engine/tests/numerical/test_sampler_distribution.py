"""E8 samplers against the E7 exact joint tables (test plan §3). SYNTHETIC models; fixed seed in the plan.

Each cell count must lie within the binomial limits with 2.9e-7 in each tail (about 5 standard errors).
"""

import numpy as np
import pytest
from scipy import stats

from fixtures.synthetic_exact import NAMES, build, linked, money, paying
from fixtures.synthetic_monte_carlo import mixed_sampler, table_sampler
from quantumrisk.core import SeedManager
from quantumrisk.engines.classical.samplers import CombinedLossSampler
from quantumrisk.models.term_state.joint_losses import add_independent_losses

SEED = 20261205
DRAWS = 2_000_000
TAIL = 2.9e-7


def check_frequencies(sampler, exact_table: np.ndarray, key: str) -> None:
    first, second = sampler.sample(DRAWS, SeedManager(SEED).generator(key))
    counts = np.zeros(exact_table.shape, dtype=np.int64)
    np.add.at(counts, (first, second), 1)
    p = np.clip(exact_table, 0.0, 1.0)
    low = stats.binom.ppf(TAIL, DRAWS, p)
    high = stats.binom.isf(TAIL, DRAWS, p)
    bad = np.argwhere((counts < low) | (counts > high))
    assert not bad.size, [(tuple(c), int(counts[tuple(c)]), float(p[tuple(c)] * DRAWS)) for c in bad[:5]]


@pytest.mark.slow
def test_shock_sampler_with_linked_shared_payouts_matches_the_exact_table() -> None:
    state = build("mixed", (30, 30, 30))
    assert state.joint.omitted_mass < 1e-20
    check_frequencies(mixed_sampler(), state.joint.probabilities, "mixed")


@pytest.mark.slow
def test_shared_table_given_in_the_other_bond_order_samples_the_same_model() -> None:
    reversed_table = linked({(1, 2): 0.5, (4, 4): 0.3, (2, 0): 0.2}, names=("B", "A"))
    state = build("mixed", (30, 30, 30))
    check_frequencies(mixed_sampler(shared_amounts=reversed_table), state.joint.probabilities, "reversed")


@pytest.mark.slow
def test_combined_sampler_matches_the_exact_sum_of_two_blocks() -> None:
    block = table_sampler([0, 2], [0, 3], [[0.70, 0.05], [0.15, 0.10]])
    caps = (money(8), money(7))
    exact = add_independent_losses(build("mixed", (30, 30, 30)), block.state, caps)
    check_frequencies(CombinedLossSampler(mixed_sampler(), block, caps), exact.joint.probabilities, "combined")


def test_sampling_does_not_depend_on_which_name_comes_first_in_the_shared_table() -> None:
    each = paying({0: 1.0})
    forward = mixed_sampler(first_amount=each, second_amount=each, shared_amounts=linked({(3, 1): 1.0}))
    backward = mixed_sampler(first_amount=each, second_amount=each,
                             shared_amounts=linked({(1, 3): 1.0}, names=("B", "A")))
    draws = [sampler.sample(5000, SeedManager(SEED).generator("order")) for sampler in (forward, backward)]
    for first, second in draws:
        # Each shared event pays A exactly 3 and B exactly 1; the caps of 7 and 5 then apply.
        assert second.max() > 0
        events_below_caps = second <= 2
        assert np.array_equal(first[events_below_caps], 3 * second[events_below_caps])
    assert np.array_equal(draws[0][0], draws[1][0]) and np.array_equal(draws[0][1], draws[1][1])

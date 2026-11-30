"""E8 boundary: runs in which nothing ever happens. SYNTHETIC model.

With every draw at zero, a guaranteed interval must still allow for the largest
loss the bonds permit, because the draws carry no information about its size.
"""

import math

import pytest

from fixtures.synthetic_exact import bond_pair, money, shock
from fixtures.synthetic_monte_carlo import HOEFFDING, mixed_sampler, run
from quantumrisk.analytics import TargetId


@pytest.mark.parametrize(("principals", "samples"), [((7, 5), 50), ((7, 5), 5000), ((90, 80), 5000)])
def test_all_zero_draws_still_use_the_largest_feasible_loss(principals, samples: int) -> None:
    sampler = mixed_sampler(model=shock(0.0, 0.0, 0.0))
    result = run(sampler, bond_pair(*principals), money(3), samples=samples, amount=HOEFFDING)
    root = math.sqrt(math.log(2 / 0.05) / (2 * samples))
    for target, bound in ((TargetId.EXPECTED_LOSS, sum(principals)), (TargetId.STOP_LOSS, sum(principals) - 3)):
        got = result.target(target)
        assert got.estimate == 0.0 and got.interval.ci_lower == 0.0
        assert got.interval.ci_upper == pytest.approx(min(bound * root, bound), rel=1e-12), target

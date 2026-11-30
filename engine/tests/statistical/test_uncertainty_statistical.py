"""The one seeded statistical test of E3 (test plan §12; limit approved as MI-48). SYNTHETIC data.

Setup, seed and limit were written into the test plan before this test was first run.
**Do not change the seed or the limit to make it pass.** A failure is investigated and reported.

For normal replicates the Student-t interval has exactly 95% coverage in theory. With 2000 sets,
P(covering < 1862 | coverage 0.95) is about 8.6e-5. The test cannot detect intervals that are too
wide, and detects one degree of freedom too many only about 9% of the time (hand cases cover both).
"""

import pytest

from fixtures.synthetic_distributions import bond_pair
from quantumrisk.analytics import TargetId
from quantumrisk.analytics.intervals import Estimand, IntervalStatus, ReplicateEstimates, replicate_interval
from quantumrisk.core import SeedManager

ROOT_SEED = 20261130
SETS = 2000
REPLICATES = 5
TRUE_MEAN, TRUE_SD = 50.0, 1.0
MINIMUM_COVERING = 1862  # approved limit (MI-48)


@pytest.mark.slow
def test_replicate_interval_coverage_on_normal_data() -> None:
    seeds = SeedManager(ROOT_SEED)
    estimand = Estimand(TargetId.EXPECTED_LOSS, bond_pair(60, 40), "synthetic-mi48")  # range [0, 100]
    covering = 0
    for index in range(SETS):
        keys = [("mi48", index, replicate) for replicate in range(REPLICATES)]
        values = tuple(TRUE_MEAN + TRUE_SD * float(seeds.generator(*key).standard_normal()) for key in keys)
        data = ReplicateEstimates(values, tuple((ROOT_SEED, key) for key in keys), ("synthetic-mi48",) * REPLICATES)
        interval = replicate_interval(data, estimand)
        assert interval.status is IntervalStatus.COMPUTED
        assert not interval.clipped_lower and not interval.clipped_upper
        covering += interval.ci_lower <= TRUE_MEAN <= interval.ci_upper
    print(f"MI-48: {covering} of {SETS} intervals contain the true value (minimum {MINIMUM_COVERING})")
    assert covering >= MINIMUM_COVERING, f"{covering} of {SETS}"

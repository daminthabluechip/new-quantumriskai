"""E9 boundaries: which budgets and run sets are accepted, and what must never be mixed. SYNTHETIC."""

import pytest

from fixtures.synthetic_exact import bond_pair, money
from fixtures.synthetic_monte_carlo import mixed_sampler, syn_2
from fixtures.synthetic_sobol import sobol_run
from quantumrisk.core import EngineValidationError
from quantumrisk.engines.classical.sobol import combine_scramblings


def test_of_the_budgets_up_to_forty_exactly_the_powers_of_two_are_accepted() -> None:
    sampler, bonds, threshold, _ = syn_2()
    accepted = []
    for samples in range(1, 41):
        try:
            sobol_run(sampler, bonds, threshold, None, samples=samples)
            accepted.append(samples)
        except EngineValidationError:
            pass
    assert accepted == [1, 2, 4, 8, 16, 32]


@pytest.mark.parametrize(("count", "allowed"), [(0, False), (1, False), (2, True), (3, True)])
def test_an_interval_needs_at_least_two_scramblings(count: int, allowed: bool) -> None:
    sampler, bonds, threshold, _ = syn_2()
    runs = [sobol_run(sampler, bonds, threshold, None, 64, 2, i) for i in range(count)]
    if allowed:
        assert combine_scramblings(runs).scramblings == count
    else:
        with pytest.raises(EngineValidationError):
            combine_scramblings(runs)


@pytest.mark.parametrize("other_limits", [(0, 2, 2), (2, 3, 2), (2, 2, 5)])
def test_runs_capped_at_different_limits_are_never_combined(other_limits) -> None:
    # They estimate different capped quantities, so averaging them would be meaningless.
    first = sobol_run(mixed_sampler(), bond_pair(7, 5), money(4), (2, 2, 2), 64, 2, 0)
    second = sobol_run(mixed_sampler(), bond_pair(7, 5), money(4), other_limits, 64, 2, 1)
    with pytest.raises(EngineValidationError, match="different configurations"):
        combine_scramblings([first, second])

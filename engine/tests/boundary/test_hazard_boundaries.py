"""E5 boundaries (test plan §2). SYNTHETIC inputs."""

import math

import pytest

from fixtures.synthetic_hazard import ONE_YEAR, amount, decimal_tail, frequency
from quantumrisk.core import EngineValidationError
from quantumrisk.models.hazard import ExceedanceCurve, compound_poisson_panjer, truncated_poisson
from quantumrisk.models.term_state import capped_convolution


@pytest.mark.parametrize("position", [1, 2])
def test_a_curve_may_stay_level_but_not_rise_by_even_one_step_of_a_float(position: int) -> None:
    level = [0.5, 0.5, 0.5]
    assert ExceedanceCurve((1, 2, 3), level, ONE_YEAR, "synthetic", True).rates.tolist() == level
    rising = list(level)
    rising[position] = math.nextafter(0.5, 1.0)
    with pytest.raises(EngineValidationError, match="must not increase"):
        ExceedanceCurve((1, 2, 3), rising, ONE_YEAR, "synthetic", True)


@pytest.mark.parametrize(("first_limit", "second_limit"), [(0, 0), (1, 4), (3, 2), (8, 8)])
def test_adding_two_truncated_counts_brackets_the_exact_sum(first_limit: int, second_limit: int) -> None:
    # Independent Poisson(2) + Poisson(1) is Poisson(3).
    result = capped_convolution(truncated_poisson(2.0, first_limit), truncated_poisson(1.0, second_limit), 100)
    exact = truncated_poisson(3.0, first_limit + second_limit)
    for count in range(result.support.size):
        shortfall = exact.probability_of(count) - result.probability_of(count)
        assert -1e-14 <= shortfall <= result.omitted_mass + 1e-14, count
    both = (1 - decimal_tail(2.0, first_limit)) * (1 - decimal_tail(1.0, second_limit))
    assert result.omitted_mass == pytest.approx(1 - both, abs=1e-14)


@pytest.mark.parametrize(("mean", "s_max"), [(0.0005, 10), (0.002, 25), (0.5, 60)])
def test_a_recursion_cut_off_at_any_point_always_declares_something_missing(mean: float, s_max: int) -> None:
    result = compound_poisson_panjer(frequency(mean), amount("one"), s_max)
    assert decimal_tail(mean, s_max) < 1e-30  # the true tail is far below rounding
    assert result.distribution.omitted_mass > 0.0

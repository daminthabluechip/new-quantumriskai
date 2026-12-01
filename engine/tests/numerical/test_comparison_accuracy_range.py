"""Error ranges against a bounded reference, checked by brute force over the unknown true value. SYNTHETIC."""

import math
import random

import numpy as np
import pytest

from quantumrisk.core import EngineValidationError
from quantumrisk.harness.accuracy_range import (
    EXACT,
    TOO_WIDE,
    USABLE,
    accuracy_status,
    error_ranges,
    interval_against_reference,
)


@pytest.mark.parametrize("seed", range(12))
def test_ranges_equal_a_brute_force_search_over_the_true_value(seed: int) -> None:
    generator = random.Random(seed)
    estimates = [generator.uniform(-2, 2) for _ in range(generator.randrange(1, 9))]
    low = generator.uniform(-3, 3)
    high = low + generator.choice([0.0, 0.01, 0.5, 5.0])
    thetas = np.linspace(low, high, 20_001)
    rmse = [math.sqrt(np.mean((np.array(estimates) - t) ** 2)) for t in thetas]
    bias = [float(np.mean(estimates)) - t for t in thetas]
    got = error_ranges(estimates, low, high)
    assert got.rmse[0] == pytest.approx(min(rmse), abs=1e-4) and got.rmse[0] <= min(rmse) + 1e-12
    assert got.rmse[1] == pytest.approx(max(rmse), abs=1e-12)
    assert got.bias == pytest.approx((min(bias), max(bias)), abs=1e-12)


def test_hand_cases() -> None:
    inside = error_ranges([1.0, 3.0], 0.0, 10.0)  # the mean 2 is inside: smallest RMSE is the spread
    assert inside.rmse == (1.0, pytest.approx(math.sqrt((81 + 49) / 2)))
    below = error_ranges([1.0, 3.0], 5.0, 6.0)  # the mean is below the whole range
    assert below.rmse == (pytest.approx(math.sqrt((16 + 4) / 2)), pytest.approx(math.sqrt((25 + 9) / 2)))
    assert below.bias == (-4.0, -3.0)


@pytest.mark.parametrize(("lower", "upper", "rmse", "final", "status"), [
    (1.0, 1.0, 0.5, True, EXACT), (1.0, 1.0, 0.0, True, EXACT),
    (1.0, 1.0, 0.5, False, USABLE),  # bounded: equal floating-point bounds do NOT make it exact
    (1.0, 1.0, 0.0, False, TOO_WIDE),  # nothing to compare the width with
    (0.0, 0.25, 25.0, False, USABLE), (0.0, 0.25, 24.999999, False, TOO_WIDE), (0.0, 0.25, 25.000001, False, USABLE),
])
def test_the_width_rule_at_just_below_and_just_above_its_limit(lower, upper, rmse, final, status) -> None:
    assert accuracy_status(lower, upper, rmse, 0.01, final) == status


def test_a_final_reference_with_a_width_is_rejected() -> None:
    with pytest.raises(EngineValidationError):
        accuracy_status(0.0, 1.0, 1.0, 0.01, True)


@pytest.mark.parametrize(("interval", "expected"), [
    ((0.0, 3.0), "contains_all_of_reference_range"), ((1.0, 2.0), "contains_all_of_reference_range"),
    ((1.5, 3.0), "overlaps_part_of_reference_range"), ((0.0, 1.5), "overlaps_part_of_reference_range"),
    ((1.2, 1.8), "overlaps_part_of_reference_range"), ((2.1, 3.0), "outside_reference_range"),
    ((0.0, 0.9), "outside_reference_range"), ((None, None), "no_interval"),
])
def test_an_interval_against_a_reference_range(interval, expected: str) -> None:
    assert interval_against_reference(*interval, 1.0, 2.0) == expected


@pytest.mark.parametrize("arguments", [([], 0, 1), ([float("nan")], 0, 1), ([1.0], 2, 1), ([1.0], float("inf"), 1)])
def test_invalid_inputs(arguments) -> None:
    with pytest.raises(EngineValidationError):
        error_ranges(*arguments)

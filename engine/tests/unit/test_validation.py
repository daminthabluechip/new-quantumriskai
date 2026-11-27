import math

import numpy as np
import pytest

from quantumrisk.core.errors import EngineValidationError
from quantumrisk.core.validation import (
    INT64_MAX,
    require_finite_float,
    require_identifier,
    require_int,
    require_int64_array,
    require_probability,
    require_probability_array,
)


@pytest.mark.parametrize("value", [0, -5, 2**70, np.int64(7), np.uint8(3)])
def test_require_int_accepts_integers(value: object) -> None:
    assert require_int("x", value) == int(value)  # type: ignore[call-overload]


@pytest.mark.parametrize("value", [True, False, np.bool_(True), 1.0, 1.5, "1", None, np.float64(2.0)])
def test_require_int_rejects_non_integers(value: object) -> None:
    with pytest.raises(EngineValidationError, match="x: must be an integer"):
        require_int("x", value)


def test_require_int_bounds() -> None:
    assert require_int("x", 5, minimum=5, maximum=5) == 5
    with pytest.raises(EngineValidationError, match=">= 6"):
        require_int("x", 5, minimum=6)
    with pytest.raises(EngineValidationError, match="<= 4"):
        require_int("x", 5, maximum=4)


@pytest.mark.parametrize("value", [math.nan, math.inf, -math.inf, True, "0.5", None, 10**400])
def test_require_finite_float_rejects(value: object) -> None:
    with pytest.raises(EngineValidationError):
        require_finite_float("x", value)


@pytest.mark.parametrize("value", [0, 1, 0.5, np.float32(0.25)])
def test_require_probability_accepts_unit_interval(value: object) -> None:
    assert 0.0 <= require_probability("p", value) <= 1.0


@pytest.mark.parametrize("value", [-1e-300, 1.0000000001, math.nan])
def test_require_probability_rejects_outside_unit_interval(value: float) -> None:
    with pytest.raises(EngineValidationError):
        require_probability("p", value)


@pytest.mark.parametrize("value", ["", " padded", "padded ", 3, None])
def test_require_identifier_rejects(value: object) -> None:
    with pytest.raises(EngineValidationError):
        require_identifier("name", value)


def test_int64_array_rejects_floats_bools_and_overflowing_unsigned() -> None:
    with pytest.raises(EngineValidationError, match="integers"):
        require_int64_array("a", [1.0, 2.0])
    with pytest.raises(EngineValidationError, match="integers"):
        require_int64_array("a", [True, False])
    with pytest.raises(EngineValidationError, match="int64 range"):
        require_int64_array("a", np.array([INT64_MAX + 1], dtype=np.uint64))


def test_int64_array_accepts_empty_sequence_but_not_empty_float_array() -> None:
    assert require_int64_array("a", []).dtype == np.int64
    with pytest.raises(EngineValidationError, match="integers"):
        require_int64_array("a", np.array([], dtype=np.float64))  # an explicit float array stays rejected


def test_int64_array_is_readonly_copy() -> None:
    source = np.array([1, 2, 3], dtype=np.int32)
    result = require_int64_array("a", source)
    source[0] = 99
    assert result.dtype == np.int64 and result.tolist() == [1, 2, 3]
    with pytest.raises(ValueError):
        result[0] = 5


def test_probability_array_validation() -> None:
    assert require_probability_array("p", [0, 0.5, 1]).dtype == np.float64
    for bad in ([0.5, np.nan], [0.5, 1.5], [-0.1], ["a"], [True]):
        with pytest.raises(EngineValidationError):
            require_probability_array("p", bad)

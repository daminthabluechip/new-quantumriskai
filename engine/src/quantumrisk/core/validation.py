"""Small, strict validation helpers shared by the engine.

Rules applied everywhere:
* ``bool`` is never accepted where a number is expected (``True`` is an int in Python).
* Floats are never accepted where an integer is expected.
* NaN and infinity are always rejected.
"""

import math
from numbers import Integral, Real
from typing import Any

import numpy as np
import numpy.typing as npt

from quantumrisk.core.errors import EngineValidationError

INT64_MIN = -(2**63)
INT64_MAX = 2**63 - 1


def require_int(
    name: str, value: Any, *, minimum: int | None = None, maximum: int | None = None
) -> int:
    """Return ``value`` as a Python int, or raise. Rejects bool and floats."""
    if isinstance(value, (bool, np.bool_)) or not isinstance(value, Integral):
        raise EngineValidationError(name, f"must be an integer, got {type(value).__name__}")
    result = int(value)
    if minimum is not None and result < minimum:
        raise EngineValidationError(name, f"must be >= {minimum}, got {result}")
    if maximum is not None and result > maximum:
        raise EngineValidationError(name, f"must be <= {maximum}, got {result}")
    return result


def require_finite_float(
    name: str, value: Any, *, minimum: float | None = None, maximum: float | None = None
) -> float:
    """Return ``value`` as a finite float, or raise. Accepts real numbers, rejects bool."""
    if isinstance(value, (bool, np.bool_)) or not isinstance(value, Real):
        raise EngineValidationError(name, f"must be a real number, got {type(value).__name__}")
    try:
        result = float(value)
    except OverflowError as exc:
        raise EngineValidationError(name, "is too large to represent as a float") from exc
    if not math.isfinite(result):
        raise EngineValidationError(name, f"must be finite, got {result}")
    if minimum is not None and result < minimum:
        raise EngineValidationError(name, f"must be >= {minimum}, got {result}")
    if maximum is not None and result > maximum:
        raise EngineValidationError(name, f"must be <= {maximum}, got {result}")
    return result


def require_probability(name: str, value: Any) -> float:
    """Return a float in [0, 1], or raise."""
    return require_finite_float(name, value, minimum=0.0, maximum=1.0)


def require_identifier(name: str, value: Any) -> str:
    """Return a non-empty string without surrounding whitespace, or raise."""
    if not isinstance(value, str) or not value or value != value.strip():
        raise EngineValidationError(name, "must be a non-empty string without surrounding whitespace")
    return value


def readonly_copy(array: npt.NDArray[Any]) -> npt.NDArray[Any]:
    """Return a contiguous, read-only copy so validated data cannot be changed later."""
    result = np.array(array, copy=True, order="C")
    result.setflags(write=False)
    return result


def require_int64_array(name: str, values: Any, *, ndim: int | None = None) -> npt.NDArray[np.int64]:
    """Return a read-only int64 copy of an integer array, or raise.

    Rejects floating-point, boolean and object arrays, and unsigned values that
    do not fit in int64.
    """
    array = np.asarray(values)
    if array.size == 0 and array.dtype == np.float64 and not isinstance(values, np.ndarray):
        # np.asarray([]) defaults to float64; an empty Python sequence contains no floats.
        array = array.astype(np.int64)
    if array.dtype == np.bool_ or not np.issubdtype(array.dtype, np.integer):
        raise EngineValidationError(name, f"must contain integers, got dtype {array.dtype}")
    if ndim is not None and array.ndim != ndim:
        raise EngineValidationError(name, f"must have {ndim} dimension(s), got {array.ndim}")
    if np.issubdtype(array.dtype, np.unsignedinteger) and array.size and int(array.max()) > INT64_MAX:
        raise EngineValidationError(name, "contains values above the int64 range")
    return readonly_copy(array.astype(np.int64, copy=False))


def require_probability_array(name: str, values: Any, *, ndim: int | None = None) -> npt.NDArray[np.float64]:
    """Return a read-only float64 copy with every entry finite and in [0, 1], or raise."""
    array = np.asarray(values)
    if array.dtype == np.bool_ or not (
        np.issubdtype(array.dtype, np.floating) or np.issubdtype(array.dtype, np.integer)
    ):
        raise EngineValidationError(name, f"must contain real numbers, got dtype {array.dtype}")
    if ndim is not None and array.ndim != ndim:
        raise EngineValidationError(name, f"must have {ndim} dimension(s), got {array.ndim}")
    result = array.astype(np.float64)
    if not np.all(np.isfinite(result)):
        raise EngineValidationError(name, "contains NaN or infinite values")
    if result.size and (result.min() < 0.0 or result.max() > 1.0):
        raise EngineValidationError(name, "contains values outside [0, 1]")
    return readonly_copy(result)

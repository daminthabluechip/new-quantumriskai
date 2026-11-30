"""Capped convolution and terminal capping (formula reference F-H7, [STD]).

Valid **only** for additive accumulation of non-negative integer amounts with one
cap. Whether ADB accumulates this way is unknown (MI-17, MI-22). These functions
work on plain PMFs and carry no source or synthetic label: the caller keeps them.
"""

import math
from typing import Any

import numpy as np
import numpy.typing as npt

from quantumrisk.core import DiscretePMF, EngineValidationError
from quantumrisk.core.validation import require_int

MAX_SUPPORT_VALUE = 100_000


def require_amounts(name: str, pmf: Any) -> DiscretePMF:
    """A DiscretePMF on non-negative values no larger than the supported size."""
    if not isinstance(pmf, DiscretePMF):
        raise EngineValidationError(name, f"must be a DiscretePMF, got {type(pmf).__name__}")
    if int(pmf.support[0]) < 0:
        raise EngineValidationError(name, "amounts must not be negative")
    if int(pmf.support[-1]) > MAX_SUPPORT_VALUE:
        raise EngineValidationError(name, f"amounts above {MAX_SUPPORT_VALUE} are not supported; use a coarser unit")
    return pmf


def require_cap(cap: Any) -> int:
    return require_int("cap", cap, minimum=0, maximum=MAX_SUPPORT_VALUE)


def dense(pmf: DiscretePMF) -> npt.NDArray[np.float64]:
    """Probabilities on 0 .. largest support value."""
    result = np.zeros(int(pmf.support[-1]) + 1)
    result[pmf.support] = pmf.probabilities
    return result


def cap_array(values: npt.NDArray[np.float64], cap: int) -> npt.NDArray[np.float64]:
    """Move all mass at or above ``cap`` onto ``cap`` (array indexed by amount)."""
    if values.size <= cap + 1:
        return values
    result = values[: cap + 1].copy()
    result[cap] = math.fsum(values[cap:].tolist())
    return result


def from_dense(values: npt.NDArray[np.float64], omitted: float) -> DiscretePMF:
    # A single probability may exceed 1 by rounding only; DiscretePMF still checks the total.
    clipped = np.where((values > 1.0) & (values <= 1.0 + 1e-12), 1.0, values)
    return DiscretePMF(np.arange(values.size), clipped, omitted)


def cap_distribution(pmf: DiscretePMF, cap: int) -> DiscretePMF:
    """Distribution of ``min(amount, cap)``. Omitted mass is carried over unchanged."""
    require_amounts("pmf", pmf)
    return from_dense(cap_array(dense(pmf), require_cap(cap)), pmf.omitted_mass)


def capped_convolution(first: DiscretePMF, second: DiscretePMF, cap: int) -> DiscretePMF:
    """F-H7: distribution of ``min(A + B, cap)`` for independent amounts A and B.

    The represented mass of the result is the product of the two represented
    masses, so the omitted mass is ``a + b - a*b``.
    """
    require_amounts("first", first)
    require_amounts("second", second)
    limit = require_cap(cap)
    left, right = cap_array(dense(first), limit), cap_array(dense(second), limit)
    a, b = first.omitted_mass, second.omitted_mass
    return from_dense(cap_array(np.convolve(left, right), limit), min(a + b * (1.0 - a), 1.0))

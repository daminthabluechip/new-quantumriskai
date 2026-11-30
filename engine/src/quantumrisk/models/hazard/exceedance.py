"""Severity bins from an exceedance-**rate** curve (formula reference F-H5; [STD]).

``rates[k]`` is the rate of events with severity at or above ``thresholds[k]``.
Exceedance *probabilities* are not accepted: converting them to rates would
assume a process that is not confirmed (MI-03, MI-04).

The bin probabilities are **conditional on severity >= thresholds[0]**, and they
belong with the event rate ``total_rate`` and no other. Events below the first
threshold are not represented.
"""

from dataclasses import dataclass
from typing import Any

import numpy as np
import numpy.typing as npt

from quantumrisk.core import Duration, EngineValidationError, Rate
from quantumrisk.core.validation import readonly_copy, require_identifier


def _real_vector(name: str, values: Any) -> npt.NDArray[np.float64]:
    array = np.asarray(values)
    if array.ndim != 1 or array.size == 0 or array.dtype == np.bool_ or not (
        np.issubdtype(array.dtype, np.integer) or np.issubdtype(array.dtype, np.floating)
    ):
        raise EngineValidationError(name, "must be a non-empty one-dimensional array of real numbers")
    result = array.astype(np.float64)
    if not np.all(np.isfinite(result)):
        raise EngineValidationError(name, "contains NaN or infinite values")
    return readonly_copy(result)


@dataclass(frozen=True, eq=False)
class ExceedanceCurve:
    thresholds: npt.NDArray[np.float64]  # strictly increasing severity values
    rates: npt.NDArray[np.float64]  # events per period at or above each threshold
    period: Duration
    source: str
    synthetic: bool

    def __post_init__(self) -> None:
        thresholds = _real_vector("thresholds", self.thresholds)
        rates = _real_vector("rates", self.rates)
        if rates.shape != thresholds.shape:
            raise EngineValidationError("rates", f"has {rates.size} entries for {thresholds.size} thresholds")
        if np.any(np.diff(thresholds) <= 0):
            raise EngineValidationError("thresholds", "must be strictly increasing")
        if rates.min() < 0:
            raise EngineValidationError("rates", "must not be negative")
        rising = np.flatnonzero(np.diff(rates) > 0)
        if rising.size:
            where = ", ".join(
                f"bin {k} [{thresholds[k]:g}, {thresholds[k + 1]:g}): {rates[k]:g} rises to {rates[k + 1]:g}"
                for k in rising.tolist()
            )
            raise EngineValidationError("rates", f"the exceedance curve must not increase ({where})")
        if not isinstance(self.period, Duration):
            raise EngineValidationError("period", "must be a Duration")
        require_identifier("source", self.source)
        if not isinstance(self.synthetic, bool):
            raise EngineValidationError("synthetic", "must be True or False")
        object.__setattr__(self, "thresholds", thresholds)
        object.__setattr__(self, "rates", rates)


@dataclass(frozen=True, eq=False)
class SeverityBins:
    """Bin k is [lower_edges[k], lower_edges[k+1]); the last bin has no upper edge."""

    lower_edges: npt.NDArray[np.float64]
    bin_rates: npt.NDArray[np.float64]
    probabilities: npt.NDArray[np.float64]  # conditional on severity >= lower_edges[0]
    total_rate: Rate  # the rate of the events these probabilities describe
    source: str
    synthetic: bool


def severity_bins(curve: ExceedanceCurve) -> SeverityBins:
    if not isinstance(curve, ExceedanceCurve):
        raise EngineValidationError("curve", f"must be an ExceedanceCurve, got {type(curve).__name__}")
    total = float(curve.rates[0])
    if total <= 0.0:
        raise EngineValidationError("rates", "the rate at the first threshold is 0, so no probabilities exist")
    # The last bin holds every event at or above the last threshold: exactly rates[-1].
    rates = curve.rates - np.append(curve.rates[1:], 0.0)
    return SeverityBins(
        curve.thresholds, readonly_copy(rates), readonly_copy(rates / total), Rate(total, curve.period),
        curve.source, curve.synthetic,
    )

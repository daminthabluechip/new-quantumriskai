"""Probabilities, durations and rates as distinct validated types.

A ``Rate`` is never converted to a ``Probability`` here. Any such conversion
depends on the occurrence process (for example a Poisson assumption), which
belongs to the hazard component and must be confirmed by official material
(MI-04). No conversion functions exist in the core on purpose.
"""

from dataclasses import dataclass
from typing import Any

from quantumrisk.core.errors import EngineValidationError
from quantumrisk.core.validation import require_finite_float, require_probability


class Probability(float):
    """A float guaranteed to be finite and within [0, 1]."""

    def __new__(cls, value: Any) -> "Probability":
        return super().__new__(cls, require_probability("probability", value))


@dataclass(frozen=True, slots=True)
class Duration:
    """A positive, finite length of time in years."""

    years: float

    def __post_init__(self) -> None:
        years = require_finite_float("duration years", self.years)
        if years <= 0:
            raise EngineValidationError("duration years", "must be positive")
        object.__setattr__(self, "years", years)

    def __str__(self) -> str:
        return f"{self.years:g} year(s)"


@dataclass(frozen=True, slots=True)
class Rate:
    """A non-negative, finite number of events per ``period``.

    The period is mandatory so that a rate always carries its time basis
    (specification §7: units and temporal consistency).
    """

    value: float
    period: Duration

    def __post_init__(self) -> None:
        object.__setattr__(self, "value", require_finite_float("rate", self.value, minimum=0.0))
        if not isinstance(self.period, Duration):
            raise EngineValidationError("rate period", "must be a Duration")

    def __str__(self) -> str:
        return f"{self.value:g} per {self.period}"

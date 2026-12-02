"""Result types for the risk targets.

``lower`` and ``upper`` are **truncation bounds** arising from omitted
probability mass. They are not statistical confidence intervals; sampling
uncertainty is a separate, later concern.
"""

import math
from dataclasses import dataclass
from enum import Enum

from quantumrisk.analytics.targets import QuantityKind, TargetId, definition_of
from quantumrisk.core import Duration, EngineValidationError, Money, MoneyUnit, config_hash


class ResultStatus(str, Enum):
    EVALUATED = "evaluated"  # determined by the supplied distribution (up to floating-point rounding)
    BOUNDED = "bounded"  # omitted probability could change the answer: only bounds are known
    NOT_COMPUTED = "not_computed"  # a required input is missing


@dataclass(frozen=True, slots=True)
class MetricResult:
    target: TargetId
    status: ResultStatus
    quantity: QuantityKind
    lower: float | None
    upper: float | None
    unit: MoneyUnit | None  # set for expected amounts (counts of this unit)
    threshold: Money | None  # the T used (R3 and R4 only)
    omitted_mass_used: float | None
    reason: str | None = None  # set for NOT_COMPUTED
    notes: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if self.quantity is not definition_of(self.target).quantity:
            raise EngineValidationError("quantity", f"does not match target {self.target.value}")
        if self.status is ResultStatus.NOT_COMPUTED:
            if self.lower is not None or self.upper is not None or not self.reason:
                raise EngineValidationError("result", "NOT_COMPUTED needs a reason and no bounds")
            return
        if self.lower is None or self.upper is None:
            raise EngineValidationError("result", "computed results need both bounds")
        if not (math.isfinite(self.lower) and math.isfinite(self.upper)):
            raise EngineValidationError("result", "bounds must be finite")
        if not 0.0 <= self.lower <= self.upper:
            raise EngineValidationError("result", f"invalid bounds [{self.lower}, {self.upper}]")
        if self.quantity is QuantityKind.PROBABILITY and self.upper > 1.0:
            raise EngineValidationError("result", f"probability bound {self.upper} exceeds 1")
        if self.status is ResultStatus.EVALUATED and self.lower != self.upper:
            raise EngineValidationError("result", "EVALUATED requires equal bounds")
        # R1: a bounded result cannot be relabelled as final, nor the reverse.
        mass = self.omitted_mass_used
        if mass is None or isinstance(mass, bool) or not math.isfinite(mass) or not 0.0 <= mass <= 1.0:
            raise EngineValidationError("result", "a computed result needs omitted_mass_used between 0 and 1")
        if self.status is ResultStatus.BOUNDED and mass == 0.0:
            raise EngineValidationError("result", "BOUNDED needs omitted probability above 0")
        if self.status is ResultStatus.EVALUATED and mass > 0.0 and self.lower != 0.0:
            raise EngineValidationError(
                "result", "EVALUATED with omitted probability is allowed only when the value is exactly 0"
            )

    @property
    def value(self) -> float:
        """The single value. Only available when EVALUATED; a bounded result has no single value."""
        if self.status is not ResultStatus.EVALUATED or self.lower is None:
            detail = f": {self.reason}" if self.reason else "; use lower and upper"
            raise EngineValidationError("value", f"not available, status is {self.status.value}{detail}")
        return self.lower


@dataclass(frozen=True, slots=True)
class MetricsReport:
    """All five targets for one distribution, with the labels needed to trace them."""

    results: tuple[MetricResult, ...]  # always R1..R5 in order
    source: str
    synthetic: bool
    term: Duration
    engine_version: str
    input_hash: str
    seal: str  # a hash of everything above; see ``report_seal``

    def __post_init__(self) -> None:
        if tuple(r.target for r in self.results) != tuple(TargetId):
            raise EngineValidationError("results", "must contain all five targets in order R1..R5")
        self.verify_seal()

    def verify_seal(self) -> None:
        """Raise if the report no longer matches its seal (it was altered after it was sealed).

        The seal is **not security**: anyone can build a matching seal with ``seal_report``.
        It catches careless changes. The authority is ``check_report``, which recomputes
        the report from its inputs.
        """
        expected = report_seal(
            self.results, self.source, self.synthetic, self.term, self.engine_version, self.input_hash
        )
        if self.seal != expected:
            raise EngineValidationError("seal", "the report does not match its seal: it has been altered")

    def result(self, target: TargetId) -> MetricResult:
        return self.results[list(TargetId).index(target)]


def report_seal(
    results: tuple[MetricResult, ...], source: str, synthetic: bool, term: Duration, engine_version: str,
    input_hash: str,
) -> str:
    return config_hash({
        "kind": "metrics_report", "results": results, "source": source, "synthetic": synthetic, "term": term,
        "engine_version": engine_version, "input_hash": input_hash,
    })


def seal_report(
    results: tuple[MetricResult, ...], source: str, synthetic: bool, term: Duration, engine_version: str,
    input_hash: str,
) -> MetricsReport:
    """The only intended way to build a report: it computes the seal."""
    return MetricsReport(
        results, source, synthetic, term, engine_version, input_hash,
        report_seal(results, source, synthetic, term, engine_version, input_hash),
    )

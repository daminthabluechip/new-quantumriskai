"""Risk analytics.

Importing this package gives E2: the five risk targets of the specification
(section 4), evaluated on a finite joint loss distribution (with bounds for
incomplete distributions) and per outcome. E2 does not average samples.

E3 is imported explicitly and needs SciPy:
``quantumrisk.analytics.intervals`` (confidence intervals; may average values the
caller declares independent) and ``quantumrisk.analytics.accuracy`` (error and
coverage against an exact reference). It is deliberately not imported here.

No ADB benchmark value is contained anywhere in this package.
"""

from quantumrisk.analytics.expectation import (
    both_exhausted,
    check_report,
    evaluate_distribution,
    exceedance,
    expected_loss,
    joint_attachment,
    largest_feasible_value,
    stop_loss,
)
from quantumrisk.analytics.inputs import Bond, BondPair, LossDistribution, LossOutcomes
from quantumrisk.analytics.results import MetricResult, MetricsReport, ResultStatus
from quantumrisk.analytics.targets import (
    MISSING_THRESHOLD_REASON,
    TARGET_DEFINITIONS,
    PointwiseValues,
    QuantityKind,
    TargetDefinition,
    TargetId,
    evaluate_pointwise,
)

__all__ = [
    "MISSING_THRESHOLD_REASON",
    "TARGET_DEFINITIONS",
    "Bond",
    "BondPair",
    "LossDistribution",
    "LossOutcomes",
    "MetricResult",
    "MetricsReport",
    "PointwiseValues",
    "QuantityKind",
    "ResultStatus",
    "TargetDefinition",
    "TargetId",
    "both_exhausted",
    "check_report",
    "evaluate_distribution",
    "evaluate_pointwise",
    "exceedance",
    "expected_loss",
    "joint_attachment",
    "largest_feasible_value",
    "stop_loss",
]

"""E2 risk analytics: the five risk targets of the specification (section 4).

Provides evaluation on a finite joint loss distribution (with bounds for
incomplete distributions) and per-outcome target values. It does not average
samples, compute confidence intervals, or contain any ADB benchmark value.
"""

from quantumrisk.analytics.expectation import (
    both_exhausted,
    evaluate_distribution,
    exceedance,
    expected_loss,
    joint_attachment,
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
    "evaluate_distribution",
    "evaluate_pointwise",
    "exceedance",
    "expected_loss",
    "joint_attachment",
    "stop_loss",
]

"""E6: **candidate** common-shock tools for event counts (formula reference F-D1 to F-D4).

Standard textbook mathematics. **Not confirmed as the ADB model.** Joint totals of
amounts and severity within a shared event belong to a later step (E7).
"""

from quantumrisk.models.dependence.common_shock import (
    CommonShockModel,
    DependenceChange,
    marginals_match,
    with_shared_keeping_marginals,
    without_shared_events,
)
from quantumrisk.models.dependence.joint import MAX_COUNT_LIMIT, JointCountResult, independent_joint, joint_counts
from quantumrisk.models.dependence.thinning import split_rate, superpose

__all__ = [
    "MAX_COUNT_LIMIT",
    "CommonShockModel",
    "DependenceChange",
    "JointCountResult",
    "independent_joint",
    "joint_counts",
    "marginals_match",
    "split_rate",
    "superpose",
    "with_shared_keeping_marginals",
    "without_shared_events",
]

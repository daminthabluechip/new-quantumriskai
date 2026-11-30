"""Classical engines. E7 provides the exact path only; samplers are not built.

**Candidate, synthetic models only. Not an ADB reproduction.**
"""

from quantumrisk.engines.classical.event_payouts import cover_event_amount
from quantumrisk.engines.classical.exact import ExactResult, exact_evaluate

__all__ = ["ExactResult", "cover_event_amount", "exact_evaluate"]

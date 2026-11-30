"""QuantumRisk AI mathematical engine.

Standalone package. It must never import web, database or backend code.

Implemented so far: E1, the shared engine core (``quantumrisk.core``), and E2,
the five risk targets (``quantumrisk.analytics``).
Not implemented: hazard, dependence, payout, portfolio, estimators,
uncertainty. No ADB benchmark parameters are contained here.
"""

__version__ = "0.1.0"

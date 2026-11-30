"""QuantumRisk AI mathematical engine.

Standalone package. It must never import web, database or backend code.

Implemented so far: E1, the shared engine core (``quantumrisk.core``); E2,
the five risk targets (``quantumrisk.analytics``); E3, confidence intervals
and accuracy measures (``quantumrisk.analytics.intervals`` and ``.accuracy``);
E4, generic payout rules and portfolio aggregation (``quantumrisk.payout``);
and E5, **candidate** standard hazard tools (``quantumrisk.models``), which are
not confirmed as the ADB model.
Not implemented: dependence, joint term states, exact engine and sampling.
No ADB benchmark parameters are contained here.
"""

__version__ = "0.1.0"

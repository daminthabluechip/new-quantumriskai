"""QuantumRisk AI mathematical engine.

Standalone package. It must never import web, database or backend code.

Implemented so far: E1, the shared engine core (``quantumrisk.core``); E2,
the five risk targets (``quantumrisk.analytics``); E3, confidence intervals
and accuracy measures (``quantumrisk.analytics.intervals`` and ``.accuracy``);
E4, generic payout rules and portfolio aggregation (``quantumrisk.payout``);
E5, **candidate** standard hazard tools; and E6, **candidate** common-shock tools
for event counts (both in ``quantumrisk.models``), neither confirmed as the ADB
model; and E7, an additive joint term state and exact evaluation of **candidate,
synthetic** models (``quantumrisk.engines.classical``); and E8, plain Monte Carlo
(``quantumrisk.engines.classical.monte_carlo``); and E9, scrambled Sobol
(``quantumrisk.engines.classical.sobol``); and E10, stratified and importance
sampling (``.stratified`` and ``.importance`` in the same package); and run
records (``quantumrisk.tracking``); and a comparison harness
(``quantumrisk.harness``) whose rules come from a protocol file. No comparison
rule is approved.
Not implemented: the quantum-inspired engine. Nothing reproduces the ADB
benchmark.
No ADB benchmark parameters are contained here.
"""

__version__ = "0.1.0"

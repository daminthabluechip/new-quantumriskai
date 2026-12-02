"""Domain reference data taken verbatim from the product specification.

This module holds *descriptions only*: names, stated definitions and status.
It performs no risk calculation. Scenario definitions, model parameters,
the threshold T, reference values and tolerances are NOT in the specification
and are deliberately absent (see docs/research/adb-benchmark-gaps.md).
"""

from dataclasses import dataclass
from typing import Literal

SPEC_SOURCE = "QuantumRisk AI Product Specification, concept v1.0, 9 November 2026"

Status = Literal["not_started", "in_progress", "implemented"]


@dataclass(frozen=True)
class ProductModule:
    id: str
    name: str
    priority: str  # as stated in spec §3
    implementation_status: Status = "not_started"


@dataclass(frozen=True)
class Scenario:
    key: str
    name: str
    definition_status: Literal["pending_official_material", "defined"] = "pending_official_material"
    note: str = "Named in the specification (§3); definition not provided (gap G07)."


@dataclass(frozen=True)
class RiskTarget:
    key: str
    code: str
    name: str
    definition: str  # verbatim from spec §4
    interpretation: str  # verbatim from spec §4
    # In progress: the engine evaluates the target on a supplied synthetic distribution; the ADB model is missing.
    implementation_status: Status = "in_progress"


PRODUCT_MODULES: tuple[ProductModule, ...] = (
    ProductModule("M1", "Data ingestion", "MVP"),
    ProductModule("M2", "Dependence modelling", "MVP"),
    ProductModule("M3", "Loss and payout engine", "MVP"),
    ProductModule("M4", "Classical benchmark engine", "MVP"),
    ProductModule("M5", "Quantum-inspired engine", "MVP research"),
    ProductModule("M6", "Scenario manager", "MVP"),
    ProductModule("M7", "Risk analytics", "MVP", "in_progress"),
    ProductModule("M8", "Experiment tracking", "MVP"),
    ProductModule("M9", "Web dashboard", "Phase 2", "in_progress"),
    ProductModule("M10", "Enterprise integration", "Commercial"),
)

SCENARIOS: tuple[Scenario, ...] = (
    Scenario("base", "Base"),
    Scenario("independent", "Independent"),
    Scenario("common_shock", "Common-shock"),
    Scenario("rain_stress", "Rain-stress"),
    Scenario("rain_cover", "Rain-cover"),
)

RISK_TARGETS: tuple[RiskTarget, ...] = (
    RiskTarget(
        "expected_loss", "R1", "Expected principal loss", "E[L]",
        "Expected contract loss over a specified term",
    ),
    RiskTarget(
        "joint_attachment", "R2", "Joint attachment probability", "P(L1 > 0 and L2 > 0)",
        "Likelihood both countries have payouts",
    ),
    RiskTarget(
        "exceedance", "R3", "Portfolio exceedance probability", "P(L > T)",
        "Likelihood total loss exceeds a chosen threshold",
    ),
    RiskTarget(
        "stop_loss", "R4", "Expected stop-loss", "E[max(L − T, 0)]",
        "Expected amount above the threshold",
    ),
    RiskTarget(
        "both_exhausted", "R5", "Both bonds exhausted", "P(L1 = P1 and L2 = P2)",
        "Very rare maximum-loss joint event",
    ),
)

# ADB benchmark configuration as stated in spec §4. Values are test fixtures,
# not product forecasts.
BENCHMARK_COUNTRIES = ("Kyrgyz Republic", "Tajikistan")
BENCHMARK_PRINCIPAL_USD = 80_000_000
BENCHMARK_EARTHQUAKE_USD = 70_000_000
BENCHMARK_PRECIPITATION_USD = 10_000_000
BENCHMARK_TERM_YEARS = 3
BENCHMARK_NOTES = (
    "Stepwise earthquake payouts.",
    "One precipitation payout per term.",
    "Values are test fixtures, not product forecasts.",
)
BENCHMARK_MISSING = (
    "Event rates and severity bins (G01, G04)",
    "Earthquake payout step table and accumulation rule (G02, G03)",
    "Shared-shock structure (G05)",
    "Precipitation trigger definition (G06)",
    "Scenario definitions (G07)",
    "Threshold T (G08)",
    "Exact reference values (G09)",
    "Capped term-state convolution definition (G10)",
    "Numerical tolerances (G11)",
)

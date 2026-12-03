"""Shapes for the demonstration: recorded runs on a made-up model. No calculation is done here."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, StrictInt

MethodKey = Literal["monte_carlo", "scrambled_sobol", "stratified", "importance", "tensor_train"]


class RunRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    method: MethodKey
    samples: StrictInt = Field(description="Simulations per repeat. One of the budgets the demo offers.")
    replicates: StrictInt = Field(ge=2, le=20, description="How many times the whole run is repeated.")
    seed: StrictInt = Field(ge=0, le=2**32)


class MethodOut(BaseModel):
    key: str
    label: str
    plain: str
    kind: Literal["classical", "quantum_inspired"]


class RegimeOut(BaseModel):
    name: str
    weight: float
    plain: str


class DemoModelOut(BaseModel):
    title: str
    description: str
    synthetic: bool
    unit: str
    bonds: list[dict]
    threshold: int
    term_years: float
    exposures: int
    exposure_levels: list[int]
    loss_caps: list[int]
    regimes: list[RegimeOut]
    methods: list[MethodOut]
    budgets: list[int]
    replicates_min: int
    replicates_max: int
    replicates_default: int
    default_seed: int
    not_included: list[str]


class ReferenceTargetOut(BaseModel):
    key: str
    code: str
    name: str
    definition: str
    quantity: Literal["probability", "money_counts"]
    status: str
    lower: float | None
    upper: float | None


class ReferenceOut(BaseModel):
    run_id: str
    manifest_sha256: str
    targets: list[ReferenceTargetOut]
    truncation_bound: float
    synthetic: bool
    use: str


class IntervalOut(BaseModel):
    lower: float
    upper: float
    confidence_level: float
    method: str


class TargetSummaryOut(BaseModel):
    key: str
    code: str
    name: str
    definition: str
    quantity: Literal["probability", "money_counts"]
    estimate: float | None
    interval: IntervalOut | None
    replicate_estimates: list[float | None]
    reference_status: str
    reference_lower: float | None
    reference_upper: float | None
    bias: float | None
    rmse: float | None
    interval_vs_reference: str | None


class CostOut(BaseModel):
    wall_seconds: float
    peak_memory_bytes: int
    simulations_drawn: int
    probability_queries: int
    training_queries: int


class RunSummaryOut(BaseModel):
    run_id: str
    reference_run_id: str
    created_utc: str
    title: str
    method_key: str
    method_label: str
    samples_per_replicate: int
    replicates: int
    seed: int
    threshold: int
    unit: str
    targets: list[TargetSummaryOut]
    cost: CostOut
    verified: bool
    manifest_sha256: str
    reference_manifest_sha256: str
    commit: str | None
    uncommitted_changes: bool
    synthetic: bool
    model_status: str
    assumptions: list[str]
    data_sources: list[str]
    engine_version: str
    use: str


class RunRowOut(BaseModel):
    run_id: str
    verified: bool
    created_utc: str | None = None
    method_key: str | None = None
    method_label: str | None = None
    samples_per_replicate: int | None = None
    replicates: int | None = None
    seed: int | None = None
    wall_seconds: float | None = None
    synthetic: bool | None = None
    manifest_sha256: str | None = None

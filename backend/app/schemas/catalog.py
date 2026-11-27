from typing import Literal

from pydantic import BaseModel, Field

ImplementationStatus = Literal["not_started", "in_progress", "implemented"]


class ModuleOut(BaseModel):
    id: str
    name: str
    priority: str = Field(description="Priority as stated in the specification (§3).")
    implementation_status: ImplementationStatus


class ScenarioOut(BaseModel):
    key: str
    name: str
    definition_status: Literal["pending_official_material", "defined"]
    note: str


class RiskTargetOut(BaseModel):
    key: str
    code: str
    name: str
    definition: str = Field(description="Definition text exactly as in the specification (§4).")
    interpretation: str
    implementation_status: ImplementationStatus


class BenchmarkConfigOut(BaseModel):
    countries: list[str]
    principal_per_country_usd: int
    earthquake_component_usd: int
    precipitation_component_usd: int
    term_years: int
    notes: list[str]
    missing: list[str]


class CatalogResponse(BaseModel):
    source: str
    modules: list[ModuleOut]
    scenarios: list[ScenarioOut]
    risk_targets: list[RiskTargetOut]
    benchmark: BenchmarkConfigOut

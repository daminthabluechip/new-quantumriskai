"""Exposes specification reference data. Contains no risk calculations."""

from app.models import catalog
from app.schemas.catalog import (
    BenchmarkConfigOut,
    CatalogResponse,
    ModuleOut,
    RiskTargetOut,
    ScenarioOut,
)


def get_catalog() -> CatalogResponse:
    return CatalogResponse(
        source=catalog.SPEC_SOURCE,
        modules=[
            ModuleOut(
                id=m.id, name=m.name, priority=m.priority, implementation_status=m.implementation_status
            )
            for m in catalog.PRODUCT_MODULES
        ],
        scenarios=[
            ScenarioOut(key=s.key, name=s.name, definition_status=s.definition_status, note=s.note)
            for s in catalog.SCENARIOS
        ],
        risk_targets=[
            RiskTargetOut(
                key=t.key,
                code=t.code,
                name=t.name,
                definition=t.definition,
                interpretation=t.interpretation,
                implementation_status=t.implementation_status,
            )
            for t in catalog.RISK_TARGETS
        ],
        benchmark=BenchmarkConfigOut(
            countries=list(catalog.BENCHMARK_COUNTRIES),
            principal_per_country_usd=catalog.BENCHMARK_PRINCIPAL_USD,
            earthquake_component_usd=catalog.BENCHMARK_EARTHQUAKE_USD,
            precipitation_component_usd=catalog.BENCHMARK_PRECIPITATION_USD,
            term_years=catalog.BENCHMARK_TERM_YEARS,
            notes=list(catalog.BENCHMARK_NOTES),
            missing=list(catalog.BENCHMARK_MISSING),
        ),
    )

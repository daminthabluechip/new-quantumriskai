"""Health and version information. Contains no risk calculations."""

import importlib
import platform
import time
from datetime import UTC, datetime
from importlib.metadata import PackageNotFoundError, version

from app.core.config import Settings
from app.schemas.system import ComponentStatus, HealthResponse, VersionResponse
from app.services import engine_service

_STARTED_AT = time.monotonic()

SCIENTIFIC_PACKAGES = ("numpy", "scipy", "pandas")
REPORTED_PACKAGES = ("fastapi", "pydantic", "uvicorn", *SCIENTIFIC_PACKAGES)


def _installed_version(package: str) -> str | None:
    try:
        return version(package)
    except PackageNotFoundError:
        return None


def _scientific_stack_status() -> ComponentStatus:
    missing: list[str] = []
    for name in SCIENTIFIC_PACKAGES:
        try:
            importlib.import_module(name)
        except ImportError:
            missing.append(name)
    if missing:
        return ComponentStatus(
            name="scientific_stack", status="unavailable", detail=f"Cannot import: {', '.join(missing)}"
        )
    return ComponentStatus(name="scientific_stack", status="ok", detail="numpy, scipy, pandas importable")


def _risk_engine_status() -> ComponentStatus:
    if not engine_service.engine_available():
        return ComponentStatus(name="risk_engine", status="unavailable", detail="The calculation engine cannot be loaded.")
    return ComponentStatus(
        name="risk_engine",
        status="ok",
        detail=(
            f"Engine {engine_service.ENGINE_VERSION}: the five risk targets can be evaluated on synthetic "
            "distributions supplied by the caller. ADB benchmark reproduction is blocked pending official "
            "materials; estimators and experiments are not exposed."
        ),
    )


def get_health(settings: Settings) -> HealthResponse:
    components = [
        ComponentStatus(name="api", status="ok"),
        _scientific_stack_status(),
        _risk_engine_status(),
        ComponentStatus(name="database", status="not_configured", detail="PostgreSQL not configured."),
    ]
    required_ok = all(c.status == "ok" for c in components if c.name in {"api", "scientific_stack"})
    return HealthResponse(
        status="ok" if required_ok else "degraded",
        service=settings.app_name,
        environment=settings.environment,
        version=settings.app_version,
        timestamp=datetime.now(UTC),
        uptime_seconds=round(time.monotonic() - _STARTED_AT, 3),
        components=components,
    )


def get_version(settings: Settings) -> VersionResponse:
    return VersionResponse(
        name=settings.app_name,
        app_version=settings.app_version,
        api_version=settings.api_version,
        python_version=platform.python_version(),
        dependencies={pkg: _installed_version(pkg) for pkg in REPORTED_PACKAGES},
    )

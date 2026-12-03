"""Dependency rules between the backend and the engine (project structure section 3)."""

import ast
from pathlib import Path

APP = Path(__file__).resolve().parents[1] / "app"
ENGINE_SRC = Path(__file__).resolve().parents[2] / "engine" / "src" / "quantumrisk"
ALLOWED_ENGINE_MODULES = {"quantumrisk", "quantumrisk.core", "quantumrisk.analytics"}
DEMO_ENGINE_MODULES = {"quantumrisk.core", "quantumrisk.demo"}


def modules(path: Path) -> list[str]:
    found: list[str] = []
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            found += [a.name for a in node.names]
        elif isinstance(node, ast.ImportFrom) and node.module:
            found.append(node.module)
    return found


def test_only_the_engine_service_imports_the_engine() -> None:
    importers = {p.relative_to(APP).as_posix() for p in APP.rglob("*.py")
                 if any(m.split(".")[0] == "quantumrisk" for m in modules(p))}
    assert importers == {"services/engine_service.py", "services/demo_service.py"}


def test_the_backend_uses_only_the_engines_public_packages() -> None:
    used = {m for m in modules(APP / "services" / "engine_service.py") if m.split(".")[0] == "quantumrisk"}
    assert used <= ALLOWED_ENGINE_MODULES, used - ALLOWED_ENGINE_MODULES


def test_the_demo_service_uses_only_the_demo_layer_and_the_error_types() -> None:
    used = {m for m in modules(APP / "services" / "demo_service.py") if m.split(".")[0] == "quantumrisk"}
    assert used <= DEMO_ENGINE_MODULES, used - DEMO_ENGINE_MODULES


def test_the_engine_never_imports_the_backend_or_web_code() -> None:
    for path in ENGINE_SRC.rglob("*.py"):
        for module in modules(path):
            assert module.split(".")[0] not in {"app", "fastapi", "starlette", "pydantic", "sqlalchemy", "uvicorn"}, (
                path.name, module)


def test_no_endpoint_or_schema_calculates_risk() -> None:
    # The calculation stays in the engine: no NumPy or SciPy outside the one service module.
    for path in (APP / "api").rglob("*.py"):
        assert not {m.split(".")[0] for m in modules(path)} & {"numpy", "scipy"}, path.name
    assert not {m.split(".")[0] for m in modules(APP / "schemas" / "engine.py")} & {"numpy", "scipy", "quantumrisk"}

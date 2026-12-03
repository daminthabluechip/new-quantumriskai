"""The demo layer sits on top: nothing imports it, and it has no web code, randomness or ADB values."""

import ast
import json
import subprocess
import sys

from conftest import SRC_ROOT

PACKAGE = SRC_ROOT / "quantumrisk"
DEMO = PACKAGE / "demo.py"


def imports(path) -> set[str]:
    names: set[str] = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            names.update(a.name for a in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            names.add(node.module)
            names.update(f"{node.module}.{a.name}" for a in node.names)
    return names


def test_nothing_in_the_engine_imports_the_demo_layer() -> None:
    for path in PACKAGE.rglob("*.py"):
        if path != DEMO:
            assert not any(n == "quantumrisk.demo" or n.startswith("quantumrisk.demo.") for n in imports(path)), path


def test_the_demo_layer_uses_only_run_records_and_the_error_ranges() -> None:
    allowed = ("quantumrisk.core", "quantumrisk.tracking", "quantumrisk.harness.accuracy_range")
    for name in imports(DEMO):
        if name.split(".")[0] == "quantumrisk":
            assert name.startswith(allowed), name
        else:
            assert name.split(".")[0] in set(sys.stdlib_module_names), name


def test_the_demo_layer_has_no_web_code_randomness_or_secret_paths() -> None:
    text = DEMO.read_text(encoding="utf-8")
    assert not {n.split(".")[0] for n in imports(DEMO)} & {"fastapi", "starlette", "pydantic", "numpy", "scipy"}
    assert "random" not in text.lower() and "SeedManager" not in text and "benchmarks" not in text


def test_importing_the_demo_layer_loads_no_estimator_or_reference_code_in_this_process() -> None:
    code = (
        "import sys, json; sys.path.insert(0, sys.argv[1]); import quantumrisk.demo;"
        "print(json.dumps(sorted(m for m in sys.modules if m.startswith(("
        "'quantumrisk.analytics.accuracy', 'quantumrisk.engines.quantum_inspired')))))"
    )
    out = subprocess.run(
        [sys.executable, "-I", "-c", code, str(SRC_ROOT)], capture_output=True, text=True, check=True, timeout=120
    ).stdout
    assert json.loads(out.strip().splitlines()[-1]) == []

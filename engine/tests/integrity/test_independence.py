"""Integrity: the engine is standalone, uses no global randomness and holds no ADB values."""

import ast
import json
import subprocess
import sys
from pathlib import Path

from conftest import SRC_ROOT

PACKAGE_ROOT = SRC_ROOT / "quantumrisk"
SOURCE_FILES = sorted(PACKAGE_ROOT.rglob("*.py"))

FORBIDDEN_IMPORT_ROOTS = {"fastapi", "starlette", "pydantic", "pydantic_settings", "sqlalchemy", "uvicorn", "app", "backend"}
ALLOWED_NUMPY_RANDOM = {"Generator", "PCG64", "SeedSequence"}


def _imports(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    roots: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            roots.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            roots.add(node.module.split(".")[0])
    return roots


def test_source_files_found() -> None:
    assert len(SOURCE_FILES) >= 10


def test_engine_never_imports_web_database_or_backend_code() -> None:
    for path in SOURCE_FILES:
        bad = _imports(path) & FORBIDDEN_IMPORT_ROOTS
        assert not bad, f"{path.name} imports {bad}"


def test_engine_core_uses_only_stdlib_and_numpy() -> None:
    allowed = set(sys.stdlib_module_names) | {"numpy", "quantumrisk"}
    # One named exception (E3-9, E3-10): this single file may also import SciPy.
    # E9 adds a second named file: the Sobol estimator (scipy.stats.qmc).
    exceptions = {
        PACKAGE_ROOT / "analytics" / "intervals.py": {"scipy"},
        PACKAGE_ROOT / "engines" / "classical" / "sobol.py": {"scipy"},
    }
    for path in SOURCE_FILES:
        extra = _imports(path) - allowed - exceptions.get(path, set())
        assert not extra, f"{path.name} imports non-stdlib modules {extra}"


def test_engine_imports_in_a_clean_interpreter_without_fastapi() -> None:
    code = (
        "import sys, json; sys.path.insert(0, sys.argv[1]);"
        "import quantumrisk, quantumrisk.core;"
        "roots = sorted({m.split('.')[0] for m in sys.modules} - set(sys.stdlib_module_names));"
        "print(json.dumps(roots))"
    )
    result = subprocess.run(
        [sys.executable, "-I", "-c", code, str(SRC_ROOT)], capture_output=True, text=True, check=True, timeout=120
    )
    loaded = set(json.loads(result.stdout.strip().splitlines()[-1]))
    # Ignore the interpreter's __main__ and Cython runtime modules that NumPy's
    # compiled extensions register (e.g. "cython_runtime", "_cython_3_3_1"); they are not packages.
    loaded = {m for m in loaded if m != "__main__" and not m.startswith("_cython") and m != "cython_runtime"}
    assert loaded <= {"numpy", "quantumrisk"}, loaded
    assert "fastapi" not in loaded and "pydantic" not in loaded


def test_no_global_or_legacy_random_number_generation() -> None:
    for path in SOURCE_FILES:
        tree = ast.parse(path.read_text(encoding="utf-8"))
        assert "random" not in _imports(path), f"{path.name} imports the stdlib random module"
        for node in ast.walk(tree):
            if (
                isinstance(node, ast.Attribute)
                and isinstance(node.value, ast.Attribute)
                and node.value.attr == "random"
                and isinstance(node.value.value, ast.Name)
                and node.value.value.id in {"np", "numpy"}
            ):
                assert node.attr in ALLOWED_NUMPY_RANDOM, f"{path.name} uses np.random.{node.attr}"


def test_no_benchmark_amounts_hard_coded() -> None:
    # The ADB fixture amounts from the specification (USD 80M, 70M, 10M) must never be engine constants.
    benchmark_amounts = {80_000_000, 70_000_000, 10_000_000}
    for path in SOURCE_FILES:
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)) and not isinstance(node.value, bool):
                assert node.value not in benchmark_amounts, f"{path.name} contains {node.value}"

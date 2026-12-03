"""Tracking integrity: no engine module depends on it; no reference access, SciPy or own randomness."""

import ast

from conftest import SRC_ROOT

PACKAGE = SRC_ROOT / "quantumrisk"
TRACKING = sorted((PACKAGE / "tracking").glob("*.py"))


def imports(path) -> set[str]:
    names: set[str] = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            names.update(a.name for a in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            names.add(node.module)
            names.update(f"{node.module}.{a.name}" for a in node.names)
    return names


def test_only_the_planned_modules_exist() -> None:
    assert [p.name for p in TRACKING] == [
        "__init__.py", "__main__.py", "environment.py", "execute.py", "manifest.py", "memory.py", "spec.py",
        "worker.py",
    ]


def test_no_engine_module_imports_tracking() -> None:
    # The comparison harness is the one layer above tracking (project structure §3: it may
    # import everything). No other package may import tracking.
    for path in PACKAGE.rglob("*.py"):
        # Planned edit (demo): demo.py is the application layer above tracking and the harness.
        if path.parent.name not in {"tracking", "harness"} and path.name != "demo.py":
            assert not any(n.startswith("quantumrisk.tracking") for n in imports(path)), path.name


def test_tracking_never_imports_accuracy_scipy_or_psutil() -> None:
    for path in TRACKING:
        for name in imports(path):
            assert not name.startswith("quantumrisk.analytics.accuracy"), path.name
            assert name.split(".")[0] not in {"scipy", "psutil", "fastapi", "sqlalchemy"}, (path.name, name)


def test_tracking_draws_no_random_numbers_of_its_own() -> None:
    for path in TRACKING:
        names = imports(path)
        assert "random" not in names and "secrets" not in names, path.name
        assert "SeedManager" not in path.read_text(encoding="utf-8"), path.name
        assert "np.random" not in path.read_text(encoding="utf-8"), path.name

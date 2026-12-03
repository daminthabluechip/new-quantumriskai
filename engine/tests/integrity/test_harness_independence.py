"""Harness integrity: nothing below it depends on it; it does not touch E3's accuracy rules or randomness."""

import ast

from conftest import SRC_ROOT

PACKAGE = SRC_ROOT / "quantumrisk"
HARNESS = sorted((PACKAGE / "harness").glob("*.py"))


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
    assert [p.name for p in HARNESS] == [
        "__init__.py", "__main__.py", "accuracy_range.py", "compare.py", "criterion.py", "protocol.py",
    ]


def test_no_engine_or_tracking_module_imports_the_harness() -> None:
    for path in PACKAGE.rglob("*.py"):
        # Planned edit (demo): demo.py is the application layer above the harness.
        if path.parent.name != "harness" and path.name != "demo.py":
            assert not any(n.startswith("quantumrisk.harness") for n in imports(path)), path.name


def test_the_harness_runs_methods_only_through_run_records() -> None:
    for path in HARNESS:
        for name in imports(path):
            assert not name.startswith("quantumrisk.engines"), (path.name, name)
            assert name.split(".")[0] not in {"scipy", "numpy", "fastapi"}, (path.name, name)


def test_e3_is_not_used_to_score_against_bounded_references() -> None:
    for path in HARNESS:
        assert not any(n.startswith("quantumrisk.analytics.accuracy") for n in imports(path)), path.name

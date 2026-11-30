"""E4 integrity (test plan §5): dependency rule, no randomness, no averaging, no probabilities."""

import ast
import json
import subprocess
import sys

from conftest import SRC_ROOT

PAYOUT_FILES = sorted((SRC_ROOT / "quantumrisk" / "payout").glob("*.py"))


def trees():
    return [(p.name, ast.parse(p.read_text(encoding="utf-8"))) for p in PAYOUT_FILES]


def test_only_the_planned_modules_exist() -> None:
    assert [p.name for p in PAYOUT_FILES] == [
        "__init__.py", "accumulation.py", "contracts.py", "events.py", "portfolio.py", "steps.py",
    ]


def test_payout_imports_only_stdlib_numpy_core_and_itself() -> None:
    # Approved dependency rule (project structure §3): payout may import core only.
    for name, tree in trees():
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                modules = [a.name for a in node.names]
            elif isinstance(node, ast.ImportFrom):
                if node.module == "quantumrisk":
                    assert [a.name for a in node.names] == ["__version__"], name
                    continue
                modules = [node.module or ""]
            else:
                continue
            for module in modules:
                if module.split(".")[0] == "quantumrisk":
                    assert module.startswith(("quantumrisk.core", "quantumrisk.payout")), (name, module)
                else:
                    assert module.split(".")[0] in set(sys.stdlib_module_names) | {"numpy"}, (name, module)


def test_importing_payout_loads_no_analytics_or_third_party_packages() -> None:
    code = (
        "import sys, json; sys.path.insert(0, sys.argv[1]); import quantumrisk.payout;"
        "print(json.dumps([sorted({m.split('.')[0] for m in sys.modules} - set(sys.stdlib_module_names)),"
        " [m for m in sys.modules if m.startswith('quantumrisk.analytics')]]))"
    )
    out = subprocess.run(
        [sys.executable, "-I", "-c", code, str(SRC_ROOT)], capture_output=True, text=True, check=True, timeout=120
    ).stdout
    roots, analytics = json.loads(out.strip().splitlines()[-1])
    loaded = {m for m in roots if m != "__main__" and not m.startswith("_cython") and m != "cython_runtime"}
    assert loaded <= {"numpy", "quantumrisk"} and analytics == []


def test_no_randomness_averaging_or_probability_types() -> None:
    forbidden_calls = {"mean", "average", "fmean", "median", "std", "var", "default_rng", "choice", "shuffle"}
    forbidden_names = {"Probability", "DiscretePMF", "JointPMF", "SeedManager", "random"}
    for name, tree in trees():
        for node in ast.walk(tree):
            if isinstance(node, ast.Call):
                called = getattr(node.func, "attr", getattr(node.func, "id", ""))
                assert called not in forbidden_calls, (name, called)
            if isinstance(node, (ast.Name, ast.Attribute)):
                used = node.id if isinstance(node, ast.Name) else node.attr
                assert used not in forbidden_names, (name, used)
            if isinstance(node, ast.alias):
                assert node.name.split(".")[-1] not in forbidden_names, (name, node.name)


def test_no_float_constants_in_payout_source() -> None:
    # Every threshold and rate must come from the caller: the source holds no non-integer numbers.
    for name, tree in trees():
        for node in ast.walk(tree):
            if isinstance(node, ast.Constant):
                assert not isinstance(node.value, float), (name, node.value)

"""E8 integrity: no reference access, no global randomness, only SeedManager streams."""

import ast
import json
import subprocess
import sys

from conftest import SRC_ROOT

ROOT = SRC_ROOT / "quantumrisk" / "engines" / "classical"


def modules_of(path) -> set[str]:
    names: set[str] = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            names.update(a.name for a in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            names.add(node.module)
            names.update(f"{node.module}.{a.name}" for a in node.names)
    return names


def test_estimator_and_samplers_never_import_references_accuracy_or_the_exact_engine() -> None:
    for filename in ("monte_carlo.py", "samplers.py"):
        for module in modules_of(ROOT / filename):
            assert not module.startswith(
                ("quantumrisk.analytics.accuracy", "quantumrisk.engines.classical.exact",
                 "quantumrisk.analytics.expectation.evaluate", "fixtures")
            ), (filename, module)


def test_running_the_estimator_loads_neither_accuracy_nor_the_exact_engine_directly() -> None:
    code = (
        "import sys, json; sys.path.insert(0, sys.argv[1]); import quantumrisk.engines.classical.monte_carlo;"
        "print(json.dumps('quantumrisk.analytics.accuracy' in sys.modules))"
    )
    out = subprocess.run(
        [sys.executable, "-I", "-c", code, str(SRC_ROOT)], capture_output=True, text=True, check=True, timeout=120
    ).stdout
    assert json.loads(out.strip().splitlines()[-1]) is False


def test_no_generator_is_created_outside_the_seed_manager() -> None:
    forbidden = {"default_rng", "PCG64", "SeedSequence", "RandomState", "seed"}
    for filename in ("monte_carlo.py", "samplers.py"):
        for node in ast.walk(ast.parse((ROOT / filename).read_text(encoding="utf-8"))):
            if isinstance(node, ast.Call):
                called = getattr(node.func, "attr", getattr(node.func, "id", ""))
                assert called not in forbidden, (filename, called)


def test_monte_carlo_is_not_exported_by_the_package() -> None:
    import quantumrisk.engines.classical as classical

    assert not any("monte" in name.lower() or "sampler" in name.lower() for name in classical.__all__)

"""E10 integrity: no reference access, randomness only through SeedManager, no automatic proposals."""

import ast
import json
import subprocess
import sys

import pytest

from conftest import SRC_ROOT

ROOT = SRC_ROOT / "quantumrisk" / "engines" / "classical"
FILES = ("stratified.py", "importance.py", "replicates.py")


@pytest.mark.parametrize("filename", FILES)
def test_no_reference_accuracy_or_exact_engine_imports_and_no_own_generators(filename: str) -> None:
    tree = ast.parse((ROOT / filename).read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module:
            for name in [node.module, *(f"{node.module}.{a.name}" for a in node.names)]:
                assert not name.startswith(("quantumrisk.analytics.accuracy", "quantumrisk.engines.classical.exact",
                                            "quantumrisk.analytics.expectation.evaluate", "fixtures")), name
        if isinstance(node, ast.Call):
            called = getattr(node.func, "attr", getattr(node.func, "id", ""))
            assert called not in {"default_rng", "PCG64", "SeedSequence", "RandomState", "seed"}, called


def test_importing_the_exact_engine_still_loads_none_of_e10_and_no_scipy() -> None:
    code = (
        "import sys, json; sys.path.insert(0, sys.argv[1]); import quantumrisk.engines.classical;"
        "print(json.dumps(sorted(m for m in sys.modules if m.split('.')[0] == 'scipy'"
        " or m.rsplit('.', 1)[-1] in ('stratified', 'importance', 'replicates'))))"
    )
    out = subprocess.run(
        [sys.executable, "-I", "-c", code, str(SRC_ROOT)], capture_output=True, text=True, check=True, timeout=120
    ).stdout
    assert json.loads(out.strip().splitlines()[-1]) == []

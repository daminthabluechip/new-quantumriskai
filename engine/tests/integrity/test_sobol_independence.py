"""E9 integrity: no reference access, randomness only through SeedManager, SciPy contained."""

import ast
import json
import subprocess
import sys

from conftest import SRC_ROOT

PATH = SRC_ROOT / "quantumrisk" / "engines" / "classical" / "sobol.py"


def test_the_estimator_never_imports_references_accuracy_or_the_exact_engine() -> None:
    names: set[str] = set()
    for node in ast.walk(ast.parse(PATH.read_text(encoding="utf-8"))):
        if isinstance(node, ast.ImportFrom) and node.module:
            names.add(node.module)
            names.update(f"{node.module}.{a.name}" for a in node.names)
    for name in names:
        assert not name.startswith(("quantumrisk.analytics.accuracy", "quantumrisk.engines.classical.exact",
                                    "quantumrisk.analytics.expectation.evaluate", "fixtures")), name


def test_randomness_comes_only_from_the_seed_manager() -> None:
    for node in ast.walk(ast.parse(PATH.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Call):
            called = getattr(node.func, "attr", getattr(node.func, "id", ""))
            assert called not in {"default_rng", "PCG64", "SeedSequence", "RandomState", "seed"}, called
            if called == "Sobol":
                keywords = {k.arg for k in node.keywords}
                assert "rng" in keywords and "seed" not in keywords


def test_importing_the_exact_engine_still_loads_no_sobol_and_no_scipy() -> None:
    code = (
        "import sys, json; sys.path.insert(0, sys.argv[1]); import quantumrisk.engines.classical;"
        "print(json.dumps(sorted(m for m in sys.modules if m.split('.')[0] == 'scipy' or m.endswith('.sobol'))))"
    )
    out = subprocess.run(
        [sys.executable, "-I", "-c", code, str(SRC_ROOT)], capture_output=True, text=True, check=True, timeout=120
    ).stdout
    assert json.loads(out.strip().splitlines()[-1]) == []

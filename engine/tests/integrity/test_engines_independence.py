"""E7 integrity: dependency rules, no reference access, no randomness."""

import ast
import json
import subprocess
import sys

from conftest import SRC_ROOT

ENGINES_ROOT = SRC_ROOT / "quantumrisk" / "engines"
FILES = sorted(ENGINES_ROOT.rglob("*.py"))
ALLOWED = ("quantumrisk.core", "quantumrisk.models", "quantumrisk.payout", "quantumrisk.engines",
           "quantumrisk.analytics.targets", "quantumrisk.analytics.inputs", "quantumrisk.analytics.results",
           "quantumrisk.analytics.expectation")


def modules_of(path) -> list[str]:
    modules = []
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            modules += [a.name for a in node.names]
        elif isinstance(node, ast.ImportFrom) and node.module != "quantumrisk":
            modules.append(node.module or "")
    return modules


def test_only_the_planned_modules_exist() -> None:
    assert [p.relative_to(ENGINES_ROOT).as_posix() for p in FILES] == [
        "__init__.py", "classical/__init__.py", "classical/event_payouts.py", "classical/exact.py",
        "classical/importance.py", "classical/monte_carlo.py", "classical/replicates.py", "classical/samplers.py",
        "classical/sobol.py", "classical/stratified.py",
        # Tensor train (planned edit)
        "quantum_inspired/__init__.py", "quantum_inspired/born_mps.py", "quantum_inspired/construction.py",
        "quantum_inspired/contraction.py", "quantum_inspired/diagnostics.py", "quantum_inspired/estimator.py",
        "quantum_inspired/pipeline.py", "quantum_inspired/problem.py",
    ]


# E8 (planned edit): the Monte Carlo estimator alone also imports the E3 intervals.
EXTRA_ALLOWED = {
    "monte_carlo.py": ("quantumrisk.analytics.intervals",),
    "sobol.py": ("quantumrisk.analytics.intervals",),  # E9 (planned edit)
    # E10 (planned edit)
    "importance.py": ("quantumrisk.analytics.intervals",),
    "replicates.py": ("quantumrisk.analytics.intervals",),
    "stratified.py": ("quantumrisk.analytics.intervals",),
    "estimator.py": ("quantumrisk.analytics.intervals",),  # tensor train (planned edit)
    "pipeline.py": ("quantumrisk.analytics.intervals",),  # tensor-train comparison
}


def test_engines_import_only_what_the_plan_allows() -> None:
    for path in FILES:
        for module in modules_of(path):
            if module.split(".")[0] == "quantumrisk":
                assert module.startswith(ALLOWED + EXTRA_ALLOWED.get(path.name, ())), (path.name, module)
            else:
                extra = {"scipy"} if path.name == "sobol.py" else set()  # E9: SciPy in this one file only
                assert module.split(".")[0] in set(sys.stdlib_module_names) | {"numpy"} | extra, (path.name, module)


def test_importing_the_engine_loads_no_reference_or_accuracy_code_and_no_scipy() -> None:
    code = (
        "import sys, json; sys.path.insert(0, sys.argv[1]); import quantumrisk.engines.classical;"
        "print(json.dumps(sorted(m for m in sys.modules if m.split('.')[0] == 'scipy' or m in"
        " ('quantumrisk.analytics.accuracy', 'quantumrisk.analytics.intervals'))))"
    )
    out = subprocess.run(
        [sys.executable, "-I", "-c", code, str(SRC_ROOT)], capture_output=True, text=True, check=True, timeout=120
    ).stdout
    assert json.loads(out.strip().splitlines()[-1]) == []


def test_lower_layers_never_import_engines() -> None:
    for package in ("core", "models", "payout", "analytics"):
        for path in (SRC_ROOT / "quantumrisk" / package).rglob("*.py"):
            assert not any(m.startswith("quantumrisk.engines") for m in modules_of(path)), path.name


def test_the_exact_engine_uses_no_randomness() -> None:
    # E8 edit: the Monte Carlo files are excluded here; their randomness rules are in
    # test_monte_carlo_independence.py.
    # Tensor train (planned edit): born_mps samples, construction picks starting rows, estimator draws.
    sampling = {"monte_carlo.py", "samplers.py", "sobol.py", "importance.py", "stratified.py",
                "born_mps.py", "construction.py", "estimator.py",
                "pipeline.py"}  # tensor-train comparison: derives each replicate's construction seed
    exact_files = [p for p in FILES if p.name not in sampling]
    for path in [*exact_files, SRC_ROOT / "quantumrisk" / "models" / "term_state" / "joint_losses.py"]:
        text = path.read_text(encoding="utf-8")
        assert "np.random" not in text and "SeedManager" not in text and "default_rng" not in text, path.name

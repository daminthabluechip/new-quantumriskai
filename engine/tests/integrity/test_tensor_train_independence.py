"""Tensor-train integrity: no reference, accuracy or exact-result access; one route to p."""

import ast
import json
import subprocess
import sys

from conftest import SRC_ROOT

PACKAGE = SRC_ROOT / "quantumrisk" / "engines" / "quantum_inspired"
METHOD_FILES = ["problem.py", "born_mps.py", "construction.py", "contraction.py", "estimator.py", "pipeline.py"]
FORBIDDEN = (
    "quantumrisk.engines.classical.exact", "quantumrisk.engines.classical.event_payouts",
    "quantumrisk.analytics.accuracy", "quantumrisk.harness", "quantumrisk.tracking",
    "quantumrisk.models.term_state", "quantumrisk.engines.quantum_inspired.diagnostics",
)


def imports_of(path) -> list[str]:
    found = []
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            found += [a.name for a in node.names]
        elif isinstance(node, ast.ImportFrom):
            found += [f"{node.module}.{a.name}" for a in node.names]
    return found


def test_method_files_never_import_references_exact_results_or_the_diagnostic() -> None:
    for name in METHOD_FILES:
        for module in imports_of(PACKAGE / name):
            assert not module.startswith(FORBIDDEN), (name, module)


def test_no_other_part_of_the_engine_imports_the_diagnostic() -> None:
    for path in (SRC_ROOT / "quantumrisk").rglob("*.py"):
        if path.name != "diagnostics.py":
            assert not any("quantum_inspired.diagnostics" in m for m in imports_of(path)), path


def test_importing_the_method_loads_no_accuracy_harness_or_diagnostic_code() -> None:
    # The exact engine IS loaded here, as a side effect: engines/classical/__init__.py (E7) imports it,
    # and the method reuses the run types in that package, as the classical samplers do. That no method
    # file imports or uses it is checked from the source above, not at run time.
    code = (
        "import sys, json; sys.path.insert(0, sys.argv[1]);"
        "import quantumrisk.engines.quantum_inspired.estimator;"
        "print(json.dumps(sorted(m for m in sys.modules if m.startswith(("
        "'quantumrisk.analytics.accuracy', 'quantumrisk.harness', 'quantumrisk.tracking',"
        "'quantumrisk.engines.quantum_inspired.diagnostics')))))"
    )
    out = subprocess.run(
        [sys.executable, "-I", "-c", code, str(SRC_ROOT)], capture_output=True, text=True, check=True, timeout=120
    ).stdout
    assert json.loads(out.strip().splitlines()[-1]) == []


def test_probabilities_under_p_are_asked_only_through_the_counter() -> None:
    # Source check: the only ".probability(" calls in the method are on the counter or on the tensor train q.
    for name in METHOD_FILES:
        for node in ast.walk(ast.parse((PACKAGE / name).read_text(encoding="utf-8"))):
            if isinstance(node, ast.Call) and getattr(node.func, "attr", None) == "probability":
                receiver = ast.unparse(node.func.value)
                assert receiver in ("counter", "self.counter", "mps"), (name, receiver)


def test_no_global_random_state_and_no_extra_libraries() -> None:
    for path in sorted(PACKAGE.glob("*.py")):
        text = path.read_text(encoding="utf-8")
        assert "np.random.seed" not in text and "default_rng" not in text, path.name
        roots = {m.split(".")[0] for m in imports_of(path)}
        assert roots <= set(sys.stdlib_module_names) | {"numpy", "quantumrisk"}, (path.name, roots)


def test_quantum_hardware_is_not_involved() -> None:
    for path in PACKAGE.glob("*.py"):
        roots = {m.split(".")[0] for m in imports_of(path)}
        assert not roots & {"qiskit", "cirq", "pennylane", "braket", "quimb", "tensornetwork"}

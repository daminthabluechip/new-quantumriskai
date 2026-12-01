"""E5 integrity: the approved dependency rule (models imports core only), and no randomness."""

import ast
import json
import subprocess
import sys

from conftest import SRC_ROOT

MODELS_ROOT = SRC_ROOT / "quantumrisk" / "models"
FILES = sorted(MODELS_ROOT.rglob("*.py"))


def test_only_the_planned_modules_exist() -> None:
    assert [p.relative_to(MODELS_ROOT).as_posix() for p in FILES] == [
        "__init__.py",
        "dependence/__init__.py", "dependence/common_shock.py", "dependence/joint.py", "dependence/thinning.py",
        "hazard/__init__.py", "hazard/compound.py", "hazard/exceedance.py", "hazard/poisson.py",
        "state_models.py",  # tensor train (planned edit)
        "term_state/__init__.py", "term_state/convolution.py", "term_state/joint_losses.py",
        "term_state/unit_losses.py",  # tensor-train comparison
    ]


def test_models_import_only_stdlib_numpy_core_and_themselves() -> None:
    # Project structure §3: models may import core; never payout, engines or reference values.
    for path in FILES:
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Import):
                modules = [a.name for a in node.names]
            elif isinstance(node, ast.ImportFrom):
                if node.module == "quantumrisk":
                    assert [a.name for a in node.names] == ["__version__"], path.name
                    continue
                modules = [node.module or ""]
            else:
                continue
            for module in modules:
                if module.split(".")[0] == "quantumrisk":
                    assert module.startswith(("quantumrisk.core", "quantumrisk.models")), (path.name, module)
                else:
                    assert module.split(".")[0] in set(sys.stdlib_module_names) | {"numpy"}, (path.name, module)


def test_importing_models_loads_no_payout_analytics_or_scipy() -> None:
    code = (
        "import sys, json; sys.path.insert(0, sys.argv[1]);"
        "import quantumrisk.models.hazard, quantumrisk.models.term_state;"
        "print(json.dumps(sorted(m for m in sys.modules if m.split('.')[0] == 'scipy'"
        " or m.startswith(('quantumrisk.payout', 'quantumrisk.analytics')))))"
    )
    out = subprocess.run(
        [sys.executable, "-I", "-c", code, str(SRC_ROOT)], capture_output=True, text=True, check=True, timeout=120
    ).stdout
    assert json.loads(out.strip().splitlines()[-1]) == []


def test_payout_never_imports_models() -> None:
    for path in (SRC_ROOT / "quantumrisk" / "payout").glob("*.py"):
        assert "quantumrisk.models" not in path.read_text(encoding="utf-8"), path.name


def test_no_random_numbers() -> None:
    # Tensor train (planned edit): state_models.py can draw states; it is checked separately below.
    for path in [p for p in FILES if p.name != "state_models.py"]:
        text = path.read_text(encoding="utf-8")
        assert "random" not in text.lower() and "SeedManager" not in text, path.name


def test_state_models_draw_only_from_a_generator_the_caller_supplies() -> None:
    text = (MODELS_ROOT / "state_models.py").read_text(encoding="utf-8")
    assert "SeedManager" not in text and "default_rng" not in text and "np.random.seed" not in text
    assert text.count("np.random.") == text.count("np.random.Generator")

"""E3 integrity (test plan §14): imports, no sampling, estimator isolation, and where averaging is allowed."""

import ast
import inspect
import json
import subprocess
import sys

import numpy as np

from conftest import SRC_ROOT
from fixtures.synthetic_distributions import SYN_A_BONDS, XTS
from quantumrisk import analytics
from quantumrisk.analytics import LossOutcomes, TargetId, accuracy, evaluate_pointwise, intervals

PACKAGE_ROOT = SRC_ROOT / "quantumrisk"
ANALYTICS_ROOT = PACKAGE_ROOT / "analytics"
E2_MODULES = ("inputs.py", "targets.py", "results.py", "expectation.py", "__init__.py")
E3_MODULES = ("intervals.py", "accuracy.py")


def imported_modules(path) -> set[str]:
    names: set[str] = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            names.update(a.name for a in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            names.add(node.module)
            names.update(f"{node.module}.{a.name}" for a in node.names)
    return names


def test_scipy_is_imported_only_by_intervals_and_only_scipy_special() -> None:
    for path in PACKAGE_ROOT.rglob("*.py"):
        scipy_names = {n for n in imported_modules(path) if n.split(".")[0] == "scipy"}
        if path == ANALYTICS_ROOT / "intervals.py":
            assert scipy_names == {"scipy", "scipy.special"}  # "from scipy import special"
        elif path == PACKAGE_ROOT / "engines" / "classical" / "sobol.py":  # E9: one more named file
            assert scipy_names == {"scipy", "scipy.stats", "scipy.stats.qmc"}
        else:
            assert not scipy_names, f"{path.name} imports {scipy_names}"


def test_e3_modules_load_only_numpy_and_scipy_in_a_clean_interpreter() -> None:
    code = (
        "import sys, json; sys.path.insert(0, sys.argv[1]);"
        "import quantumrisk.analytics.intervals, quantumrisk.analytics.accuracy;"
        "roots = sorted({m.split('.')[0] for m in sys.modules} - set(sys.stdlib_module_names));"
        "print(json.dumps(roots))"
    )
    out = subprocess.run(
        [sys.executable, "-I", "-c", code, str(SRC_ROOT)], capture_output=True, text=True, check=True, timeout=120
    ).stdout
    loaded = {
        m for m in json.loads(out.strip().splitlines()[-1])
        if m != "__main__" and not m.startswith("_cython") and m not in {"cython_runtime", "_cyutility"}
    }
    assert loaded <= {"numpy", "scipy", "quantumrisk"}, loaded


def test_importing_analytics_does_not_expose_e3() -> None:
    assert not any(name in analytics.__all__ for name in ("intervals", "accuracy"))


def test_e3_contains_no_sampling_or_weighting() -> None:
    forbidden = ("draw", "sampler", "sobol", "stratif", "importance", "weighting", "rng", "generator")
    for module in (intervals, accuracy):
        for name, obj in inspect.getmembers(module):
            if inspect.isfunction(obj) or inspect.isclass(obj):
                if obj.__module__ != module.__name__:
                    continue
                assert not any(word in name.lower() for word in forbidden), name
            if inspect.isfunction(obj) and obj.__module__ == module.__name__:
                for parameter in inspect.signature(obj).parameters:
                    assert parameter not in {"rng", "generator", "seed", "weights", "weight"}, (name, parameter)
    for filename in E3_MODULES:
        assert "numpy.random" not in imported_modules(ANALYTICS_ROOT / filename)
        assert "np.random" not in (ANALYTICS_ROOT / filename).read_text(encoding="utf-8")


def test_estimators_and_e2_never_import_accuracy() -> None:
    estimator_files = list((PACKAGE_ROOT / "engines").rglob("*.py"))  # none exist yet
    e2_and_core = [ANALYTICS_ROOT / n for n in E2_MODULES] + list((PACKAGE_ROOT / "core").glob("*.py"))
    for path in estimator_files + e2_and_core + [ANALYTICS_ROOT / "intervals.py"]:
        assert not any(n.startswith("quantumrisk.analytics.accuracy") for n in imported_modules(path)), path.name


# ---------- E3-8: where averaging is allowed ----------

AVERAGING_CALLS = {"mean", "average", "nanmean", "fmean", "var", "nanvar", "std", "nanstd", "stdev", "variance",
                   "median", "nanmedian", "_mean_and_sd"}


def averaging_sites(source: str) -> list[str]:
    """Calls to averaging or spread functions, and divisions by a number of values."""
    sites = []
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Call):
            func = node.func
            name = func.attr if isinstance(func, ast.Attribute) else getattr(func, "id", "")
            if name in AVERAGING_CALLS:
                sites.append(f"line {node.lineno}: {name}()")
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Div):
            divisor = node.right
            if isinstance(divisor, ast.BinOp) and isinstance(divisor.op, ast.Sub):
                divisor = divisor.left
            by_count = (
                (isinstance(divisor, ast.Call) and getattr(divisor.func, "id", "") == "len")
                or (isinstance(divisor, ast.Attribute) and divisor.attr in {"size", "count", "trials"})
                or (isinstance(divisor, ast.Name) and divisor.id in {"count", "runs", "trials"})
            )
            if by_count:
                sites.append(f"line {node.lineno}: division by a number of values")
    return sites


def test_the_averaging_detector_recognises_averaging() -> None:
    for snippet in ("np.mean(x)", "statistics.fmean(x)", "x.std()", "sum(x) / len(x)", "s / (count - 1)",
                    "total / values.size"):
        assert averaging_sites(snippet), snippet
    for snippet in ("math.fsum(p[mask])", "probabilities * values", "a / b"):
        assert not averaging_sites(snippet), snippet


def test_e2_contains_no_averaging() -> None:
    for filename in E2_MODULES:
        sites = averaging_sites((ANALYTICS_ROOT / filename).read_text(encoding="utf-8"))
        assert not sites, f"{filename}: {sites}"
    for filename in E2_MODULES:
        imports = imported_modules(ANALYTICS_ROOT / filename)
        assert not any(n.startswith(("quantumrisk.analytics.intervals", "quantumrisk.analytics.accuracy"))
                       for n in imports), filename


def test_averaging_appears_only_in_the_e3_modules() -> None:
    found = {path.name for path in ANALYTICS_ROOT.glob("*.py") if averaging_sites(path.read_text(encoding="utf-8"))}
    assert found == set(E3_MODULES)


def test_e2_per_outcome_values_keep_one_entry_per_outcome() -> None:
    first = np.array([100, 100, 100, 0, 40, 40])
    second = np.array([60, 60, 60, 0, 25, 25])
    values = evaluate_pointwise(LossOutcomes(("A", "B"), first, second, XTS), SYN_A_BONDS)
    for target in (TargetId.EXPECTED_LOSS, TargetId.JOINT_ATTACHMENT, TargetId.BOTH_EXHAUSTED):
        assert values.get(target).shape == first.shape
    assert values.loss.tolist() == [160, 160, 160, 0, 65, 65]

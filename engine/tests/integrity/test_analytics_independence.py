"""E2 independence and integrity (test plan §10). Existing E1 integrity tests also scan these files."""

import ast
import inspect
import json
import subprocess
import sys

from conftest import SRC_ROOT
from quantumrisk import analytics
from quantumrisk.analytics import (
    MetricResult,
    MetricsReport,
    evaluate_distribution,
    evaluate_pointwise,
    exceedance,
    stop_loss,
)

ANALYTICS_ROOT = SRC_ROOT / "quantumrisk" / "analytics"
ANALYTICS_FILES = sorted(ANALYTICS_ROOT.glob("*.py"))


def test_only_the_approved_analytics_modules_exist() -> None:
    # E2 modules plus E3's intervals.py and accuracy.py. Anything else (curves, samplers) is not approved.
    assert [p.name for p in ANALYTICS_FILES] == [
        "__init__.py", "accuracy.py", "expectation.py", "inputs.py", "intervals.py", "results.py", "targets.py",
    ]


# The only third-party imports allowed beyond NumPy, per file.
EXTRA_IMPORTS_ALLOWED = {"intervals.py": {"scipy.special"}}


def test_analytics_imports_only_core_itself_and_the_package_version() -> None:
    allowed_prefixes = ("quantumrisk.core", "quantumrisk.analytics")
    for path in ANALYTICS_FILES:
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Import):
                names = [a.name for a in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module == "scipy":
                names = [f"scipy.{a.name}" for a in node.names]  # "from scipy import special"
            elif isinstance(node, ast.ImportFrom):
                names = [node.module or ""]
                if node.module == "quantumrisk":
                    assert [a.name for a in node.names] == ["__version__"], path.name
                    continue
            else:
                continue
            for name in names:
                root = name.split(".")[0]
                if root == "quantumrisk":
                    assert name.startswith(allowed_prefixes), f"{path.name} imports {name}"
                elif name not in EXTRA_IMPORTS_ALLOWED.get(path.name, set()):
                    assert root in set(sys.stdlib_module_names) | {"numpy"}, f"{path.name} imports {name}"


def test_analytics_imports_in_a_clean_interpreter_without_fastapi() -> None:
    code = (
        "import sys, json; sys.path.insert(0, sys.argv[1]);"
        "import quantumrisk.analytics;"
        "roots = sorted({m.split('.')[0] for m in sys.modules} - set(sys.stdlib_module_names));"
        "print(json.dumps(roots))"
    )
    result = subprocess.run(
        [sys.executable, "-I", "-c", code, str(SRC_ROOT)], capture_output=True, text=True, check=True, timeout=120
    )
    loaded = {
        m for m in json.loads(result.stdout.strip().splitlines()[-1])
        if m != "__main__" and not m.startswith("_cython") and m != "cython_runtime"
    }
    assert loaded <= {"numpy", "quantumrisk"}, loaded


def test_threshold_defaults_are_only_none_and_there_is_only_one_threshold_parameter() -> None:
    for function in (evaluate_distribution, evaluate_pointwise, exceedance, stop_loss):
        parameters = inspect.signature(function).parameters
        threshold_like = [name for name in parameters if "threshold" in name.lower() or name.lower() in {"t", "t3", "t4"}]
        assert threshold_like == ["threshold"], function.__name__
        assert parameters["threshold"].default is None, function.__name__


def test_targets_without_thresholds_take_no_threshold_parameter() -> None:
    for function in (analytics.expected_loss, analytics.joint_attachment, analytics.both_exhausted):
        assert "threshold" not in inspect.signature(function).parameters


def test_no_numeric_threshold_constant_in_source() -> None:
    for path in ANALYTICS_FILES:
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, (ast.Assign, ast.AnnAssign)):
                targets = node.targets if isinstance(node, ast.Assign) else [node.target]
                for target in targets:
                    name = getattr(target, "id", "")
                    if "threshold" in name.lower() and node.value is not None:
                        assert not (isinstance(node.value, ast.Constant) and isinstance(node.value.value, (int, float))), (
                            path.name, name,
                        )


def test_labels_present_and_no_confidence_interval_fields() -> None:
    assert {"source", "synthetic", "term", "engine_version", "input_hash"} <= set(MetricsReport.__dataclass_fields__)
    forbidden = ("confidence", "interval", "std_error", "standard_error")
    for field in MetricResult.__dataclass_fields__:
        assert not any(word in field.lower() for word in forbidden), field


def test_no_sample_averaging_is_offered() -> None:
    # E2-2: averaging samples belongs to the later sampling stages.
    for name in analytics.__all__:
        assert not any(word in name.lower() for word in ("sample", "average", "mean", "weight")), name

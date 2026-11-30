"""E6 reproducibility (test plan §2). SYNTHETIC rates."""

import json
import subprocess
import sys

from conftest import ENGINE_ROOT, SRC_ROOT
from quantumrisk.core import Duration, Rate
from quantumrisk.models.dependence import CommonShockModel, joint_counts


def build(shared: float = 0.3, synthetic: bool = True):
    year = Duration(1)
    model = CommonShockModel.from_components(
        Rate(0.5, year), Rate(0.7, year), Rate(shared, year), Duration(3), "synthetic", synthetic
    )
    return joint_counts(model, ("A", "B"), 8, 9)


def snapshot() -> list:
    result = build()
    return [result.joint.probabilities.tolist(), result.joint.omitted_mass, result.input_hash]


def test_repeated_and_separate_process_results_are_identical() -> None:
    assert snapshot() == snapshot()
    code = (
        "import sys, json; sys.path[:0] = sys.argv[1:];"
        "from test_dependence_reproducibility import snapshot; print(json.dumps(snapshot()))"
    )
    tests = ENGINE_ROOT / "tests"
    out = subprocess.run(
        [sys.executable, "-I", "-c", code, str(SRC_ROOT), str(tests), str(tests / "reproducibility")],
        capture_output=True, text=True, check=True, timeout=120,
    ).stdout
    assert json.loads(out.strip().splitlines()[-1]) == snapshot()


def test_runs_with_different_shared_rates_never_share_a_hash() -> None:
    assert build(0.3).input_hash != build(0.4).input_hash


def test_a_run_on_unlabelled_rates_is_not_called_synthetic() -> None:
    assert [build(synthetic=flag).synthetic for flag in (True, False)] == [True, False]

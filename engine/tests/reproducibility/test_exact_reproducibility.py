"""E7 reproducibility (test plan §2). SYNTHETIC models."""

import json
import subprocess
import sys

from conftest import ENGINE_ROOT, SRC_ROOT
from fixtures.synthetic_exact import bond_pair, build, linked, money
from quantumrisk.engines.classical import exact_evaluate


def snapshot() -> list:
    result = exact_evaluate(build("mixed"), bond_pair(7, 5), money(4))
    return [
        result.distribution.joint.probabilities.tolist(), result.exceedance_upper.tolist(),
        [[r.lower, r.upper] for r in result.report.results], result.input_hash,
    ]


def test_repeated_and_separate_process_results_are_identical() -> None:
    assert snapshot() == snapshot()
    code = (
        "import sys, json; sys.path[:0] = sys.argv[1:];"
        "from test_exact_reproducibility import snapshot; print(json.dumps(snapshot()))"
    )
    tests = ENGINE_ROOT / "tests"
    out = subprocess.run(
        [sys.executable, "-I", "-c", code, str(SRC_ROOT), str(tests), str(tests / "reproducibility")],
        capture_output=True, text=True, check=True, timeout=120,
    ).stdout
    assert json.loads(out.strip().splitlines()[-1]) == snapshot()


def test_runs_with_different_shared_payouts_never_share_a_hash() -> None:
    other = linked({(2, 1): 0.5, (4, 3): 0.3, (0, 2): 0.2})
    assert build("mixed").input_hash != build("mixed", shared_amounts=other).input_hash


def test_a_result_built_only_on_real_labelled_inputs_is_not_called_synthetic() -> None:
    from fixtures.synthetic_exact import MODELS, paying, shock

    means, own_a, own_b, shared, _ = MODELS["mixed"]
    flags = []
    for flag in (True, False):
        state = build("mixed", model=shock(*means, synthetic=False), first_amount=paying(own_a, synthetic=False),
                      second_amount=paying(own_b, synthetic=False), shared_amounts=linked(shared, synthetic=flag))
        flags.append(state.synthetic)
    assert flags == [True, False]

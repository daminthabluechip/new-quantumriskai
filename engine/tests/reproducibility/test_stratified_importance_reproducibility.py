"""E10 reproducibility (test plan §3). SYNTHETIC models."""

import json
import subprocess
import sys

import numpy as np

from conftest import ENGINE_ROOT, SRC_ROOT
from fixtures.synthetic_e10 import NEYMAN, importance, mixed_proposal, run, stratified
from fixtures.synthetic_exact import bond_pair, money
from fixtures.synthetic_monte_carlo import mixed_sampler
from quantumrisk.analytics import TargetId
from quantumrisk.engines.classical.stratified import CountStrata


def both(root_seed=5, replicate=0):
    estimators = [stratified(CountStrata("shared", 2), NEYMAN, 2, TargetId.EXPECTED_LOSS, 50),
                  importance(mixed_proposal(), 0.3)]
    return [run(e, mixed_sampler(), bond_pair(7, 5), money(4), 120_000, root_seed, replicate) for e in estimators]


def snapshot() -> list:
    return [[[t.estimate, t.standard_error] for t in r.targets] + [r.configuration_hash] for r in both()]


def test_same_seed_gives_bit_identical_results_here_and_in_another_process() -> None:
    assert snapshot() == snapshot()
    assert both() == both()  # elapsed time is excluded from equality
    code = (
        "import sys, json; sys.path[:0] = sys.argv[1:];"
        "from test_stratified_importance_reproducibility import snapshot; print(json.dumps(snapshot()))"
    )
    tests = ENGINE_ROOT / "tests"
    out = subprocess.run(
        [sys.executable, "-I", "-c", code, str(SRC_ROOT), str(tests), str(tests / "reproducibility")],
        capture_output=True, text=True, check=True, timeout=120,
    ).stdout
    assert json.loads(out.strip().splitlines()[-1]) == snapshot()


def test_other_seeds_and_replicates_give_other_estimates() -> None:
    base = [r.targets[0].estimate for r in both()]
    for other in (both(root_seed=6), both(replicate=1)):
        assert all(a != r.targets[0].estimate for a, r in zip(base, other))


def test_no_global_random_state_is_used() -> None:
    np.random.seed(1)  # the test's own legacy state, only to detect consumption
    before = np.random.get_state()[1].copy()
    both()
    assert np.array_equal(np.random.get_state()[1], before)

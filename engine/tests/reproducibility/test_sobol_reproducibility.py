"""E9 reproducibility (test plan §3). SYNTHETIC models."""

import dataclasses
import json
import subprocess
import sys

import numpy as np
import pytest

from conftest import ENGINE_ROOT, SRC_ROOT
from fixtures.synthetic_exact import bond_pair, money
from fixtures.synthetic_monte_carlo import mixed_sampler
from fixtures.synthetic_sobol import sobol_result, sobol_run


def result(root_seed=5):
    return sobol_result(mixed_sampler(), bond_pair(7, 5), money(4), (4, 4, 4), samples=512, root_seed=root_seed)


def snapshot() -> list:
    r = result()
    return [[list(t.scrambling_estimates), t.estimate, t.interval.ci_lower, t.interval.ci_upper] for t in r.targets] + [
        r.configuration_hash]


def test_same_seed_gives_bit_identical_results_here_and_in_another_process() -> None:
    assert snapshot() == snapshot()
    code = (
        "import sys, json; sys.path[:0] = sys.argv[1:];"
        "from test_sobol_reproducibility import snapshot; print(json.dumps(snapshot()))"
    )
    tests = ENGINE_ROOT / "tests"
    out = subprocess.run(
        [sys.executable, "-I", "-c", code, str(SRC_ROOT), str(tests), str(tests / "reproducibility")],
        capture_output=True, text=True, check=True, timeout=120,
    ).stdout
    assert json.loads(out.strip().splitlines()[-1]) == snapshot()


def test_different_seeds_and_replicates_give_different_estimates() -> None:
    assert result(5).target(next(iter(result(5).targets)).target).scrambling_estimates != \
        result(6).targets[0].scrambling_estimates
    values = [sobol_run(mixed_sampler(), bond_pair(7, 5), money(4), (4, 4, 4), 512, 5, i).targets[0].estimate
              for i in range(5)]
    assert len(set(values)) == 5


def test_no_global_random_state_is_used() -> None:
    np.random.seed(1)  # the test's own legacy state, only to detect consumption
    before = np.random.get_state()[1].copy()
    result()
    assert np.array_equal(np.random.get_state()[1], before)


def test_results_are_immutable() -> None:
    r = result()
    with pytest.raises(dataclasses.FrozenInstanceError):
        r.synthetic = False  # type: ignore[misc]
    with pytest.raises(dataclasses.FrozenInstanceError):
        r.runs[0].targets[0].estimate = 0.0  # type: ignore[misc]

"""E8 reproducibility (test plan §3). SYNTHETIC models."""

import dataclasses
import json
import subprocess
import sys

import numpy as np
import pytest

from conftest import ENGINE_ROOT, SRC_ROOT
from fixtures.synthetic_exact import bond_pair, money
from fixtures.synthetic_monte_carlo import mixed_sampler, run


def result(root_seed=5, replicate=0, samples=120_000):
    return run(mixed_sampler(), bond_pair(7, 5), money(4), samples=samples, root_seed=root_seed, replicate=replicate)


def snapshot() -> list:
    r = result()
    return [[e.estimate, e.hits, e.interval.ci_lower, e.interval.ci_upper] for e in r.targets] + [r.configuration_hash]


def test_same_seed_gives_bit_identical_results_here_and_in_another_process() -> None:
    assert snapshot() == snapshot()
    assert result() == result()  # elapsed time is excluded from equality
    code = (
        "import sys, json; sys.path[:0] = sys.argv[1:];"
        "from test_monte_carlo_reproducibility import snapshot; print(json.dumps(snapshot()))"
    )
    tests = ENGINE_ROOT / "tests"
    out = subprocess.run(
        [sys.executable, "-I", "-c", code, str(SRC_ROOT), str(tests), str(tests / "reproducibility")],
        capture_output=True, text=True, check=True, timeout=120,
    ).stdout
    assert json.loads(out.strip().splitlines()[-1]) == snapshot()


def estimates(r) -> list:
    return [e.estimate for e in r.targets]


def test_a_different_root_seed_gives_different_estimates() -> None:
    assert estimates(result(root_seed=5)) != estimates(result(root_seed=6))


def test_a_different_replicate_number_gives_different_estimates() -> None:
    assert estimates(result(replicate=0)) != estimates(result(replicate=1))


def test_a_run_can_be_replayed_from_the_stream_it_records() -> None:
    first = result(root_seed=11, replicate=4, samples=3000)
    from quantumrisk.core import SeedManager

    losses = mixed_sampler().sample(3000, SeedManager(first.root_seed).generator(*first.stream_key))
    assert first.targets[0].estimate == (int(losses[0].sum()) + int(losses[1].sum())) / 3000


def test_global_numpy_randomness_is_not_used() -> None:
    np.random.seed(1)  # the test's own legacy state, only to detect consumption
    before = np.random.get_state()[1].copy()
    result(samples=100)
    assert np.array_equal(np.random.get_state()[1], before)


def test_results_are_immutable() -> None:
    r = result(samples=100)
    with pytest.raises(dataclasses.FrozenInstanceError):
        r.synthetic = False  # type: ignore[misc]
    with pytest.raises(dataclasses.FrozenInstanceError):
        r.targets[0].estimate = 0.0  # type: ignore[misc]


def test_runs_of_different_models_never_share_a_configuration_hash() -> None:
    from fixtures.synthetic_exact import paying

    other = mixed_sampler(second_amount=paying({3: 1.0}))
    first, second = (run(s, bond_pair(7, 5), money(4), samples=10) for s in (mixed_sampler(), other))
    assert first.configuration_hash != second.configuration_hash


def test_synthetic_rates_keep_a_run_synthetic_even_with_unlabelled_payouts() -> None:
    from fixtures.synthetic_exact import linked, paying

    sampler = mixed_sampler(
        first_amount=paying({1: 1.0}, synthetic=False), second_amount=paying({2: 1.0}, synthetic=False),
        shared_amounts=linked({(1, 1): 1.0}, synthetic=False),
    )
    assert run(sampler, bond_pair(7, 5), None, samples=5).synthetic is True

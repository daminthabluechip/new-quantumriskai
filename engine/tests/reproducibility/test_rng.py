"""Deterministic seed management, tested over several seeds."""

import hashlib
import json
import subprocess
import sys

import numpy as np
import pytest

from conftest import SEEDS, SRC_ROOT
from quantumrisk.core import BIT_GENERATOR, EngineValidationError, SeedManager, SeedReuseError


def _draws(rng: np.random.Generator, n: int = 1000) -> np.ndarray:
    return rng.integers(0, 2**63, size=n, dtype=np.int64)


@pytest.mark.parametrize("seed", SEEDS)
def test_same_seed_and_key_reproduce_identical_streams(seed: int) -> None:
    a = _draws(SeedManager(seed).generator("monte_carlo", 0))
    b = _draws(SeedManager(seed).generator("monte_carlo", 0))
    assert np.array_equal(a, b)


@pytest.mark.parametrize("seed", SEEDS)
def test_streams_do_not_depend_on_request_order(seed: int) -> None:
    first = SeedManager(seed)
    x1, y1 = _draws(first.generator("x")), _draws(first.generator("y"))
    second = SeedManager(seed)
    y2, x2 = _draws(second.generator("y")), _draws(second.generator("x"))
    assert np.array_equal(x1, x2) and np.array_equal(y1, y2)


@pytest.mark.parametrize("seed", SEEDS)
def test_different_keys_give_different_streams(seed: int) -> None:
    manager = SeedManager(seed)
    keys = [("a",), ("b",), ("a", 0), ("a", 1), (0,), (1,), ("0",), ("a", "b"), ("b", "a")]
    streams = [_draws(manager.generator(*k)).tobytes() for k in keys]
    assert len(set(streams)) == len(keys)


def test_different_seeds_give_different_streams() -> None:
    streams = {_draws(SeedManager(s).generator("k")).tobytes() for s in SEEDS}
    assert len(streams) == len(SEEDS)


@pytest.mark.parametrize("seed", SEEDS)
def test_replicate_streams_are_distinct_and_uncorrelated(seed: int) -> None:
    rngs = SeedManager(seed).generators("replicate", 8)
    samples = np.array([rng.random(5000) for rng in rngs])
    assert len({row.tobytes() for row in samples}) == 8
    corr = np.corrcoef(samples)
    off_diagonal = corr[~np.eye(8, dtype=bool)]
    # Independent streams: |r| ~ 0.014 typical; 0.1 is > 7 standard errors.
    assert np.max(np.abs(off_diagonal)) < 0.1


def test_key_reuse_is_refused() -> None:
    manager = SeedManager(7)
    manager.generator("k", 1)
    with pytest.raises(SeedReuseError):
        manager.generator("k", 1)
    manager.generators("rep", 3)
    with pytest.raises(SeedReuseError):
        manager.generator("rep", 2)


def test_streams_match_documented_construction() -> None:
    # Independent re-derivation of the documented scheme: tagged spawn_key over SeedSequence + PCG64.
    seed = 2026
    name_hash = int.from_bytes(hashlib.sha256(b"monte_carlo").digest()[:8], "big")
    reference = np.random.Generator(
        np.random.PCG64(np.random.SeedSequence(entropy=seed, spawn_key=(1, name_hash, 0, 3)))
    )
    assert np.array_equal(_draws(SeedManager(seed).generator("monte_carlo", 3)), _draws(reference))


def test_bit_generator_is_pcg64() -> None:
    assert BIT_GENERATOR == "PCG64"
    assert isinstance(SeedManager(1).generator("x").bit_generator, np.random.PCG64)


@pytest.mark.parametrize("seed", [-1, 2**128, 1.5, True, "1", None])
def test_invalid_root_seeds_rejected(seed: object) -> None:
    with pytest.raises(EngineValidationError):
        SeedManager(seed)  # type: ignore[arg-type]


@pytest.mark.parametrize("key", [(), (-1,), (1.5,), ("",), (True,), (2**64,), (None,)])
def test_invalid_keys_rejected(key: tuple) -> None:
    with pytest.raises(EngineValidationError):
        SeedManager(1).generator(*key)


def test_generators_count_validation() -> None:
    with pytest.raises(EngineValidationError):
        SeedManager(1).generators("x", 0)


@pytest.mark.parametrize("seed", SEEDS)
def test_streams_are_identical_in_a_separate_process(seed: int) -> None:
    code = (
        "import sys, json; sys.path.insert(0, sys.argv[1]);"
        "from quantumrisk.core import SeedManager;"
        "rng = SeedManager(int(sys.argv[2])).generator('cross_process', 5);"
        "print(json.dumps(rng.integers(0, 2**63, size=100, dtype='int64').tolist()))"
    )
    out = subprocess.run(
        [sys.executable, "-I", "-c", code, str(SRC_ROOT), str(seed)],
        capture_output=True, text=True, check=True, timeout=120,
    ).stdout
    other_process = json.loads(out.strip().splitlines()[-1])
    this_process = SeedManager(seed).generator("cross_process", 5).integers(0, 2**63, size=100, dtype=np.int64)
    assert other_process == this_process.tolist()


def test_describe_records_everything_needed_to_replay() -> None:
    manager = SeedManager(99)
    manager.generator("a", 0)
    manager.generators("rep", 2)
    info = manager.describe()
    assert info["root_seed"] == 99 and info["bit_generator"] == "PCG64"
    assert info["numpy_version"] == np.__version__
    assert info["issued_keys"] == [["a", 0], ["rep", 0], ["rep", 1]]
    # Replaying the recorded keys reproduces the same streams.
    replay = SeedManager(info["root_seed"])
    original = SeedManager(99)
    for key in info["issued_keys"]:
        assert np.array_equal(_draws(replay.generator(*key)), _draws(original.generator(*key)))

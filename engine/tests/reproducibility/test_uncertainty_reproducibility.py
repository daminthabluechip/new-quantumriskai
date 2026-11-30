"""Reproducibility of E3 results (test plan §13). SYNTHETIC data only."""

import dataclasses
import json
import subprocess
import sys

import numpy as np
import pytest

from conftest import ENGINE_ROOT, SRC_ROOT
from fixtures.synthetic_distributions import SYN_A_BONDS, syn_a
from quantumrisk.analytics import TargetId
from quantumrisk.analytics.accuracy import ReferenceProblem, measure_errors
from quantumrisk.analytics.intervals import (
    BinomialCounts,
    Estimand,
    IidSummary,
    ReplicateEstimates,
    clopper_pearson_interval,
    student_t_interval,
    wilson_interval,
)
from quantumrisk.core import EngineValidationError, SeedManager

PROB = Estimand(TargetId.JOINT_ATTACHMENT, SYN_A_BONDS, "synthetic-repro")
AMOUNT = Estimand(TargetId.EXPECTED_LOSS, SYN_A_BONDS, "synthetic-repro")


def snapshot() -> list:
    results = [
        clopper_pearson_interval(BinomialCounts(3, 1000), PROB),
        wilson_interval(BinomialCounts(3, 1000), PROB),
        student_t_interval(IidSummary.from_values([1.0, 4.0, 9.0, 40.0]), AMOUNT),
    ]
    errors = measure_errors([0.21, 0.19], PROB, ReferenceProblem(syn_a(), SYN_A_BONDS, "synthetic-repro"))
    return [[r.ci_lower, r.ci_upper, r.input_hash] for r in results] + [
        [errors.rmse, errors.bias, errors.labels.input_hash]
    ]


def test_repeated_evaluation_is_identical() -> None:
    assert snapshot() == snapshot()


def test_identical_in_a_separate_process() -> None:
    code = (
        "import sys, json; sys.path[:0] = [sys.argv[1], sys.argv[2], sys.argv[3]];"
        "from test_uncertainty_reproducibility import snapshot;"
        "print(json.dumps(snapshot()))"
    )
    tests = ENGINE_ROOT / "tests"
    out = subprocess.run(
        [sys.executable, "-I", "-c", code, str(SRC_ROOT), str(tests), str(tests / "reproducibility")],
        capture_output=True, text=True, check=True, timeout=120,
    ).stdout
    assert json.loads(out.strip().splitlines()[-1]) == snapshot()


def test_no_random_state_is_consumed() -> None:
    np.random.seed(7)  # the test's own legacy state, only to detect consumption
    before = np.random.get_state()[1].copy()
    snapshot()
    assert np.array_equal(np.random.get_state()[1], before)


def seeded_run(root_seed: int, index: int) -> tuple[float, tuple]:
    """A made-up seeded run: its value and the identity of the stream it used."""
    key = ("synthetic-run", index)
    return float(SeedManager(root_seed).generator(*key).random()), (root_seed, key)


def replicate_set(runs: list) -> ReplicateEstimates:
    return ReplicateEstimates(tuple(v for v, _ in runs), tuple(s for _, s in runs), ("synthetic",) * len(runs))


def test_a_replayed_run_cannot_be_counted_twice() -> None:
    first = [seeded_run(11, i) for i in range(4)]
    replay = seeded_run(11, 0)  # a new manager reproduces the first run exactly
    assert replay == first[0]
    with pytest.raises(EngineValidationError, match="stream"):
        replicate_set(first + [replay])


def test_runs_under_different_root_seeds_may_reuse_stream_keys() -> None:
    runs = [seeded_run(seed, 0) for seed in (11, 12, 13, 14)]
    assert len({value for value, _ in runs}) == 4
    assert len(replicate_set(runs).values) == 4


def test_changing_only_the_synthetic_flag_changes_labels_and_hash() -> None:
    reports = [
        measure_errors([0.2], PROB, ReferenceProblem(syn_a(synthetic=flag), SYN_A_BONDS, "synthetic-repro"))
        for flag in (True, False)
    ]
    assert [r.labels.synthetic for r in reports] == [True, False]
    assert reports[0].labels.input_hash != reports[1].labels.input_hash
    assert reports[0].reference_value == reports[1].reference_value


def test_inputs_and_results_are_immutable() -> None:
    values = np.array([1.0, 4.0, 9.0])
    summary = IidSummary.from_values(values)
    values[:] = 100.0
    assert summary.mean == pytest.approx(14 / 3)
    result = student_t_interval(summary, AMOUNT)
    with pytest.raises(dataclasses.FrozenInstanceError):
        result.ci_lower = 0.0  # type: ignore[misc]
    with pytest.raises(dataclasses.FrozenInstanceError):
        summary.mean = 0.0  # type: ignore[misc]
    with pytest.raises(dataclasses.FrozenInstanceError):
        AMOUNT.problem_id = "other"  # type: ignore[misc]

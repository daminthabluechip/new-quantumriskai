"""Evaluation counter accuracy. Models are synthetic (see conftest)."""

import numpy as np
import pytest

from conftest import SEEDS, SyntheticTableModel
from quantumrisk.core import (
    BudgetExceededError,
    CounterPhaseError,
    CountingProbabilityModel,
    EngineValidationError,
    EvaluationLimit,
    Phase,
    PhaseCounts,
    ProbabilityModel,
    SeedManager,
)


def _states(*rows: tuple[int, int]) -> np.ndarray:
    return np.array(rows, dtype=np.int64).reshape(-1, 2)


def test_wrapper_satisfies_interface_and_returns_model_values(synthetic_model: SyntheticTableModel) -> None:
    counter = CountingProbabilityModel(synthetic_model)
    assert isinstance(counter, ProbabilityModel)
    assert counter.state_space is synthetic_model.state_space
    with counter.phase(Phase.INFERENCE):
        result = counter.probability(_states((0, 0), (1, 1), (1, 2)))
    assert result.tolist() == [0.10, 0.30, 0.20]


def test_rejects_non_models_and_double_wrapping(synthetic_model: SyntheticTableModel) -> None:
    with pytest.raises(EngineValidationError):
        CountingProbabilityModel(object())  # type: ignore[arg-type]
    counter = CountingProbabilityModel(synthetic_model)
    with pytest.raises(EngineValidationError, match="double counting"):
        CountingProbabilityModel(counter)


def test_evaluation_outside_phase_is_refused_and_not_counted(synthetic_model: SyntheticTableModel) -> None:
    counter = CountingProbabilityModel(synthetic_model)
    with pytest.raises(CounterPhaseError):
        counter.probability(_states((0, 0)))
    assert counter.snapshot().total == PhaseCounts(0, 0)
    assert synthetic_model.calls == 0


def test_counts_are_exact_and_separated_by_phase(synthetic_model: SyntheticTableModel) -> None:
    counter = CountingProbabilityModel(synthetic_model)
    with counter.phase(Phase.TRAINING):
        counter.probability(_states((0, 0), (0, 1), (0, 2)))
        counter.probability(_states(*[(1, 0)] * 5))
    with counter.phase(Phase.INFERENCE):
        counter.probability(_states((1, 1)))
        counter.probability(_states((0, 0), (1, 1), (0, 1), (1, 2)))
        counter.probability(np.empty((0, 2), dtype=np.int64))
    snap = counter.snapshot()
    assert snap.training == PhaseCounts(calls=2, evaluations=8)
    assert snap.inference == PhaseCounts(calls=3, evaluations=5)
    assert snap.total == PhaseCounts(calls=5, evaluations=13)
    # Independent tally kept by the model itself.
    assert (synthetic_model.calls, synthetic_model.evaluations) == (5, 13)


@pytest.mark.parametrize("seed", SEEDS)
def test_counter_matches_independent_tally_over_random_workloads(seed: int) -> None:
    model = SyntheticTableModel(np.full((4, 5), 1 / 20), ("a", "b"))
    counter = CountingProbabilityModel(model)
    rng = SeedManager(seed).generator("counter-workload")
    expected = {Phase.TRAINING: [0, 0], Phase.INFERENCE: [0, 0]}
    for _ in range(200):
        phase = Phase.TRAINING if rng.random() < 0.3 else Phase.INFERENCE
        n = int(rng.integers(0, 50))
        states = np.column_stack([rng.integers(0, 4, n), rng.integers(0, 5, n)]).astype(np.int64)
        with counter.phase(phase):
            counter.probability(states)
        expected[phase][0] += 1
        expected[phase][1] += n
    snap = counter.snapshot()
    assert snap.training == PhaseCounts(*expected[Phase.TRAINING])
    assert snap.inference == PhaseCounts(*expected[Phase.INFERENCE])
    assert snap.total == PhaseCounts(model.calls, model.evaluations)


def test_phases_cannot_be_nested_and_reset_after_errors(synthetic_model: SyntheticTableModel) -> None:
    counter = CountingProbabilityModel(synthetic_model)
    with counter.phase(Phase.TRAINING):
        with pytest.raises(CounterPhaseError, match="nested"):
            with counter.phase(Phase.INFERENCE):
                pass
    assert counter.active_phase is None
    with pytest.raises(RuntimeError):
        with counter.phase(Phase.INFERENCE):
            raise RuntimeError("boom")
    assert counter.active_phase is None
    with pytest.raises(EngineValidationError):
        with counter.phase("training"):  # type: ignore[arg-type]
            pass


def test_invalid_states_are_rejected_before_counting(synthetic_model: SyntheticTableModel) -> None:
    counter = CountingProbabilityModel(synthetic_model)
    with counter.phase(Phase.INFERENCE):
        with pytest.raises(EngineValidationError):
            counter.probability(_states((5, 0)))
    assert counter.snapshot().total == PhaseCounts(0, 0) and synthetic_model.calls == 0


def test_failing_model_call_is_still_counted(synthetic_model: SyntheticTableModel) -> None:
    counter = CountingProbabilityModel(synthetic_model)
    synthetic_model.fail_next = True
    with counter.phase(Phase.INFERENCE):
        with pytest.raises(RuntimeError):
            counter.probability(_states((0, 0), (0, 1)))
    assert counter.snapshot().inference == PhaseCounts(calls=1, evaluations=2)


@pytest.mark.parametrize("bad", [np.array([0.5]), np.array([0.5, 1.5]), np.array([0.5, np.nan])])
def test_invalid_model_output_is_rejected(synthetic_model: SyntheticTableModel, bad: np.ndarray) -> None:
    counter = CountingProbabilityModel(synthetic_model)
    synthetic_model.bad_output = bad
    with counter.phase(Phase.INFERENCE):
        with pytest.raises(EngineValidationError):
            counter.probability(_states((0, 0), (0, 1)))


def test_evaluation_limit_is_enforced_exactly(synthetic_model: SyntheticTableModel) -> None:
    counter = CountingProbabilityModel(synthetic_model, {Phase.INFERENCE: EvaluationLimit(max_evaluations=10)})
    with counter.phase(Phase.INFERENCE):
        counter.probability(_states(*[(0, 0)] * 6))
        with pytest.raises(BudgetExceededError, match="6 used, 5 requested"):
            counter.probability(_states(*[(0, 0)] * 5))
        counter.probability(_states(*[(0, 0)] * 4))  # reaching the limit exactly is allowed
    assert counter.snapshot().inference == PhaseCounts(calls=2, evaluations=10)
    assert synthetic_model.calls == 2  # the refused call never reached the model
    with counter.phase(Phase.TRAINING):  # other phase unaffected
        counter.probability(_states(*[(0, 0)] * 50))


def test_call_limit_is_enforced(synthetic_model: SyntheticTableModel) -> None:
    counter = CountingProbabilityModel(synthetic_model, {Phase.TRAINING: EvaluationLimit(max_calls=1)})
    with counter.phase(Phase.TRAINING):
        counter.probability(_states((0, 0)))
        with pytest.raises(BudgetExceededError):
            counter.probability(_states((0, 0)))
    assert counter.snapshot().training == PhaseCounts(calls=1, evaluations=1)


def test_limit_validation() -> None:
    with pytest.raises(EngineValidationError):
        EvaluationLimit(max_calls=-1)
    with pytest.raises(EngineValidationError):
        EvaluationLimit(max_evaluations=1.5)  # type: ignore[arg-type]
    with pytest.raises(EngineValidationError):
        CountingProbabilityModel(SyntheticTableModel(np.ones((1, 1)), ("a", "b")[:2]), {"training": EvaluationLimit()})  # type: ignore[dict-item]


def test_counts_cannot_be_reset_or_edited(synthetic_model: SyntheticTableModel) -> None:
    counter = CountingProbabilityModel(synthetic_model)
    assert not any(name.startswith("reset") for name in dir(counter))
    with counter.phase(Phase.INFERENCE):
        counter.probability(_states((0, 0)))
    snap = counter.snapshot()
    with pytest.raises(AttributeError):
        snap.inference.calls = 0  # type: ignore[misc]
    assert counter.snapshot().inference.calls == 1

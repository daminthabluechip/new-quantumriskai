"""Construction by TT-cross: recovery, query counting, limits and the tail tilt."""

import numpy as np
import pytest

from fixtures import synthetic_tensor_train as syn
from quantumrisk.core import BudgetExceededError, EngineValidationError
from quantumrisk.engines.quantum_inspired.construction import TrainingSettings, build_proposal, maxvol

ALL = np.array(syn.STATES)


def total_variation(prop, p) -> float:
    return 0.5 * float(np.abs(syn.dense_q(prop) - p).sum())


def test_an_independent_model_is_recovered_at_rank_one() -> None:
    model = syn.independent_model()
    prop = syn.proposal(syn.problem(model), max_rank=1)
    assert prop.mps.ranks == (1, 1, 1, 1, 1)
    assert syn.dense_q(prop) == pytest.approx(model.probability(ALL), rel=1e-10)


@pytest.mark.parametrize("model", [syn.mixture(), syn.random_table(), syn.random_table(9)],
                         ids=["mixture", "table-3", "table-9"])
def test_a_small_model_is_recovered_at_full_rank(model) -> None:
    prop = syn.proposal(syn.problem(model), max_rank=8)
    assert total_variation(prop, model.probability(ALL)) < 1e-10


def test_a_low_rank_fit_of_a_high_rank_table_is_visibly_wrong() -> None:
    model = syn.random_table()
    assert total_variation(syn.proposal(syn.problem(model), max_rank=1), model.probability(ALL)) > 0.1


def test_every_query_the_model_sees_is_counted_as_training() -> None:
    spy = syn.SpyModel()
    prop = syn.proposal(syn.problem(spy))
    assert spy.evaluations == prop.training_queries > 0
    assert spy.calls == prop.training_calls > 0
    assert spy.sampled == 0  # construction draws nothing from the model


def test_repeated_states_are_counted_every_time() -> None:
    spy = syn.SpyModel()
    prop = syn.proposal(syn.problem(spy))
    distinct = len(np.unique(np.vstack(spy.asked), axis=0))
    assert prop.training_queries > distinct
    assert prop.training_queries > len(syn.STATES)  # on a small model, training costs more than listing it


def test_the_query_limit_is_exact() -> None:
    needed = syn.proposal().training_queries
    assert syn.proposal(max_queries=needed).training_queries == needed
    with pytest.raises(BudgetExceededError):
        syn.proposal(max_queries=needed - 1)


def test_the_model_is_never_asked_for_more_than_the_limit() -> None:
    spy = syn.SpyModel()
    with pytest.raises(BudgetExceededError):
        syn.proposal(syn.problem(spy), max_queries=40)
    assert spy.evaluations <= 40


def test_more_sweeps_cost_more_queries() -> None:
    assert syn.proposal(sweeps=0).training_queries < syn.proposal(sweeps=1).training_queries


def test_the_tilt_fits_p_times_the_tilt_exactly_at_full_rank() -> None:
    prop = syn.proposal(tail_boost=50.0, tail_level=8)
    tilt = np.array([51.0 if sum(syn.oracle_losses(s)) >= 8 else 1.0 for s in syn.STATES])
    target = syn.exact_probabilities() * tilt
    assert prop.tilted
    assert syn.dense_q(prop) == pytest.approx(target / target.sum(), rel=1e-8, abs=1e-14)


def test_the_tilt_moves_probability_into_the_tail() -> None:
    tail = np.array([sum(syn.oracle_losses(s)) >= 8 for s in syn.STATES])
    plain = syn.dense_q(syn.proposal())[tail].sum()
    tilted = syn.dense_q(syn.proposal(tail_boost=50.0, tail_level=8))[tail].sum()
    assert tilted > 5 * plain


@pytest.mark.parametrize("changes", [
    {"max_rank": 0}, {"relative_tolerance": -1.0}, {"relative_tolerance": 2.0}, {"sweeps": -1},
    {"max_queries": 0}, {"tail_boost": -1.0}, {"tail_boost": 1.0, "tail_level": None}, {"tail_level": 4},
])
def test_invalid_settings_are_rejected(changes) -> None:
    with pytest.raises(EngineValidationError):
        syn.settings(**changes)


def test_every_setting_is_required() -> None:
    with pytest.raises(TypeError):
        TrainingSettings()  # type: ignore[call-arg]


def test_build_checks_its_inputs() -> None:
    with pytest.raises(EngineValidationError):
        build_proposal(syn.mixture(), syn.settings(), 1)  # type: ignore[arg-type]
    with pytest.raises(EngineValidationError):
        build_proposal(syn.problem(), None, 1)  # type: ignore[arg-type]


def test_maxvol_returns_distinct_rows_with_bounded_coefficients() -> None:
    basis = np.linalg.qr(np.random.default_rng(8).standard_normal((40, 6)))[0]
    pivots = maxvol(basis)
    assert len(set(pivots.tolist())) == 6
    assert np.abs(basis @ np.linalg.inv(basis[pivots])).max() <= 1.01 + 1e-9

"""Synthetic state models, the loss problem and the Born tensor train."""

import numpy as np
import pytest

from fixtures import synthetic_tensor_train as syn
from quantumrisk.core import EngineValidationError, Money, MoneyUnit, UnitMismatchError
from quantumrisk.engines.quantum_inspired.born_mps import BornMPS
from quantumrisk.models.state_models import LatentMixtureModel, TableStateModel

ALL = np.array(syn.STATES)


def random_mps(seed=5, ranks=(1, 2, 3, 2, 1)) -> BornMPS:
    rng = np.random.default_rng(seed)
    return BornMPS([rng.standard_normal((ranks[i], n, ranks[i + 1])) for i, n in enumerate(syn.SIZES)])


def test_mixture_probabilities_match_the_formula_and_add_to_one() -> None:
    values = syn.mixture().probability(ALL)
    assert values == pytest.approx(syn.exact_probabilities(), rel=1e-13)
    assert values.sum() == pytest.approx(1.0, abs=1e-12)


@pytest.mark.parametrize("model", [syn.mixture(), syn.random_table()], ids=["mixture", "table"])
def test_model_samples_follow_the_probabilities(model) -> None:
    draws = model.sample(200_000, np.random.default_rng(101))
    cells = np.ravel_multi_index(tuple(draws.T), syn.SIZES)
    frequency = np.bincount(cells, minlength=len(syn.STATES)) / len(draws)
    p = model.probability(ALL)
    assert np.all(np.abs(frequency - p) <= 6 * np.sqrt(p * (1 - p) / len(draws)) + 2 / len(draws))


def test_table_sampling_never_returns_a_zero_probability_state() -> None:
    table = np.zeros(syn.SIZES)
    table[0, 0, 0, 0] = table[2, 1, 2, 1] = 0.5
    model = TableStateModel(syn.space(), table, "synthetic two states", True)
    draws = model.sample(5_000, np.random.default_rng(2))
    assert np.all(model.probability(draws) == 0.5)


@pytest.mark.parametrize("weights, conditional", [
    ([0.5, 0.4], None), ([1.0], None), ([0.9, 0.1], [[0.5, 0.5, 0.5], [1, 0, 0]]),
    ([0.9, 0.1], [[1.0, 0.0], [1.0, 0.0]]),
])
def test_invalid_mixtures_are_rejected(weights, conditional) -> None:
    tables = [np.array(c) for c in syn.CONDITIONALS]
    if conditional is not None:
        tables[0] = np.array(conditional)
    with pytest.raises(EngineValidationError):
        LatentMixtureModel(syn.space(), weights, tables, "s", True)


@pytest.mark.parametrize("table", [np.full(syn.SIZES, 1.0), np.full((2, 2), 0.25)])
def test_invalid_tables_are_rejected(table) -> None:
    with pytest.raises(EngineValidationError):
        TableStateModel(syn.space(), table, "s", True)


def test_losses_are_added_per_bond_and_capped() -> None:
    first, second = syn.problem().losses(ALL)
    assert [(int(a), int(b)) for a, b in zip(first, second)] == [syn.oracle_losses(s) for s in syn.STATES]
    assert syn.problem().losses(np.array([[2, 1, 2, 1]]))[0][0] == 7  # 5 + 4, capped at 7
    assert syn.problem().losses(np.array([[0, 1, 0, 0]])) == (0, 3)


@pytest.mark.parametrize("changes", [
    {"names": ("A", "A")}, {"unit_bond": (0, 1, 0, 2)}, {"unit_bond": (0, 1, 0)},
    {"payouts": tuple(np.array(p) for p in syn.PAYOUTS[:3])},
    {"payouts": (np.array([0, -1, 5]), *(np.array(p) for p in syn.PAYOUTS[1:]))},
    {"caps": (syn.money(0), syn.money(5))},
])
def test_invalid_problems_are_rejected(changes) -> None:
    with pytest.raises(EngineValidationError):
        syn.problem(**changes)


def test_caps_must_use_the_problem_unit() -> None:
    with pytest.raises(UnitMismatchError):
        syn.problem(caps=(Money(7, MoneyUnit("ZZZ", "1")), syn.money(5)))


def test_problem_hash_changes_with_the_payouts() -> None:
    other = syn.problem(unit_bond=(0, 1, 1, 0))
    assert other.model_hash != syn.problem().model_hash


def test_amplitudes_norm_and_probability_equal_the_dense_computation() -> None:
    mps = random_mps()
    dense = np.einsum("aib,bjc,ckd,dle->ijkl", *mps.cores)
    assert mps.to_dense() == pytest.approx(dense, rel=1e-12)
    assert mps.amplitude(ALL) == pytest.approx(dense[tuple(ALL.T)], rel=1e-10)
    assert mps.norm_squared == pytest.approx(np.sum(dense**2), rel=1e-12)
    q = mps.probability(ALL)
    assert q.min() >= 0 and q.sum() == pytest.approx(1.0, abs=1e-12)
    assert q == pytest.approx(dense[tuple(ALL.T)] ** 2 / np.sum(dense**2), rel=1e-10)


def test_parameter_count_and_ranks() -> None:
    mps = random_mps()
    assert mps.ranks == (1, 2, 3, 2, 1)
    assert mps.parameter_count == 1 * 3 * 2 + 2 * 2 * 3 + 3 * 3 * 2 + 2 * 2 * 1


def test_sampling_follows_q() -> None:
    # A random tensor train has strongly dependent variables, so the right environments matter.
    mps = random_mps()
    draws = mps.sample(200_000, np.random.default_rng(77))
    cells = np.ravel_multi_index(tuple(draws.T), syn.SIZES)
    frequency = np.bincount(cells, minlength=len(syn.STATES)) / len(draws)
    q = mps.probability(ALL)
    assert np.all(np.abs(frequency - q) <= 6 * np.sqrt(q * (1 - q) / len(draws)) + 2 / len(draws))


def test_sampling_survives_very_small_and_very_large_cores() -> None:
    base = random_mps()
    scaled = BornMPS([base.cores[0] * 1e-90, base.cores[1] * 1e90, *base.cores[2:]])
    assert np.array_equal(scaled.sample(500, np.random.default_rng(1)), base.sample(500, np.random.default_rng(1)))


@pytest.mark.parametrize("cores", [
    [], [np.zeros((1, 2, 1))], [np.ones((1, 2, 2))], [np.ones((1, 2, 2)), np.ones((3, 2, 1))],
    [np.full((1, 2, 1), np.nan)],
])
def test_invalid_cores_are_rejected(cores) -> None:
    with pytest.raises(EngineValidationError):
        BornMPS(cores)


def test_dense_diagnostic_refuses_large_state_spaces() -> None:
    mps = BornMPS([np.ones((1, 2, 1))] * 25)
    with pytest.raises(EngineValidationError):
        mps.to_dense()

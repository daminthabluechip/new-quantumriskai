"""The multi-unit model in the exact reference, the four classical methods and the tensor-train pipeline.

Statistical limits here (|t| <= 4, R = 200, seed 20261251) are PROPOSED, NOT APPROVED (MI-48).
"""

import itertools
import math

import numpy as np
import pytest

from fixtures import synthetic_tensor_train as syn
from fixtures.synthetic_units import method, units_model
from quantumrisk.analytics.targets import TargetId
from quantumrisk.core import BudgetExceededError, Dimension, EngineValidationError, SeedManager, StateSpace
from quantumrisk.engines.classical.importance import ImportanceEstimator, _unit_draw
from quantumrisk.engines.classical.replicates import combine_replicates
from quantumrisk.engines.classical.sobol import LossMapping
from quantumrisk.engines.classical.stratified import RegimeStrata, StratifiedEstimator, _Bound
from quantumrisk.engines.quantum_inspired.construction import build_proposal
from quantumrisk.engines.quantum_inspired.estimator import TensorTrainEstimator
from quantumrisk.engines.quantum_inspired.pipeline import SEED_STREAM, TensorTrainPipeline
from quantumrisk.models.state_models import LatentMixtureModel
from quantumrisk.models.term_state.unit_losses import unit_mixture_term_state
from quantumrisk.tracking.spec import build_estimator, build_sampler, build_term_state, parse_spec

from fixtures.synthetic_contracts import XTS

ALL = np.array(syn.STATES)
THRESHOLD = syn.money(syn.THRESHOLD)


def sampler(**changes):
    return build_sampler({**units_model(), **changes}, XTS)


def estimator(kind: str, **changes):
    return build_estimator({**method(kind, **changes), "confidence_level": 0.95}, sampler(), XTS)[0]


def estimate(kind, samples=1024, replicate=0, seed=3, **changes):
    return estimator(kind, **changes).estimate(
        sampler(), syn.bonds(), THRESHOLD, samples=samples, root_seed=seed, replicate=replicate,
        problem_id="synthetic-units-test",
    )


def exact_table() -> np.ndarray:
    table = np.zeros((syn.CAPS[0] + 1, syn.CAPS[1] + 1))
    for state, probability in zip(syn.STATES, syn.exact_probabilities()):
        table[syn.oracle_losses(state)] += probability
    return table


def test_sampler_losses_match_the_oracle() -> None:
    first, second = sampler().losses(ALL)
    assert list(zip(first.tolist(), second.tolist())) == [syn.oracle_losses(s) for s in syn.STATES]
    theirs = syn.problem().losses(ALL)
    assert np.array_equal(first, theirs[0]) and np.array_equal(second, theirs[1])


def test_the_exact_reference_equals_listing_every_state() -> None:
    state = build_term_state(units_model(), XTS, None)
    grid = np.zeros_like(exact_table())
    grid[: state.joint.probabilities.shape[0], : state.joint.probabilities.shape[1]] = state.joint.probabilities
    assert grid == pytest.approx(exact_table(), abs=1e-15)


def test_the_exact_reference_with_three_regimes_and_unordered_bonds() -> None:
    rng = np.random.default_rng(4)
    sizes, bonds_of, caps = (3, 4, 2, 3, 2), (1, 0, 0, 1, 1), (6, 8)
    payouts = [rng.integers(0, 6, size) for size in sizes]
    weights = np.array([0.5, 0.3, 0.2])
    conditionals = [rng.dirichlet(np.ones(size), 3) for size in sizes]
    model = LatentMixtureModel(
        StateSpace(tuple(Dimension(f"u{i}", n) for i, n in enumerate(sizes))), weights, conditionals, "s", True)
    result = unit_mixture_term_state(model, bonds_of, payouts, caps, ("A", "B"), XTS, syn.problem().term)
    expected = np.zeros((caps[0] + 1, caps[1] + 1))
    for state in itertools.product(*(range(n) for n in sizes)):
        losses = [0, 0]
        probability = sum(
            weights[k] * math.prod(conditionals[u][k, x] for u, x in enumerate(state)) for k in range(3))
        for u, x in enumerate(state):
            losses[bonds_of[u]] += int(payouts[u][x])
        expected[min(losses[0], caps[0]), min(losses[1], caps[1])] += probability
    grid = np.zeros_like(expected)
    grid[: result.joint.probabilities.shape[0], : result.joint.probabilities.shape[1]] = result.joint.probabilities
    assert grid == pytest.approx(expected, abs=1e-14)


def test_the_sobol_mapping_sends_each_interval_to_its_state() -> None:
    mapping = LossMapping(sampler(), None)
    assert mapping.dimension == 1 + len(syn.SIZES) and mapping.truncation_probability == 0.0
    points, expected = [], []
    for regime, state in itertools.product(range(2), syn.STATES):
        low = sum(syn.WEIGHTS[:regime])
        row = [low + syn.WEIGHTS[regime] / 2]
        for unit, level in enumerate(state):
            probabilities = syn.CONDITIONALS[unit][regime]
            row.append(sum(probabilities[:level]) + probabilities[level] / 2)
        points.append(row)
        expected.append(syn.oracle_losses(state))
    first, second = mapping(np.array(points))
    assert list(zip(first.tolist(), second.tolist())) == expected


def test_regime_strata_use_the_model_weights_and_draw_within_the_regime() -> None:
    bound = _Bound(RegimeStrata(), sampler())
    assert bound.weights == syn.WEIGHTS and bound.names == ("regime=0", "regime=1")
    for regime in (0, 1):
        draws = sampler().model.sample_given_regime(regime, 100_000, np.random.default_rng(8))
        for unit, size in enumerate(syn.SIZES):
            frequency = np.bincount(draws[:, unit], minlength=size) / len(draws)
            expected = np.array(syn.CONDITIONALS[unit][regime])
            assert np.all(np.abs(frequency - expected) < 6 * np.sqrt(expected * (1 - expected) / len(draws)))


def test_importance_log_ratio_uses_whole_state_probabilities() -> None:
    base, proposal = sampler(), build_sampler(units_model("p", (0.4, 0.6)), XTS)

    class Fixed:
        def sample(self, count, rng):
            return ALL

    source = type("S", (), {"model": Fixed(), "losses": staticmethod(base.losses)})()
    _, ratio = _unit_draw(source, len(ALL), np.random.default_rng(0), base, proposal)
    q = [sum(w * math.prod(syn.CONDITIONALS[u][k][x] for u, x in enumerate(s)) for k, w in enumerate((0.4, 0.6)))
         for s in syn.STATES]
    assert ratio == pytest.approx(np.log(np.array(q) / syn.exact_probabilities()), rel=1e-10)


def test_importance_counts_and_weight_bound() -> None:
    result = estimate("importance", samples=2000)
    assert result.access.model_probabilities_computed == result.access.proposal_probabilities_computed == 2000
    assert result.details.largest_weight <= 10.0


@pytest.mark.parametrize("changes", [
    {"weights": [1.0, 0.0]}, {"caps": [7, 4]}, {"unit_bond": [0, 1, 1, 0]},
    {"payouts": [[0, 2, 6], [0, 3], [0, 1, 4], [0, 4]]},
])
def test_an_incompatible_importance_proposal_is_rejected(changes) -> None:
    proposal = build_sampler({**units_model("p"), **changes}, XTS)
    with pytest.raises(EngineValidationError):
        ImportanceEstimator(proposal, 0.1, 0).estimate(
            sampler(), syn.bonds(), THRESHOLD, samples=10, root_seed=1, replicate=0, problem_id="x")


def test_a_proposal_that_is_zero_where_the_model_is_not_is_refused_with_the_reason() -> None:
    conditionals = units_model("p")["conditionals"]
    conditionals[0][1] = [1.0, 0.0, 0.0]  # the model gives these levels positive probability in this regime
    proposal = build_sampler({**units_model("p"), "conditionals": conditionals}, XTS)
    with pytest.raises(EngineValidationError, match="zero probability exactly where the model has zero"):
        estimator("importance").__class__(proposal, 0.1, 0).estimate(
            sampler(), syn.bonds(), THRESHOLD, samples=10, root_seed=1, replicate=0, problem_id="x")


def test_regime_strata_need_a_units_model() -> None:
    from fixtures.synthetic_run_specs import table_model

    with pytest.raises(EngineValidationError):
        _Bound(RegimeStrata(), build_sampler(table_model(), XTS))
    assert isinstance(estimator("stratified"), StratifiedEstimator)


@pytest.mark.parametrize("kind", ["monte_carlo", "scrambled_sobol", "stratified", "importance", "tensor_train"])
def test_every_method_is_unbiased_on_the_units_model(kind) -> None:
    runs = [estimate(kind, samples=2048, replicate=i, seed=20261251) for i in range(200)]
    for target in TargetId:
        exact = syn.oracle_target(target, syn.exact_probabilities())
        values = np.array([r.target(target).estimate for r in runs])
        spread = values.std(ddof=1)
        t = (values.mean() - exact) / (spread / math.sqrt(len(values)))
        assert abs(t) <= 4, (kind, target.value, t)


# ---------- tensor-train pipeline ----------

def test_training_comes_out_of_the_allowance() -> None:
    result = estimate("tensor_train", samples=1000)
    training = result.training_access.model_probabilities_computed
    assert 0 < training == result.details.training_queries < 1000
    assert result.samples_drawn == result.access.model_probabilities_computed == 1000 - training


def test_an_allowance_too_small_for_construction_fails() -> None:
    needed = estimate("tensor_train", samples=1000).details.training_queries
    with pytest.raises(BudgetExceededError):
        estimate("tensor_train", samples=needed)
    assert estimate("tensor_train", samples=needed + 1).samples_drawn == 1


def test_replicates_do_not_share_one_tensor_train() -> None:
    hashes = {estimate("tensor_train", replicate=i).details.proposal_hash for i in range(3)}
    assert len(hashes) == 3


def test_construction_never_takes_the_whole_allowance() -> None:
    needed = estimate("tensor_train", samples=1000).details.training_queries
    for allowance in (needed, needed + 1, needed + 7):
        if allowance == needed:
            with pytest.raises(BudgetExceededError):
                estimate("tensor_train", samples=allowance)
        else:
            run = estimate("tensor_train", samples=allowance)
            assert run.samples_drawn >= 1 and run.details.training_queries + run.samples_drawn == allowance


def test_each_replicate_builds_its_own_tensor_train_with_the_derived_seed() -> None:
    pipeline = estimator("tensor_train")
    runs = [estimate("tensor_train", replicate=i) for i in range(3)]
    for number, run in enumerate(runs):
        seed = int(SeedManager(3).generator(SEED_STREAM, number).integers(0, 2**63))
        problem = syn.problem()
        proposal = build_proposal(problem, pipeline._settings(1023), seed)
        by_hand = TensorTrainEstimator(proposal, 0.1).estimate(
            problem, syn.bonds(), THRESHOLD, samples=1024 - proposal.training_queries, root_seed=3,
            replicate=number, problem_id="synthetic-units-test")
        assert [t.estimate for t in run.targets] == [t.estimate for t in by_hand.targets]
    assert len({r.details.proposal_hash for r in runs}) == 3
    assert len({r.configuration_hash for r in runs}) == 1
    assert combine_replicates(runs).replicates == 3


def test_runs_with_different_allowances_cannot_be_combined() -> None:
    with pytest.raises(EngineValidationError):
        combine_replicates([estimate("tensor_train", samples=1000), estimate("tensor_train", replicate=1)])


def test_the_tensor_train_needs_a_units_model_and_two_replicates() -> None:
    from fixtures.synthetic_run_specs import shock_model
    from fixtures.synthetic_units import spec

    with pytest.raises(EngineValidationError, match="units"):
        parse_spec(spec("tensor_train", model=shock_model()))
    with pytest.raises(EngineValidationError):
        parse_spec(spec("tensor_train", replicates=1))
    with pytest.raises(EngineValidationError):
        TensorTrainPipeline(2, 1e-12, 1, 0.0, None, 0.0)

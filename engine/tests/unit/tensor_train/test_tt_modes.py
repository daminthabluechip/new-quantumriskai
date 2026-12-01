"""The two modes and the diagnostic."""

import dataclasses
import math

import numpy as np
import pytest

from fixtures import synthetic_tensor_train as syn
from quantumrisk.analytics.intervals import BoundedCounts, Estimand, bounded_hit_interval
from quantumrisk.analytics.results import MetricsReport
from quantumrisk.analytics.targets import TargetId, definition_of
from quantumrisk.core import EngineValidationError, SeedManager
from quantumrisk.engines.classical.replicates import combine_replicates
from quantumrisk.engines.quantum_inspired.contraction import (
    approximate_loss_distribution,
    direct_contraction,
)
from quantumrisk.engines.quantum_inspired.diagnostics import fidelity
from quantumrisk.engines.quantum_inspired.estimator import TensorTrainEstimator
from quantumrisk.models.state_models import TableStateModel

THRESHOLD = syn.money(syn.THRESHOLD)


def run(prop, prob=None, samples=3_000, alpha=0.25, seed=7, replicate=0, threshold=THRESHOLD):
    return TensorTrainEstimator(prop, alpha).estimate(
        syn.problem() if prob is None else prob, syn.bonds(), threshold, samples=samples, root_seed=seed,
        replicate=replicate, problem_id=syn.PROBLEM,
    )


# ------------------------------------------------------------------ direct contraction

@pytest.mark.parametrize("rank", [1, 2, 8])
def test_direct_mode_equals_listing_every_state_under_q(rank) -> None:
    prop = syn.proposal(max_rank=rank)
    q = syn.dense_q(prop)
    result = direct_contraction(prop, syn.problem(), syn.bonds(), THRESHOLD)
    for entry in result.targets:
        assert entry.approximate_value == pytest.approx(syn.oracle_target(entry.target, q), rel=1e-9, abs=1e-13)


def test_the_approximate_loss_table_matches_the_oracle() -> None:
    prop = syn.proposal(syn.problem(syn.random_table()), max_rank=3)
    expected = np.zeros((syn.CAPS[0] + 1, syn.CAPS[1] + 1))
    for state, probability in zip(syn.STATES, syn.dense_q(prop)):
        expected[syn.oracle_losses(state)] += probability
    table = approximate_loss_distribution(prop, syn.problem(syn.random_table()))
    assert table == pytest.approx(expected, abs=1e-12)
    assert table.sum() == pytest.approx(1.0, abs=1e-12)


def test_direct_mode_is_biased_at_low_rank() -> None:
    result = direct_contraction(syn.proposal(max_rank=1), syn.problem(), syn.bonds(), THRESHOLD)
    exact = syn.oracle_target(TargetId.EXCEEDANCE, syn.exact_probabilities())
    assert abs(result.targets[2].approximate_value - exact) > 0.2 * exact


def test_direct_mode_is_labelled_and_is_not_an_exact_report() -> None:
    result = direct_contraction(syn.proposal(), syn.problem(), syn.bonds(), THRESHOLD)
    assert "APPROXIMATION" in result.warning and "no error bound" in result.warning
    assert not isinstance(result, MetricsReport)
    names = {f.name for f in dataclasses.fields(result)} | {f.name for f in dataclasses.fields(result.targets[0])}
    assert not any("interval" in n or "error" in n or "status" == n for n in names)
    assert result.synthetic and result.model_status == "candidate"


def test_direct_mode_without_a_threshold_leaves_r3_and_r4_empty() -> None:
    result = direct_contraction(syn.proposal(), syn.problem(), syn.bonds(), None)
    assert [t.approximate_value is None for t in result.targets] == [False, False, True, True, False]


def test_direct_mode_refuses_a_tilted_proposal() -> None:
    with pytest.raises(EngineValidationError, match="tilted"):
        direct_contraction(syn.proposal(tail_boost=5.0, tail_level=8), syn.problem(), syn.bonds(), THRESHOLD)


def test_a_tilted_q_is_far_from_p_so_only_reweighting_accepts_it() -> None:
    prop = syn.proposal(tail_boost=50.0, tail_level=8)
    assert 0.5 * np.abs(syn.dense_q(prop) - syn.exact_probabilities()).sum() > 0.05
    with pytest.raises(EngineValidationError):
        direct_contraction(prop, syn.problem(), syn.bonds(), THRESHOLD)
    assert run(prop).details.tilted


def test_a_proposal_cannot_be_used_for_another_problem() -> None:
    prop = syn.proposal()
    other = syn.problem(unit_bond=(0, 1, 1, 0))
    with pytest.raises(EngineValidationError, match="different problem"):
        direct_contraction(prop, other, syn.bonds(), THRESHOLD)
    with pytest.raises(EngineValidationError, match="different problem"):
        run(prop, other)


# ------------------------------------------------------------------ reweighted estimator

def test_weights_and_estimates_follow_the_mixture_formula() -> None:
    prop = syn.proposal(max_rank=1)  # a poor proposal, so p and q differ clearly
    spy = syn.SpyModel()
    prob = syn.problem(spy)
    spy.asked.clear()
    result = run(prop, prob, samples=2_000, alpha=0.25)
    states = [tuple(int(v) for v in row) for row in np.vstack(spy.asked)]
    q = dict(zip(syn.STATES, syn.dense_q(prop)))
    weights = [syn.oracle_mixture_probability(s) / (0.25 * syn.oracle_mixture_probability(s) + 0.75 * q[s])
               for s in states]
    for entry in result.targets:
        terms = [syn.oracle_value(entry.target, s) * w for s, w in zip(states, weights)]
        mean = math.fsum(terms) / len(terms)
        deviation = math.sqrt(sum((t - mean) ** 2 for t in terms) / (len(terms) - 1) / len(terms))
        assert entry.estimate == pytest.approx(mean, rel=1e-9, abs=1e-14)
        assert entry.standard_error == pytest.approx(deviation, rel=1e-9, abs=1e-14)
    assert result.details.largest_weight == pytest.approx(max(weights), rel=1e-9)
    assert result.details.mean_weight == pytest.approx(sum(weights) / len(weights), rel=1e-9)
    assert result.details.effective_sample_size == pytest.approx(
        sum(weights) ** 2 / sum(w * w for w in weights), rel=1e-9)
    assert result.details.largest_weight <= result.details.weight_bound == 4.0
    assert result.details.estimator_type == "unbiased"


def test_weight_one_means_every_draw_comes_from_the_model() -> None:
    spy = syn.SpyModel()
    result = run(syn.proposal(max_rank=1), syn.problem(spy), alpha=1.0)
    assert spy.sampled == 3_000
    assert result.details.largest_weight == result.details.mean_weight == 1.0


def test_the_model_supplies_about_the_defensive_share_of_draws() -> None:
    spy = syn.SpyModel()
    run(syn.proposal(), syn.problem(spy), samples=20_000, alpha=0.25)
    assert abs(spy.sampled / 20_000 - 0.25) < 6 * math.sqrt(0.25 * 0.75 / 20_000)


def test_one_inference_query_per_draw_and_no_new_training_query() -> None:
    prop = syn.proposal()
    spy = syn.SpyModel()
    result = run(prop, syn.problem(spy), samples=1_234)
    assert spy.evaluations == result.probability_model_evaluations == 1_234
    assert result.access.model_probabilities_computed == result.access.proposal_probabilities_computed == 1_234
    assert result.access.histories_drawn == result.samples_drawn == 1_234
    assert result.training_access.model_probabilities_computed == 0
    assert result.details.training_queries == prop.training_queries


@pytest.mark.parametrize("alpha", [0.0, -0.1, 1.5, float("nan")])
def test_the_defensive_weight_must_be_above_zero_and_at_most_one(alpha) -> None:
    with pytest.raises(EngineValidationError):
        TensorTrainEstimator(syn.proposal(), alpha)


def test_each_interval_uses_the_bound_s_over_alpha() -> None:
    prop = syn.proposal()
    spy = syn.SpyModel()
    prob = syn.problem(spy)
    result = run(prop, prob, alpha=0.25)
    states = [tuple(int(v) for v in row) for row in np.vstack(spy.asked)]
    largest = {TargetId.EXPECTED_LOSS: 12, TargetId.JOINT_ATTACHMENT: 1, TargetId.EXCEEDANCE: 1,
               TargetId.STOP_LOSS: 6, TargetId.BOTH_EXHAUSTED: 1}
    for entry in result.targets:
        hits = sum(syn.oracle_value(entry.target, s) != 0 and syn.oracle_mixture_probability(s) > 0 for s in states)
        estimand = Estimand(entry.target, syn.bonds(), syn.PROBLEM,
                            THRESHOLD if definition_of(entry.target).uses_threshold else None)
        expected = bounded_hit_interval(
            BoundedCounts(hits, 0, len(states)), estimand, largest[entry.target] / 0.25, 0.95)
        assert (entry.interval.ci_lower, entry.interval.ci_upper) == pytest.approx((expected.ci_lower, expected.ci_upper))


@pytest.mark.parametrize("alpha", [1.0, 0.9])
def test_with_no_hits_the_interval_still_reflects_the_bound(alpha) -> None:
    r5 = run(syn.proposal(max_rank=1), samples=2, alpha=alpha, seed=3).target(TargetId.BOTH_EXHAUSTED)
    assert r5.estimate == 0.0 and r5.standard_error == 0.0
    assert r5.interval.ci_lower == 0.0
    # B * upper Clopper-Pearson limit for 0 of 2, with B = 1 / alpha
    assert r5.interval.ci_upper == pytest.approx((1 - 0.025**0.5) / alpha, rel=1e-9)


def test_one_draw_has_no_standard_error_and_a_missing_threshold_leaves_gaps() -> None:
    single = run(syn.proposal(), samples=1)
    assert all(t.standard_error is None for t in single.targets)
    without = run(syn.proposal(), threshold=None)
    assert [t.estimate is None for t in without.targets] == [False, False, True, True, False]


def test_replicates_use_their_own_streams_and_combine_with_e3() -> None:
    prop = syn.proposal()
    runs = [run(prop, replicate=i) for i in range(4)]
    assert len({r.target(TargetId.EXPECTED_LOSS).estimate for r in runs}) == 4
    combined = combine_replicates(runs)
    assert combined.replicates == 4 and combined.samples_drawn == 12_000
    r1 = combined.target(TargetId.EXPECTED_LOSS)
    values = [r.target(TargetId.EXPECTED_LOSS).estimate for r in runs]
    assert r1.estimate == pytest.approx(sum(values) / 4)
    assert r1.interval.ci_lower < r1.estimate < r1.interval.ci_upper


def test_a_replicate_asks_about_different_states() -> None:
    prop = syn.proposal()
    asked = []
    for replicate in (0, 1):
        spy = syn.SpyModel()
        run(prop, syn.problem(spy), samples=500, replicate=replicate)
        asked.append(np.vstack(spy.asked))
    assert not np.array_equal(asked[0], asked[1])


def test_runs_with_different_proposals_cannot_be_combined() -> None:
    with pytest.raises(EngineValidationError):
        combine_replicates([run(syn.proposal(max_rank=1), replicate=0), run(syn.proposal(), replicate=1)])


def test_the_run_is_labelled_synthetic_and_candidate() -> None:
    result = run(syn.proposal())
    assert result.synthetic and result.model_status == "candidate" and result.estimator == "tensor_train"
    assert "not the ADB model" in result.assumptions[0]


def test_bond_names_and_losses_are_checked() -> None:
    with pytest.raises(EngineValidationError):
        run(syn.proposal(syn.problem(names=("A", "C"))), syn.problem(names=("A", "C")))


# ------------------------------------------------------------------ diagnostic

def test_diagnostic_values_match_the_oracle() -> None:
    prop = syn.proposal(max_rank=1)
    report = fidelity(prop, syn.problem(), syn.bonds(), THRESHOLD, 8)
    p, q = syn.exact_probabilities(), syn.dense_q(prop)
    assert report.total_variation == pytest.approx(0.5 * np.abs(p - q).sum())
    assert report.kl_divergence == pytest.approx(sum(a * math.log(a / b) for a, b in zip(p, q)))
    tail = [i for i, s in enumerate(syn.STATES) if sum(syn.oracle_losses(s)) >= 8]
    assert report.tail_probability_under_model == pytest.approx(p[tail].sum())
    assert report.tail_probability_under_approximation == pytest.approx(q[tail].sum())
    for row in report.targets:
        exact, approximate = syn.oracle_target(row.target, p), syn.oracle_target(row.target, q)
        assert row.under_model == pytest.approx(exact)
        assert row.under_approximation == pytest.approx(approximate)
        assert row.relative_error == pytest.approx(abs(approximate - exact) / exact, abs=1e-9)
    assert report.states == len(syn.STATES) and "Not an efficiency result" in report.label


def test_diagnostic_flags_training_that_costs_more_than_listing_every_state() -> None:
    report = fidelity(syn.proposal(), syn.problem(), syn.bonds(), THRESHOLD, 8)
    assert report.cost_exceeds_enumeration is True
    assert report.queries_per_state == report.training_queries / report.states > 1


def test_diagnostic_does_not_flag_cheap_training() -> None:
    prop = syn.proposal(max_rank=1, sweeps=0)
    report = fidelity(prop, syn.problem(), syn.bonds(), THRESHOLD, 8)
    assert prop.training_queries < report.states
    assert report.cost_exceeds_enumeration is False


def two_state_problem():
    table = np.zeros(syn.SIZES)
    table[0, 0, 0, 0], table[2, 1, 2, 1] = 0.9, 0.1
    return syn.problem(TableStateModel(syn.space(), table, "synthetic two states", True))


def test_construction_can_miss_a_whole_region_without_any_warning() -> None:
    # Rank 2 can hold this model exactly, but TT-cross only knows the entries it happened to sample.
    prob = two_state_problem()
    missed = fidelity(syn.proposal(prob, max_rank=2, sweeps=1, seed=0), prob, syn.bonds(), THRESHOLD, 8)
    assert missed.probability_missed == pytest.approx(0.1)
    assert math.isinf(missed.kl_divergence)
    found = fidelity(syn.proposal(prob, max_rank=2, sweeps=1, seed=6), prob, syn.bonds(), THRESHOLD, 8)
    assert found.probability_missed == 0.0 and found.total_variation < 1e-10


def test_reweighting_stays_correct_when_the_proposal_misses_a_region() -> None:
    prob = two_state_problem()
    prop = syn.proposal(prob, max_rank=2, sweeps=1, seed=0)
    direct = direct_contraction(prop, prob, syn.bonds(), THRESHOLD)
    assert direct.targets[4].approximate_value == pytest.approx(0.0, abs=1e-12)  # true value is 0.1
    estimate = run(prop, prob, samples=40_000, alpha=0.25).target(TargetId.BOTH_EXHAUSTED)
    assert abs(estimate.estimate - 0.1) < 6 * estimate.standard_error
    assert estimate.interval.ci_lower <= 0.1 <= estimate.interval.ci_upper


def test_diagnostic_needs_a_threshold_and_refuses_a_tilt() -> None:
    with pytest.raises(EngineValidationError):
        fidelity(syn.proposal(), syn.problem(), syn.bonds(), None, 8)
    with pytest.raises(EngineValidationError):
        fidelity(syn.proposal(tail_boost=5.0, tail_level=8), syn.problem(), syn.bonds(), THRESHOLD, 8)

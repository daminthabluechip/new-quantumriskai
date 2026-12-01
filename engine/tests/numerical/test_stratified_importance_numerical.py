"""E10 against enumeration, independent likelihoods and SciPy (test plan §3). SYNTHETIC models."""

import itertools
import math

import numpy as np
import pytest
from scipy import stats

from fixtures.synthetic_exact import bond_pair, money
from fixtures.synthetic_e10 import (
    case_b_proposal,
    importance,
    mixed_proposal,
    run,
    stratified,
    syn_2_strata,
    syn_5_proposal,
)
from fixtures.synthetic_monte_carlo import mixed_sampler, syn_2, syn_5
from fixtures.synthetic_sobol import counting_sampler
from quantumrisk.analytics import TargetId
from quantumrisk.core import SeedManager
from quantumrisk.engines.classical.importance import _log_ratio, effective_sample_size, mixture_weights
from quantumrisk.engines.classical.stratified import CountStrata, _Bound, _open_stratum_cdf

R1, R2, R3, R4, R5 = TargetId


def values_of(a: int, b: int, threshold: int, principals: tuple) -> dict:
    return {R1: a + b, R2: int(a > 0 and b > 0), R3: int(a + b > threshold), R4: max(a + b - threshold, 0),
            R5: int((a, b) == principals)}


def syn_2_by_stratum() -> list:
    """For each stratum of SYN-2: its weight and (losses, conditional probability) pairs."""
    table = np.array([[50, 10, 5], [10, 8, 2], [5, 6, 4]]) / 100
    result = []
    for i, a in enumerate((0, 40, 100)):
        weight = math.fsum(table[i].tolist())
        result.append((weight, [((a, b), table[i, j] / weight) for j, b in enumerate((0, 25, 60))]))
    return result


# ---------- stratified variance by enumerating every possible sample ----------

def test_every_possible_stratified_sample_gives_the_exact_mean_and_the_f_s4_variance(monkeypatch) -> None:
    sampler, bonds, threshold, exact = syn_2()
    strata = syn_2_by_stratum()
    per_stratum = 2
    choices = [list(itertools.product(cells, repeat=per_stratum)) for _, cells in strata]
    current: list = []

    def prescribed(self, stratum, count, rng):
        assert count == per_stratum
        pairs = [losses for losses, _ in current[stratum]]
        return np.array([a for a, _ in pairs]), np.array([b for _, b in pairs])

    monkeypatch.setattr(_Bound, "draw", prescribed)
    # Equal scores of 2 draws each: force the allocation (2, 2, 2).
    monkeypatch.setattr("quantumrisk.engines.classical.stratified.allocate", lambda total, scores, minimum: (2, 2, 2))
    estimator = stratified(syn_2_strata())
    probabilities, estimates, squared_errors = [], {t: [] for t in TargetId}, {t: [] for t in TargetId}
    for combination in itertools.product(*choices):
        current[:] = combination
        probabilities.append(math.prod(p for sample in combination for _, p in sample))
        result = run(estimator, sampler, bonds, threshold, samples=6)
        for target in TargetId:
            estimates[target].append(result.target(target).estimate)
            squared_errors[target].append(result.target(target).standard_error ** 2)
    weights = np.array(probabilities)
    assert len(weights) == 729 and weights.sum() == pytest.approx(1.0)
    for target, truth in zip(TargetId, exact):
        formula = 0.0
        for weight, cells in strata:
            values = np.array([values_of(a, b, 100, (100, 60))[target] for (a, b), _ in cells], dtype=float)
            p = np.array([q for _, q in cells])
            formula += weight**2 * (p @ values**2 - (p @ values) ** 2) / per_stratum
        got = np.array(estimates[target])
        mean = float(weights @ got)
        assert mean == pytest.approx(truth, rel=1e-12)  # unbiased
        assert float(weights @ (got - mean) ** 2) == pytest.approx(formula, rel=1e-10)  # F-S4
        assert float(weights @ np.array(squared_errors[target])) == pytest.approx(formula, rel=1e-10)


def test_exact_proportional_allocation_never_has_more_variance_than_plain_monte_carlo() -> None:
    strata = syn_2_by_stratum()
    for target in TargetId:
        means, within = [], []
        for _, cells in strata:
            values = np.array([values_of(a, b, 100, (100, 60))[target] for (a, b), _ in cells], dtype=float)
            p = np.array([q for _, q in cells])
            means.append(float(p @ values))
            within.append(float(p @ values**2 - (p @ values) ** 2))
        weights = np.array([w for w, _ in strata])
        proportional = float(weights @ within)  # times 1/n
        plain = proportional + float(weights @ (np.array(means) - weights @ means) ** 2)  # law of total variance
        assert proportional <= plain + 1e-15


# ---------- strata ----------

def test_cell_stratum_weights_are_the_exact_row_sums() -> None:
    sampler, _, _, _ = syn_2()
    bound = _Bound(syn_2_strata(), sampler)
    assert bound.weights == pytest.approx([w for w, _ in syn_2_by_stratum()], abs=1e-15)
    for stratum, loss in enumerate((0, 40, 100)):
        first, _ = bound.draw(stratum, 2000, SeedManager(3).generator("s", stratum))
        assert set(first.tolist()) == {loss}


@pytest.mark.parametrize("kind", ["first", "second", "shared"])
@pytest.mark.parametrize("top", [1, 3, 8])
def test_count_stratum_weights_are_poisson_with_an_exact_open_tail(kind: str, top: int) -> None:
    sampler = counting_sampler(0.7, 1.1, 0.4)
    mean = {"shared": 0.7, "first": 1.1, "second": 0.4}[kind]
    weights = _Bound(CountStrata(kind, top), sampler).weights
    assert len(weights) == top + 1
    np.testing.assert_allclose(weights[:-1], stats.poisson.pmf(np.arange(top), mean), rtol=1e-12)
    assert weights[-1] == pytest.approx(stats.poisson.sf(top - 1, mean), rel=1e-10)
    assert math.fsum(weights) == pytest.approx(1.0, abs=1e-12)


@pytest.mark.parametrize(("mean", "top"), [(0.1, 1), (0.1, 5), (3.0, 1), (3.0, 10), (40.0, 5), (40.0, 60)])
def test_the_open_stratum_follows_the_conditional_poisson_without_a_cap(mean: float, top: int) -> None:
    cumulative = _open_stratum_cdf(mean, top)
    counts = np.arange(top, top + cumulative.size)
    expected = (stats.poisson.sf(top - 1, mean) - stats.poisson.sf(counts, mean)) / stats.poisson.sf(top - 1, mean)
    np.testing.assert_allclose(cumulative, expected, rtol=0, atol=1e-9)
    assert cumulative[-1] == pytest.approx(1.0, abs=1e-14) and cumulative.size > 3


@pytest.mark.parametrize("kind", ["first", "second", "shared"])
def test_draws_land_in_their_stratum_and_the_open_one_goes_beyond_top(kind: str) -> None:
    sampler = counting_sampler(2.0, 2.0, 2.0)
    bound = _Bound(CountStrata(kind, 3), sampler)
    for stratum in range(4):
        first, second = bound.draw(stratum, 4000, SeedManager(4).generator(kind, stratum))
        shared = first // 100
        counts = {"shared": shared, "first": first - 100 * shared, "second": second - 1000 * shared}[kind]
        if stratum < 3:
            assert set(counts.tolist()) == {stratum}
        else:
            assert counts.min() == 3 and counts.max() >= 6


# ---------- importance weights ----------

def history_probability(sampler, draw, position: int) -> float:
    """Likelihood of one whole history, computed directly from the model's tables."""
    means = dict(zip(("first", "second"), sampler.model.own_means), shared=sampler.model.shared_mean)
    probability = 1.0
    for kind, mean in means.items():
        n = int(draw.counts[kind][position])
        probability *= math.exp(-mean) * mean**n / math.factorial(n)
    tables = {"first": sampler.first_amount.pmf.probabilities, "second": sampler.second_amount.pmf.probabilities,
              "shared": sampler.shared_table()[0].ravel()}
    for kind, table in tables.items():
        owners, chosen = draw.events[kind]
        for index in chosen[owners == position]:
            probability *= float(table[index])
    return probability


@pytest.mark.parametrize("alpha", [0.0, 0.1, 0.5, 1.0])
@pytest.mark.parametrize("source", ["model", "proposal"])
def test_shock_weights_equal_the_ratio_of_whole_history_likelihoods(alpha: float, source: str) -> None:
    base, proposal = mixed_sampler(), mixed_proposal()
    drawer = base if source == "model" else proposal
    draw = drawer.draw(300, SeedManager(11).generator("weights", source))
    weights = mixture_weights(_log_ratio(draw, base, proposal, 300), alpha)
    for position in range(300):
        p, q = history_probability(base, draw, position), history_probability(proposal, draw, position)
        assert weights[position] == pytest.approx(p / (alpha * p + (1 - alpha) * q), rel=1e-10), position
    if alpha > 0:
        assert weights.max() <= 1 / alpha * (1 + 1e-12)


def test_extreme_likelihood_ratios_stay_finite_and_within_the_bound() -> None:
    ratios = np.array([-2000.0, -50.0, 0.0, 50.0, 2000.0])
    weights = mixture_weights(ratios, 0.2)
    assert np.all(np.isfinite(weights)) and weights[0] == pytest.approx(5.0) and weights[-1] == 0.0
    assert mixture_weights(ratios, 1.0).tolist() == [1.0] * 5


def table_draws(base, proposal, alpha, samples, seed, replicate):
    """Redo the table estimator's draws in the test, with its own weight formula p / q_alpha."""
    p = base.state.joint.probabilities.ravel()
    mixture = alpha * p + (1 - alpha) * proposal.state.joint.probabilities.ravel()
    u = SeedManager(seed).generator("importance", replicate).random(samples)
    cells = np.minimum(np.searchsorted(np.cumsum(mixture), u, side="right"), np.flatnonzero(mixture)[-1])
    rows, columns = np.divmod(cells, base.state.joint.probabilities.shape[1])
    return rows, columns, p[cells] / mixture[cells]


@pytest.mark.parametrize("alpha", [0.0, 0.1, 0.7])
def test_table_estimates_standard_errors_and_diagnostics_by_plain_python(alpha: float) -> None:
    sampler, bonds, threshold, _ = syn_5()
    result = run(importance(syn_5_proposal(), alpha), sampler, bonds, threshold, samples=3000, root_seed=8, replicate=2)
    first, second, weights = table_draws(sampler, syn_5_proposal(), alpha, 3000, 8, 2)
    for target in TargetId:
        terms = [values_of(int(a), int(b), 100, (100, 100))[target] * float(w) for a, b, w in zip(first, second, weights)]
        mean = math.fsum(terms) / 3000
        error = math.sqrt(math.fsum((t - mean) ** 2 for t in terms) / 2999 / 3000)
        got = result.target(target)
        assert got.estimate == pytest.approx(mean, rel=1e-12), target
        assert got.standard_error == pytest.approx(error, rel=1e-9), target
    details = result.details
    assert details.largest_weight == pytest.approx(float(weights.max()))
    assert details.mean_weight == pytest.approx(float(weights.mean()), rel=1e-12)
    assert details.effective_sample_size == pytest.approx(
        math.fsum(weights.tolist()) ** 2 / math.fsum((weights**2).tolist()), rel=1e-12)


def test_batches_give_the_same_standard_error_as_one_pass() -> None:
    sampler, bonds, threshold, _ = syn_5()
    result = run(importance(syn_5_proposal(), 0.1), sampler, bonds, threshold, samples=230_001, root_seed=8)
    first, second, weights = table_draws(sampler, syn_5_proposal(), 0.1, 230_001, 8, 0)
    terms = (first + second).astype(float) * weights
    assert result.target(R1).estimate == pytest.approx(float(terms.mean()), rel=1e-12)
    assert result.target(R1).standard_error == pytest.approx(float(terms.std(ddof=1)) / math.sqrt(terms.size), rel=1e-9)


@pytest.mark.parametrize("alpha", [0.0, 0.5, 1.0])
def test_a_proposal_equal_to_a_table_model_gives_unit_weights_and_plain_averages(alpha: float) -> None:
    sampler, bonds, threshold, _ = syn_2()
    result = run(importance(sampler, alpha), sampler, bonds, threshold, samples=4000, root_seed=5, replicate=1)
    first, second = sampler.sample(4000, SeedManager(5).generator("importance", 1))
    assert result.target(R1).estimate == pytest.approx(float((first + second).mean()), rel=1e-12)
    assert result.target(R3).estimate == pytest.approx(float((first + second > 100).mean()), rel=1e-12)
    assert result.details.largest_weight == pytest.approx(1.0) and result.details.mean_weight == pytest.approx(1.0)
    assert result.details.effective_sample_size == pytest.approx(4000.0)


def test_a_shock_run_drawn_entirely_from_the_model_has_unit_weights() -> None:
    result = run(importance(mixed_proposal(), 1.0), mixed_sampler(), bond_pair(7, 5), money(4), samples=2000)
    assert result.details.largest_weight == 1.0 and result.details.effective_sample_size == pytest.approx(2000.0)
    rng = SeedManager(1).generator("importance", 0)
    rng.random(2000)  # the draws that choose the mixture component
    first, second = mixed_sampler().sample(2000, rng)
    assert result.target(R1).estimate == pytest.approx(float((first + second).mean()), rel=1e-12)


def test_shock_weights_average_close_to_one_and_stay_within_the_bound() -> None:
    result = run(importance(case_b_proposal(), 0.25), __import__(
        "fixtures.synthetic_monte_carlo", fromlist=["x"]).case_b_sampler(), bond_pair(10, 10), money(10), samples=200_000)
    assert result.details.mean_weight == pytest.approx(1.0, abs=0.01)
    assert result.details.largest_weight <= 4.0 and result.details.weight_bound == 4.0


@pytest.mark.parametrize(("weights", "expected"), [([1, 1, 1, 1], 4.0), ([2.5] * 7, 7.0), ([1, 0, 0, 0], 1.0),
                                                   ([3, 1], 1.6), ([1, 2, 3], 36 / 14)])
def test_effective_sample_size_by_hand(weights, expected: float) -> None:
    assert effective_sample_size(weights) == pytest.approx(expected, rel=1e-15)

"""E10 boundaries, checked through what a finished run reports and estimates. SYNTHETIC models."""

import math

import pytest

from fixtures.synthetic_e10 import importance, run, stratified, syn_2_strata
from fixtures.synthetic_exact import bond_pair, linked, money, paying, shock
from fixtures.synthetic_monte_carlo import mixed_sampler, syn_2, table_sampler
from quantumrisk.analytics import TargetId
from quantumrisk.engines.classical.stratified import CountStrata


@pytest.mark.parametrize("top", [1, 2, 6])
def test_the_weights_a_run_reports_cover_all_the_probability(top: int) -> None:
    result = run(stratified(CountStrata("shared", top)), mixed_sampler(), bond_pair(7, 5), None, samples=500)
    assert math.fsum(result.details.weights) == pytest.approx(1.0, abs=1e-12)
    assert result.details.weights[-1] == pytest.approx(1 - math.fsum(result.details.weights[:-1]), abs=1e-12)


@pytest.mark.parametrize("minimum", [2, 25, 180, 200])
def test_no_stratum_in_a_finished_run_has_fewer_draws_than_the_minimum(minimum: int) -> None:
    sampler, bonds, threshold, _ = syn_2()
    result = run(stratified(syn_2_strata(), minimum=minimum), sampler, bonds, threshold, samples=600)
    assert min(result.details.allocation) >= minimum and sum(result.details.allocation) == 600


def one_unit_model(payouts: dict):
    """Only shared events; each pays both bonds (1, 1) or (3, 3) with the given probabilities."""
    nothing = paying({0: 1.0})
    return mixed_sampler(
        model=shock(0.8, 0.0, 0.0), first_amount=nothing, second_amount=nothing,
        shared_amounts=linked({(1, 1): payouts[1], (3, 3): payouts[3]}), caps=(money(100), money(100)),
    )


def exact_standard_error(model_p1: float, proposal_p1: float, samples: int) -> float:
    """True standard error of the weighted estimate, by enumerating the number of events and their payouts.

    Events: Poisson(0.8) in both. An event pays 1 to each bond with the given chance, otherwise 3 to each.
    """
    first_moment = second_moment = 0.0
    for events in range(60):
        base = math.exp(-0.8) * 0.8**events / math.factorial(events)
        for ones in range(events + 1):
            ways = math.comb(events, ones)
            q = base * ways * proposal_p1**ones * (1 - proposal_p1) ** (events - ones)
            weight = (model_p1 / proposal_p1) ** ones * ((1 - model_p1) / (1 - proposal_p1)) ** (events - ones)
            term = 2 * (ones + 3 * (events - ones)) * weight
            first_moment += q * term
            second_moment += q * term * term
    assert first_moment == pytest.approx(2 * 0.8 * (model_p1 + 3 * (1 - model_p1)), rel=1e-9)  # unbiased
    return math.sqrt((second_moment - first_moment**2) / samples)


def test_a_proposal_that_only_changes_payout_chances_is_still_unbiased() -> None:
    # Same event rates, a different payout mix: only the payout part of the weight can correct it.
    model, proposal = one_unit_model({1: 0.9, 3: 0.1}), one_unit_model({1: 0.6, 3: 0.4})
    result = run(importance(proposal, 0.0), model, bond_pair(100, 100), None, samples=200_000, root_seed=31)
    truth = 2 * 0.8 * (0.9 * 1 + 0.1 * 3)  # events x expected payout per event, to both bonds
    error = exact_standard_error(0.9, 0.6, 200_000)
    uncorrected = 2 * 0.8 * (0.6 * 1 + 0.4 * 3)  # the answer if payout chances were left out of the weight
    assert abs(uncorrected - truth) > 50 * error
    assert abs(result.target(TargetId.EXPECTED_LOSS).estimate - truth) < 5 * error


def test_a_poor_proposal_can_report_an_error_far_too_small_while_diagnostics_look_healthy() -> None:
    """A documented LIMITATION (formula reference F-S7), shown with a fixed seed; not a desired behaviour."""
    model, proposal = one_unit_model({1: 0.9, 3: 0.1}), one_unit_model({1: 0.1, 3: 0.9})
    result = run(importance(proposal, 0.0), model, bond_pair(100, 100), None, samples=200_000, root_seed=31)
    reported = result.target(TargetId.EXPECTED_LOSS).standard_error
    assert exact_standard_error(0.9, 0.1, 200_000) > 5 * reported
    assert result.details.effective_sample_size > 1000
    assert result.details.mean_weight == pytest.approx(1.0, abs=0.02)


def test_an_unlabelled_model_with_a_synthetic_proposal_gives_a_synthetic_result() -> None:
    uniform = [[0.25, 0.25], [0.25, 0.25]]
    model = table_sampler([0, 1], [0, 1], uniform, synthetic=False)
    for flag in (True, False):
        proposal = table_sampler([0, 1], [0, 1], uniform, synthetic=flag)
        result = run(importance(proposal, 0.5), model, bond_pair(1, 1), None, samples=10)
        assert result.synthetic is flag

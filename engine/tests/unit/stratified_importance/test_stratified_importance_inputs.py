"""E10 allocation, support, intervals, validation and labels (test plan §3). SYNTHETIC models."""

import dataclasses
import inspect
import itertools
import math

import numpy as np
import pytest

from fixtures.synthetic_e10 import (
    NEYMAN,
    PROPORTIONAL,
    case_b_proposal,
    importance,
    mixed_proposal,
    run,
    stratified,
    syn_2_strata,
    syn_5_proposal,
)
from fixtures.synthetic_exact import bond_pair, linked, money, paying, shock
from fixtures.synthetic_monte_carlo import PROBLEM, case_b_sampler, mixed_sampler, syn_2, syn_5, table_sampler
from quantumrisk.analytics import TargetId
from quantumrisk.analytics.intervals import (
    BoundedCounts,
    Estimand,
    IntervalMethod,
    IntervalStatus,
    ReplicateEstimates,
    bounded_hit_interval,
    replicate_interval,
)
from quantumrisk.core import EngineValidationError, Estimator, UnitMismatchError
from quantumrisk.engines.classical.importance import ImportanceEstimator, effective_sample_size
from quantumrisk.engines.classical.replicates import combine_replicates
from quantumrisk.engines.classical.stratified import (
    Allocation,
    CellStrata,
    CountStrata,
    StratifiedEstimator,
    _Bound,
    allocate,
)

R1, R2, R3, R4, R5 = TargetId
BAD = (EngineValidationError, UnitMismatchError)


def syn_2_run(estimator=None, **changes):
    sampler, bonds, threshold, _ = syn_2()
    return run(estimator or stratified(syn_2_strata()), sampler, bonds, threshold, **changes)


# ---------- allocation ----------

@pytest.mark.parametrize("total", [6, 7, 100, 1001, 999_999])
@pytest.mark.parametrize("scores", [(0.65, 0.2, 0.15), (0.999, 0.0005, 0.0005), (1.0, 0.0, 0.0), (1, 1, 1)])
def test_allocation_uses_the_budget_exactly_and_respects_the_minimum(total: int, scores) -> None:
    counts = allocate(total, scores, 2)
    assert sum(counts) == total and min(counts) >= 2


def test_proportional_when_the_minimum_does_not_bind() -> None:
    assert allocate(1000, (0.65, 0.2, 0.15), 2) == (650, 200, 150)
    assert allocate(10, (1, 1, 1), 2) == (4, 3, 3)


def test_small_shares_get_exactly_the_minimum_and_the_rest_stays_proportional() -> None:
    # 990 left for two strata: 990*0.600/0.999 = 594.59 and 990*0.399/0.999 = 395.41; the larger remainder rounds up.
    assert allocate(1000, (0.6, 0.399, 0.001), 10) == (595, 395, 10)


def test_zero_scores_get_only_the_minimum() -> None:
    assert allocate(100, (0.0, 3.0, 0.0), 5) == (5, 90, 5)


@pytest.mark.parametrize("arguments", [(5, (1, 1, 1), 2), (10, (), 2), (10, (0, 0), 2), (10, (-1, 2), 2),
                                       (10, (float("nan"), 1), 2), (10, (1, 1), 0)])
def test_invalid_allocations(arguments) -> None:
    with pytest.raises(EngineValidationError):
        allocate(*arguments)


def test_the_run_uses_proportional_counts_and_reports_them() -> None:
    result = syn_2_run(samples=1000)
    assert result.details.allocation == (650, 200, 150) and result.samples_drawn == 1000
    assert result.details.weights == pytest.approx((0.65, 0.20, 0.15))
    assert result.details.stratum_names == ("label=0", "label=1", "label=2")
    assert (result.details.used_allocation, result.details.fell_back, result.details.pilot_samples) == (
        PROPORTIONAL, False, 0)


def spy_draws(monkeypatch) -> list:
    original, calls = _Bound.draw, []

    def recording(self, stratum, count, rng):
        losses = original(self, stratum, count, rng)
        calls.append((stratum, losses))
        return losses

    monkeypatch.setattr(_Bound, "draw", recording)
    return calls


def test_the_pilot_is_counted_in_the_budget_and_thrown_away(monkeypatch) -> None:
    calls = spy_draws(monkeypatch)
    result = syn_2_run(stratified(syn_2_strata(), NEYMAN, 2, R1, 100), samples=2000)
    assert [c[1][0].size for c in calls[:3]] == [100, 100, 100]
    assert tuple(c[1][0].size for c in calls[3:]) == result.details.allocation
    assert result.details.pilot_samples == 300 and sum(result.details.allocation) == 1700
    assert result.samples_drawn == 2000 == sum(c[1][0].size for c in calls)
    # The estimate uses only the draws made after the pilot.
    expected = sum(w * float((a + b).mean()) for w, (_, (a, b)) in zip(result.details.weights, calls[3:]))
    assert result.target(R1).estimate == pytest.approx(expected, rel=1e-12)


def test_neyman_allocation_follows_weight_times_spread(monkeypatch) -> None:
    calls = spy_draws(monkeypatch)
    result = syn_2_run(stratified(syn_2_strata(), NEYMAN, 2, R1, 500), samples=20_000)
    scores = [w * float(np.std(a + b, ddof=1)) for w, (_, (a, b)) in zip(result.details.weights, calls[:3])]
    assert result.details.allocation == allocate(18_500, scores, 2)
    assert result.details.used_allocation is NEYMAN and not result.details.fell_back


def test_neyman_with_a_blind_pilot_falls_back_and_says_so() -> None:
    result = syn_2_run(stratified(syn_2_strata(), NEYMAN, 2, R5, 2), samples=500, root_seed=3)
    constant_target = run(stratified(syn_2_strata(), NEYMAN, 2, R3, 5), syn_2()[0], syn_2()[1], money(160), samples=500)
    assert constant_target.details.fell_back is True
    assert constant_target.details.used_allocation is PROPORTIONAL
    assert constant_target.details.requested_allocation is NEYMAN
    assert constant_target.details.allocation == allocate(485, constant_target.details.weights, 2)
    assert result.details.requested_allocation is NEYMAN


def test_a_budget_that_cannot_cover_pilot_and_minimum_is_rejected() -> None:
    with pytest.raises(EngineValidationError, match="pilot"):
        syn_2_run(stratified(syn_2_strata(), NEYMAN, 2, R1, 100), samples=305)
    with pytest.raises(EngineValidationError, match="at least"):
        syn_2_run(stratified(syn_2_strata(), minimum=10), samples=29)


def test_stratified_arithmetic_by_plain_python(monkeypatch) -> None:
    calls = spy_draws(monkeypatch)
    result = syn_2_run(samples=777)
    for target, f in [(R1, lambda a, b: a + b), (R4, lambda a, b: max(a + b - 100, 0)),
                      (R2, lambda a, b: int(a > 0 and b > 0))]:
        mean_parts, variance_parts = [], []
        for weight, (_, (first, second)) in zip(result.details.weights, calls):
            values = [f(a, b) for a, b in zip(first.tolist(), second.tolist())]
            mean = sum(values) / len(values)
            mean_parts.append(weight * mean)
            variance_parts.append(weight**2 * sum((v - mean) ** 2 for v in values) / (len(values) - 1) / len(values))
        assert result.target(target).estimate == pytest.approx(math.fsum(mean_parts), rel=1e-12)
        assert result.target(target).standard_error == pytest.approx(math.sqrt(math.fsum(variance_parts)), rel=1e-10)


def test_zero_probability_strata_get_no_draws() -> None:
    sampler = mixed_sampler(model=shock(0.0, 0.5, 0.3))
    result = run(stratified(CountStrata("shared", 3)), sampler, bond_pair(7, 5), None, samples=100)
    assert result.details.stratum_names == ("shared=0",) and result.details.allocation == (100,)


# ---------- support ----------

def hole(*cells):
    """SYN-5's grid with the proposal probability of the named (loss A, loss B) cells set to 0."""
    table = np.full((2, 2), 0.25)
    for a, b in cells:
        table[a // 100, b // 100] = 0.0
    return table_sampler([0, 100], [0, 100], table / table.sum(), source="synthetic proposal")


@pytest.mark.parametrize("missing", [(100, 100), (100, 0), (0, 100)])
def test_a_proposal_that_is_zero_where_a_target_needs_it_is_rejected_naming_the_target(missing) -> None:
    sampler, bonds, threshold, _ = syn_5()
    with pytest.raises(EngineValidationError, match="expected_loss"):
        run(importance(hole(missing), 0.0), sampler, bonds, threshold)


def test_without_a_threshold_the_check_still_covers_the_remaining_targets() -> None:
    sampler, bonds, _, _ = syn_5()
    with pytest.raises(EngineValidationError, match="proposal is zero"):
        run(importance(hole((100, 100)), 0.0), sampler, bonds, None)


def test_a_proposal_may_omit_cells_that_no_target_needs() -> None:
    sampler, bonds, threshold, _ = syn_5()
    result = run(importance(hole((0, 0)), 0.0), sampler, bonds, threshold, samples=2000)
    assert result.target(R1).estimate > 0 and result.details.mean_weight < 0.5


def test_a_defensive_weight_covers_any_hole() -> None:
    sampler, bonds, threshold, _ = syn_5()
    run(importance(hole((100, 100)), 0.1), sampler, bonds, threshold, samples=100)


@pytest.mark.parametrize(
    "proposal",
    [lambda: mixed_proposal(model=shock(0.0, 0.8, 0.6)), lambda: mixed_proposal(model=shock(0.9, 0.0, 0.6)),
     lambda: mixed_proposal(first_amount=paying({1: 1.0})),
     lambda: mixed_proposal(first_amount=paying({1: 0.5, 4: 0.5})),
     lambda: mixed_proposal(first_amount=paying({1: 1.0, 3: 0.0})),
     lambda: mixed_proposal(second_amount=paying({3: 1.0})),
     lambda: mixed_proposal(shared_amounts=linked({(2, 1): 0.5, (4, 4): 0.5})),
     lambda: mixed_proposal(shared_amounts=linked({(2, 1): 0.2, (4, 3): 0.6, (0, 2): 0.2})),
     lambda: mixed_proposal(caps=(money(8), money(5))),
     lambda: table_sampler([0, 1], [0, 1], np.full((2, 2), 0.25))],
    ids=["no shared", "no own", "fewer payouts", "other payouts", "zero payout", "second payout", "shared zeros",
         "shared values", "caps", "table for shock"],
)
def test_incompatible_shock_proposals_are_rejected(proposal) -> None:
    with pytest.raises(EngineValidationError, match="proposal"):
        run(importance(proposal(), 0.25), mixed_sampler(), bond_pair(7, 5), None)


def test_a_table_proposal_must_use_the_same_grid() -> None:
    sampler, bonds, threshold, _ = syn_5()
    with pytest.raises(EngineValidationError, match="grid"):
        run(importance(table_sampler([0, 99], [0, 100], np.full((2, 2), 0.25)), 0.5), sampler, bonds, threshold)


# ---------- intervals ----------

def test_one_stratified_run_has_no_interval() -> None:
    result = syn_2_run()
    assert all(t.interval is None and t.standard_error is not None for t in result.targets)


@pytest.mark.parametrize("alpha", [0.1, 0.5])
def test_the_importance_interval_is_the_bounded_one_with_b_equal_to_sf_over_alpha(alpha: float) -> None:
    sampler, bonds, threshold, _ = syn_5()
    result = run(importance(syn_5_proposal(), alpha), sampler, bonds, threshold, samples=500)
    for target, s_f in zip(TargetId, (200, 1, 1, 100, 1)):
        interval = result.target(target).interval
        assert interval.method is IntervalMethod.BOUNDED_HIT
        assert interval.status is IntervalStatus.COMPUTED and interval.width > 0
    r1 = result.target(R1).interval
    hits = r1.nonzero_count
    expected = bounded_hit_interval(BoundedCounts(hits, 0, 500), r1.estimand, 200 / alpha)
    assert (r1.ci_lower, r1.ci_upper) == (expected.ci_lower, expected.ci_upper)


def test_no_hits_still_give_a_bound_with_positive_width() -> None:
    sampler, bonds, threshold, _ = syn_5()
    result = run(importance(sampler, 0.25), sampler, bonds, threshold, samples=20, root_seed=2)
    rare = result.target(R5)
    assert rare.estimate == 0.0 and rare.interval.ci_upper > 0.5  # wide: B = 4 with 20 draws
    expected = min(4 * (1 - 0.025 ** (1 / 20)), 1.0)
    assert rare.interval.ci_upper == pytest.approx(expected, rel=1e-10)


def test_without_a_defensive_weight_there_is_no_single_run_interval() -> None:
    sampler, bonds, threshold, _ = syn_5()
    result = run(importance(syn_5_proposal(), 0.0), sampler, bonds, threshold, samples=100)
    assert all(t.interval is None for t in result.targets)
    assert result.details.weight_bound is None


def test_binomial_intervals_are_never_used() -> None:
    sampler, bonds, threshold, _ = syn_5()
    runs = [run(importance(syn_5_proposal(), 0.25), sampler, bonds, threshold, samples=300, replicate=i)
            for i in range(3)]
    methods = {t.interval.method for r in runs for t in r.targets}
    methods |= {t.interval.method for t in combine_replicates(runs).targets}
    assert methods == {IntervalMethod.BOUNDED_HIT, IntervalMethod.STUDENT_T_REPLICATE}


@pytest.mark.parametrize("kind", ["stratified", "importance"])
@pytest.mark.parametrize("level", [0.90, 0.99])
def test_the_combined_interval_is_e3s_replicate_interval(kind: str, level: float) -> None:
    sampler, bonds, threshold, _ = syn_2()
    estimator = stratified(syn_2_strata()) if kind == "stratified" else importance(sampler, 0.5)
    runs = [run(estimator, sampler, bonds, threshold, samples=200, root_seed=4, replicate=i) for i in range(5)]
    result = combine_replicates(runs, level)
    assert (result.replicates, result.samples_drawn, result.confidence_level) == (5, 1000, level)
    for target in TargetId:
        values = tuple(r.target(target).estimate for r in runs)
        data = ReplicateEstimates(values, tuple((4, (kind, i)) for i in range(5)),
                                  (runs[0].configuration_hash,) * 5)
        expected = replicate_interval(data, Estimand(target, bonds, PROBLEM, threshold if target in (R3, R4) else None),
                                      level)
        got = result.target(target)
        assert (got.interval.ci_lower, got.interval.ci_upper) == (expected.ci_lower, expected.ci_upper)
        assert got.estimate == pytest.approx(math.fsum(values) / 5, rel=1e-14)


def test_combining_needs_two_distinct_matching_runs() -> None:
    a = syn_2_run(replicate=0)
    for bad in ([], [a], None, [a, "run"]):
        with pytest.raises(EngineValidationError, match="two"):
            combine_replicates(bad)
    with pytest.raises(EngineValidationError, match="same \\(root_seed, key\\)"):
        combine_replicates([a, a])
    with pytest.raises(EngineValidationError, match="different configurations"):
        combine_replicates([a, syn_2_run(samples=1001, replicate=1)])


def test_without_a_threshold_r3_and_r4_have_no_value() -> None:
    sampler, bonds, _, _ = syn_2()
    for estimator in (stratified(syn_2_strata()), importance(sampler, 0.5)):
        runs = [run(estimator, sampler, bonds, None, samples=100, replicate=i) for i in range(2)]
        combined = combine_replicates(runs)
        for target in (R3, R4):
            assert runs[0].target(target).estimate is None and combined.target(target).interval is None


# ---------- validation ----------

@pytest.mark.parametrize(
    "build",
    [lambda: CountStrata("third", 2), lambda: CountStrata("shared", 0), lambda: CountStrata("shared", 2001),
     lambda: CellStrata(np.zeros((2, 2))), lambda: CellStrata(np.zeros(4, dtype=int)),
     lambda: StratifiedEstimator("strata", PROPORTIONAL, 2, None, None),
     lambda: StratifiedEstimator(syn_2_strata(), "proportional", 2, None, None),
     lambda: stratified(syn_2_strata(), minimum=1),
     lambda: stratified(syn_2_strata(), NEYMAN, 2, None, 10),
     lambda: stratified(syn_2_strata(), NEYMAN, 2, R1, None),
     lambda: stratified(syn_2_strata(), NEYMAN, 2, R1, 1),
     lambda: stratified(syn_2_strata(), PROPORTIONAL, 2, R1, None),
     lambda: stratified(syn_2_strata(), PROPORTIONAL, 2, None, 10),
     lambda: ImportanceEstimator(None, 0.5, 0), lambda: ImportanceEstimator(syn_5_proposal(), -0.1, 0),
     lambda: ImportanceEstimator(syn_5_proposal(), 1.1, 0), lambda: ImportanceEstimator(syn_5_proposal(), 0.5, -1),
     lambda: ImportanceEstimator(syn_5_proposal(), 0.5, 1.5), lambda: ImportanceEstimator(syn_5_proposal(), 0.5, 0, 95),
     lambda: effective_sample_size([]), lambda: effective_sample_size([0, 0]), lambda: effective_sample_size([-1, 2])],
)
def test_invalid_settings(build) -> None:
    with pytest.raises(BAD):
        build()


def test_strata_must_fit_the_model() -> None:
    sampler, bonds, threshold, _ = syn_2()
    for estimator, model, pair in [
        (stratified(CountStrata("shared", 2)), sampler, bonds),
        (stratified(syn_2_strata()), mixed_sampler(), bond_pair(7, 5)),
        (stratified(CellStrata(np.zeros((3, 3), dtype=int))), sampler, bonds),
    ]:
        with pytest.raises(BAD):
            run(estimator, model, pair, None)
    with pytest.raises(EngineValidationError, match="threshold"):
        run(stratified(syn_2_strata(), NEYMAN, 2, R3, 5), sampler, bonds, None, samples=100)


@pytest.mark.parametrize("changes", [{"samples": 0}, {"samples": 10.0}, {"replicate": -1}, {"root_seed": -1},
                                     {"problem_id": ""}])
def test_invalid_run_settings(changes) -> None:
    for estimator in (stratified(syn_2_strata()), importance(syn_2()[0], 0.5)):
        with pytest.raises(BAD):
            syn_2_run(estimator, **changes)


def test_settings_have_no_default_and_both_implement_the_shared_interface() -> None:
    for owner, names in [(StratifiedEstimator, ("strata", "allocation", "minimum_per_stratum", "neyman_target",
                                                "pilot_per_stratum")),
                         (ImportanceEstimator, ("proposal", "defensive_weight", "proposal_tuning_samples"))]:
        for name in names:
            assert inspect.signature(owner).parameters[name].default is inspect.Parameter.empty, name
        shared = list(inspect.signature(Estimator.estimate).parameters)
        assert list(inspect.signature(owner.estimate).parameters) == shared
    for estimator, name in [(stratified(syn_2_strata()), "stratified"), (importance(syn_5_proposal()), "importance")]:
        assert isinstance(estimator, Estimator) and estimator.name == name


# ---------- labels and hashes ----------

@pytest.mark.parametrize("flags", list(itertools.product((True, False), repeat=2)))
def test_importance_is_synthetic_if_the_model_or_the_proposal_is(flags) -> None:
    def table(flag, source):
        return table_sampler([0, 1], [0, 1], np.full((2, 2), 0.25), source=source, synthetic=flag)

    result = run(importance(table(flags[1], "q label"), 0.5), table(flags[0], "p label"), bond_pair(1, 1), None,
                 samples=10)
    assert result.synthetic is any(flags)
    assert "p label" in result.source and "q label" in result.source


def test_importance_records_its_type_proposal_and_declared_tuning_cost() -> None:
    result = run(importance(syn_5_proposal(), 0.2, tuning=12_345), *syn_5()[:3])
    details = result.details
    assert (details.estimator_type, details.defensive_weight, details.weight_bound) == ("unbiased", 0.2, 5.0)
    assert details.declared_proposal_tuning_samples == 12_345
    assert details.proposal_hash == syn_5_proposal().model_hash
    assert (result.model_status, result.probability_model_evaluations) == ("candidate", 0)


def test_stratified_hash_ignores_the_seed_and_changes_with_the_settings() -> None:
    base = syn_2_run().configuration_hash
    assert base == syn_2_run(root_seed=77, replicate=4).configuration_hash
    other_labels = syn_2_strata().labels.copy()
    other_labels[100] = 1
    variants = [
        syn_2_run(stratified(CellStrata(other_labels))), syn_2_run(stratified(syn_2_strata(), minimum=3)),
        syn_2_run(stratified(syn_2_strata(), NEYMAN, 2, R1, 10)),
        syn_2_run(stratified(syn_2_strata(), NEYMAN, 2, R4, 10)),
        syn_2_run(stratified(syn_2_strata(), NEYMAN, 2, R1, 11)),
        syn_2_run(samples=1001), syn_2_run(problem_id="x"),
    ]
    hashes = [v.configuration_hash for v in variants]
    assert len({base, *hashes}) == len(hashes) + 1


def test_count_strata_hash_changes_with_the_count_and_top() -> None:
    hashes = {run(stratified(CountStrata(k, top)), mixed_sampler(), bond_pair(7, 5), None, samples=100).configuration_hash
              for k in ("shared", "first") for top in (1, 2)}
    assert len(hashes) == 4


def test_importance_hash_ignores_the_seed_and_changes_with_the_settings() -> None:
    sampler, bonds, threshold, _ = syn_5()
    def digest(estimator=None, **changes):
        return run(estimator or importance(syn_5_proposal(), 0.2), sampler, bonds, threshold, samples=50, **changes
                   ).configuration_hash

    base = digest()
    assert base == digest(root_seed=3, replicate=9)
    variants = [digest(importance(sampler, 0.2)), digest(importance(syn_5_proposal(), 0.3)),
                digest(importance(syn_5_proposal(), 0.2, tuning=1)),
                digest(importance(syn_5_proposal(), 0.2, level=0.9)), digest(problem_id="x")]
    assert len({base, *variants}) == len(variants) + 1


def test_results_are_immutable() -> None:
    result = syn_2_run()
    with pytest.raises(dataclasses.FrozenInstanceError):
        result.synthetic = False  # type: ignore[misc]
    with pytest.raises(dataclasses.FrozenInstanceError):
        result.details.fell_back = True  # type: ignore[misc]
    with pytest.raises(ValueError):
        syn_2_strata().labels[0, 0] = 5

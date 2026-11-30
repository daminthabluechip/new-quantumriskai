"""E8 deterministic behaviour, exact arithmetic, intervals, validation and labels. SYNTHETIC models."""

import dataclasses
import inspect
import itertools
import math
import statistics

import numpy as np
import pytest

from fixtures.synthetic_contracts import XTS, XTS_CENT
from fixtures.synthetic_exact import NAMES, TERM, bond_pair, build, linked, money, paying, shock
from fixtures.synthetic_monte_carlo import (
    CP,
    HOEFFDING,
    PROBLEM,
    STUDENT,
    WILSON,
    case_b_sampler,
    estimator,
    mixed_sampler,
    run,
    syn_1,
    syn_2,
    syn_5,
    table_sampler,
)
from quantumrisk.analytics import TargetId
from quantumrisk.analytics.intervals import IntervalMethod, IntervalStatus, replicate_interval, Estimand
from quantumrisk.core import (
    Duration,
    EngineValidationError,
    Estimator,
    JointPMF,
    Money,
    SeedManager,
    UnitMismatchError,
)
from quantumrisk.engines.classical import monte_carlo as mc_module
from quantumrisk.engines.classical.monte_carlo import EstimateStatus, MonteCarloEstimator, replicate_estimates
from quantumrisk.engines.classical.samplers import (
    CombinedLossSampler,
    ShockLossSampler,
    TableLossSampler,
    inverse_cdf,
)
from quantumrisk.models.term_state.joint_losses import term_state_from_joint

R1, R2, R3, R4, R5 = TargetId
BAD = (EngineValidationError, UnitMismatchError)


def rng(key="t", seed=7):
    return SeedManager(seed).generator(key)


# ---------- inverse CDF and deterministic sampling ----------

def test_inverse_cdf_never_picks_a_zero_probability_entry() -> None:
    cumulative = np.cumsum([0.0, 0.25, 0.0, 0.75, 0.0])
    uniforms = np.array([0.0, 0.2499999, 0.25, 0.9999999999999999, 1.0])
    assert inverse_cdf(cumulative, uniforms).tolist() == [1, 1, 3, 3, 3]


def test_inverse_cdf_with_a_total_just_below_one() -> None:
    cumulative = np.array([0.5, 1.0 - 4e-16, 1.0 - 4e-16])
    assert inverse_cdf(cumulative, np.array([0.5, 1.0 - 1e-17, 0.9999999999999999])).tolist() == [1, 1, 1]


def test_inverse_cdf_uses_greater_than_on_exact_boundaries() -> None:
    cumulative = np.cumsum([0.25, 0.25, 0.5])
    assert inverse_cdf(cumulative, np.array([0.0, 0.25, 0.5, 0.75])).tolist() == [0, 1, 2, 2]


def test_a_certain_table_cell_is_always_drawn() -> None:
    sampler = table_sampler([0, 3, 9], [0, 4], [[0.0, 0.0], [0.0, 1.0], [0.0, 0.0]])
    first, second = sampler.sample(500, rng())
    assert set(first.tolist()) == {3} and set(second.tolist()) == {4}


def test_zero_rates_give_zero_losses() -> None:
    sampler = mixed_sampler(model=shock(0.0, 0.0, 0.0))
    first, second = sampler.sample(1000, rng())
    assert not first.any() and not second.any()


def test_certain_payouts_are_multiples_and_are_capped() -> None:
    each = paying({3: 1.0})
    sampler = ShockLossSampler(shock(0.0, 4.0, 0.0), NAMES, each, each, linked({(0, 0): 1.0}), (money(10), money(10)))
    first, second = sampler.sample(4000, rng())
    assert set(first.tolist()) == {0, 3, 6, 9, 10} and not second.any()


def test_shared_events_use_one_draw_for_both_bonds() -> None:
    nothing = paying({0: 1.0})
    sampler = ShockLossSampler(shock(1.5, 0.0, 0.0), NAMES, nothing, nothing, linked({(1, 0): 0.5, (0, 1): 0.5}),
                               (money(1000), money(1000)))
    first, second = sampler.sample(3000, rng())
    # Each shared event pays exactly 1 in total, so the two losses add up to the number of shared events.
    totals = first + second
    assert abs(totals.mean() - 1.5) < 0.1 and abs(totals.var() - 1.5) < 0.2


def test_own_rates_belong_to_their_own_bonds() -> None:
    sampler = ShockLossSampler(shock(0.0, 3.0, 0.0), NAMES, paying({1: 1.0}), paying({1: 1.0}),
                               linked({(0, 0): 1.0}), (money(100), money(100)))
    first, second = sampler.sample(3000, rng())
    assert abs(first.mean() - 3.0) < 0.2 and not second.any() and first.var() > 2.0


# ---------- exact arithmetic and budget ----------

def spy_on(monkeypatch, cls) -> list:
    original = cls.sample
    batches: list = []

    def recording(self, count, generator):
        losses = original(self, count, generator)
        batches.append(losses)
        return losses

    monkeypatch.setattr(cls, "sample", recording)
    return batches


@pytest.mark.parametrize("samples", [1, 2, 999, 100_000, 100_001, 250_000])
def test_the_budget_is_met_exactly_across_batches(monkeypatch, samples: int) -> None:
    sampler, bonds, threshold, _ = syn_2()
    batches = spy_on(monkeypatch, TableLossSampler)
    result = run(sampler, bonds, threshold, samples=samples)
    assert sum(b[0].size for b in batches) == samples == result.samples_drawn
    assert all(b[0].size <= 100_000 for b in batches)
    assert result.probability_model_evaluations == 0


@pytest.mark.parametrize("samples", [1, 7, 150_003])
def test_estimates_equal_plain_python_arithmetic_on_the_drawn_losses(monkeypatch, samples: int) -> None:
    sampler, bonds, threshold, _ = syn_2()
    batches = spy_on(monkeypatch, TableLossSampler)
    result = run(sampler, bonds, threshold, samples=samples)
    first = [v for b in batches for v in b[0].tolist()]
    second = [v for b in batches for v in b[1].tolist()]
    pairs = list(zip(first, second))
    values = {
        R1: [a + b for a, b in pairs], R2: [int(a > 0 and b > 0) for a, b in pairs],
        R3: [int(a + b > 100) for a, b in pairs], R4: [max(a + b - 100, 0) for a, b in pairs],
        R5: [int(a == 100 and b == 60) for a, b in pairs],
    }
    for target, data in values.items():
        got = result.target(target)
        assert got.estimate == sum(data) / samples
        assert got.hits == (sum(data) if target in (R2, R3, R5) else None)
        if samples > 1 and len(set(data)) > 1:
            assert got.standard_error == pytest.approx(statistics.stdev(data) / math.sqrt(samples), rel=1e-12)
        else:
            assert got.standard_error is None


def test_large_losses_do_not_overflow_the_sums(monkeypatch) -> None:
    each = paying({100_000: 1.0})
    cap = 10**8
    sampler = ShockLossSampler(shock(0.0, 200.0, 200.0), NAMES, each, each, linked({(0, 0): 1.0}),
                               (money(cap), money(cap)))
    batches = spy_on(monkeypatch, ShockLossSampler)
    result = run(sampler, bond_pair(cap, cap), money(0), samples=10_000)
    totals = [a + b for a, b in zip(batches[0][0].tolist(), batches[0][1].tolist())]
    assert sum(v * v for v in totals) > 2**63  # the sum of squares really exceeds 64 bits
    assert result.target(R1).standard_error == pytest.approx(statistics.stdev(totals) / math.sqrt(10_000), rel=1e-12)


def test_names_in_a_different_order_from_the_bonds_are_matched() -> None:
    sampler, bonds, threshold, _ = syn_2()
    swapped = bond_pair(60, 100, ("B", "A"))
    a, b = run(sampler, bonds, threshold, samples=5000), run(sampler, swapped, threshold, samples=5000)
    assert [e.estimate for e in a.targets] == [e.estimate for e in b.targets]


# ---------- intervals ----------

@pytest.mark.parametrize("probability", [CP, WILSON])
@pytest.mark.parametrize("amount", [STUDENT, HOEFFDING])
@pytest.mark.parametrize("level", [0.90, 0.95])
def test_the_named_methods_are_used_for_every_target(probability, amount, level) -> None:
    sampler, bonds, threshold, _ = syn_2()
    result = run(sampler, bonds, threshold, samples=3000, probability=probability, amount=amount, level=level)
    for target in TargetId:
        interval = result.target(target).interval
        expected = probability if target in (R2, R3, R5) else amount
        assert (interval.method, interval.confidence_level) == (expected, level)
        assert interval.status is IntervalStatus.COMPUTED and interval.width > 0
        assert interval.estimand.problem_id == PROBLEM and interval.n == 3000
        assert interval.ci_lower <= result.target(target).estimate <= interval.ci_upper


@pytest.mark.parametrize(("target", "bound"), [(R1, 160), (R4, 60)])
def test_hoeffding_uses_the_largest_feasible_value_as_its_bound(target, bound: int) -> None:
    sampler, bonds, threshold, _ = syn_2()
    interval = run(sampler, bonds, threshold, samples=1_000_000, amount=HOEFFDING).target(target).interval
    half = bound * math.sqrt(math.log(2 / 0.05) / (2 * 1_000_000))
    assert interval.width / 2 == pytest.approx(half, rel=1e-9)


def test_no_events_give_bounds_or_say_not_available_never_zero_width() -> None:
    sampler = mixed_sampler(model=shock(0.0, 0.0, 0.0))
    student = run(sampler, bond_pair(7, 5), money(3), samples=50, amount=STUDENT)
    assert student.target(R1).interval.status is IntervalStatus.NOT_AVAILABLE
    for target in (R2, R3, R5):
        assert student.target(target).interval.ci_upper > 0 and student.target(target).standard_error is None
    guaranteed = run(sampler, bond_pair(7, 5), money(3), samples=50, amount=HOEFFDING)
    assert guaranteed.target(R1).interval.ci_upper > 0 and guaranteed.target(R4).interval.ci_upper > 0


@pytest.mark.parametrize("amount", [STUDENT, HOEFFDING])
def test_a_threshold_nothing_can_exceed_gives_zero_and_no_sampling_interval(amount) -> None:
    sampler, bonds, _, _ = syn_2()
    result = run(sampler, bonds, money(160), samples=200, amount=amount)
    for target in (R3, R4):
        got = result.target(target)
        assert got.estimate == 0.0 and got.interval.status is IntervalStatus.NOT_AVAILABLE


def test_without_a_threshold_r3_and_r4_are_not_computed() -> None:
    sampler, bonds, _, _ = syn_2()
    result = run(sampler, bonds, None, samples=100)
    for target in (R3, R4):
        got = result.target(target)
        assert (got.status, got.estimate, got.interval) == (EstimateStatus.NOT_COMPUTED, None, None) and got.reason
    assert result.target(R1).status is EstimateStatus.ESTIMATED
    with pytest.raises(EngineValidationError, match="not computed"):
        replicate_estimates([result], R3)


@pytest.mark.parametrize(
    "build_it",
    [lambda: MonteCarloEstimator(STUDENT, STUDENT), lambda: MonteCarloEstimator(CP, CP),
     lambda: MonteCarloEstimator(CP, IntervalMethod.BOUNDED_HIT),
     lambda: MonteCarloEstimator(IntervalMethod.HOEFFDING, STUDENT),
     lambda: MonteCarloEstimator("clopper_pearson", STUDENT), lambda: MonteCarloEstimator(CP, "student_t_iid"),
     lambda: MonteCarloEstimator("wilson", STUDENT), lambda: MonteCarloEstimator(CP, "hoeffding"),
     lambda: MonteCarloEstimator(CP, STUDENT, 95)],
)
def test_invalid_interval_choices(build_it) -> None:
    with pytest.raises(BAD):
        build_it()


def test_interval_methods_and_the_budget_have_no_default() -> None:
    parameters = inspect.signature(MonteCarloEstimator).parameters
    assert parameters["probability_interval"].default is inspect.Parameter.empty
    assert parameters["amount_interval"].default is inspect.Parameter.empty
    estimate = inspect.signature(MonteCarloEstimator.estimate).parameters
    for name in ("threshold", "samples", "root_seed", "replicate", "problem_id"):
        assert estimate[name].default is inspect.Parameter.empty, name


def test_the_estimator_implements_the_shared_interface() -> None:
    assert isinstance(estimator(), Estimator) and estimator().name == "monte_carlo"
    shared = list(inspect.signature(Estimator.estimate).parameters)
    assert list(inspect.signature(MonteCarloEstimator.estimate).parameters) == shared


# ---------- validation ----------

@pytest.mark.parametrize(
    "changes",
    [{"samples": 0}, {"samples": 1.5}, {"samples": True}, {"samples": 10**9 + 1}, {"replicate": -1},
     {"root_seed": -1}, {"root_seed": 1.5}, {"problem_id": ""}],
)
def test_invalid_run_settings(changes) -> None:
    sampler, bonds, threshold, _ = syn_2()
    with pytest.raises(BAD):
        run(sampler, bonds, threshold, **changes)


def test_invalid_models_and_bonds() -> None:
    sampler, bonds, threshold, _ = syn_2()
    for arguments in [(sampler.state, bonds, threshold), (sampler, bond_pair(100, 60, ("A", "C")), threshold),
                      (sampler, bond_pair(99, 60), threshold), (sampler, bonds, 100),
                      (sampler, bonds, Money(1, XTS_CENT))]:
        with pytest.raises(BAD):
            run(*arguments)


@pytest.mark.parametrize("omitted", [0.1, 1e-13])
def test_a_table_with_declared_missing_probability_is_rejected(omitted: float) -> None:
    joint = JointPMF((np.array([0, 1]), np.array([0, 1])), np.full((2, 2), (1 - omitted) / 4), NAMES, omitted)
    with pytest.raises(EngineValidationError, match="never rescaled"):
        TableLossSampler(term_state_from_joint(joint, XTS, TERM, "s", True))


def test_a_table_with_undeclared_missing_probability_is_rejected() -> None:
    table = np.full((2, 2), 0.25)
    table[1, 1] -= 5e-13  # not declared; E2 would treat it as missing too
    joint = JointPMF((np.array([0, 1]), np.array([0, 1])), table, NAMES)
    with pytest.raises(EngineValidationError, match="missing"):
        TableLossSampler(term_state_from_joint(joint, XTS, TERM, "s", True))


def test_a_truncated_exact_term_state_cannot_be_sampled() -> None:
    with pytest.raises(EngineValidationError, match="event model itself"):
        TableLossSampler(build("mixed", (2, 2, 2)))


@pytest.mark.parametrize(
    "changes",
    [{"model": None}, {"names": ("A",)}, {"names": ("A", "A")}, {"names": ("A", "C")},
     {"first_amount": paying({1: 1.0}, quantity="other")}, {"shared_amounts": paying({1: 1.0})},
     {"caps": (money(5),)}, {"caps": (money(0), money(5))}, {"caps": (money(5), Money(5, XTS_CENT))},
     {"caps": (Money(2**52 + 1, XTS), money(5))}],
)
def test_invalid_shock_sampler_inputs(changes) -> None:
    with pytest.raises(BAD):
        mixed_sampler(**changes)


def test_invalid_combined_samplers_and_calls() -> None:
    sampler = mixed_sampler()
    other_term = mixed_sampler(model=dataclasses.replace(sampler.model, term=Duration(2)))
    renamed = table_sampler([0, 1], [0, 1], np.full((2, 2), 0.25))
    for arguments in [(sampler, None, sampler.caps), (sampler, other_term, sampler.caps), (sampler, sampler, (money(1),))]:
        with pytest.raises(BAD):
            CombinedLossSampler(*arguments)
    assert renamed.names == NAMES
    for call in (lambda: sampler.sample(0, rng()), lambda: sampler.sample(5, np.random),
                 lambda: renamed.sample(5, None)):
        with pytest.raises(BAD):
            call()


def test_combined_losses_add_the_second_source_then_cap() -> None:
    one = table_sampler([0, 3], [0, 4], [[0.0, 0.0], [0.0, 1.0]])
    two = table_sampler([0, 5], [0, 1], [[0.0, 0.0], [0.0, 1.0]])
    first, second = CombinedLossSampler(one, two, (money(7), money(20))).sample(20, rng())
    assert set(first.tolist()) == {7} and set(second.tolist()) == {5}


# ---------- replicates, labels and hashes ----------

def test_replicates_feed_the_e3_replicate_interval() -> None:
    sampler, bonds, threshold, _ = syn_2()
    runs = [run(sampler, bonds, threshold, samples=500, root_seed=3, replicate=i) for i in range(6)]
    data = replicate_estimates(runs, R1)
    assert data.streams == tuple((3, ("monte_carlo", i)) for i in range(6))
    interval = replicate_interval(data, Estimand(R1, bonds, PROBLEM))
    assert interval.status is IntervalStatus.COMPUTED and interval.n == 6
    with pytest.raises(EngineValidationError, match="same \\(root_seed, key\\)"):
        replicate_estimates([runs[0], runs[0]], R1)
    different = run(sampler, bonds, threshold, samples=501, root_seed=3, replicate=9)
    with pytest.raises(EngineValidationError, match="different configurations"):
        replicate_estimates([runs[0], different], R1)


@pytest.mark.parametrize("flags", list(itertools.product((True, False), repeat=2)))
def test_shock_results_are_synthetic_if_any_input_is(flags) -> None:
    sampler = mixed_sampler(
        model=shock(0.4, 0.5, 0.3, synthetic=flags[0]), first_amount=paying({1: 1.0}, synthetic=flags[1]),
        second_amount=paying({2: 1.0}, synthetic=False), shared_amounts=linked({(1, 1): 1.0}, synthetic=False),
    )
    assert run(sampler, bond_pair(7, 5), None, samples=5).synthetic is any(flags)


def test_labels_are_carried_into_the_result() -> None:
    sampler = table_sampler([0, 1], [0, 1], np.full((2, 2), 0.25), source="label x", synthetic=False)
    result = run(sampler, bond_pair(1, 1), None, samples=5, root_seed=42, replicate=3)
    assert (result.source, result.synthetic, result.term, result.unit) == ("label x", False, TERM, XTS)
    assert (result.root_seed, result.stream_key, result.model_status) == (42, ("monte_carlo", 3), "candidate")
    assert (result.estimator, result.bit_generator, result.engine_version) == ("monte_carlo", "PCG64", "0.1.0")
    assert result.numpy_version == np.__version__ and result.elapsed_seconds >= 0


def test_configuration_hash_ignores_the_seed_and_changes_with_everything_else() -> None:
    sampler, bonds, threshold, _ = syn_2()
    base = run(sampler, bonds, threshold, samples=10).configuration_hash
    assert base == run(sampler, bonds, threshold, samples=10, root_seed=99, replicate=5).configuration_hash
    other_model = table_sampler([0, 40, 100], [0, 25, 60], np.full((3, 3), 1 / 9))
    variants = [
        run(other_model, bonds, threshold, samples=10), run(sampler, bond_pair(100, 61), threshold, samples=10),
        run(sampler, bonds, money(99), samples=10), run(sampler, bonds, None, samples=10),
        run(sampler, bonds, threshold, samples=11), run(sampler, bonds, threshold, samples=10, problem_id="x"),
        run(sampler, bonds, threshold, samples=10, probability=WILSON),
        run(sampler, bonds, threshold, samples=10, amount=HOEFFDING),
        run(sampler, bonds, threshold, samples=10, level=0.9),
    ]
    hashes = [v.configuration_hash for v in variants]
    assert len({base, *hashes}) == len(hashes) + 1


def test_model_hash_changes_with_every_shock_input() -> None:
    base = mixed_sampler().model_hash
    variants = [
        mixed_sampler(model=shock(0.41, 0.5, 0.3)), mixed_sampler(model=shock(0.4, 0.51, 0.3)),
        mixed_sampler(model=shock(0.4, 0.5, 0.3, source="x")),
        mixed_sampler(first_amount=paying({1: 0.5, 3: 0.5})), mixed_sampler(second_amount=paying({3: 1.0})),
        mixed_sampler(shared_amounts=linked({(2, 1): 0.4, (4, 4): 0.4, (0, 2): 0.2})),
        mixed_sampler(caps=(money(8), money(5))),
    ]
    hashes = [v.model_hash for v in variants]
    assert len({base, *hashes}) == len(hashes) + 1
    block = table_sampler([0, 1], [0, 1], np.full((2, 2), 0.25))
    combined = CombinedLossSampler(mixed_sampler(), block, (money(9), money(9)))
    assert combined.model_hash != CombinedLossSampler(mixed_sampler(), block, (money(9), money(8))).model_hash
    assert combined.synthetic and any("ASSUMED independent" in a for a in combined.assumptions)


def test_the_estimator_checks_that_a_sampler_respects_the_principals() -> None:
    sampler, bonds, threshold, _ = syn_2()
    assert mc_module.BATCH_SIZE == 100_000
    with pytest.raises(EngineValidationError, match="must lie in"):
        run(case_b_sampler(), bond_pair(9, 10), None, samples=500)


def test_the_hoeffding_bound_comes_from_the_principals_not_from_the_losses_drawn() -> None:
    # Principals 200 + 100, but this table never loses more than 160: s_f is 300, not the largest loss seen.
    sampler, _, _, _ = syn_2()
    result = run(sampler, bond_pair(200, 100), money(100), samples=100_000, amount=HOEFFDING)
    for target, bound in ((R1, 300), (R4, 200)):
        half = bound * math.sqrt(math.log(2 / 0.05) / (2 * 100_000))
        interval = result.target(target).interval
        assert interval.ci_upper == pytest.approx(result.target(target).estimate + half, rel=1e-12), target


def test_whatever_method_is_accepted_is_the_method_that_gets_used() -> None:
    sampler, bonds, threshold, _ = syn_2()
    for requested in ("clopper_pearson", "wilson", CP, WILSON):
        try:
            mc = MonteCarloEstimator(requested, STUDENT)
        except EngineValidationError:
            continue
        result = mc.estimate(sampler, bonds, threshold, samples=100, root_seed=1, replicate=0, problem_id=PROBLEM)
        assert result.target(R2).interval.method.value == getattr(requested, "value", requested)


@pytest.mark.parametrize(("method", "function"), [(CP, "clopper_pearson_interval"), (WILSON, "wilson_interval")])
def test_probability_intervals_equal_the_named_e3_function_on_the_same_hits(method, function: str) -> None:
    from quantumrisk.analytics import intervals
    from quantumrisk.analytics.intervals import BinomialCounts

    sampler, bonds, threshold, _ = syn_2()
    result = run(sampler, bonds, threshold, samples=700, probability=method)
    for target in (R2, R3, R5):
        got = result.target(target)
        expected = getattr(intervals, function)(BinomialCounts(got.hits, 700), got.interval.estimand)
        assert (got.interval.ci_lower, got.interval.ci_upper) == (expected.ci_lower, expected.ci_upper)

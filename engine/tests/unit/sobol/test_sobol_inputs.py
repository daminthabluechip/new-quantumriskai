"""E9 validation, arithmetic, intervals and labels (test plan §3). SYNTHETIC models."""

import dataclasses
import inspect
import itertools

import numpy as np
import pytest

from fixtures.synthetic_contracts import XTS_CENT
from fixtures.synthetic_exact import bond_pair, linked, money, paying, shock
from fixtures.synthetic_monte_carlo import PROBLEM, mixed_sampler, syn_2, table_sampler
from fixtures.synthetic_sobol import sobol_result, sobol_run
from quantumrisk.analytics import TargetId
from quantumrisk.analytics.intervals import (
    Estimand,
    IntervalMethod,
    IntervalStatus,
    ReplicateEstimates,
    replicate_interval,
)
from quantumrisk.core import EngineValidationError, Estimator, Money, SeedManager, UnitMismatchError
from quantumrisk.engines.classical import sobol as module
from quantumrisk.engines.classical.sobol import (
    LossMapping,
    ScrambledSobolEstimator,
    SobolRun,
    combine_scramblings,
    sobol_points,
)

R1, R2, R3, R4, R5 = TargetId
BAD = (EngineValidationError, UnitMismatchError)


def standard(**changes):
    sampler, bonds, threshold, _ = syn_2()
    return sobol_run(sampler, bonds, threshold, None, **changes)


# ---------- points ----------

def points(dimension, log2, seed=5, replicate=0) -> np.ndarray:
    rng = SeedManager(seed).generator("scrambled_sobol", replicate)
    return np.vstack(list(sobol_points(dimension, log2, rng)))


@pytest.mark.parametrize(("dimension", "log2"), [(1, 0), (1, 10), (7, 8), (40, 6)])
def test_points_have_the_right_shape_range_and_balance(dimension: int, log2: int) -> None:
    u = points(dimension, log2)
    assert u.shape == (2**log2, dimension) and u.min() >= 0.0 and u.max() < 1.0
    for column in range(dimension):  # a scrambled net puts exactly one point in each of the 2^m equal slices
        assert sorted(np.floor(u[:, column] * 2**log2).astype(int).tolist()) == list(range(2**log2))


def test_points_are_scrambled_and_reproducible() -> None:
    a = points(3, 6)
    assert np.array_equal(a, points(3, 6))
    assert not np.array_equal(a, points(3, 6, replicate=1))
    assert not np.array_equal(a, points(3, 6, seed=6))
    assert a.min() > 0.0  # the unscrambled sequence would start with an exact zero


def test_chunked_generation_equals_one_block(monkeypatch) -> None:
    whole = points(5, 9)
    monkeypatch.setattr(module, "CHUNK_VALUES", 40)  # 8 points at a time
    assert np.array_equal(points(5, 9), whole)


# ---------- budget and arithmetic ----------

@pytest.mark.parametrize("samples", [1, 2, 64, 4096])
def test_the_budget_is_met_exactly(samples: int) -> None:
    assert standard(samples=samples).samples_drawn == samples


@pytest.mark.parametrize("samples", [3, 5, 100, 1000, 2**10 + 1])
def test_a_budget_that_is_not_a_power_of_two_is_rejected(samples: int) -> None:
    with pytest.raises(EngineValidationError, match="power of two"):
        standard(samples=samples)


@pytest.mark.parametrize("model", ["table", "shock"])
def test_estimates_equal_plain_python_values_on_the_mapped_points(model: str) -> None:
    if model == "table":
        sampler, bonds, threshold, _ = syn_2()
        limits, caps = None, (100, 60)
    else:
        sampler, bonds, threshold, limits, caps = mixed_sampler(), bond_pair(7, 5), money(4), (3, 3, 3), (7, 5)
    run = sobol_run(sampler, bonds, threshold, limits, samples=512, root_seed=9, replicate=2)
    mapping = LossMapping(sampler, limits)
    first, second = mapping(points(mapping.dimension, 9, seed=9, replicate=2))
    pairs = list(zip(first.tolist(), second.tolist()))
    t = threshold.amount
    expected = {
        R1: sum(a + b for a, b in pairs), R2: sum(a > 0 and b > 0 for a, b in pairs),
        R3: sum(a + b > t for a, b in pairs), R4: sum(max(a + b - t, 0) for a, b in pairs),
        R5: sum(a == caps[0] and b == caps[1] for a, b in pairs),
    }
    for target, total in expected.items():
        assert run.target(target).estimate == total / 512, target


def test_bonds_given_in_the_other_order_are_matched_by_name() -> None:
    sampler, bonds, threshold, _ = syn_2()
    a = sobol_run(sampler, bonds, threshold, None)
    b = sobol_run(sampler, bond_pair(60, 100, ("B", "A")), threshold, None)
    assert [e.estimate for e in a.targets] == [e.estimate for e in b.targets]


def test_without_a_threshold_r3_and_r4_have_no_value() -> None:
    result = sobol_result(mixed_sampler(), bond_pair(7, 5), None, (2, 2, 2), scramblings=3)
    for target in (R3, R4):
        got = result.target(target)
        assert (got.estimate, got.interval, got.truncation_bias_bound, got.scrambling_estimates) == (None, None, None, ())
    assert result.target(R1).interval is not None


# ---------- intervals ----------

def test_one_scrambling_has_no_interval() -> None:
    run = standard()
    names = {f.name for f in dataclasses.fields(SobolRun)}
    assert not any("interval" in n or "error" in n or "confidence" in n for n in names)
    assert {f.name for f in dataclasses.fields(run.targets[0])} == {"target", "estimate"}


@pytest.mark.parametrize("bad", [[], "one", "tuple of one", None, [1, 2]])
def test_fewer_than_two_scramblings_are_rejected(bad) -> None:
    run = standard()
    value = [run] if bad == "one" else (run,) if bad == "tuple of one" else bad
    with pytest.raises(EngineValidationError, match="two"):
        combine_scramblings(value)


@pytest.mark.parametrize("level", [0.90, 0.95, 0.99])
def test_the_combined_interval_is_e3s_replicate_interval(level: float) -> None:
    sampler, bonds, threshold, _ = syn_2()
    runs = [sobol_run(sampler, bonds, threshold, None, 128, 4, i) for i in range(6)]
    result = combine_scramblings(runs, level)
    assert (result.scramblings, result.points_per_scrambling, result.samples_drawn) == (6, 128, 768)
    for target in TargetId:
        values = tuple(r.target(target).estimate for r in runs)
        data = ReplicateEstimates(values, tuple((4, ("scrambled_sobol", i)) for i in range(6)),
                                  (runs[0].configuration_hash,) * 6)
        estimand = Estimand(target, bonds, PROBLEM, threshold if target in (R3, R4) else None)
        expected = replicate_interval(data, estimand, level)
        got = result.target(target)
        assert got.scrambling_estimates == values
        assert (got.interval.ci_lower, got.interval.ci_upper, got.interval.status) == (
            expected.ci_lower, expected.ci_upper, expected.status)
        assert got.interval.method is IntervalMethod.STUDENT_T_REPLICATE and got.interval.n == 6
        assert got.estimate == pytest.approx(sum(values) / 6, rel=1e-14)


def test_the_bias_bound_is_not_added_to_the_interval() -> None:
    result = sobol_result(mixed_sampler(), bond_pair(7, 5), money(4), (0, 0, 0), scramblings=3)
    got = result.target(R1)
    assert got.truncation_bias_bound > 1.0  # capping every count at 0 is badly biased
    assert got.estimate == 0.0 and got.interval.status is IntervalStatus.NOT_AVAILABLE


def test_repeated_or_mismatched_runs_are_rejected() -> None:
    sampler, bonds, threshold, _ = syn_2()
    a = sobol_run(sampler, bonds, threshold, None, 128, 4, 0)
    with pytest.raises(EngineValidationError, match="same \\(root_seed, key\\)"):
        combine_scramblings([a, a])
    for other in (sobol_run(sampler, bonds, threshold, None, 256, 4, 1),
                  sobol_run(sampler, bonds, money(99), None, 128, 4, 1),
                  sobol_run(sampler, bonds, None, None, 128, 4, 1)):
        with pytest.raises(EngineValidationError, match="different configurations"):
            combine_scramblings([a, other])


# ---------- validation ----------

@pytest.mark.parametrize("limits", [(1, 1), (1, 1, -1), (1.0, 1, 1), (True, 1, 1), "111", (1, 1, 2001)])
def test_invalid_count_limits(limits) -> None:
    with pytest.raises(EngineValidationError):
        ScrambledSobolEstimator(limits)


def test_limits_are_required_for_event_models_and_refused_for_tables() -> None:
    sampler, bonds, threshold, _ = syn_2()
    with pytest.raises(EngineValidationError, match="required"):
        sobol_run(mixed_sampler(), bond_pair(7, 5), None, None)
    with pytest.raises(EngineValidationError, match="pass None"):
        sobol_run(sampler, bonds, threshold, (1, 1, 1))


def test_too_many_inputs_are_refused() -> None:
    with pytest.raises(EngineValidationError, match="inputs"):
        LossMapping(mixed_sampler(), (700, 700, 700))


@pytest.mark.parametrize("bad", [np.zeros((3, 2)), np.zeros(6), np.ones((1, 6)), np.full((1, 6), -0.1),
                                 np.full((1, 6), np.nan)])
def test_invalid_points(bad) -> None:
    with pytest.raises(EngineValidationError):
        LossMapping(mixed_sampler(), (1, 1, 1))(bad)


@pytest.mark.parametrize(
    "changes",
    [{"samples": 0}, {"samples": 2**25}, {"samples": 4.0}, {"replicate": -1}, {"root_seed": -1}, {"problem_id": ""}],
)
def test_invalid_run_settings(changes) -> None:
    with pytest.raises(BAD):
        standard(**changes)


def test_invalid_models_and_bonds() -> None:
    sampler, bonds, threshold, _ = syn_2()
    for arguments in [(sampler.state, bonds, threshold), (sampler, bond_pair(100, 60, ("A", "C")), threshold),
                      (sampler, bond_pair(99, 60), threshold), (sampler, bonds, Money(1, XTS_CENT))]:
        with pytest.raises(BAD):
            sobol_run(*arguments, None)


def test_required_arguments_have_no_default_and_the_interface_matches() -> None:
    assert inspect.signature(ScrambledSobolEstimator).parameters["count_limits"].default is inspect.Parameter.empty
    shared = list(inspect.signature(Estimator.estimate).parameters)
    assert list(inspect.signature(ScrambledSobolEstimator.estimate).parameters) == shared
    estimator = ScrambledSobolEstimator(None)
    assert isinstance(estimator, Estimator) and estimator.name == "scrambled_sobol"


# ---------- labels and hashes ----------

@pytest.mark.parametrize("flags", list(itertools.product((True, False), repeat=2)))
def test_synthetic_follows_the_model(flags) -> None:
    sampler = mixed_sampler(
        model=shock(0.4, 0.5, 0.3, synthetic=flags[0]), first_amount=paying({1: 1.0}, synthetic=flags[1]),
        second_amount=paying({2: 1.0}, synthetic=False), shared_amounts=linked({(1, 1): 1.0}, synthetic=False),
    )
    result = sobol_result(sampler, bond_pair(7, 5), None, (1, 1, 1), samples=4, scramblings=2)
    assert result.synthetic is any(flags) and all(r.synthetic is any(flags) for r in result.runs)


@pytest.mark.parametrize("synthetic", [True, False])
def test_labels_are_carried(synthetic: bool) -> None:
    sampler = table_sampler([0, 1], [0, 1], np.full((2, 2), 0.25), source=f"table {synthetic}", synthetic=synthetic)
    run = sobol_run(sampler, bond_pair(1, 1), None, None, samples=8, root_seed=3, replicate=7)
    assert (run.source, run.synthetic, run.root_seed, run.stream_key) == (
        f"table {synthetic}", synthetic, 3, ("scrambled_sobol", 7))
    assert (run.model_status, run.probability_model_evaluations, run.engine_version) == ("candidate", 0, "0.1.0")
    assert run.scipy_version and run.numpy_version and run.input_layout


def test_configuration_hash_ignores_the_seed_and_changes_with_everything_else() -> None:
    base_args = (mixed_sampler(), bond_pair(7, 5), money(4), (2, 2, 2))
    base = sobol_run(*base_args, samples=8).configuration_hash
    assert base == sobol_run(*base_args, samples=8, root_seed=50, replicate=3).configuration_hash
    variants = [
        sobol_run(mixed_sampler(second_amount=paying({3: 1.0})), bond_pair(7, 5), money(4), (2, 2, 2), samples=8),
        sobol_run(mixed_sampler(), bond_pair(8, 5), money(4), (2, 2, 2), samples=8),
        sobol_run(mixed_sampler(), bond_pair(7, 5), money(3), (2, 2, 2), samples=8),
        sobol_run(mixed_sampler(), bond_pair(7, 5), money(4), (3, 2, 2), samples=8),
        sobol_run(mixed_sampler(), bond_pair(7, 5), money(4), (2, 3, 2), samples=8),
        sobol_run(mixed_sampler(), bond_pair(7, 5), money(4), (2, 2, 3), samples=8),
        sobol_run(*base_args, samples=16),
        sobol_run(*base_args, samples=8, problem_id="other"),
    ]
    hashes = [v.configuration_hash for v in variants]
    assert len({base, *hashes}) == len(hashes) + 1

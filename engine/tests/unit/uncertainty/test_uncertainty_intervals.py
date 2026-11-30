"""E3 interval methods: hand values, special cases and validation (test plan §2-§10). SYNTHETIC data only."""

import dataclasses
import inspect
import math

import numpy as np
import pytest

from fixtures.synthetic_distributions import SYN_A_BONDS, XTS, XTS_CENT, bond_pair, syn_a
from quantumrisk.analytics import (
    LossOutcomes,
    TargetId,
    evaluate_distribution,
    evaluate_pointwise,
    largest_feasible_value,
)
from quantumrisk.analytics import intervals as iv
from quantumrisk.analytics.intervals import (
    BinomialCounts,
    BoundedCounts,
    CountKind,
    CoverageBasis,
    Estimand,
    IidSummary,
    IntervalMethod,
    IntervalStatus,
    ReplicateEstimates,
    bounded_hit_interval,
    clopper_pearson_interval,
    clopper_pearson_limits,
    describe_variability,
    hoeffding_interval,
    replicate_interval,
    student_t_interval,
    wilson_interval,
    wilson_limits,
)
from quantumrisk.core import EngineValidationError, Money, UnitMismatchError

R1, R2, R3, R4, R5 = TargetId
PROBLEM = "synthetic-problem-1"
HASH = "synthetic-config"


def est(target=R2, bonds=SYN_A_BONDS, threshold=None, problem_id=PROBLEM) -> Estimand:
    return Estimand(target, bonds, problem_id, threshold)


PROB = est(R2)
AMOUNT_100 = est(R1, bond_pair(60, 40))  # feasible range [0, 100]
AMOUNT_10 = est(R1, bond_pair(6, 4))  # feasible range [0, 10]


def reps(values, seeds=None, keys=None, hashes=None) -> ReplicateEstimates:
    values = tuple(values)
    seeds = seeds or [1] * len(values)
    keys = keys or [("rep", i) for i in range(len(values))]
    return ReplicateEstimates(values, tuple(zip(seeds, keys, strict=True)), tuple(hashes or [HASH] * len(values)))


def approx9(value):
    return pytest.approx(value, rel=1e-9, abs=1e-12)


BUILDERS = {
    "clopper_pearson": lambda level: clopper_pearson_interval(BinomialCounts(3, 1000), PROB, level),
    "wilson": lambda level: wilson_interval(BinomialCounts(3, 1000), PROB, level),
    "student_t": lambda level: student_t_interval(IidSummary.from_values([2, 4, 4, 4, 5, 5, 7, 9]), AMOUNT_100, level),
    "replicate": lambda level: replicate_interval(reps([9.0, 10.0, 11.0]), AMOUNT_100, level),
    "hoeffding": lambda level: hoeffding_interval(IidSummary.from_values([2, 4, 6] * 40), AMOUNT_100, 10.0, level),
    "bounded_hit": lambda level: bounded_hit_interval(BoundedCounts(3, 1, 1000), AMOUNT_100, 50.0, level),
}


# ---------- confidence level ----------

@pytest.mark.parametrize("name", BUILDERS)
def test_default_level_is_95_two_sided_and_recorded(name: str) -> None:
    default_call = {
        "clopper_pearson": lambda: clopper_pearson_interval(BinomialCounts(3, 1000), PROB),
        "wilson": lambda: wilson_interval(BinomialCounts(3, 1000), PROB),
        "student_t": lambda: student_t_interval(IidSummary.from_values([2, 4, 5, 9]), AMOUNT_100),
        "replicate": lambda: replicate_interval(reps([9.0, 10.0, 11.0]), AMOUNT_100),
        "hoeffding": lambda: hoeffding_interval(IidSummary.from_values([2, 4, 6]), AMOUNT_100, 10.0),
        "bounded_hit": lambda: bounded_hit_interval(BoundedCounts(3, 1, 1000), AMOUNT_100, 50.0),
    }[name]
    result = default_call()
    assert (result.confidence_level, result.sidedness) == (0.95, "two_sided")


@pytest.mark.parametrize("name", BUILDERS)
def test_requested_level_is_recorded_and_changes_the_width(name: str) -> None:
    results = {level: BUILDERS[name](level) for level in (0.90, 0.95, 0.99)}
    for level, result in results.items():
        assert result.confidence_level == level
        assert result.status is IntervalStatus.COMPUTED
    assert results[0.90].width < results[0.95].width < results[0.99].width
    assert len({r.input_hash for r in results.values()}) == 3


@pytest.mark.parametrize("name", BUILDERS)
@pytest.mark.parametrize("bad", [0, 1, 1.5, -0.1, 95, float("nan"), True, "0.95", None])
def test_invalid_levels(name: str, bad) -> None:
    with pytest.raises(EngineValidationError):
        BUILDERS[name](bad)


def test_percentage_error_message() -> None:
    with pytest.raises(EngineValidationError, match="fraction such as 0.95"):
        BUILDERS["wilson"](95)


def test_no_sidedness_parameter_exists() -> None:
    for function in (clopper_pearson_interval, wilson_interval, student_t_interval, replicate_interval,
                     hoeffding_interval, bounded_hit_interval, clopper_pearson_limits, wilson_limits):
        names = inspect.signature(function).parameters
        assert not any("side" in n or "tail" in n for n in names), function.__name__


def test_not_available_results_also_record_level_and_sidedness() -> None:
    result = student_t_interval(IidSummary.from_values([0.0] * 5), AMOUNT_100, 0.9)
    assert (result.status, result.confidence_level, result.sidedness) == (IntervalStatus.NOT_AVAILABLE, 0.9, "two_sided")


def test_provenance_and_hash_sensitivity() -> None:
    base = clopper_pearson_interval(BinomialCounts(3, 1000), PROB)
    assert base.engine_version == "0.1.0" and len(base.input_hash) == 64
    assert base.input_hash == clopper_pearson_interval(BinomialCounts(3, 1000), PROB).input_hash
    others = [
        clopper_pearson_interval(BinomialCounts(4, 1000), PROB),
        wilson_interval(BinomialCounts(3, 1000), PROB),
        clopper_pearson_interval(BinomialCounts(3, 1000), PROB, 0.9),
        clopper_pearson_interval(BinomialCounts(3, 1000), est(R2, problem_id="synthetic-problem-2")),
        clopper_pearson_interval(BinomialCounts(3, 1000), est(R5)),
        clopper_pearson_interval(BinomialCounts(3, 1000), est(R2, bond_pair(100, 61))),
    ]
    assert len({base.input_hash, *(o.input_hash for o in others)}) == len(others) + 1
    a = bounded_hit_interval(BoundedCounts(0, 0, 10), AMOUNT_100, 50.0)
    assert a.input_hash != bounded_hit_interval(BoundedCounts(0, 0, 10), AMOUNT_100, 60.0).input_hash


@pytest.mark.parametrize(
    ("name", "method", "kind", "basis"),
    [
        ("clopper_pearson", IntervalMethod.CLOPPER_PEARSON, CountKind.SAMPLES, CoverageBasis.FINITE_SAMPLE_GUARANTEE),
        ("wilson", IntervalMethod.WILSON, CountKind.SAMPLES, CoverageBasis.APPROXIMATE),
        ("student_t", IntervalMethod.STUDENT_T_IID, CountKind.SAMPLES, CoverageBasis.APPROXIMATE),
        ("replicate", IntervalMethod.STUDENT_T_REPLICATE, CountKind.REPLICATES, CoverageBasis.APPROXIMATE),
        ("hoeffding", IntervalMethod.HOEFFDING, CountKind.SAMPLES, CoverageBasis.FINITE_SAMPLE_GUARANTEE),
        ("bounded_hit", IntervalMethod.BOUNDED_HIT, CountKind.SAMPLES, CoverageBasis.FINITE_SAMPLE_GUARANTEE),
    ],
)
def test_each_result_names_its_method_count_kind_and_coverage_basis(name, method, kind, basis) -> None:
    result = BUILDERS[name](0.95)
    assert (result.method, result.n_kind, result.coverage_basis) == (method, kind, basis)


# ---------- binomial hand table ----------

HAND = [  # x, n, CP lower, CP upper, Wilson lower, Wilson upper (95%)
    (0, 10, 0, 0.3084971078, 0, 0.2775327999),
    (10, 10, 0.6915028922, 1, 0.7224672001, 1),
    (1, 10, 0.002528578544, 0.445016117, 0.0178762131, 0.4041500268),
    (5, 10, 0.1870860284, 0.8129139716, 0.2365930905, 0.7634069095),
    (0, 100, 0, 0.03621669265, 0, 0.03699349821),
    (0, 1000, 0, 0.003682083897, 0, 0.003826758486),
    (1, 1000, 0.00002531748749, 0.00555892428, 0.0001765463706, 0.005642558598),
    (3, 1000, 0.0006190999316, 0.008742023238, 0.001020783881, 0.008783014054),
]


@pytest.mark.parametrize(("x", "n", "cpl", "cpu", "wl", "wu"), HAND)
def test_hand_table(x, n, cpl, cpu, wl, wu) -> None:
    cp = clopper_pearson_interval(BinomialCounts(x, n), PROB)
    w = wilson_interval(BinomialCounts(x, n), PROB)
    for result, lower, upper in ((cp, cpl, cpu), (w, wl, wu)):
        assert result.ci_lower == approx9(lower) and result.ci_upper == approx9(upper)
        assert result.estimate == x / n and result.n == n and result.nonzero_count == x
        assert result.n_kind is CountKind.SAMPLES and result.standard_error is None
    assert cp.method is IntervalMethod.CLOPPER_PEARSON and cp.coverage_basis is CoverageBasis.FINITE_SAMPLE_GUARANTEE
    assert w.method is IntervalMethod.WILSON and w.coverage_basis is CoverageBasis.APPROXIMATE
    assert any("no coverage guarantee" in text for text in w.warnings) and not cp.warnings


@pytest.mark.parametrize(
    ("level", "cp", "wil"),
    [
        (0.90, (0.000818175398, 0.007735244718), (0.001199562478, 0.007482491302)),
        (0.99, (0.000338144529, 0.010933777420), (0.000758101231, 0.011793516683)),
    ],
)
def test_other_levels(level, cp, wil) -> None:
    assert clopper_pearson_limits(3, 1000, level) == pytest.approx(cp, rel=1e-8)
    assert wilson_limits(3, 1000, level) == pytest.approx(wil, rel=1e-8)


def test_preferred_probability_method_is_clopper_pearson() -> None:
    assert iv.PREFERRED_PROBABILITY_METHOD is IntervalMethod.CLOPPER_PEARSON


# ---------- zero and all hits (two-sided) ----------

@pytest.mark.parametrize("n", [1, 10, 30, 100, 1000, 100_000, 10**9, 10**12])
@pytest.mark.parametrize("limits", [clopper_pearson_limits, wilson_limits], ids=["cp", "wilson"])
def test_zero_and_all_hits_never_have_zero_width(limits, n: int) -> None:
    low0, up0 = limits(0, n)
    low_n, up_n = limits(n, n)
    assert low0 == 0.0 and up_n == 1.0
    assert up0 > 0.0 and low_n < 1.0


@pytest.mark.parametrize("n", [10, 30, 100, 1000, 100_000])
def test_zero_hit_upper_is_the_two_sided_value_not_the_one_sided(n: int) -> None:
    upper = clopper_pearson_limits(0, n)[1]
    assert upper == pytest.approx(1 - 0.025 ** (1 / n), rel=1e-10)
    assert upper > 1.15 * (1 - 0.05 ** (1 / n))  # one-sided is smaller: ratio 1.19 at n=10, tending to 1.23
    assert clopper_pearson_limits(n, n)[0] == pytest.approx(0.025 ** (1 / n), rel=1e-12)
    z2 = 1.959963984540054**2
    assert wilson_limits(0, n)[1] == pytest.approx(z2 / (n + z2), rel=1e-12)


@pytest.mark.parametrize(("n", "printed"), [(10, 0.308497), (100, 0.036217), (1000, 0.003682)])
def test_zero_hit_table(n: int, printed: float) -> None:
    assert clopper_pearson_limits(0, n)[1] == pytest.approx(printed, abs=5e-7)


def test_zero_hits_estimate_zero_with_nonzero_upper_and_no_relative_width() -> None:
    result = clopper_pearson_interval(BinomialCounts(0, 1000), PROB)
    assert result.estimate == 0.0 and result.ci_upper > 0 and result.relative_width is None
    assert clopper_pearson_limits(0, 1000, 0.99)[1] == pytest.approx(0.0052843060, abs=1e-10)


@pytest.mark.parametrize("limits", [clopper_pearson_limits, wilson_limits], ids=["cp", "wilson"])
def test_symmetry(limits) -> None:
    for n in (1, 2, 5, 17, 50):
        for x in range(n + 1):
            assert limits(x, n)[0] == pytest.approx(1 - limits(n - x, n)[1], abs=1e-12)


@pytest.mark.parametrize("bad", [(1.0, 10), (1, 10.0), (-1, 10), (11, 10), (0, 0), (True, 10), (3.7, 100), (1, 2**54)])
def test_invalid_binomial_counts_include_effective_sample_sizes(bad) -> None:
    with pytest.raises(EngineValidationError):
        BinomialCounts(*bad)


def test_binomial_methods_reject_amount_targets() -> None:
    for method in (clopper_pearson_interval, wilson_interval):
        with pytest.raises(EngineValidationError, match="probability targets only"):
            method(BinomialCounts(1, 10), AMOUNT_100)


# ---------- estimand ----------

def test_estimand_derives_unit_and_range_from_the_bonds() -> None:
    assert (est(R1).maximum, est(R1).unit, est(R1).largest_value) == (160.0, XTS, 160)
    assert (est(R4, threshold=Money(100, XTS)).maximum, est(R4, threshold=Money(100, XTS)).unit) == (60.0, XTS)
    assert (PROB.maximum, PROB.unit) == (1.0, None)
    assert "maximum" not in {f.name for f in dataclasses.fields(Estimand)}


@pytest.mark.parametrize("target", [R3, R4])
def test_threshold_is_required_for_threshold_targets(target) -> None:
    with pytest.raises(EngineValidationError, match="required"):
        est(target)
    with pytest.raises(UnitMismatchError):
        est(target, threshold=Money(100, XTS_CENT))
    with pytest.raises(EngineValidationError):
        est(target, threshold=Money(-1, XTS))


@pytest.mark.parametrize("target", [R1, R2, R5])
def test_threshold_is_refused_for_other_targets(target) -> None:
    with pytest.raises(EngineValidationError, match="must not be given"):
        est(target, threshold=Money(100, XTS))


@pytest.mark.parametrize("bad", ["", " padded ", None])
def test_problem_id_is_required(bad) -> None:
    with pytest.raises(EngineValidationError):
        Estimand(R2, SYN_A_BONDS, bad)


@pytest.mark.parametrize("target", [R3, R4])
def test_certainly_zero_target_has_no_sampling_interval(target) -> None:
    estimand = est(target, threshold=Money(160, XTS))
    results = [
        bounded_hit_interval(BoundedCounts(0, 0, 100), estimand, 1.0),
        hoeffding_interval(IidSummary.from_values([0.0] * 10), estimand, 1.0),
        replicate_interval(reps([0.0, 0.0]), estimand),
    ]
    if target is R3:
        results.append(clopper_pearson_interval(BinomialCounts(0, 100), estimand))
    for result in results:
        assert result.status is IntervalStatus.NOT_AVAILABLE and "certainly 0" in result.reason


# ---------- s_f from E2 (E3-12) ----------

@pytest.mark.parametrize(("first", "second"), [(1, 1), (5, 3), (10, 10), (7, 12)])
def test_largest_feasible_value_equals_the_brute_force_maximum(first: int, second: int) -> None:
    bonds = bond_pair(first, second)
    losses = [(a, b) for a in range(first + 1) for b in range(second + 1)]
    outcomes = LossOutcomes(
        ("A", "B"), np.array([a for a, _ in losses]), np.array([b for _, b in losses]), XTS
    )
    total = first + second
    for threshold in (0, 1, first, total - 1, total, total + 5):
        money = Money(threshold, XTS)
        values = evaluate_pointwise(outcomes, bonds, money)
        for target in TargetId:
            counts = threshold if target in (R3, R4) else None
            brute = int(max(values.get(target)))
            assert largest_feasible_value(target, bonds, counts) == brute, (target, threshold)
            assert est(target, bonds, money if target in (R3, R4) else None).largest_value == brute


# ---------- Student-t, iid ----------

def test_student_t_hand_case() -> None:
    result = student_t_interval(IidSummary.from_values([2, 4, 4, 4, 5, 5, 7, 9]), AMOUNT_100)
    summary = IidSummary.from_values([2, 4, 4, 4, 5, 5, 7, 9])
    assert summary.mean == 5.0 and summary.sample_variance == pytest.approx(32 / 7, rel=1e-14)  # divisor n - 1
    assert result.standard_error == pytest.approx(math.sqrt(4 / 7), rel=1e-12)
    assert (result.ci_upper - result.ci_lower) / 2 == approx9(1.787487918)
    assert (result.ci_lower, result.ci_upper) == (approx9(3.212512082), approx9(6.787487918))
    assert (result.estimate, result.n, result.coverage_basis) == (5.0, 8, CoverageBasis.APPROXIMATE)
    assert not result.clipped_lower and not result.clipped_upper


def test_student_t_clipping_is_recorded() -> None:
    result = student_t_interval(IidSummary.from_values([0, 0, 0, 0, 10]), AMOUNT_10)
    assert result.standard_error == pytest.approx(2.0, rel=1e-12)
    assert (result.ci_lower, result.ci_upper) == (0.0, approx9(7.552890210))
    assert result.clipped_lower is True and result.clipped_upper is False
    wider = student_t_interval(IidSummary.from_values([0, 0, 0, 0, 10]), AMOUNT_10, 0.99)
    assert wider.clipped_lower and wider.clipped_upper
    unclipped = student_t_interval(IidSummary.from_values([0, 0, 0, 0, 10]), AMOUNT_100, 0.99)
    assert unclipped.ci_upper == pytest.approx(2 + 4.604094871 * 2, rel=1e-9)


@pytest.mark.parametrize("values", [[0.0] * 100, [0.1] * 1000, [7.0, 7.0], [3.0]], ids=["zeros", "0.1s", "sevens", "one"])
def test_student_t_unusable_data_is_not_available(values) -> None:
    result = student_t_interval(IidSummary.from_values(values), AMOUNT_100)
    assert result.status is IntervalStatus.NOT_AVAILABLE and result.reason
    assert result.ci_lower is None and result.ci_upper is None and result.width is None
    assert result.standard_error is None


@pytest.mark.parametrize("residue", [1e-34, 1e-20, 1e-6])
def test_constant_data_is_detected_from_minimum_and_maximum_not_variance(residue: float) -> None:
    # A streaming summary of constant data may carry a non-zero variance from rounding. The larger
    # residues would give a visible interval, so the zero-width rule alone cannot reject them.
    summary = IidSummary(1000, 0.1, residue, 1000, 0.1, 0.1, False)
    result = student_t_interval(summary, AMOUNT_100)
    assert result.status is IntervalStatus.NOT_AVAILABLE and "identical" in result.reason
    assert result.standard_error is None


@pytest.mark.parametrize(("nonzero", "warned"), [(1, True), (9, True), (10, False), (25, False)])
def test_few_nonzero_warning(nonzero: int, warned: bool) -> None:
    values = [0.0] * 30 + [1.0 + i for i in range(nonzero)]
    result = student_t_interval(IidSummary.from_values(values), AMOUNT_100)
    assert any("rule of thumb" in w for w in result.warnings) is warned


def test_yes_no_data_for_a_probability_is_refused_but_weighted_terms_are_not() -> None:
    with pytest.raises(EngineValidationError, match="clopper_pearson_interval"):
        student_t_interval(IidSummary.from_values([0, 1, 0, 1]), PROB)
    weighted = student_t_interval(IidSummary.from_values([0.0, 0.03, 0.0, 2.5]), PROB)
    assert weighted.status is IntervalStatus.COMPUTED
    assert student_t_interval(IidSummary.from_values([0, 1, 0, 1]), AMOUNT_100).status is IntervalStatus.COMPUTED


@pytest.mark.parametrize("bad", [[np.nan, 1], [np.inf], [-1.0, 2.0], [], [[1, 2]], [True, False], ["a"]])
def test_invalid_values(bad) -> None:
    with pytest.raises(EngineValidationError):
        IidSummary.from_values(np.array(bad))


def test_streaming_summary_matches_from_values() -> None:
    data = [0.0, 2.0, 3.0, 11.0]
    mean = sum(data) / 4
    variance = sum((v - mean) ** 2 for v in data) / 3
    direct = IidSummary(4, mean, variance, 3, 0.0, 11.0, False)
    assert direct == IidSummary.from_values(data)


@pytest.mark.parametrize(
    "change",
    [
        {"sample_variance": -1.0}, {"mean": 20.0}, {"nonzero_count": 9}, {"nonzero_count": 0},
        {"minimum": 12.0}, {"only_zero_or_one": True}, {"only_zero_or_one": 1}, {"sample_variance": None},
        {"count": 0}, {"minimum": 1.0},
    ],
)
def test_inconsistent_summaries_are_rejected(change) -> None:
    good = {"count": 4, "mean": 4.0, "sample_variance": 23.0, "nonzero_count": 3, "minimum": 0.0,
            "maximum": 11.0, "only_zero_or_one": False}
    IidSummary(**good)
    with pytest.raises(EngineValidationError):
        IidSummary(**{**good, **change})


# ---------- replicates ----------

def test_replicate_hand_case() -> None:
    result = replicate_interval(reps([0.9, 1.0, 1.1]), AMOUNT_100)
    assert result.method is IntervalMethod.STUDENT_T_REPLICATE
    assert (result.n, result.n_kind) == (3, CountKind.REPLICATES)
    assert result.estimate == pytest.approx(1.0, rel=1e-14)
    assert result.standard_error == pytest.approx(0.1 / math.sqrt(3), rel=1e-12)
    assert (result.ci_lower, result.ci_upper) == (approx9(0.751586229), approx9(1.248413771))
    assert any("does not include bias" in a for a in result.assumptions)
    half_90 = 2.919985580 * 0.1 / math.sqrt(3)
    assert replicate_interval(reps([0.9, 1.0, 1.1]), AMOUNT_100, 0.90).width == pytest.approx(2 * half_90, rel=1e-9)


def test_two_replicates_use_one_degree_of_freedom() -> None:
    result = replicate_interval(reps([49.0, 51.0]), AMOUNT_100)
    assert result.width == pytest.approx(2 * 12.706204736 * 1.0, rel=1e-9)


@pytest.mark.parametrize("values", [[1.0], [0.0, 0.0, 0.0], [0.3, 0.3, 0.3]], ids=["one", "zeros", "same"])
def test_unusable_replicates_are_not_available(values) -> None:
    result = replicate_interval(reps(values), AMOUNT_100)
    assert result.status is IntervalStatus.NOT_AVAILABLE and result.ci_lower is None


def test_replicate_clipping_and_empty_intersection() -> None:
    clipped = replicate_interval(reps([0.0, 0.0, 0.3]), PROB)
    assert clipped.ci_lower == 0.0 and clipped.clipped_lower
    outside = replicate_interval(reps([1.50, 1.51, 1.52]), PROB)  # unbiased weighted estimates can exceed 1
    assert outside.status is IntervalStatus.NOT_AVAILABLE and "feasible range" in outside.reason


def test_variability_summary_is_not_an_interval() -> None:
    summary = describe_variability(reps([0.9, 1.0, 1.1]))
    assert (summary.replicates, summary.minimum, summary.maximum) == (3, 0.9, 1.1)
    assert summary.mean == pytest.approx(1.0) and summary.standard_deviation == pytest.approx(0.1, rel=1e-12)
    assert describe_variability(reps([2.0])).standard_deviation is None
    assert not any("confidence" in f.name for f in dataclasses.fields(summary))


def test_duplicate_stream_is_rejected_but_same_key_under_other_root_seeds_is_not() -> None:
    key = ("monte_carlo", 0)
    with pytest.raises(EngineValidationError, match="same \\(root_seed, key\\)"):
        reps([1.0, 2.0], seeds=[5, 5], keys=[key, key])
    reps([1.0, 2.0, 3.0], seeds=[1, 2, 3], keys=[key, key, key])
    reps([1.0, 2.0], seeds=[5, 5], keys=[("a", 1), ("a", "1")])  # integer and text key parts differ


def test_same_root_seed_and_key_really_give_identical_draws() -> None:
    from quantumrisk.core import SeedManager

    draws = [SeedManager(5).generator("monte_carlo", 0).random(20).tolist() for _ in range(2)]
    assert draws[0] == draws[1]


@pytest.mark.parametrize(
    "kwargs",
    [
        {"hashes": ["a", "b"]}, {"hashes": ["a", ""]}, {"hashes": ["a"]},
        {"seeds": [-1, 2]}, {"seeds": [1.5, 2]}, {"keys": [(), ("a",)]}, {"keys": [("",), ("a",)]},
        {"keys": [(True,), ("a",)]}, {"keys": ["ab", ("a",)]},
    ],
)
def test_invalid_replicates(kwargs) -> None:
    with pytest.raises(EngineValidationError):
        reps([1.0, 2.0], **kwargs)


@pytest.mark.parametrize("values", [[], [float("nan"), 1.0], [float("inf"), 1.0], [True, 1.0]])
def test_invalid_replicate_values(values) -> None:
    with pytest.raises(EngineValidationError):
        reps(values)


# ---------- bounded support ----------

def test_hoeffding_hand_case_and_all_zero_data() -> None:
    summary = IidSummary.from_values([0] * 50 + [10] * 50)
    result = hoeffding_interval(summary, AMOUNT_100, 10.0)
    assert result.width / 2 == approx9(1.358101516) and result.standard_error is None
    assert result.coverage_basis is CoverageBasis.FINITE_SAMPLE_GUARANTEE
    zeros = hoeffding_interval(IidSummary.from_values([0.0] * 1000), est(R1), 160.0)
    assert zeros.ci_lower == 0.0 and zeros.ci_upper == approx9(6.871510534)


@pytest.mark.parametrize("bound", [9.999, 0.0, -1.0, float("nan"), float("inf"), None, True])
def test_invalid_observation_bounds(bound) -> None:
    with pytest.raises(EngineValidationError):
        hoeffding_interval(IidSummary.from_values([0, 10]), AMOUNT_100, bound)


def test_the_bound_is_never_defaulted_or_inferred() -> None:
    for function in (hoeffding_interval, bounded_hit_interval):
        assert inspect.signature(function).parameters["observation_bound"].default is inspect.Parameter.empty


def test_bounded_hit_hand_cases() -> None:
    zero = bounded_hit_interval(BoundedCounts(0, 0, 1000), est(R1), 160.0)
    assert (zero.ci_lower, zero.ci_upper, zero.estimate) == (0.0, approx9(0.589133423), 0.0)
    full = bounded_hit_interval(BoundedCounts(20, 20, 20), AMOUNT_10, 10.0)
    assert (full.ci_lower, full.ci_upper, full.estimate) == (approx9(8.315665290), 10.0, 10.0)
    some = bounded_hit_interval(BoundedCounts(5, 0, 100), AMOUNT_10, 10.0)
    assert some.ci_lower == 0.0 and some.estimate is None and some.nonzero_count == 5


@pytest.mark.parametrize("n", [1, 2, 7, 40])
def test_bounded_hit_reduces_to_clopper_pearson(n: int) -> None:
    for x in range(n + 1):
        hit = bounded_hit_interval(BoundedCounts(x, x, n), PROB, 1.0)
        cp = clopper_pearson_interval(BinomialCounts(x, n), PROB)
        assert (hit.ci_lower, hit.ci_upper) == (cp.ci_lower, cp.ci_upper)


@pytest.mark.parametrize("bad", [(1, 2, 10), (11, 0, 10), (-1, 0, 10), (1.0, 0, 10), (0, 0, 0), (True, 0, 10)])
def test_invalid_bounded_counts(bad) -> None:
    with pytest.raises(EngineValidationError):
        BoundedCounts(*bad)


# ---------- weighted samples ----------

def test_weighted_zero_hits_with_bounded_weights() -> None:
    # Synthetic defensive mixture: s_f = 1, alpha_mix = 0.25, so B = 4; no draw hits the target.
    result = bounded_hit_interval(BoundedCounts(0, 0, 1000), PROB, 4.0)
    assert result.ci_lower == 0.0
    assert result.ci_upper == pytest.approx(0.014728336, abs=5e-10)  # printed to 9 decimals
    assert result.ci_upper == pytest.approx(4 * clopper_pearson_limits(0, 1000)[1], rel=1e-14)
    assert not result.clipped_upper
    wide = bounded_hit_interval(BoundedCounts(0, 0, 2), PROB, 4.0)  # B above the target range: trimmed
    assert wide.ci_upper == 1.0 and wide.clipped_upper


def test_weighted_values_above_the_unweighted_maximum_are_accepted_under_their_own_bound() -> None:
    summary = IidSummary.from_values([0.0] * 20 + [3.5, 2.0])  # s_f = 1, weights at most 4
    result = hoeffding_interval(summary, PROB, 4.0)
    assert result.status is IntervalStatus.COMPUTED and result.ci_upper <= 1.0
    with pytest.raises(EngineValidationError, match="exceed B"):
        hoeffding_interval(summary, PROB, 1.0)


def test_unbounded_weights_with_all_zeros_give_no_interval() -> None:
    result = student_t_interval(IidSummary.from_values([0.0] * 500), PROB)
    assert result.status is IntervalStatus.NOT_AVAILABLE


def test_no_interval_function_takes_weights() -> None:
    for name, function in inspect.getmembers(iv, inspect.isfunction):
        if function.__module__ == iv.__name__:
            assert not any("weight" in p for p in inspect.signature(function).parameters), name


# ---------- separation from truncation bounds ----------

def test_interval_fields_are_distinct_from_truncation_bounds() -> None:
    names = {f.name for f in dataclasses.fields(iv.ConfidenceInterval)}
    assert {"ci_lower", "ci_upper"} <= names
    assert not names & {"lower", "upper", "omitted_mass", "omitted_mass_used"}


def test_no_function_combines_omitted_mass_with_sample_data() -> None:
    for name, function in inspect.getmembers(iv, inspect.isfunction):
        if function.__module__ == iv.__name__:
            for parameter in inspect.signature(function).parameters.values():
                assert not any(w in parameter.name for w in ("omitted", "truncation", "result")), name
                assert "MetricResult" not in str(parameter.annotation), name


def test_e2_results_cannot_be_turned_into_intervals() -> None:
    result = evaluate_distribution(syn_a(), SYN_A_BONDS).result(R2)
    for call in (
        lambda: clopper_pearson_interval(result, PROB),
        lambda: student_t_interval(result, PROB),
        lambda: replicate_interval(result, PROB),
        lambda: clopper_pearson_interval(BinomialCounts(1, 2), result),
        lambda: bounded_hit_interval(result, PROB, 1.0),
    ):
        with pytest.raises(EngineValidationError):
            call()


@pytest.mark.parametrize("change", [{"ci_lower": 0.5, "ci_upper": 0.5}, {"ci_upper": 1.5}, {"ci_lower": -0.1},
                                    {"ci_lower": None}, {"sidedness": "one_sided"}])
def test_computed_interval_cannot_have_zero_width_or_leave_the_range(change) -> None:
    good = clopper_pearson_interval(BinomialCounts(1, 10), PROB)
    with pytest.raises(EngineValidationError):
        dataclasses.replace(good, **change)


def test_relative_width() -> None:
    result = clopper_pearson_interval(BinomialCounts(5, 10), PROB)
    assert result.relative_width == pytest.approx(result.width / 0.5)

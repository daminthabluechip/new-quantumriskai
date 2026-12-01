"""E9 the fixed-dimension map (F-S2) and the capping bound (test plan §3). SYNTHETIC models; no randomness."""

import math

import numpy as np
import pytest

from fixtures.synthetic_exact import MODELS, bond_pair, build, linked, money, paying, shock
from fixtures.synthetic_monte_carlo import mixed_sampler, syn_2, table_sampler
from fixtures.synthetic_sobol import capped_expectation, capped_probabilities, counting_sampler, sobol_run
from quantumrisk.analytics import TargetId
from quantumrisk.engines.classical import exact_evaluate
from quantumrisk.engines.classical.samplers import CombinedLossSampler
from quantumrisk.engines.classical.sobol import LossMapping
from quantumrisk.models.hazard import poisson_tail

GRID = 200_000
FINE = (np.arange(GRID) + 0.5) / GRID
TOLERANCE = 2.0 / GRID  # a fine grid reproduces each probability to within the grid spacing
ALMOST_ONE = 1.0 - 2.0**-40


def frequencies(values: np.ndarray) -> dict:
    keys, counts = np.unique(values, return_counts=True)
    return {int(k): c / values.size for k, c in zip(keys, counts)}


def varying(dimension: int, column: int, others: dict | None = None) -> np.ndarray:
    points = np.zeros((GRID, dimension))
    for index, value in (others or {}).items():
        points[:, index] = value
    points[:, column] = FINE
    return points


def test_a_table_uses_one_input_and_reproduces_every_cell() -> None:
    sampler, _, _, _ = syn_2()
    mapping = LossMapping(sampler, None)
    assert mapping.dimension == 1 and mapping.truncation_probability == 0.0
    first, second = mapping(FINE[:, None])
    table = sampler.state.joint.probabilities
    for a in (0, 40, 100):
        for b in (0, 25, 60):
            assert np.mean((first == a) & (second == b)) == pytest.approx(table[a, b], abs=TOLERANCE)  # grid indexed by loss


def test_table_cells_are_ordered_row_by_row() -> None:
    sampler = table_sampler([0, 1], [0, 1], [[0.1, 0.2], [0.3, 0.4]])
    points = np.array([[0.05], [0.2], [0.45], [0.95]])
    first, second = LossMapping(sampler, None)(points)
    assert list(zip(first.tolist(), second.tolist())) == [(0, 0), (0, 1), (1, 0), (1, 1)]


@pytest.mark.parametrize(("column", "kind"), [(0, "shared"), (1, "first"), (2, "second")])
def test_each_count_input_gives_its_own_capped_poisson(column: int, kind: str) -> None:
    sampler = counting_sampler(0.7, 1.1, 0.4)
    mapping = LossMapping(sampler, (3, 2, 2))
    first, second = mapping(varying(mapping.dimension, column))
    shared = first // 100
    counts = {"shared": shared, "first": first - 100 * shared, "second": second - 1000 * shared}
    mean, limit = {"shared": (0.7, 2), "first": (1.1, 3), "second": (0.4, 2)}[kind]
    seen = frequencies(counts[kind])
    for n, p in enumerate(capped_probabilities(mean, limit)):
        assert seen.get(n, 0.0) == pytest.approx(p, abs=TOLERANCE), n
    for other, values in counts.items():
        if other != kind:
            assert not values.any(), other


def test_a_count_above_the_limit_is_treated_as_the_limit_not_rescaled() -> None:
    mapping = LossMapping(counting_sampler(5.0, 5.0, 5.0), (2, 1, 3))
    points = np.zeros((1, mapping.dimension))
    points[0, :3] = ALMOST_ONE
    first, second = mapping(points)
    assert (first[0], second[0]) == (2 + 300, 1 + 3000)
    # P(count = 0) is the unscaled Poisson probability.
    zero_edge = math.exp(-5.0)
    low, high = np.zeros((1, mapping.dimension)), np.zeros((1, mapping.dimension))
    low[0, 1], high[0, 1] = zero_edge * (1 - 1e-9), zero_edge * (1 + 1e-9)
    assert mapping(low)[0][0] == 0 and mapping(high)[0][0] == 1


def test_input_order_is_counts_then_event_by_event() -> None:
    mapping = LossMapping(counting_sampler(), (2, 1, 3))
    assert mapping.dimension == 3 + 2 + 1 + 3
    assert mapping.layout == (
        "count shared", "count first", "count second",
        "payout shared event 1", "payout first event 1", "payout second event 1",
        "payout shared event 2", "payout first event 2",
        "payout shared event 3",
    )


def payout_sampler():
    return mixed_sampler(
        first_amount=paying({1: 0.25, 2: 0.75}), second_amount=paying({3: 0.6, 5: 0.4}),
        shared_amounts=linked({(10, 20): 0.1, (30, 40): 0.3, (50, 60): 0.6}),
        caps=(money(10**5), money(10**5)),
    )


# columns for limits (1, 1, 1): 3 = shared pair, 4 = first payout, 5 = second payout
@pytest.mark.parametrize(
    ("column", "expected"),
    [(3, {(11, 23): 0.1, (31, 43): 0.3, (51, 63): 0.6}),
     (4, {(11, 23): 0.25, (12, 23): 0.75}),
     (5, {(11, 23): 0.6, (11, 25): 0.4})],
    ids=["shared pair", "first payout", "second payout"],
)
def test_each_payout_input_controls_only_its_own_event(column: int, expected: dict) -> None:
    mapping = LossMapping(payout_sampler(), (1, 1, 1))
    first, second = mapping(varying(6, column, {0: ALMOST_ONE, 1: ALMOST_ONE, 2: ALMOST_ONE}))
    pairs = first * 100_000 + second
    seen = frequencies(pairs)
    assert set(seen) == {a * 100_000 + b for a, b in expected}
    for (a, b), p in expected.items():
        assert seen[a * 100_000 + b] == pytest.approx(p, abs=TOLERANCE)


def test_every_event_has_its_own_input() -> None:
    mapping = LossMapping(payout_sampler(), (2, 0, 0))
    base = [0.0, ALMOST_ONE, 0.0, 0.0, 0.0]
    changed_second_event = [*base[:4], 0.9]
    first, _ = mapping(np.array([base, changed_second_event]))
    assert first.tolist() == [1 + 1, 1 + 2]


def test_hand_written_points() -> None:
    mapping = LossMapping(payout_sampler(), (1, 1, 1))
    points = np.array([
        [0.0, 0.0, 0.0, 0.9, 0.9, 0.9],  # no events at all
        [ALMOST_ONE, 0.0, 0.0, 0.2, 0.9, 0.9],  # one shared event: pair (30, 40)
        [0.0, ALMOST_ONE, 0.0, 0.9, 0.1, 0.9],  # one A event: pays 1
        [0.0, 0.0, ALMOST_ONE, 0.9, 0.9, 0.7],  # one B event: pays 5
    ])
    first, second = mapping(points)
    assert list(zip(first.tolist(), second.tolist())) == [(0, 0), (30, 40), (1, 0), (0, 5)]


def test_caps_apply_to_the_totals() -> None:
    sampler = mixed_sampler(caps=(money(2), money(1)))
    mapping = LossMapping(sampler, (3, 3, 3))
    first, second = mapping(np.full((1, mapping.dimension), ALMOST_ONE))
    assert (first[0], second[0]) == (2, 1)


def test_combined_models_use_separate_inputs_one_after_the_other() -> None:
    block = table_sampler([0, 2], [0, 3], [[0.7, 0.05], [0.15, 0.10]])
    combined = CombinedLossSampler(mixed_sampler(), block, (money(30), money(30)))
    mapping = LossMapping(combined, (1, 1, 1))
    assert mapping.dimension == 7 and mapping.layout[-1].startswith("table cell")
    points = np.zeros((2, 7))
    points[1, 6] = 0.999  # only the block's input changes: its last cell is (2, 3)
    first, second = mapping(points)
    assert (first[1] - first[0], second[1] - second[0]) == (2, 3)


# ---------- the capping bound ----------

def mixed_capped(limits, threshold=4):
    means, own_a, own_b, shared, caps = MODELS["mixed"]
    return capped_expectation(means, own_a, own_b, shared, caps, limits, threshold, caps)


@pytest.mark.parametrize("limits", [(0, 0, 0), (1, 1, 1), (2, 1, 1), (2, 2, 2), (3, 3, 3)], ids=str)
def test_the_true_value_lies_within_the_capped_value_plus_the_reported_bound(limits) -> None:
    caps = MODELS["mixed"][4]
    truth = [r.lower for r in exact_evaluate(build("mixed", (25, 25, 25)), bond_pair(*caps), money(4)).report.results]
    capped = mixed_capped(limits)
    mapping = LossMapping(mixed_sampler(), limits)
    largest = (sum(caps), 1, 1, sum(caps) - 4, 1)
    for target, low, true, s_f in zip(TargetId, capped, truth, largest):
        assert low - 1e-12 <= true <= low + mapping.truncation_probability * s_f + 1e-12, target


def test_the_truncation_probability_covers_all_three_counts() -> None:
    mapping = LossMapping(mixed_sampler(), (3, 2, 1))
    kept = (1 - poisson_tail(0.5, 3)) * (1 - poisson_tail(0.3, 2)) * (1 - poisson_tail(0.4, 1))
    assert mapping.truncation_probability == pytest.approx(1 - kept, rel=1e-12)
    only_shared = LossMapping(counting_sampler(2.0, 0.0, 0.0), (0, 0, 4))
    assert only_shared.truncation_probability == pytest.approx(poisson_tail(2.0, 4), rel=1e-12)


def test_the_bound_shrinks_as_limits_grow_and_a_tiny_bound_stays_positive() -> None:
    values = [LossMapping(mixed_sampler(), (n, n, n)).truncation_probability for n in (0, 1, 3, 8, 30)]
    assert all(b < a for a, b in zip(values, values[1:])) and 0 < values[-1] < 1e-30


def test_combined_truncation_includes_both_models() -> None:
    combined = CombinedLossSampler(mixed_sampler(), mixed_sampler(), (money(30), money(30)))
    single = LossMapping(mixed_sampler(), (2, 2, 2)).truncation_probability
    assert LossMapping(combined, (2, 2, 2)).truncation_probability == pytest.approx(1 - (1 - single) ** 2, rel=1e-12)


def test_results_report_the_bound_in_the_units_of_each_target() -> None:
    from fixtures.synthetic_sobol import sobol_result

    result = sobol_result(mixed_sampler(), bond_pair(7, 5), money(4), (2, 2, 2), scramblings=3)
    epsilon = result.runs[0].truncation_probability
    assert epsilon > 0.001
    for target, s_f in zip(TargetId, (12, 1, 1, 8, 1)):
        assert result.target(target).truncation_bias_bound == pytest.approx(epsilon * s_f, rel=1e-12)


def test_a_threshold_nothing_exceeds_has_no_bias() -> None:
    from fixtures.synthetic_sobol import sobol_result

    result = sobol_result(mixed_sampler(), bond_pair(7, 5), money(12), (1, 1, 1), scramblings=2)
    assert result.target(TargetId.EXCEEDANCE).truncation_bias_bound == 0.0
    assert result.target(TargetId.STOP_LOSS).truncation_bias_bound == 0.0


def test_tables_have_no_truncation() -> None:
    sampler, bonds, threshold, _ = syn_2()
    run = sobol_run(sampler, bonds, threshold, None)
    assert run.truncation_probability == 0.0 and run.count_limits is None and run.dimension == 1

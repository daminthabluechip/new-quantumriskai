"""E4 boundary tests (test plan §2). SYNTHETIC contract SYN-6."""

import math

import pytest

from fixtures.synthetic_contracts import GE, GT, SYN_6_STEPS, bond, cover, events, schedule
from quantumrisk.core import EngineValidationError
from quantumrisk.payout import FirstPayouts, SumOfPayouts, portfolio_losses, term_payouts

THRESHOLDS = [t for t, _, _ in SYN_6_STEPS]
LOWER = [0, 10, 25]  # amount just below each threshold
UPPER = [10, 25, 40]  # amount just above it


@pytest.mark.parametrize("inclusivity", [GE, GT], ids=["at_or_above", "above"])
@pytest.mark.parametrize("position", range(3))
def test_every_threshold_below_at_and_above_under_both_settings(position: int, inclusivity) -> None:
    steps = tuple((t, a, inclusivity if i == position else g) for i, (t, a, g) in enumerate(SYN_6_STEPS))
    threshold = THRESHOLDS[position]
    values = [math.nextafter(threshold, -math.inf), threshold, math.nextafter(threshold, math.inf)]
    at = UPPER[position] if inclusivity is GE else LOWER[position]
    assert schedule(steps).event_payouts(values).tolist() == [LOWER[position], at, UPPER[position]]


@pytest.mark.parametrize("inclusivity", [GE, GT], ids=["at_or_above", "above"])
def test_integer_triggers_one_unit_either_side(inclusivity) -> None:
    table = schedule(((100, 7, inclusivity), (200, 9, inclusivity)))
    expected_at = [7, 9] if inclusivity is GE else [0, 7]
    assert table.event_payouts([99, 100, 101]).tolist() == [0, expected_at[0], 7]
    assert table.event_payouts([199, 200, 201]).tolist() == [7, expected_at[1], 9]


def test_mixed_settings_of_syn_6() -> None:
    assert schedule().event_payouts([5.0, 6.5, 8.0]).tolist() == [10, 10, 40]


def test_extreme_values() -> None:
    assert schedule().event_payouts([-1e300, -1.0, 0.0, 1e300]).tolist() == [0, 0, 0, 40]


def test_no_events_pay_nothing() -> None:
    assert schedule().event_payouts([]).tolist() == []
    assert term_payouts([], [], 3, SumOfPayouts(), 40).tolist() == [0, 0, 0]


def test_one_event_exactly_at_the_sublimit() -> None:
    assert term_payouts([40], [0], 1, SumOfPayouts(), 40).tolist() == [40]


@pytest.mark.parametrize(("parts", "expected"), [([25, 10, 4], 39), ([25, 10, 5], 40), ([25, 10, 6], 40)])
def test_sums_just_below_at_and_above_the_sublimit(parts, expected: int) -> None:
    assert term_payouts(parts, [0, 0, 0], 1, SumOfPayouts(), 40).tolist() == [expected]


def test_single_payout_per_term_ignores_later_triggers() -> None:
    one_step = schedule(((50, 6, GE),))
    paid = one_step.event_payouts([49, 50, 80, 90])
    for n_events, expected in [(1, 0), (2, 6), (3, 6), (4, 6)]:
        assert term_payouts(paid[:n_events], [0] * n_events, 1, FirstPayouts(1), 100).tolist() == [expected]


@pytest.mark.parametrize(("second", "accepted"), [(29, True), (30, True), (31, False)])
def test_sublimit_total_one_below_at_and_above_the_principal(second: int, accepted: bool) -> None:
    covers = (cover("x", ((1, 70, GE),), sublimit=70), cover("y", ((1, 1, GE),), sublimit=second))
    if accepted:
        assert bond("A", covers, principal=100).principal.amount == 100
    else:
        with pytest.raises(EngineValidationError, match="add up to"):
            bond("A", covers, principal=100)


def test_a_huge_event_stream_still_ends_at_the_sublimit_in_a_portfolio() -> None:
    big = 2**52  # 4096 of these sum to exactly 2**64: a wrapped 64-bit total would read 0
    pair = [bond(n, (cover("x", ((1, big, GE),), sublimit=big),), principal=big) for n in ("A", "B")]
    rows = {("A", "x"): [(0, 1)] * 4096, ("B", "x"): [(0, 1)]}
    result = portfolio_losses(*pair, events(rows, 1))
    assert result.losses_first.tolist() == [big] and result.total.tolist() == [2 * big]

"""E4 accumulation against a plain-Python oracle, and payout properties (test plan §3, §4). SYNTHETIC."""

import itertools
import random

import pytest

from fixtures.synthetic_contracts import GE, GT, SYN_6_STEPS, schedule
from quantumrisk.payout import FirstPayouts, LargestPayouts, SumOfPayouts, term_payouts

RULES = [SumOfPayouts(), FirstPayouts(1), FirstPayouts(2), FirstPayouts(3), LargestPayouts(1),
         LargestPayouts(2), LargestPayouts(3)]
NEAR = [0.0, 4.9, 5.0, 5.1, 6.5, 6.6, 8.0, 9.0]  # values around SYN-6's thresholds


def oracle_event(value: float) -> int:
    paid = 0
    for threshold, amount, inclusivity in SYN_6_STEPS:
        if value > threshold or (inclusivity is GE and value == threshold):
            paid = amount
    return paid


def oracle_term(values, rule, sublimit: int) -> int:
    paying = [p for p in (oracle_event(v) for v in values) if p > 0]
    if isinstance(rule, FirstPayouts):
        paying = paying[: rule.count]
    elif isinstance(rule, LargestPayouts):
        paying = sorted(paying, reverse=True)[: rule.count]
    return min(sum(paying), sublimit)


def engine_term(per_outcome, rule, sublimit: int) -> list[int]:
    """Engine result when the rows of all outcomes are listed outcome by outcome."""
    values = [v for events in per_outcome for v in events]
    index = [i for i, events in enumerate(per_outcome) for _ in events]
    return term_payouts(schedule().event_payouts(values), index, len(per_outcome), rule, sublimit).tolist()


ALL_SEQUENCES = [list(s) for n in range(5) for s in itertools.product(NEAR, repeat=n)]


@pytest.mark.parametrize("sublimit", [40, 55, 1000])
@pytest.mark.parametrize("rule", RULES, ids=repr)
def test_every_sequence_of_up_to_four_events(rule, sublimit: int) -> None:
    assert engine_term(ALL_SEQUENCES, rule, sublimit) == [oracle_term(s, rule, sublimit) for s in ALL_SEQUENCES]


@pytest.mark.parametrize("seed", [1, 2, 3, 4, 5])
@pytest.mark.parametrize("rule", RULES, ids=repr)
def test_random_interleaved_outcomes(rule, seed: int) -> None:
    generator = random.Random(seed)
    n = 60
    rows = [(generator.randrange(n), generator.choice(NEAR)) for _ in range(400)]  # some outcomes get none
    per_outcome = [[v for o, v in rows if o == i] for i in range(n)]
    paid = schedule().event_payouts([v for _, v in rows])
    got = term_payouts(paid, [o for o, _ in rows], n, rule, 90).tolist()
    assert got == [oracle_term(s, rule, 90) for s in per_outcome]


HAND = [0, 10, 40, 25, 10]


@pytest.mark.parametrize(
    ("rule", "expected"),
    [(SumOfPayouts(), 85), (FirstPayouts(1), 10), (FirstPayouts(2), 50), (FirstPayouts(3), 75),
     (LargestPayouts(1), 40), (LargestPayouts(2), 65), (LargestPayouts(3), 75),
     (FirstPayouts(4), 85), (LargestPayouts(4), 85), (FirstPayouts(99), 85)],
    ids=repr,
)
def test_hand_case(rule, expected: int) -> None:
    assert term_payouts(HAND, [0] * 5, 1, rule, 1000).tolist() == [expected]


def test_order_matters_only_for_first_payouts() -> None:
    forward, backward = [10, 40, 25], [25, 40, 10]
    for rule in (SumOfPayouts(), LargestPayouts(2)):
        assert (term_payouts(forward, [0] * 3, 1, rule, 1000).tolist()
                == term_payouts(backward, [0] * 3, 1, rule, 1000).tolist())
    assert term_payouts(forward, [0] * 3, 1, FirstPayouts(1), 1000).tolist() == [10]
    assert term_payouts(backward, [0] * 3, 1, FirstPayouts(1), 1000).tolist() == [25]


@pytest.mark.parametrize("rule", [SumOfPayouts(), FirstPayouts(3000), LargestPayouts(3000)], ids=repr)
def test_totals_beyond_64_bits_are_exact(rule) -> None:
    big = 2**52
    n_events = 3000  # true sum 3000 * 2**52, far above 2**63
    result = term_payouts([big] * n_events + [7], [0] * n_events + [1], 2, rule, 2**62)
    assert result.tolist() == [2**62, 7]


# ---------- properties ----------

MONOTONE_RULES = [SumOfPayouts(), LargestPayouts(1), LargestPayouts(2)]
SHORT = [list(s) for n in range(4) for s in itertools.product(NEAR, repeat=n)]


def neighbours(sequence):
    """Sequences with one event appended, or one value raised to the next level."""
    for value in NEAR:
        yield sequence + [value]
    for position, value in enumerate(sequence):
        higher = [v for v in NEAR if v > value]
        if higher:
            yield sequence[:position] + [higher[0]] + sequence[position + 1 :]


def violations(rule, steps) -> list:
    table = schedule(steps)
    sequences = SHORT + [n for s in SHORT for n in neighbours(s)]
    values = [v for s in sequences for v in s]
    index = [i for i, s in enumerate(sequences) for _ in s]
    paid = term_payouts(table.event_payouts(values), index, len(sequences), rule, 55).tolist()
    result = {tuple(s): p for s, p in zip(sequences, paid)}
    assert all(0 <= p <= 55 for p in paid)
    return [(s, n) for s in SHORT for n in neighbours(s) if result[tuple(n)] < result[tuple(s)]]


@pytest.mark.parametrize("rule", MONOTONE_RULES, ids=repr)
def test_sum_and_largest_never_decrease(rule) -> None:
    assert violations(rule, SYN_6_STEPS) == []


@pytest.mark.parametrize("count", [1, 2])
def test_first_payouts_never_decrease_when_all_steps_pay_the_same(count: int) -> None:
    assert violations(FirstPayouts(count), ((5.0, 10, GE), (6.5, 10, GT))) == []


def test_first_payouts_with_unequal_amounts_can_decrease() -> None:
    # Documented counterexample (design §4): the invariant does not hold for this rule.
    assert violations(FirstPayouts(1), SYN_6_STEPS)
    before = engine_term([[0.0, 8.0]], FirstPayouts(1), 1000)
    after = engine_term([[5.0, 8.0]], FirstPayouts(1), 1000)  # the first event became more severe
    assert (before, after) == ([40], [10])

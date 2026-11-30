"""E4 validation, portfolio aggregation and labels (test plan §5). SYNTHETIC data only."""

import dataclasses
import inspect
import itertools
import random

import numpy as np
import pytest

from fixtures.synthetic_contracts import (
    GE,
    TERM,
    XTS,
    XTS_CENT,
    bond,
    cover,
    events,
    money,
    schedule,
)
from quantumrisk.analytics import Bond, BondPair, LossOutcomes, TargetId, evaluate_pointwise
from quantumrisk.core import Duration, EngineValidationError, Money, UnitMismatchError
from quantumrisk.payout import (
    BondTerms,
    CombinationRule,
    EventSet,
    FirstPayouts,
    LargestPayouts,
    PerilCover,
    PerilEvents,
    Step,
    StepSchedule,
    SumOfPayouts,
    portfolio_losses,
    term_payouts,
)

WITHIN = CombinationRule.SUBLIMITS_WITHIN_PRINCIPAL
CAPPED = CombinationRule.TOTAL_CAPPED_AT_PRINCIPAL
BAD = (EngineValidationError, UnitMismatchError)


# ---------- invalid contracts ----------

@pytest.mark.parametrize(
    "steps",
    [(), ((5, 10, GE), (5, 20, GE)), ((6, 10, GE), (5, 20, GE)), ((5, 20, GE), (6, 10, GE)), ((5, -1, GE),),
     ((float("nan"), 10, GE),), ((float("inf"), 10, GE),), ((True, 10, GE),), ((2**53 + 1, 10, GE),),
     ((5, 10, ">="),), ((5, 10, None),)],
)
def test_invalid_steps(steps) -> None:
    with pytest.raises(BAD):
        schedule(steps)


def test_step_money_and_units() -> None:
    with pytest.raises(BAD):
        Step(5, 10, GE)  # type: ignore[arg-type]
    with pytest.raises(UnitMismatchError):
        StepSchedule("x", (Step(1, money(1), GE), Step(2, money(2, XTS_CENT), GE)))
    with pytest.raises(BAD):
        StepSchedule("", (Step(1, money(1), GE),))


@pytest.mark.parametrize("count", [0, -1, 1.0, True, None])
@pytest.mark.parametrize("rule", [FirstPayouts, LargestPayouts])
def test_invalid_counts(rule, count) -> None:
    with pytest.raises(BAD):
        rule(count)


@pytest.mark.parametrize(
    "build",
    [
        lambda: cover(sublimit=39),  # top step 40 is above it
        lambda: cover(sublimit=0, steps=((1, 0, GE),)),
        lambda: cover(accumulation="sum"),
        lambda: cover(accumulation=SumOfPayouts),  # the class, not an instance
        lambda: cover(name=" "),
        lambda: PerilCover("a", schedule(), SumOfPayouts(), money(40, XTS_CENT)),
        lambda: bond(principal=0),
        lambda: bond(principal=2**52 + 1),
        lambda: bond(principal=39),  # sub-limit above principal
        lambda: bond(covers=(cover("a"), cover("a"))),
        lambda: bond(combination="capped"),
        lambda: bond(term=1),
        lambda: bond(source=""),
        lambda: bond(synthetic=1),
        lambda: BondTerms("A", money(100, XTS_CENT), (cover(),), WITHIN, TERM, "s", True),
        lambda: BondTerms("A", money(100), (), WITHIN, TERM, "s", True),
    ],
)
def test_invalid_contracts(build) -> None:
    with pytest.raises(BAD):
        build()


def test_unknown_rules_have_no_default() -> None:
    for owner, name in [(Step, "inclusivity"), (PerilCover, "accumulation"), (BondTerms, "combination")]:
        assert inspect.signature(owner).parameters[name].default is inspect.Parameter.empty, name
    for name, parameter in inspect.signature(term_payouts).parameters.items():
        assert parameter.default is inspect.Parameter.empty, name


# ---------- invalid events ----------

@pytest.mark.parametrize(
    ("values", "index"),
    [([float("nan")], [0]), ([float("inf")], [0]), ([True], [0]), ([[1.0]], [[0]]), ([1.0, 2.0], [0]),
     ([1.0], [-1]), ([1.0], [0.0]), (["a"], [0]), ([2**53 + 1], [0])],
)
def test_invalid_events(values, index) -> None:
    with pytest.raises(BAD):
        PerilEvents(values, index)


@pytest.mark.parametrize("n_outcomes", [0, -1, 1.5, True])
def test_invalid_outcome_count(n_outcomes) -> None:
    with pytest.raises(BAD):
        EventSet({}, n_outcomes, TERM, "s", True)


def test_outcome_index_must_be_below_the_outcome_count() -> None:
    with pytest.raises(BAD):
        events({("A", "alpha"): [(2, 1.0)]}, 2)
    with pytest.raises(BAD):
        term_payouts([1], [1], 1, SumOfPayouts(), 5)


@pytest.mark.parametrize("payouts", [[-1], [1.5]])
def test_invalid_event_payouts(payouts) -> None:
    with pytest.raises(BAD):
        term_payouts(payouts, [0], 1, SumOfPayouts(), 5)


@pytest.mark.parametrize(
    "kwargs", [{"term": 3}, {"source": ""}, {"synthetic": None}],
)
def test_invalid_event_set_labels(kwargs) -> None:
    with pytest.raises(BAD):
        events({}, 1, **kwargs)


@pytest.mark.parametrize("tables", [[], {"A": PerilEvents([], [])}, {("A", "alpha"): [1.0]}])
def test_invalid_tables(tables) -> None:
    with pytest.raises(BAD):
        EventSet(tables, 1, TERM, "s", True)


# ---------- portfolio ----------

def two_bonds(**kwargs):
    a = bond("A", (cover("alpha", sublimit=60), cover("beta", ((100, 30, GE),), FirstPayouts(1), 30)),
             principal=90, **kwargs)
    b = bond("B", (cover("alpha", sublimit=40), cover("beta", ((100, 20, GE),), FirstPayouts(1), 20)),
             principal=60, **kwargs)
    return a, b


HAND_ROWS = {
    # outcome 0: nothing. 1: A alpha 25 + 40 -> capped 60. 2: both bonds exhausted. 3: B beta only.
    ("A", "alpha"): [(1, 7.0), (1, 8.0), (2, 9.0), (2, 9.0), (3, 1.0)],
    ("A", "beta"): [(2, 100), (2, 150)],
    ("B", "alpha"): [(2, 8.0), (1, 5.0)],
    ("B", "beta"): [(2, 101), (3, 100), (3, 100)],
}


def hand_events(**kwargs):
    return events(HAND_ROWS, 4, **kwargs)


def test_hand_portfolio() -> None:
    result = portfolio_losses(*two_bonds(), hand_events())
    assert result.losses_first.tolist() == [0, 60, 90, 0]
    assert result.losses_second.tolist() == [0, 10, 60, 20]
    assert result.total.tolist() == [0, 70, 150, 20]
    assert (result.names, result.principals, result.unit) == (("A", "B"), (90, 60), XTS)
    covers = {(c.bond, c.cover): c.payouts.tolist() for c in result.cover_payouts}
    assert covers[("A", "alpha")] == [0, 60, 60, 0]
    assert covers[("A", "beta")] == [0, 0, 30, 0]
    assert covers[("B", "beta")] == [0, 0, 20, 20]


def test_hand_portfolio_through_e2_per_outcome_values() -> None:
    result = portfolio_losses(*two_bonds(), hand_events())
    outcomes = LossOutcomes(result.names, result.losses_first, result.losses_second, result.unit)
    pair = BondPair(Bond("A", money(90)), Bond("B", money(60)))
    values = evaluate_pointwise(outcomes, pair, money(70))
    assert values.get(TargetId.EXPECTED_LOSS).tolist() == [0, 70, 150, 20]
    assert values.get(TargetId.JOINT_ATTACHMENT).tolist() == [0, 1, 1, 0]
    assert values.get(TargetId.EXCEEDANCE).tolist() == [0, 0, 1, 0]  # strictly above 70
    assert values.get(TargetId.STOP_LOSS).tolist() == [0, 0, 80, 0]
    assert values.get(TargetId.BOTH_EXHAUSTED).tolist() == [0, 0, 1, 0]


def test_swapping_the_bonds_swaps_the_losses() -> None:
    a, b = two_bonds()
    forward, backward = portfolio_losses(a, b, hand_events()), portfolio_losses(b, a, hand_events())
    assert forward.losses_first.tolist() == backward.losses_second.tolist()
    assert backward.names == ("B", "A") and backward.principals == (60, 90)


def pair_for(combination, sublimits, principal=100):
    covers = tuple(cover(n, ((1, s, GE),), SumOfPayouts(), s) for n, s in zip(("x", "y"), sublimits))
    return bond("A", covers, principal, combination), bond("B", covers, principal, combination)


def single_events(x: int, y: int):
    return events({(b, c): ([(0, 1)] if hit else []) for b in ("A", "B") for c, hit in (("x", x), ("y", y))}, 1)


def test_sublimits_above_the_principal_depend_on_the_combination_rule() -> None:
    with pytest.raises(EngineValidationError, match="above the principal"):
        pair_for(WITHIN, (70, 31))
    result = portfolio_losses(*pair_for(CAPPED, (70, 80)), single_events(1, 1))
    assert (result.losses_first.tolist(), result.total.tolist()) == ([100], [200])


@pytest.mark.parametrize(("x", "y"), list(itertools.product((0, 1), repeat=2)))
def test_without_transfer_exhaustion_needs_both_covers(x: int, y: int) -> None:
    result = portfolio_losses(*pair_for(WITHIN, (70, 30)), single_events(x, y))
    assert result.losses_first.tolist() == [70 * x + 30 * y]
    assert (result.losses_first[0] == 100) is np.bool_(x and y)


def test_with_a_capped_total_one_cover_can_be_below_its_sublimit_at_exhaustion() -> None:
    covers = (cover("x", ((1, 100, GE),), SumOfPayouts(), 100), cover("y", ((1, 30, GE),), SumOfPayouts(), 30))
    pair = bond("A", covers, 100, CAPPED), bond("B", covers, 100, CAPPED)
    result = portfolio_losses(*pair, single_events(1, 0))
    assert result.losses_first.tolist() == [100]
    assert {c.cover: c.payouts.tolist() for c in result.cover_payouts if c.bond == "A"} == {"x": [100], "y": [0]}


def test_many_covers_at_the_largest_principal_do_not_overflow() -> None:
    big = 2**52
    covers = tuple(cover(f"c{i}", ((1, big, GE),), SumOfPayouts(), big) for i in range(3000))
    a, b = (bond(n, covers, big, CAPPED) for n in ("A", "B"))
    tables = {(n, c.name): [(0, 1)] for n in ("A", "B") for c in covers}
    result = portfolio_losses(a, b, events(tables, 1))
    assert result.losses_first.tolist() == [big] and result.total.tolist() == [2 * big]


@pytest.mark.parametrize("seed", [11, 12, 13])
@pytest.mark.parametrize("combination", [WITHIN, CAPPED])
def test_generated_cases_respect_bounds_and_sums(combination, seed: int) -> None:
    generator = random.Random(seed)
    n = 40
    sublimits = (60, 30) if combination is WITHIN else (80, 70)
    covers = tuple(cover(name, ((3, s // 3, GE), (7, s, GE)), SumOfPayouts(), s)
                   for name, s in zip(("x", "y"), sublimits))
    rows = {(b, c.name): [(generator.randrange(n), generator.randrange(10)) for _ in range(90)]
            for b in ("A", "B") for c in covers}
    result = portfolio_losses(bond("A", covers, 100, combination), bond("B", covers, 100, combination),
                              events(rows, n))
    for losses, name in ((result.losses_first, "A"), (result.losses_second, "B")):
        parts = [c.payouts for c in result.cover_payouts if c.bond == name]
        for outcome in range(n):
            by_hand = 0
            for c, part in zip(covers, parts):
                paid = [c.schedule.steps[1].amount.amount if v >= 7 else c.schedule.steps[0].amount.amount if v >= 3 else 0
                        for o, v in rows[(name, c.name)] if o == outcome]
                assert part[outcome] == min(sum(paid), c.sublimit.amount)
                by_hand += min(sum(paid), c.sublimit.amount)
            assert losses[outcome] == min(by_hand, 100)
    assert np.array_equal(result.total, result.losses_first + result.losses_second)
    assert result.losses_first.min() >= 0 and result.losses_first.max() <= 100


# ---------- mismatches ----------

@pytest.mark.parametrize(
    "rows",
    [{k: v for k, v in HAND_ROWS.items() if k != ("B", "beta")},
     {**HAND_ROWS, ("B", "gamma"): []},
     {**HAND_ROWS, ("C", "alpha"): []}],
    ids=["missing", "extra cover", "extra bond"],
)
def test_every_cover_needs_exactly_one_table(rows) -> None:
    with pytest.raises(EngineValidationError, match="event tables"):
        portfolio_losses(*two_bonds(), events(rows, 4))


def test_an_empty_table_means_no_events() -> None:
    rows = {key: [] for key in HAND_ROWS}
    assert portfolio_losses(*two_bonds(), events(rows, 4)).total.tolist() == [0, 0, 0, 0]


def test_mismatched_names_terms_units_and_types_are_rejected() -> None:
    a, b = two_bonds()
    with pytest.raises(EngineValidationError, match="names must differ"):
        portfolio_losses(a, a, hand_events())
    with pytest.raises(EngineValidationError, match="same term"):
        portfolio_losses(a, b, hand_events(term=Duration(2)))
    with pytest.raises(EngineValidationError, match="same term"):
        portfolio_losses(a, dataclasses.replace(b, term=Duration(2)), hand_events())
    with pytest.raises(UnitMismatchError):
        portfolio_losses(a, bond("B", unit=XTS_CENT, covers=(cover(unit=XTS_CENT),)), hand_events())
    for wrong in ((None, b, hand_events()), (a, b, HAND_ROWS)):
        with pytest.raises(BAD):
            portfolio_losses(*wrong)


# ---------- labels and hash ----------

@pytest.mark.parametrize("flags", list(itertools.product((True, False), repeat=3)))
def test_synthetic_if_any_input_is_synthetic(flags) -> None:
    a, b = two_bonds()
    a, b = dataclasses.replace(a, synthetic=flags[0]), dataclasses.replace(b, synthetic=flags[1])
    assert portfolio_losses(a, b, hand_events(synthetic=flags[2])).synthetic is any(flags)


@pytest.mark.parametrize("years", [1.0, 2.5])
def test_labels_are_copied_from_the_inputs(years: float) -> None:
    a, b = two_bonds(term=Duration(years))
    a = dataclasses.replace(a, source=f"label a {years}")
    result = portfolio_losses(a, b, hand_events(term=Duration(years), source=f"label e {years}"))
    assert result.term == Duration(years)
    assert result.contract_sources == (f"label a {years}", "synthetic contract")
    assert result.event_source == f"label e {years}"
    assert result.engine_version == "0.1.0" and len(result.input_hash) == 64


def test_input_hash_changes_with_every_kind_of_input() -> None:
    a, b = two_bonds()
    base = portfolio_losses(a, b, hand_events()).input_hash
    changed_value = {**HAND_ROWS, ("A", "alpha"): [(1, 7.0), (1, 8.0), (2, 9.0), (2, 9.0), (3, 1.5)]}
    changed_outcome = {**HAND_ROWS, ("A", "alpha"): [(1, 7.0), (1, 8.0), (2, 9.0), (2, 9.0), (0, 1.0)]}
    variants = [
        (a, b, events(changed_value, 4)),  # same losses, different input
        (a, b, events(changed_outcome, 4)),
        (a, b, events(HAND_ROWS, 5)),
        (a, b, hand_events(source="other")),
        (a, b, hand_events(synthetic=False)),
        (dataclasses.replace(a, source="other"), b, hand_events()),
        (dataclasses.replace(a, principal=money(91)), b, hand_events()),
        (a, dataclasses.replace(b, combination=CAPPED), hand_events()),
    ]
    hashes = [portfolio_losses(*v).input_hash for v in variants]
    assert len({base, *hashes}) == len(hashes) + 1


def test_table_order_does_not_change_the_hash() -> None:
    reordered = dict(reversed(list(HAND_ROWS.items())))
    a, b = two_bonds()
    assert (portfolio_losses(a, b, hand_events()).input_hash
            == portfolio_losses(a, b, events(reordered, 4)).input_hash)


def test_money_type_is_kept_exact() -> None:
    result = portfolio_losses(*two_bonds(), hand_events())
    for array in (result.losses_first, result.losses_second, result.total):
        assert array.dtype == np.int64
    assert isinstance(Money(int(result.total[2]), result.unit), Money)

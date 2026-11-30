"""E7 against brute force, E4, single-bond compound Poisson and hand formulas. SYNTHETIC models."""

import itertools
import math

import numpy as np
import pytest

from fixtures.synthetic_contracts import GE, XTS, cover, schedule
from fixtures.synthetic_exact import (
    MODELS,
    NAMES,
    TERM,
    bond_pair,
    brute_force,
    build,
    enumerate_outcomes,
    linked,
    money,
    paying,
    shock,
)
from quantumrisk.analytics import ResultStatus, TargetId
from quantumrisk.analytics.accuracy import AccuracyStatus, ReferenceProblem, measure_errors
from quantumrisk.analytics.intervals import Estimand
from quantumrisk.core import Duration, JointPMF, Rate
from quantumrisk.engines.classical import cover_event_amount, exact_evaluate
from quantumrisk.models.hazard import (
    EventAmount,
    EventFrequency,
    ExceedanceCurve,
    compound_poisson_direct,
    poisson_tail,
    severity_bins,
)
from quantumrisk.models.term_state.joint_losses import (
    SharedEventAmounts,
    add_independent_losses,
    additive_shock_losses,
    term_state_from_joint,
)
from quantumrisk.payout import BondTerms, CombinationRule, EventSet, PerilEvents, SumOfPayouts, portfolio_losses

R1, R2, R3, R4, R5 = TargetId


def lower(result, target) -> float:
    return result.report.result(target).lower


# ---------- brute force ----------

@pytest.mark.parametrize("limits", [(0, 0, 0), (3, 3, 3), (3, 1, 2), (1, 3, 0), (0, 0, 3)], ids=str)
@pytest.mark.parametrize("name", MODELS)
def test_joint_table_matches_brute_force_with_the_same_limits(name: str, limits) -> None:
    state = build(name, limits)
    np.testing.assert_allclose(state.joint.probabilities, brute_force(name, limits), rtol=0, atol=1e-12)
    means = MODELS[name][0]
    represented = math.prod(1 - poisson_tail(m, n) for m, n in zip((means[1], means[2], means[0]), limits))
    assert state.joint.omitted_mass == pytest.approx(1 - represented, abs=1e-14)


@pytest.mark.parametrize("name", MODELS)
def test_all_targets_match_brute_force_sums(name: str) -> None:
    caps = MODELS[name][4]
    table = brute_force(name, (3, 3, 3))
    result = exact_evaluate(build(name), bond_pair(*caps), money(4))
    cells = [(a, b, table[a, b]) for a in range(caps[0] + 1) for b in range(caps[1] + 1)]
    expected = {
        R1: math.fsum(p * (a + b) for a, b, p in cells),
        R2: math.fsum(p for a, b, p in cells if a > 0 and b > 0),
        R3: math.fsum(p for a, b, p in cells if a + b > 4),
        R4: math.fsum(p * max(a + b - 4, 0) for a, b, p in cells),
        R5: math.fsum(p for a, b, p in cells if (a, b) == caps),
    }
    for target, value in expected.items():
        assert lower(result, target) == pytest.approx(value, abs=1e-12), target
    for t in range(sum(caps) + 1):
        assert result.total_loss_probabilities[t] == pytest.approx(math.fsum(p for a, b, p in cells if a + b == t), abs=1e-12)
        assert result.exceedance_lower[t] == pytest.approx(math.fsum(p for a, b, p in cells if a + b > t), abs=1e-12)


# ---------- the whole chain through E5 bins and E4 payouts ----------

def test_bins_and_covers_match_enumeration_through_e4() -> None:
    curve = ExceedanceCurve((5.0, 6.5, 8.0), (1.0, 0.45, 0.15), TERM, "synthetic curve", True)
    bins = severity_bins(curve)  # probabilities 0.55, 0.30, 0.15
    cover_a = cover("quake", ((5.0, 2, GE), (8.0, 5, GE)), SumOfPayouts(), 8)
    cover_b = cover("quake", ((6.5, 3, GE),), SumOfPayouts(), 6)
    own_a = cover_event_amount(bins, cover_a, "synthetic cover", True)
    own_b = cover_event_amount(bins, cover_b, "synthetic cover", True)
    assert own_a.pmf.support.tolist() == [2, 5] and own_a.pmf.probabilities.tolist() == pytest.approx([0.85, 0.15])
    assert own_b.pmf.support.tolist() == [0, 3] and own_b.pmf.probabilities.tolist() == pytest.approx([0.55, 0.45])

    means, limits = (0.5, 0.3, 0.4), (2, 2, 2)
    # A shared event has ONE severity, applied to both covers: a linked payout table.
    severities = {5.2: 0.55, 7.0: 0.30, 9.0: 0.15}
    shared = linked({(2, 0): 0.55, (2, 3): 0.30, (5, 3): 0.15})
    state = additive_shock_losses(
        shock(*means), NAMES, own_a, own_b, shared, (money(8), money(6)), *limits
    )

    histories = list(enumerate_outcomes(means, severities, severities, severities, limits))
    rows = {("A", "quake"): [], ("B", "quake"): []}
    for outcome, (_, first, second, both) in enumerate(histories):
        rows[("A", "quake")] += [(outcome, v) for v in [*first, *both]]
        rows[("B", "quake")] += [(outcome, v) for v in [*second, *both]]
    tables = {k: PerilEvents([v for _, v in r], [o for o, _ in r]) for k, r in rows.items()}
    bonds = [BondTerms(n, money(c.sublimit.amount), (c,), CombinationRule.SUBLIMITS_WITHIN_PRINCIPAL, TERM,
                       "synthetic", True) for n, c in (("A", cover_a), ("B", cover_b))]
    paid = portfolio_losses(*bonds, EventSet(tables, len(histories), TERM, "synthetic histories", True))
    expected = np.zeros((9, 7))
    np.add.at(expected, (paid.losses_first, paid.losses_second), [h[0] for h in histories])
    np.testing.assert_allclose(state.joint.probabilities, expected, rtol=0, atol=1e-12)


# ---------- one bond alone ----------

@pytest.mark.parametrize("name", ["mixed", "tight caps", "zero payouts", "only shared"])
def test_each_bonds_marginal_is_a_compound_poisson_with_a_mixed_payout(name: str) -> None:
    means, own_a, own_b, shared, caps = MODELS[name]
    state = build(name, (25, 25, 25))
    for axis, own in enumerate((own_a, own_b)):
        own_mean, shared_mean = means[1 + axis], means[0]
        total = own_mean + shared_mean
        mixture: dict = {}
        for value, p in own.items():
            mixture[value] = mixture.get(value, 0.0) + own_mean / total * p
        for pair, p in shared.items():
            mixture[pair[axis]] = mixture.get(pair[axis], 0.0) + shared_mean / total * p
        keys = sorted(mixture)
        reference = compound_poisson_direct(
            EventFrequency(Rate(total, TERM), TERM, "s", True),
            paying({k: mixture[k] for k in keys}), 60, caps[axis],
        ).distribution
        marginal = state.joint.probabilities.sum(axis=1 - axis)
        for s in range(caps[axis] + 1):
            assert marginal[s] == pytest.approx(reference.probability_of(s), abs=1e-12), (axis, s)


# ---------- hand formulas ----------

def worked_example(payment: int, limit: int = 25):
    state = additive_shock_losses(
        shock(0.1, 0.2, 0.3), NAMES, paying({payment: 1.0}), paying({payment: 1.0}),
        linked({(payment, payment): 1.0}), (money(10), money(10)), limit, limit, limit,
    )
    return exact_evaluate(state, bond_pair(10, 10), money(10))


def test_worked_example_case_a() -> None:
    e = math.exp
    both = 1 - e(-0.3) - e(-0.4) + e(-0.6)
    result = worked_example(10)
    r1 = 10 * ((1 - e(-0.3)) + (1 - e(-0.4)))
    for target, formula, printed in [(R1, r1, 5.888617), (R2, both, 0.137673), (R3, both, 0.137673),
                                     (R4, 10 * both, 1.376734), (R5, both, 0.137673)]:
        assert lower(result, target) == pytest.approx(formula, abs=1e-12)
        assert lower(result, target) == pytest.approx(printed, abs=5e-7)


def test_worked_example_case_b() -> None:
    e = math.exp

    def pois(m, k):
        return e(-m) * m**k / math.factorial(k)

    def at_least(m, k):
        return 1 - sum(pois(m, j) for j in range(k))

    result = worked_example(5)
    r1 = sum(5 * (at_least(m, 1) + at_least(m, 2)) for m in (0.3, 0.4))
    r5 = (pois(0.1, 0) * at_least(0.2, 2) * at_least(0.3, 2) + pois(0.1, 1) * at_least(0.2, 1) * at_least(0.3, 1)
          + at_least(0.1, 2))
    for target, formula, printed in [(R1, r1, 3.436750), (R2, 1 - e(-0.3) - e(-0.4) + e(-0.6), 0.137673),
                                     (R5, r5, 0.009516)]:
        assert lower(result, target) == pytest.approx(formula, abs=1e-12)
        assert lower(result, target) == pytest.approx(printed, abs=5e-7)


def test_syn_1_two_independent_all_or_nothing_bonds() -> None:
    table = np.outer([0.9, 0.1], [0.8, 0.2])
    state = term_state_from_joint(
        JointPMF((np.array([0, 100]), np.array([0, 100])), table, NAMES), XTS, TERM, "SYN-1", True
    )
    result = exact_evaluate(state, bond_pair(100, 100), money(100))
    for target, value in zip(TargetId, (30.0, 0.02, 0.02, 2.0, 0.02)):
        assert result.report.result(target).status is ResultStatus.EVALUATED
        assert result.report.result(target).value == pytest.approx(value, rel=1e-12)
    assert result.truncation_bound == 0.0


# ---------- consistency identities F-M7 ----------

@pytest.mark.parametrize("threshold", [0, 1, 4, 7, 11, 12, 20])
@pytest.mark.parametrize("name", MODELS)
def test_consistency_identities(name: str, threshold: int) -> None:
    caps = MODELS[name][4]
    maximum = sum(caps)
    result = exact_evaluate(build(name), bond_pair(*caps), money(threshold))
    r1, r2, r3, r4, r5 = (lower(result, t) for t in TargetId)
    table = result.distribution.joint.probabilities
    assert r5 <= r2 + 1e-15
    assert r4 <= max(maximum - threshold, 0) * r3 + 1e-12
    assert r4 == pytest.approx(math.fsum(result.exceedance_lower[threshold:maximum].tolist()), abs=1e-12)
    zero = exact_evaluate(build(name), bond_pair(*caps), money(0))
    assert lower(zero, R4) == pytest.approx(r1, abs=1e-12)
    assert np.all(np.diff(result.exceedance_lower) <= 1e-15) and np.all(np.diff(result.exceedance_upper) <= 1e-15)
    parts = (table.sum(axis=1) @ np.arange(caps[0] + 1.0)) + (table.sum(axis=0) @ np.arange(caps[1] + 1.0))
    assert r1 == pytest.approx(float(parts), abs=1e-12)
    assert all(0 <= v <= 1 for v in (r2, r3, r5)) and 0 <= r1 <= maximum
    if threshold < result.exceedance_lower.size:
        assert result.exceedance_lower[threshold] == pytest.approx(r3, abs=1e-12)
        assert result.exceedance_upper[threshold] == pytest.approx(result.report.result(R3).upper, abs=1e-12)


# ---------- truncation ----------

def test_longer_computations_lie_inside_shorter_bounds_and_bounds_narrow() -> None:
    caps = MODELS["mixed"][4]
    steps = [(n, n, n) for n in (1, 2, 4, 7, 12, 30)]
    results = [exact_evaluate(build("mixed", s), bond_pair(*caps), money(5)) for s in steps]
    best = results[-1]
    for short, long in itertools.combinations(results, 2):
        for target in TargetId:
            a, b = short.report.result(target), long.report.result(target)
            assert a.lower - 1e-12 <= b.lower and b.upper <= a.upper + 1e-12, target
        assert np.all(short.exceedance_lower <= long.exceedance_lower + 1e-12)
        assert np.all(long.exceedance_upper <= short.exceedance_upper + 1e-12)
    widths = [r.report.result(R5).upper - r.report.result(R5).lower for r in results]
    assert all(later < earlier for earlier, later in zip(widths, widths[1:-1]))
    assert np.all(best.exceedance_upper - best.exceedance_lower <= best.truncation_bound + 1e-15)


def test_tiny_tails_stay_positive_and_are_never_final() -> None:
    result = exact_evaluate(build("mixed", (40, 40, 40)), bond_pair(7, 5), money(5))
    assert 0 < result.truncation_bound < 1e-40
    assert all(r.status is ResultStatus.BOUNDED for r in result.report.results)
    assert result.exceedance_upper[0] > 0 and result.exceedance_upper[-1] == 0.0


def test_exceedance_bounds_close_only_at_the_largest_possible_loss() -> None:
    result = exact_evaluate(build("mixed", (1, 1, 1)), bond_pair(9, 8), None)
    missing = result.truncation_bound
    assert result.exceedance_lower.size == 13  # caps 7 + 5
    assert result.exceedance_upper[12] == pytest.approx(result.exceedance_lower[12] + missing)  # 12 < P1 + P2
    assert result.report.result(R3).status is ResultStatus.NOT_COMPUTED


# ---------- dependence ----------

def test_with_unchanged_single_bond_distributions_dependence_moves_only_joint_targets() -> None:
    from quantumrisk.models.dependence import with_shared_keeping_marginals

    base = shock(0.0, 0.6, 0.8)
    amounts = (paying({3: 0.5, 5: 0.5}), paying({3: 0.5, 5: 0.5}))
    same = SharedEventAmounts.same_payout(amounts[0], NAMES)
    values, marginals = [], []
    for shared in (0.0, 0.2, 0.4, 0.6):
        model = with_shared_keeping_marginals(base, Rate(shared, TERM))
        state = additive_shock_losses(model, NAMES, *amounts, same, (money(10), money(10)), 22, 22, 22)
        result = exact_evaluate(state, bond_pair(10, 10), money(10))
        values.append([lower(result, t) for t in (R1, R2, R5)])
        marginals.append(state.joint.probabilities.sum(axis=1))
    for later, marginal in zip(values[1:], marginals[1:]):
        assert later[0] == pytest.approx(values[0][0], abs=1e-11)
        np.testing.assert_allclose(marginal, marginals[0], rtol=0, atol=1e-12)
    for column in (1, 2):
        assert all(b[column] > a[column] for a, b in zip(values, values[1:]))


def test_the_form_of_a_shared_payout_changes_joint_results_only() -> None:
    each = paying({2: 0.5, 6: 0.5})
    forms = {
        "independent": SharedEventAmounts.independent(each, each, NAMES),
        "same": SharedEventAmounts.same_payout(each, NAMES),
        "opposite": linked({(2, 6): 0.5, (6, 2): 0.5}),
    }
    results = {
        k: exact_evaluate(additive_shock_losses(shock(0.5, 0.1, 0.1), NAMES, each, each, form,
                                                (money(6), money(6)), 15, 15, 15), bond_pair(6, 6), money(7))
        for k, form in forms.items()
    }
    assert len({round(lower(r, R1), 10) for r in results.values()}) == 1
    first_marginals = [r.distribution.joint.probabilities.sum(axis=1) for r in results.values()]
    for other in first_marginals[1:]:
        np.testing.assert_allclose(other, first_marginals[0], rtol=0, atol=1e-12)
    assert lower(results["same"], R5) > lower(results["independent"], R5) > lower(results["opposite"], R5)


# ---------- a second, independent block ----------

BLOCK = JointPMF((np.array([0, 2]), np.array([0, 3])), np.array([[0.70, 0.05], [0.15, 0.10]]), NAMES)


def block_state(omitted: float = 0.0, **labels):
    table = JointPMF(BLOCK.axes, BLOCK.probabilities * (1 - omitted), NAMES, omitted)
    settings = {"source": "synthetic rain block", "synthetic": True, **labels}
    return term_state_from_joint(table, XTS, TERM, **settings)


@pytest.mark.parametrize("caps", [(20, 20), (8, 7), (4, 5), (1, 1)], ids=str)
def test_adding_a_block_matches_enumeration_of_pairs(caps) -> None:
    base = build("mixed")
    total = add_independent_losses(base, block_state(), (money(caps[0]), money(caps[1])))
    expected = np.zeros((caps[0] + 1, caps[1] + 1))
    first = base.joint.probabilities
    for a in range(first.shape[0]):
        for b in range(first.shape[1]):
            for i, x in enumerate((0, 2)):
                for j, y in enumerate((0, 3)):
                    expected[min(a + x, caps[0]), min(b + y, caps[1])] += first[a, b] * BLOCK.probabilities[i, j]
    np.testing.assert_allclose(total.joint.probabilities, expected, rtol=0, atol=1e-13)


def test_each_block_keeps_its_own_cap_before_the_final_cap() -> None:
    # The first block is capped at a sub-limit of 3; the total is capped at 10.
    first = additive_shock_losses(shock(2.0, 0.0, 0.0), NAMES, paying({1: 1.0}), paying({1: 1.0}),
                                  linked({(2, 2): 1.0}), (money(3), money(3)), 0, 0, 12)
    total = add_independent_losses(first, block_state(), (money(10), money(10)))
    assert total.joint.probabilities.sum(axis=1)[6:].sum() == 0.0  # never above 3 + 2


def test_omitted_masses_of_blocks_combine() -> None:
    first, second = build("mixed", (1, 1, 1)), block_state(0.2)
    total = add_independent_losses(first, second, (money(10), money(10)))
    a = first.joint.omitted_mass
    assert total.joint.omitted_mass == pytest.approx(a + 0.2 * (1 - a), abs=1e-14)
    assert any("ASSUMED independent" in text for text in total.assumptions)


# ---------- E3 ----------

def test_a_truncated_exact_result_cannot_be_used_for_e3_accuracy() -> None:
    bonds = bond_pair(7, 5)
    result = exact_evaluate(build("mixed", (20, 20, 20)), bonds, money(4))
    report = measure_errors([0.1], Estimand(R2, bonds, "synthetic"),
                            ReferenceProblem(result.distribution, bonds, "synthetic"))
    assert report.status is AccuracyStatus.NOT_AVAILABLE


def test_a_complete_exact_result_can_be_used_for_e3_accuracy() -> None:
    bonds = bond_pair(4, 4)
    state = additive_shock_losses(shock(0.0, 0.0, 0.0), NAMES, paying({1: 1.0}), paying({1: 1.0}),
                                  linked({(1, 1): 1.0}), (money(4), money(4)), 0, 0, 0)
    result = exact_evaluate(state, bonds, None)
    assert result.truncation_bound == 0.0
    report = measure_errors([0.0], Estimand(R1, bonds, "synthetic"),
                            ReferenceProblem(result.distribution, bonds, "synthetic"))
    assert report.status is AccuracyStatus.COMPUTED and report.reference_value == 0.0


# ---------- large means ----------

@pytest.mark.parametrize("means", [(100.0, 100.0, 100.0), (200.0, 0.0, 0.0), (0.0, 200.0, 200.0)], ids=str)
def test_probabilities_stay_normalised_at_large_means(means) -> None:
    each = paying({0: 0.55, 1: 0.35, 2: 0.10})
    state = additive_shock_losses(
        shock(*means), NAMES, each, each, SharedEventAmounts.independent(each, each, NAMES),
        (money(150), money(150)), 330, 330, 330,
    )
    total = math.fsum([*state.joint.probabilities.ravel().tolist(), state.joint.omitted_mass])
    assert total == pytest.approx(1.0, abs=1e-12)
    result = exact_evaluate(state, bond_pair(150, 150), money(150))
    assert 0 <= lower(result, R5) <= lower(result, R2) <= 1

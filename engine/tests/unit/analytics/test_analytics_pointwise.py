"""Per-outcome values and exact money equality (E2 test plan §4). SYNTHETIC data only."""

import numpy as np
import pytest

from fixtures.synthetic_distributions import SYN_A_BONDS, XTS, XTS_CENT, distribution
from quantumrisk.analytics import (
    Bond,
    BondPair,
    LossOutcomes,
    TargetId,
    both_exhausted,
    evaluate_distribution,
    evaluate_pointwise,
    exceedance,
    stop_loss,
)
from quantumrisk.core import EngineValidationError, Money

# l1, l2, R1, R2, R3, R4, R5 for principals A = 100, B = 60 and T = 100 (hand-written table)
ROWS = [
    (0, 0, 0, False, False, 0, False),
    (1, 0, 1, False, False, 0, False),
    (0, 1, 1, False, False, 0, False),
    (1, 1, 2, True, False, 0, False),
    (40, 60, 100, True, False, 0, False),  # L = T
    (100, 0, 100, False, False, 0, False),  # L = T, one bond
    (41, 60, 101, True, True, 1, False),
    (100, 59, 159, True, True, 59, False),
    (99, 60, 159, True, True, 59, False),
    (100, 60, 160, True, True, 60, True),
    (60, 60, 120, True, True, 20, False),
]


def outcomes_from_rows(names=("A", "B"), swap: bool = False) -> LossOutcomes:
    a = [r[0] for r in ROWS]
    b = [r[1] for r in ROWS]
    first, second = (b, a) if swap else (a, b)
    return LossOutcomes(names, np.array(first), np.array(second), XTS)


@pytest.mark.parametrize("swap", [False, True], ids=["A-B order", "B-A order"])
def test_hand_written_table(swap: bool) -> None:
    names = ("B", "A") if swap else ("A", "B")
    values = evaluate_pointwise(outcomes_from_rows(names, swap), SYN_A_BONDS, Money(100, XTS))
    assert values.loss.tolist() == [r[2] for r in ROWS]
    assert values.joint_attachment.tolist() == [r[3] for r in ROWS]
    assert values.exceedance.tolist() == [r[4] for r in ROWS]
    assert values.stop_loss.tolist() == [r[5] for r in ROWS]
    assert values.both_exhausted.tolist() == [r[6] for r in ROWS]
    assert values.missing_reason is None
    assert values.loss.dtype == np.int64 and values.stop_loss.dtype == np.int64
    assert values.exceedance.dtype == np.bool_


def test_get_by_target_returns_the_same_arrays() -> None:
    values = evaluate_pointwise(outcomes_from_rows(), SYN_A_BONDS, Money(100, XTS))
    assert values.get(TargetId.STOP_LOSS) is values.stop_loss
    assert values.get(TargetId.EXPECTED_LOSS) is values.loss


def test_missing_threshold_gives_absent_not_false_or_zero() -> None:
    values = evaluate_pointwise(outcomes_from_rows(), SYN_A_BONDS)
    assert values.exceedance is None and values.stop_loss is None
    assert values.get(TargetId.EXCEEDANCE) is None and values.get(TargetId.STOP_LOSS) is None
    assert "threshold T not supplied" in (values.missing_reason or "")
    assert values.loss.tolist() == [r[2] for r in ROWS]
    assert values.both_exhausted.tolist() == [r[6] for r in ROWS]


def test_outputs_are_read_only() -> None:
    values = evaluate_pointwise(outcomes_from_rows(), SYN_A_BONDS, Money(100, XTS))
    for array in (values.loss, values.joint_attachment, values.exceedance, values.stop_loss, values.both_exhausted):
        with pytest.raises(ValueError):
            array[0] = array[1]


# ---------- exact equality through the money representation ----------

def decimal_bonds() -> BondPair:
    return BondPair(
        Bond("A", Money.of("100.00", XTS_CENT)),
        Bond("B", Money.of("0.30", XTS_CENT)),
    )


def test_exhaustion_requires_exact_equality() -> None:
    assert 0.1 + 0.2 != 0.3  # the floating-point trap that integer money avoids
    full_b = (Money.of("0.10", XTS_CENT) + Money.of("0.20", XTS_CENT)).amount
    full_a = Money.of("100.00", XTS_CENT).amount
    one_cent_short = full_a - 1
    values = evaluate_pointwise(
        LossOutcomes(("A", "B"), np.array([full_a, one_cent_short, full_a]),
                     np.array([full_b, full_b, full_b - 1]), XTS_CENT),
        decimal_bonds(),
    )
    assert values.both_exhausted.tolist() == [True, False, False]


def test_exhaustion_exact_equality_in_a_distribution() -> None:
    full_a = Money.of("100.00", XTS_CENT).amount
    full_b = (Money.of("0.10", XTS_CENT) + Money.of("0.20", XTS_CENT)).amount
    dist = distribution(
        [full_a - 1, full_a], [full_b - 1, full_b], [[0.1, 0.2], [0.3, 0.4]], unit=XTS_CENT
    )
    assert both_exhausted(dist, decimal_bonds()).value == pytest.approx(0.4, abs=1e-12)


def test_threshold_equality_with_decimal_money() -> None:
    # L is built from decimal pieces; T is the same total written once. L = T must not exceed.
    total = (Money.of("0.10", XTS_CENT) + Money.of("0.20", XTS_CENT)).amount
    dist = distribution([0], [total], [[1.0]], unit=XTS_CENT)
    t = Money.of("0.30", XTS_CENT)
    assert exceedance(dist, decimal_bonds(), t).value == 0.0
    assert stop_loss(dist, decimal_bonds(), t).value == 0.0
    below = Money.of("0.29", XTS_CENT)
    assert exceedance(dist, decimal_bonds(), below).value == 1.0
    assert stop_loss(dist, decimal_bonds(), below).value == 1.0  # one count = 0.01


def test_pointwise_and_distribution_agree_when_weighted_in_the_test() -> None:
    rows_a = np.array([r[0] for r in ROWS])
    rows_b = np.array([r[1] for r in ROWS])
    support_a, support_b = np.unique(rows_a), np.unique(rows_b)
    table = np.zeros((support_a.size, support_b.size))
    weights = np.arange(1, len(ROWS) + 1, dtype=float)
    weights /= weights.sum()
    for a, b, w in zip(rows_a, rows_b, weights, strict=True):
        table[np.searchsorted(support_a, a), np.searchsorted(support_b, b)] += w
    t = Money(100, XTS)
    report = evaluate_distribution(distribution(support_a, support_b, table), SYN_A_BONDS, t)
    values = evaluate_pointwise(outcomes_from_rows(), SYN_A_BONDS, t)
    for target in TargetId:
        weighted = float(np.dot(weights, values.get(target).astype(float)))
        assert report.result(target).value == pytest.approx(weighted, rel=1e-12)


def test_pointwise_rejects_outcomes_with_losses_outside_range() -> None:
    for a, b in ([101, 0], [0, 61], [-1, 0], [0, -1]):
        with pytest.raises(EngineValidationError, match="must lie in 0"):
            evaluate_pointwise(LossOutcomes(("A", "B"), np.array([a]), np.array([b]), XTS), SYN_A_BONDS)

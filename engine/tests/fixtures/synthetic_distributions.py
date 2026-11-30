"""SYNTHETIC test distributions (E2 test plan §1 and §2). None is ADB data.

XTS is the ISO 4217 code reserved for testing.
"""

from decimal import Decimal

import numpy as np

from quantumrisk.analytics import Bond, BondPair, LossDistribution
from quantumrisk.core import Duration, JointPMF, Money, MoneyUnit

XTS = MoneyUnit("XTS", Decimal("1"))
XTS_CENT = MoneyUnit("XTS", Decimal("0.01"))

SOURCE = "synthetic test fixture"


def bond_pair(
    principal_a: int, principal_b: int, unit: MoneyUnit = XTS, names: tuple[str, str] = ("A", "B")
) -> BondPair:
    return BondPair(Bond(names[0], Money(principal_a, unit)), Bond(names[1], Money(principal_b, unit)))


def distribution(
    support_a,
    support_b,
    table,
    *,
    omitted: float = 0.0,
    unit: MoneyUnit = XTS,
    names: tuple[str, str] = ("A", "B"),
    term_years: float = 1.0,
    source: str = SOURCE,
    synthetic: bool = True,
) -> LossDistribution:
    joint = JointPMF(
        (np.asarray(support_a, dtype=np.int64), np.asarray(support_b, dtype=np.int64)),
        np.asarray(table, dtype=np.float64),
        names,
        omitted,
    )
    return LossDistribution(joint, unit, Duration(term_years), source, synthetic)


# SYN-A: asymmetric; principals A = 100, B = 60; probabilities in hundredths.
SYN_A_SUPPORT_A = (0, 40, 100)
SYN_A_SUPPORT_B = (0, 25, 60)
SYN_A_HUNDREDTHS = ((50, 10, 5), (10, 8, 2), (5, 6, 4))


def syn_a_table() -> np.ndarray:
    return np.array(SYN_A_HUNDREDTHS, dtype=np.float64) / 100


def syn_a(**kwargs) -> LossDistribution:
    return distribution(SYN_A_SUPPORT_A, SYN_A_SUPPORT_B, syn_a_table(), **kwargs)


def syn_a_without(loss_a: int, loss_b: int) -> LossDistribution:
    """SYN-A with one atom removed and its probability recorded as omitted mass (test plan §3)."""
    i, j = SYN_A_SUPPORT_A.index(loss_a), SYN_A_SUPPORT_B.index(loss_b)
    table = syn_a_table()
    omitted = float(table[i, j])
    table[i, j] = 0.0
    return distribution(SYN_A_SUPPORT_A, SYN_A_SUPPORT_B, table, omitted=omitted)


SYN_A_BONDS = bond_pair(100, 60)


def syn_b(case: str) -> LossDistribution:
    """SYN-B: identical marginals (0.1 total loss each), three dependence structures."""
    both = {"independent": 0.01, "comonotone": 0.10, "exclusive": 0.0}[case]
    only = {"independent": 0.09, "comonotone": 0.0, "exclusive": 0.10}[case]
    neither = {"independent": 0.81, "comonotone": 0.90, "exclusive": 0.80}[case]
    return distribution((0, 10), (0, 10), [[neither, only], [only, both]])


SYN_B_BONDS = bond_pair(10, 10)

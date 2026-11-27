"""Monetary representation. All amounts are synthetic test values, not ADB figures."""

import dataclasses
from decimal import Decimal

import numpy as np
import pytest

from quantumrisk.core import EngineValidationError, Money, MoneyUnit, UnitMismatchError, exact_sum, money_counts
from quantumrisk.core.validation import INT64_MAX, INT64_MIN

USD = MoneyUnit("USD", Decimal("1"))
CENT = MoneyUnit("USD", Decimal("0.01"))
THOUSAND = MoneyUnit("USD", Decimal("1000"))
EUR = MoneyUnit("EUR", Decimal("1"))


# ---------- MoneyUnit ----------

@pytest.mark.parametrize("code", ["usd", "US", "USDX", "", "U$D", 1])
def test_unit_rejects_bad_currency_codes(code: object) -> None:
    with pytest.raises(EngineValidationError, match="currency"):
        MoneyUnit(code, Decimal("1"))  # type: ignore[arg-type]


@pytest.mark.parametrize("value", [0, -1, Decimal("0"), 1.0, True, "abc", "NaN", "Infinity"])
def test_unit_rejects_bad_values(value: object) -> None:
    with pytest.raises(EngineValidationError):
        MoneyUnit("USD", value)  # type: ignore[arg-type]


def test_unit_values_are_normalised() -> None:
    assert MoneyUnit("USD", Decimal("1.00")) == USD
    assert MoneyUnit("USD", "1") == USD  # type: ignore[arg-type]
    assert MoneyUnit("USD", Decimal("1E+3")) == THOUSAND
    assert hash(MoneyUnit("USD", Decimal("1.0"))) == hash(USD)
    assert str(THOUSAND) == "1000 USD" and str(CENT) == "0.01 USD"


# ---------- exact conversion ----------

@pytest.mark.parametrize(
    ("amount", "unit", "counts"),
    [
        ("12345000", USD, 12_345_000),
        ("12345000", CENT, 1_234_500_000),
        ("12345000", THOUSAND, 12_345),
        (Decimal("0.10"), CENT, 10),
        ("-5", USD, -5),
        (Decimal("1E+3"), USD, 1000),
        (np.int64(12), USD, 12),
    ],
)
def test_money_of_converts_exactly(amount: object, unit: MoneyUnit, counts: int) -> None:
    assert Money.of(amount, unit).amount == counts


@pytest.mark.parametrize(("amount", "unit"), [("1500", THOUSAND), ("0.105", CENT), ("0.5", USD)])
def test_money_of_rejects_non_multiples_instead_of_rounding(amount: str, unit: MoneyUnit) -> None:
    with pytest.raises(EngineValidationError, match="not an exact multiple"):
        Money.of(amount, unit)


@pytest.mark.parametrize("amount", [0.1, 1.0, np.float64(3.0), True, None, [1], "1e", "NaN"])
def test_money_of_rejects_floats_and_invalid_input(amount: object) -> None:
    with pytest.raises(EngineValidationError):
        Money.of(amount, USD)


def test_no_floating_point_drift() -> None:
    # 0.1 + 0.2 != 0.3 in binary floating point; exact money must not inherit that.
    assert 0.1 + 0.2 != 0.3
    assert Money.of("0.1", CENT) + Money.of("0.2", CENT) == Money.of("0.3", CENT)
    total = Money(0, CENT)
    for _ in range(1000):
        total = total + Money.of("0.01", CENT)
    assert total == Money.of("10", CENT)
    assert total.to_decimal() == Decimal("10.00")


def test_to_decimal_is_exact() -> None:
    assert Money(3, CENT).to_decimal() == Decimal("0.03")
    assert Money(INT64_MAX, THOUSAND).to_decimal() == Decimal(INT64_MAX) * 1000


# ---------- integer range ----------

def test_int64_bounds() -> None:
    assert Money(INT64_MAX, USD).amount == INT64_MAX
    assert Money(INT64_MIN, USD).amount == INT64_MIN
    with pytest.raises(EngineValidationError):
        Money(INT64_MAX + 1, USD)
    with pytest.raises(EngineValidationError):
        Money(INT64_MAX, USD) + Money(1, USD)
    with pytest.raises(EngineValidationError):
        Money(INT64_MAX, USD) * 2
    with pytest.raises(EngineValidationError):
        Money.of(str(INT64_MAX + 1), USD)


@pytest.mark.parametrize("amount", [True, 1.0, "5", None])
def test_constructor_requires_integer_counts(amount: object) -> None:
    with pytest.raises(EngineValidationError):
        Money(amount, USD)  # type: ignore[arg-type]


def test_constructor_requires_unit() -> None:
    with pytest.raises(EngineValidationError):
        Money(1, "USD")  # type: ignore[arg-type]


# ---------- arithmetic and comparison ----------

def test_arithmetic_same_unit() -> None:
    a, b = Money(45, USD), Money(12, USD)
    assert a + b == Money(57, USD)
    assert a - b == Money(33, USD)
    assert -a == Money(-45, USD)
    assert a * 2 == 2 * a == Money(90, USD)
    assert b < a and b <= a and a > b and a >= b and a >= Money(45, USD)
    assert Money(0, USD).is_zero() and Money(-1, USD).is_negative()


def test_different_units_never_mix() -> None:
    with pytest.raises(UnitMismatchError):
        Money(1, USD) + Money(1, EUR)
    with pytest.raises(UnitMismatchError):
        Money(1, USD) - Money(1, CENT)
    with pytest.raises(UnitMismatchError):
        _ = Money(1, USD) < Money(1, THOUSAND)
    assert Money(100, CENT) != Money(1, USD)  # equal value, different representation


@pytest.mark.parametrize("factor", [1.5, 2.0, True, Decimal("2")])
def test_multiplication_only_by_integers(factor: object) -> None:
    with pytest.raises(TypeError):
        Money(1, USD) * factor  # type: ignore[operator]


def test_comparison_with_non_money_fails() -> None:
    with pytest.raises(TypeError):
        _ = Money(1, USD) < 2  # type: ignore[operator]
    with pytest.raises(TypeError):
        Money(1, USD) + 1  # type: ignore[operator]


def test_money_is_immutable_and_hashable() -> None:
    m = Money(5, USD)
    with pytest.raises(dataclasses.FrozenInstanceError):
        m.amount = 6  # type: ignore[misc]
    assert len({Money(5, USD), Money(5, USD), Money(5, CENT)}) == 2


def test_string_form() -> None:
    assert str(Money(1_234_500_000, CENT)) == "12345000 USD"
    assert str(Money(3, CENT)) == "0.03 USD"


# ---------- arrays ----------

def test_money_counts_validation() -> None:
    assert money_counts([1, 2, 3]).dtype == np.int64
    with pytest.raises(EngineValidationError):
        money_counts([1.0, 2.0])
    with pytest.raises(EngineValidationError):
        money_counts([True])


def test_exact_sum_handles_overflow_that_numpy_wraps() -> None:
    values = np.array([INT64_MAX, 1], dtype=np.int64)
    with np.errstate(over="ignore"):
        wrapped = int(values.sum())
    assert wrapped != 2**63  # demonstrates NumPy's silent wrap-around
    assert exact_sum(values) == 2**63
    assert exact_sum([INT64_MIN, -1]) == -(2**63) - 1


@pytest.mark.parametrize("seed", [0, 1, 42, 2026])
def test_exact_sum_matches_python_integers(seed: int) -> None:
    rng = np.random.default_rng(seed)  # test-data generation only
    values = rng.integers(-(10**12), 10**12, size=10_000, dtype=np.int64)
    assert exact_sum(values) == sum(int(v) for v in values.tolist())
    assert exact_sum([]) == 0

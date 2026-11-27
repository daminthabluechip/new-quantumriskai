"""Exact monetary representation.

Design (see docs/architecture/adr/0001-engine-core.md):

* A monetary amount is an integer count of a ``MoneyUnit``. A unit is a
  currency plus the currency value of one count (for example USD 1, USD 0.01
  or USD 1000).
* No global unit is assumed. The unit for the ADB benchmark depends on its
  payout tables (MI-21) and is chosen only when they are available.
* Floats are never accepted for money. Conversions that are not exact raise
  an error; nothing is rounded.
* Counts are limited to the int64 range so they can be stored in NumPy arrays.

Exactness matters because the "both bonds exhausted" target tests
``L_i = P_i`` for equality (specification §4).
"""

import re
from dataclasses import dataclass
from decimal import Decimal, Inexact, InvalidOperation, localcontext
from typing import Any

import numpy as np
import numpy.typing as npt

from quantumrisk.core.errors import EngineValidationError, UnitMismatchError
from quantumrisk.core.validation import INT64_MAX, INT64_MIN, require_int, require_int64_array

_CURRENCY_CODE = re.compile(r"^[A-Z]{3}$")
_DECIMAL_PRECISION = 100  # digits; far above any int64 count times a unit value


def _to_decimal(name: str, value: Any) -> Decimal:
    """Convert int, str or Decimal to a finite Decimal. Floats and bools are rejected."""
    if isinstance(value, (bool, np.bool_)):
        raise EngineValidationError(name, "must not be a boolean")
    if isinstance(value, (float, np.floating)):
        raise EngineValidationError(
            name, "floats are not accepted for money; pass an int, a decimal string or a Decimal"
        )
    if isinstance(value, Decimal):
        result = value
    elif isinstance(value, (int, np.integer)):
        result = Decimal(int(value))
    elif isinstance(value, str):
        try:
            result = Decimal(value.strip())
        except InvalidOperation as exc:
            raise EngineValidationError(name, f"is not a valid decimal number: {value!r}") from exc
    else:
        raise EngineValidationError(name, f"unsupported type {type(value).__name__}")
    if not result.is_finite():
        raise EngineValidationError(name, "must be finite")
    return result


def _canonical_decimal_text(value: Decimal) -> str:
    """Plain (non-scientific) text with no trailing zeros, e.g. '1000', '0.01'."""
    text = format(value.normalize(), "f")
    return "0" if text in {"-0", "0"} else text


@dataclass(frozen=True, slots=True)
class MoneyUnit:
    """One count of money equals ``value`` units of ``currency``."""

    currency: str
    value: Decimal

    def __post_init__(self) -> None:
        if not isinstance(self.currency, str) or not _CURRENCY_CODE.match(self.currency):
            raise EngineValidationError("currency", "must be a three-letter upper-case code such as 'USD'")
        value = _to_decimal("unit value", self.value)
        if value <= 0:
            raise EngineValidationError("unit value", "must be positive")
        # Normalise so that equal units compare and hash equally (Decimal('1.0') == Decimal('1')).
        object.__setattr__(self, "value", Decimal(_canonical_decimal_text(value)))

    def count_of(self, amount: Any) -> int:
        """Number of counts in ``amount`` (int, str or Decimal currency amount). Exact or error."""
        decimal_amount = _to_decimal("amount", amount)
        with localcontext() as ctx:
            ctx.prec = _DECIMAL_PRECISION
            ctx.traps[Inexact] = True
            try:
                quotient = decimal_amount / self.value
            except Inexact as exc:
                raise EngineValidationError(
                    "amount", f"{decimal_amount} is not an exact multiple of the unit {self}"
                ) from exc
        if quotient != quotient.to_integral_value():
            raise EngineValidationError("amount", f"{decimal_amount} is not an exact multiple of the unit {self}")
        return require_int("amount in counts", int(quotient), minimum=INT64_MIN, maximum=INT64_MAX)

    def __str__(self) -> str:
        return f"{_canonical_decimal_text(self.value)} {self.currency}"


@dataclass(frozen=True, slots=True)
class Money:
    """An exact monetary amount: ``amount`` counts of ``unit``."""

    amount: int
    unit: MoneyUnit

    def __post_init__(self) -> None:
        object.__setattr__(
            self, "amount", require_int("amount", self.amount, minimum=INT64_MIN, maximum=INT64_MAX)
        )
        if not isinstance(self.unit, MoneyUnit):
            raise EngineValidationError("unit", "must be a MoneyUnit")

    @classmethod
    def of(cls, amount: Any, unit: MoneyUnit) -> "Money":
        """Create from a currency amount (int, decimal string or Decimal), e.g. Money.of('125.50', cents)."""
        return cls(unit.count_of(amount), unit)

    def to_decimal(self) -> Decimal:
        """Exact currency value as a Decimal."""
        with localcontext() as ctx:
            ctx.prec = _DECIMAL_PRECISION
            return self.unit.value * self.amount

    def is_zero(self) -> bool:
        return self.amount == 0

    def is_negative(self) -> bool:
        return self.amount < 0

    def _same_unit(self, other: object) -> "Money":
        if not isinstance(other, Money):
            raise TypeError(f"cannot combine Money with {type(other).__name__}")
        if other.unit != self.unit:
            raise UnitMismatchError(f"units differ: {self.unit} and {other.unit}")
        return other

    def __add__(self, other: object) -> "Money":
        return Money(self.amount + self._same_unit(other).amount, self.unit)

    def __sub__(self, other: object) -> "Money":
        return Money(self.amount - self._same_unit(other).amount, self.unit)

    def __neg__(self) -> "Money":
        return Money(-self.amount, self.unit)

    def __mul__(self, factor: object) -> "Money":
        if isinstance(factor, (bool, np.bool_)) or not isinstance(factor, (int, np.integer)):
            raise TypeError("Money can only be multiplied by an integer")
        return Money(self.amount * int(factor), self.unit)

    __rmul__ = __mul__

    def __lt__(self, other: object) -> bool:
        return self.amount < self._same_unit(other).amount

    def __le__(self, other: object) -> bool:
        return self.amount <= self._same_unit(other).amount

    def __gt__(self, other: object) -> bool:
        return self.amount > self._same_unit(other).amount

    def __ge__(self, other: object) -> bool:
        return self.amount >= self._same_unit(other).amount

    def __str__(self) -> str:
        return f"{_canonical_decimal_text(self.to_decimal())} {self.unit.currency}"


def money_counts(values: Any, name: str = "money counts") -> npt.NDArray[np.int64]:
    """Validate an array of money counts (integers only) and return a read-only int64 copy."""
    return require_int64_array(name, values)


def exact_sum(values: Any, name: str = "money counts") -> int:
    """Exact sum of integer money counts, returned as a Python int.

    NumPy int64 sums silently wrap on overflow. This uses NumPy only when the
    result provably fits in int64, and falls back to exact Python integers otherwise.
    """
    counts = money_counts(values, name)
    if counts.size == 0:
        return 0
    max_abs = max(int(counts.max()), -int(counts.min()))
    if max_abs * counts.size <= INT64_MAX:
        return int(counts.sum(dtype=np.int64))
    return sum(int(v) for v in counts.ravel().tolist())

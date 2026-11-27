import dataclasses
import math
from decimal import Decimal
from enum import Enum

import numpy as np
import pytest

from quantumrisk.core import Duration, Money, MoneyUnit, Phase, Rate, canonical_json, config_hash


@dataclasses.dataclass(frozen=True)
class SyntheticConfig:
    """Synthetic configuration for hashing tests (not an engine or ADB configuration)."""

    name: str
    count: int
    weight: float
    tags: tuple[str, ...] = ()


def test_canonical_json_exact_form() -> None:
    # Hand-written expected text: guards the canonical format against accidental change.
    value = {"b": 1, "a": [True, None, 0.5, "x"], "c": Decimal("1.50")}
    expected = '{"a":[true,null,{"__float__":"0.5"},"x"],"b":1,"c":{"__decimal__":"1.5"}}'
    assert canonical_json(value) == expected


def test_key_order_does_not_change_hash() -> None:
    assert config_hash({"a": 1, "b": 2}) == config_hash({"b": 2, "a": 1})


def test_equal_configs_hash_equally_and_changes_are_detected() -> None:
    base = SyntheticConfig("x", 3, 0.25, ("t",))
    assert config_hash(base) == config_hash(SyntheticConfig("x", 3, 0.25, ("t",)))
    for changed in (
        dataclasses.replace(base, name="y"),
        dataclasses.replace(base, count=4),
        dataclasses.replace(base, weight=0.25000000000000006),  # next float up
        dataclasses.replace(base, tags=("t", "u")),
    ):
        assert config_hash(changed) != config_hash(base)


def test_types_are_distinguished() -> None:
    assert config_hash(1) != config_hash(1.0)
    assert config_hash("training") != config_hash(Phase.TRAINING)
    assert config_hash(np.array([1, 2])) != config_hash(np.array([1.0, 2.0]))
    assert config_hash([1, 2]) != config_hash(np.array([1, 2]))


def test_equal_decimals_hash_equally() -> None:
    assert config_hash(Decimal("1.0")) == config_hash(Decimal("1")) == config_hash(Decimal("1E+0"))


def test_engine_types_are_hashable() -> None:
    usd = MoneyUnit("USD", Decimal("1"))
    assert config_hash(Money(5, usd)) == config_hash(Money.of("5", usd))
    assert config_hash(Rate(0.1, Duration(1))) != config_hash(Rate(0.1, Duration(3)))


def test_hash_is_hex_sha256() -> None:
    digest = config_hash({"a": 1})
    assert len(digest) == 64 and all(c in "0123456789abcdef" for c in digest)


@pytest.mark.parametrize("bad", [math.nan, math.inf, {1: "x"}, object(), {1.5}])
def test_invalid_values_rejected(bad: object) -> None:
    with pytest.raises((ValueError, TypeError)):
        config_hash(bad)


def test_enum_values_are_tagged() -> None:
    class Colour(Enum):
        RED = "red"

    assert '"__enum__":"Colour"' in canonical_json(Colour.RED)

import math

import numpy as np
import pytest

from quantumrisk.core import Dimension, Duration, EngineValidationError, Probability, Rate, StateSpace


# ---------- Probability, Duration, Rate ----------

@pytest.mark.parametrize("value", [0, 0.0, 0.5, 1, 1.0])
def test_probability_accepts_unit_interval(value: float) -> None:
    p = Probability(value)
    assert isinstance(p, float) and p == float(value)


@pytest.mark.parametrize("value", [-0.1, 1.1, math.nan, math.inf, True, "0.5", None])
def test_probability_rejects_invalid(value: object) -> None:
    with pytest.raises(EngineValidationError):
        Probability(value)


@pytest.mark.parametrize("years", [0, -1, math.nan, math.inf, True, "3"])
def test_duration_rejects_invalid(years: object) -> None:
    with pytest.raises(EngineValidationError):
        Duration(years)  # type: ignore[arg-type]


def test_rate_requires_time_basis_and_non_negative_value() -> None:
    assert str(Rate(0.25, Duration(1))) == "0.25 per 1 year(s)"
    assert Rate(0, Duration(3)).value == 0.0
    with pytest.raises(EngineValidationError):
        Rate(-0.1, Duration(1))
    with pytest.raises(EngineValidationError):
        Rate(0.1, 1)  # type: ignore[arg-type]
    with pytest.raises(EngineValidationError):
        Rate(math.nan, Duration(1))


def test_rate_has_no_conversion_to_probability() -> None:
    # Converting a rate to a probability needs a process assumption (MI-04); the core must not offer one.
    public = {name for name in dir(Rate) if not name.startswith("_")}
    assert public == {"value", "period"}


# ---------- Dimension, StateSpace ----------

def test_dimension_validation() -> None:
    with pytest.raises(EngineValidationError):
        Dimension("", 2)
    with pytest.raises(EngineValidationError):
        Dimension("x", 0)
    with pytest.raises(EngineValidationError):
        Dimension("x", 2.0)  # type: ignore[arg-type]


def test_state_space_structure() -> None:
    space = StateSpace((Dimension("a", 2), Dimension("b", 3)))
    assert space.ndim == 2 and space.shape == (2, 3) and space.size == 6 and space.names == ("a", "b")
    with pytest.raises(EngineValidationError, match="at least one"):
        StateSpace(())
    with pytest.raises(EngineValidationError, match="unique"):
        StateSpace((Dimension("a", 2), Dimension("a", 3)))
    with pytest.raises(EngineValidationError):
        StateSpace(("a",))  # type: ignore[arg-type]


def test_validate_states_accepts_valid_and_returns_readonly_copy() -> None:
    space = StateSpace((Dimension("a", 2), Dimension("b", 3)))
    states = np.array([[0, 0], [1, 2]], dtype=np.int32)
    validated = space.validate_states(states)
    assert validated.dtype == np.int64 and not validated.flags.writeable
    empty = space.validate_states(np.empty((0, 2), dtype=np.int64))
    assert empty.shape == (0, 2)


@pytest.mark.parametrize(
    "states",
    [
        np.array([0, 1]),  # 1-D
        np.array([[0, 1, 0]]),  # wrong number of columns
        np.array([[2, 0]]),  # index == size
        np.array([[0, -1]]),  # negative
        np.array([[0.0, 1.0]]),  # float dtype
        np.array([[True, False]]),  # bool dtype
    ],
)
def test_validate_states_rejects_invalid(states: np.ndarray) -> None:
    space = StateSpace((Dimension("a", 2), Dimension("b", 3)))
    with pytest.raises(EngineValidationError):
        space.validate_states(states)


def test_flat_index_is_row_major() -> None:
    space = StateSpace((Dimension("a", 2), Dimension("b", 3)))
    states = np.array([[a, b] for a in range(2) for b in range(3)])
    assert space.flat_index(states).tolist() == list(range(6))


def test_huge_state_space_reports_exact_size_but_refuses_flat_index() -> None:
    space = StateSpace(tuple(Dimension(f"d{i}", 1000) for i in range(8)))  # 10**24 states
    assert space.size == 10**24
    with pytest.raises(EngineValidationError, match="too large"):
        space.flat_index(np.zeros((1, 8), dtype=np.int64))

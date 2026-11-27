"""Shared test helpers. Every model here is a SYNTHETIC test model, not an ADB model."""

from pathlib import Path

import numpy as np
import numpy.typing as npt
import pytest

from quantumrisk.core import Dimension, StateSpace

ENGINE_ROOT = Path(__file__).resolve().parents[1]
SRC_ROOT = ENGINE_ROOT / "src"

# Seeds used wherever a test is repeated over several seeds (including extremes of the allowed range).
SEEDS = [0, 1, 42, 2**32 + 7, 2**64 + 3, 2**128 - 1]


class SyntheticTableModel:
    """SYNTHETIC test model: probabilities read from a fixed table.

    It records its own calls and evaluations independently of the engine's
    counter, so tests can verify the counter against an independent tally.
    """

    def __init__(self, table: npt.NDArray[np.float64], names: tuple[str, ...]) -> None:
        self._table = np.asarray(table, dtype=np.float64)
        self._space = StateSpace(tuple(Dimension(n, s) for n, s in zip(names, self._table.shape, strict=True)))
        self.calls = 0
        self.evaluations = 0
        self.fail_next = False
        self.bad_output: npt.NDArray[np.float64] | None = None

    @property
    def state_space(self) -> StateSpace:
        return self._space

    def probability(self, states: npt.NDArray[np.int64]) -> npt.NDArray[np.float64]:
        self.calls += 1
        self.evaluations += int(states.shape[0])
        if self.fail_next:
            self.fail_next = False
            raise RuntimeError("synthetic model failure")
        if self.bad_output is not None:
            return self.bad_output
        return self._table[tuple(states.T)]


@pytest.fixture
def synthetic_model() -> SyntheticTableModel:
    # 2 x 3 synthetic table summing to 1 (values chosen only for testing).
    table = np.array([[0.10, 0.20, 0.05], [0.15, 0.30, 0.20]])
    return SyntheticTableModel(table, ("a", "b"))

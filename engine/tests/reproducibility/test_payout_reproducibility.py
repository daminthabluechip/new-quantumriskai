"""E4 reproducibility and immutability (test plan §5). SYNTHETIC data only."""

import dataclasses
import json
import subprocess
import sys

import numpy as np
import pytest

from conftest import ENGINE_ROOT, SRC_ROOT
from fixtures.synthetic_contracts import TERM, bond, events
from quantumrisk.payout import EventSet, PerilEvents, portfolio_losses

ROWS = {("A", "alpha"): [(0, 7.0), (1, 5.0)], ("B", "alpha"): [(1, 9.0)]}


def snapshot() -> list:
    result = portfolio_losses(bond("A"), bond("B"), events(ROWS, 3))
    return [result.losses_first.tolist(), result.losses_second.tolist(), result.total.tolist(), result.input_hash]


def test_repeated_and_separate_process_results_are_identical() -> None:
    assert snapshot() == snapshot()
    code = (
        "import sys, json; sys.path[:0] = sys.argv[1:];"
        "from test_payout_reproducibility import snapshot; print(json.dumps(snapshot()))"
    )
    tests = ENGINE_ROOT / "tests"
    out = subprocess.run(
        [sys.executable, "-I", "-c", code, str(SRC_ROOT), str(tests), str(tests / "reproducibility")],
        capture_output=True, text=True, check=True, timeout=120,
    ).stdout
    assert json.loads(out.strip().splitlines()[-1]) == snapshot()


def test_changing_the_callers_data_changes_nothing() -> None:
    values, index = np.array([7.0, 5.0]), np.array([0, 1])
    tables = {("A", "alpha"): PerilEvents(values, index), ("B", "alpha"): PerilEvents([9.0], [1])}
    event_set = EventSet(tables, 3, TERM, "synthetic events", True)
    values[:] = 100.0
    index[:] = 2
    tables.clear()
    result = portfolio_losses(bond("A"), bond("B"), event_set)
    assert [result.losses_first.tolist(), result.losses_second.tolist()] == snapshot()[:2]


def test_inputs_and_results_are_immutable() -> None:
    event_set = events(ROWS, 3)
    result = portfolio_losses(bond("A"), bond("B"), event_set)
    with pytest.raises(TypeError):
        event_set.tables[("A", "alpha")] = PerilEvents([], [])  # type: ignore[index]
    for array in (result.total, result.losses_first, result.cover_payouts[0].payouts,
                  event_set.tables[("A", "alpha")].values, event_set.tables[("A", "alpha")].outcome_index):
        with pytest.raises(ValueError):
            array[0] = 1
    with pytest.raises(dataclasses.FrozenInstanceError):
        result.synthetic = False  # type: ignore[misc]


def test_runs_on_different_events_never_share_a_hash() -> None:
    changed = {**ROWS, ("B", "alpha"): [(1, 9.5)]}  # same payouts, different event
    first, second = (portfolio_losses(bond("A"), bond("B"), events(rows, 3)) for rows in (ROWS, changed))
    assert first.total.tolist() == second.total.tolist()
    assert first.input_hash != second.input_hash


def test_synthetic_events_keep_the_result_synthetic_even_under_unlabelled_contracts() -> None:
    result = portfolio_losses(bond("A", synthetic=False), bond("B", synthetic=False), events(ROWS, 3))
    assert result.synthetic is True

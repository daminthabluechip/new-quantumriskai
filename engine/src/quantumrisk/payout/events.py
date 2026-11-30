"""Caller-supplied events: for each cover, one trigger value per event and its outcome number.

E4 generates no events. Events carry no dates, so the engine cannot check that
they fall inside the contract term or that their order is their order in time.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType

import numpy as np
import numpy.typing as npt

from quantumrisk.core import Duration, EngineValidationError
from quantumrisk.core.validation import require_identifier, require_int
from quantumrisk.payout.accumulation import require_outcome_index
from quantumrisk.payout.steps import require_trigger_values

CoverKey = tuple[str, str]  # (bond name, cover name)


@dataclass(frozen=True, eq=False)
class PerilEvents:
    """Parallel arrays: ``values[i]`` belongs to outcome ``outcome_index[i]``.

    The order of rows within one outcome is its event order. Both arrays may be empty.
    """

    values: npt.NDArray[np.float64]
    outcome_index: npt.NDArray[np.int64]

    def __post_init__(self) -> None:
        values = require_trigger_values("values", self.values)
        raw = np.asarray(self.outcome_index)
        if raw.size == 0 and raw.ndim == 1:
            raw = raw.astype(np.int64)
        index = require_outcome_index("outcome_index", raw, np.iinfo(np.int64).max)
        if values.shape != index.shape:
            raise EngineValidationError("outcome_index", f"has {index.size} entries for {values.size} values")
        object.__setattr__(self, "values", values)
        object.__setattr__(self, "outcome_index", index)


@dataclass(frozen=True, eq=False)
class EventSet:
    """All events of ``n_outcomes`` outcomes. ``tables`` maps (bond, cover) to its events."""

    tables: Mapping[CoverKey, PerilEvents]
    n_outcomes: int
    term: Duration
    source: str
    synthetic: bool

    def __post_init__(self) -> None:
        n = require_int("n_outcomes", self.n_outcomes, minimum=1)
        if not isinstance(self.tables, Mapping):
            raise EngineValidationError("tables", "must map (bond name, cover name) to PerilEvents")
        tables: dict[CoverKey, PerilEvents] = {}
        for key, events in self.tables.items():
            if not isinstance(key, tuple) or len(key) != 2:
                raise EngineValidationError("tables", f"key {key!r} is not a (bond name, cover name) pair")
            for part in key:
                require_identifier("table key", part)
            if not isinstance(events, PerilEvents):
                raise EngineValidationError("tables", f"entry {key!r} must be PerilEvents")
            require_outcome_index(f"outcome_index of {key!r}", events.outcome_index, n)
            tables[key] = events
        if not isinstance(self.term, Duration):
            raise EngineValidationError("term", "must be a Duration")
        require_identifier("source", self.source)
        if not isinstance(self.synthetic, bool):
            raise EngineValidationError("synthetic", "must be True or False")
        object.__setattr__(self, "n_outcomes", n)
        object.__setattr__(self, "tables", MappingProxyType(tables))

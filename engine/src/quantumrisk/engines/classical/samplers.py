"""Samplers of the two bond losses over one term (formula reference F-S2; [STD]).

**Candidate, synthetic models only.** A sampler draws from the same model that
the E7 exact engine evaluates, except that event counts are **not** cut off.

All randomness comes from the ``numpy.random.Generator`` that is passed in.
No sampler calls ``p(x)`` of a ``ProbabilityModel``.
"""

import math
from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Any, Protocol

import numpy as np
import numpy.typing as npt

from quantumrisk.core import Duration, EngineValidationError, Money, MoneyUnit, UnitMismatchError, config_hash
from quantumrisk.core.validation import readonly_copy, require_identifier, require_int, require_int64_array
from quantumrisk.models.dependence import CommonShockModel
from quantumrisk.models.hazard import EventAmount
from quantumrisk.models.state_models import LatentMixtureModel
from quantumrisk.models.term_state.joint_losses import SharedEventAmounts, TermState, money_quantity

MAX_CAP = 2**52
COUNT_KINDS = ("first", "second", "shared")
# A table this close to 1 is complete; the same fixed allowance as E2's rounding rule.
COMPLETE_SLACK = 4 * float(np.finfo(np.float64).eps)

Losses = tuple[npt.NDArray[np.int64], npt.NDArray[np.int64]]


class LossSampler(Protocol):
    names: tuple[str, str]
    unit: MoneyUnit
    term: Duration
    source: str
    synthetic: bool
    assumptions: tuple[str, ...]
    model_hash: str

    def sample(self, count: int, rng: np.random.Generator) -> Losses: ...


def inverse_cdf(cumulative: npt.NDArray[np.float64], uniforms: npt.NDArray[np.float64]) -> npt.NDArray[np.int64]:
    """Index of the first entry whose cumulative probability is **greater than** u, for u in [0, 1).

    "Greater than" (not "at least") so that a zero-probability entry is never drawn.
    A u at or beyond the last cumulative value, possible only through rounding,
    gives the last entry that has positive probability.
    """
    last = int(np.searchsorted(cumulative, cumulative[-1], side="left"))
    return np.minimum(np.searchsorted(cumulative, uniforms, side="right"), last).astype(np.int64)


def _require_count(count: Any) -> int:
    return require_int("count", count, minimum=1)


def _require_rng(rng: Any) -> np.random.Generator:
    if not isinstance(rng, np.random.Generator):
        raise EngineValidationError("rng", "must be a numpy.random.Generator from SeedManager")
    return rng


def _require_names(names: Any) -> tuple[str, str]:
    if isinstance(names, str) or len(tuple(names)) != 2:
        raise EngineValidationError("names", "must hold exactly two bond names")
    first, second = (require_identifier("bond name", n) for n in names)
    if first == second:
        raise EngineValidationError("names", "must differ")
    return first, second


def _require_caps(caps: Any) -> tuple[int, int, MoneyUnit]:
    if not isinstance(caps, (tuple, list)) or len(caps) != 2 or not all(isinstance(c, Money) for c in caps):
        raise EngineValidationError("caps", "must be two Money amounts, one per bond")
    if caps[0].unit != caps[1].unit:
        raise UnitMismatchError(f"cap units differ: {caps[0].unit} and {caps[1].unit}")
    if not all(0 < c.amount <= MAX_CAP for c in caps):
        raise EngineValidationError("caps", "must be positive and at most 2**52 counts")
    return caps[0].amount, caps[1].amount, caps[0].unit


def full_table_cells(sampler: object) -> int:
    """Cells of the complete joint tables a sampler reads as a whole (0 for an event model)."""
    if isinstance(sampler, TableLossSampler):
        return int(sampler.state.joint.probabilities.size)
    if isinstance(sampler, CombinedLossSampler):
        return full_table_cells(sampler.first) + full_table_cells(sampler.second)
    return 0


@dataclass(frozen=True, eq=False)
class ShockLossSampler:
    """E7's additive common-shock model, drawn event by event. Counts are not cut off."""

    model: CommonShockModel
    names: tuple[str, str]
    first_amount: EventAmount
    second_amount: EventAmount
    shared_amounts: SharedEventAmounts
    caps: tuple[Money, Money]
    unit: MoneyUnit = field(init=False)
    term: Duration = field(init=False)
    source: str = field(init=False)
    synthetic: bool = field(init=False)
    assumptions: tuple[str, ...] = field(init=False)
    model_hash: str = field(init=False)

    def __post_init__(self) -> None:
        if not isinstance(self.model, CommonShockModel):
            raise EngineValidationError("model", "must be a CommonShockModel")
        names = _require_names(self.names)
        _, _, unit = _require_caps(self.caps)
        inputs = (
            ("first_amount", self.first_amount, EventAmount),
            ("second_amount", self.second_amount, EventAmount),
            ("shared_amounts", self.shared_amounts, SharedEventAmounts),
        )
        for name, value, expected in inputs:
            if not isinstance(value, expected):
                raise EngineValidationError(name, f"must be {expected.__name__}, got {type(value).__name__}")
            if value.quantity != money_quantity(unit):
                raise EngineValidationError(name, f"payouts must be labelled {money_quantity(unit)!r}")
        joint = self.shared_amounts.joint
        if sorted(joint.names) != sorted(names):
            raise EngineValidationError("shared_amounts", f"names {joint.names} do not match {names}")
        values = [value for _, value, _ in inputs]
        digest = config_hash({
            "kind": "shock_sampler",
            "rates": [self.model.first_own, self.model.second_own, self.model.shared], "term": self.model.term,
            "model_source": self.model.source, "model_synthetic": self.model.synthetic, "names": list(names),
            "own": [[a.pmf.support, a.pmf.probabilities, a.source, a.synthetic] for a in values[:2]],
            "shared": [list(joint.names), joint.axes[0], joint.axes[1], joint.probabilities,
                       self.shared_amounts.source, self.shared_amounts.synthetic],
            "caps": list(self.caps),
        })
        for name, value in (
            ("names", names),
            ("caps", tuple(self.caps)),
            ("unit", unit),
            ("term", self.model.term),
            ("source", " | ".join(dict.fromkeys([self.model.source, *(v.source for v in values)]))),
            ("synthetic", self.model.synthetic or any(v.synthetic for v in values)),
            ("assumptions", (
                "Common-shock Poisson counts (candidate, not confirmed as the ADB model).",
                "Event payouts are independent of each other and of the counts, and are added over the term.",
            )),
            ("model_hash", digest),
        ):
            object.__setattr__(self, name, value)

    def sample(self, count: int, rng: np.random.Generator) -> Losses:
        return self.draw(count, rng).losses

    def draw(
        self, count: int, rng: np.random.Generator, fixed_counts: dict[str, npt.NDArray[np.int64]] | None = None
    ) -> "ShockDraw":
        """Draw whole histories. ``fixed_counts`` replaces the Poisson draw of the named counts
        ("first", "second", "shared") with the given values. Without it, the random numbers used
        and the losses are exactly those of ``sample``.
        """
        n = _require_count(count)
        generator = _require_rng(rng)
        fixed = fixed_counts or {}
        if not set(fixed) <= set(COUNT_KINDS):
            raise EngineValidationError("fixed_counts", f"keys must be among {COUNT_KINDS}")
        owners = np.arange(n)
        totals = [np.zeros(n, dtype=np.int64), np.zeros(n, dtype=np.int64)]
        counts: dict[str, npt.NDArray[np.int64]] = {}
        events: dict[str, tuple[npt.NDArray[np.int64], npt.NDArray[np.int64]]] = {}

        def event_counts(kind: str, mean: float) -> npt.NDArray[np.int64]:
            if kind not in fixed:
                return generator.poisson(mean, n)
            values = np.asarray(fixed[kind])
            if values.shape != (n,) or not np.issubdtype(values.dtype, np.integer) or values.min() < 0:
                raise EngineValidationError("fixed_counts", f"{kind} needs {n} non-negative integers")
            return values.astype(np.int64)

        # Own events: draw each sample's count, then one payout per event.
        own_means = self.model.own_means
        for bond, (kind, amount) in enumerate((("first", self.first_amount), ("second", self.second_amount))):
            counts[kind] = event_counts(kind, own_means[bond])
            drawn = inverse_cdf(np.cumsum(amount.pmf.probabilities), generator.random(int(counts[kind].sum())))
            index = np.repeat(owners, counts[kind])
            np.add.at(totals[bond], index, amount.pmf.support[drawn])
            events[kind] = (index, drawn)

        # Shared events: ONE draw from the joint table gives both payouts.
        table, first_axis, second_axis = self.shared_table()
        counts["shared"] = event_counts("shared", self.model.shared_mean)
        cells = inverse_cdf(np.cumsum(table.ravel()), generator.random(int(counts["shared"].sum())))
        rows, columns = np.divmod(cells, table.shape[1])
        index = np.repeat(owners, counts["shared"])
        np.add.at(totals[0], index, first_axis[rows])
        np.add.at(totals[1], index, second_axis[columns])
        events["shared"] = (index, cells)

        losses = (np.minimum(totals[0], self.caps[0].amount), np.minimum(totals[1], self.caps[1].amount))
        return ShockDraw(losses, counts, events)

    def shared_table(self) -> tuple[npt.NDArray[np.float64], npt.NDArray[np.int64], npt.NDArray[np.int64]]:
        """The shared payout table with axis 0 = the first bond, and the payout values of each axis."""
        joint = self.shared_amounts.joint
        first_at = joint.names.index(self.names[0])
        table = joint.probabilities if first_at == 0 else joint.probabilities.T
        return table, joint.axes[first_at], joint.axes[1 - first_at]


@dataclass(frozen=True, eq=False)
class ShockDraw:
    """Histories drawn from a shock model."""

    losses: Losses
    counts: dict[str, npt.NDArray[np.int64]]  # per sample, for "first", "second", "shared"
    # per kind: (sample of each event, index of its payout: a support position, or a flat table cell)
    events: dict[str, tuple[npt.NDArray[np.int64], npt.NDArray[np.int64]]]


@dataclass(frozen=True, eq=False)
class TableLossSampler:
    """Draws from a **complete** joint loss table. A table with missing probability is rejected."""

    state: TermState
    names: tuple[str, str] = field(init=False)
    unit: MoneyUnit = field(init=False)
    term: Duration = field(init=False)
    source: str = field(init=False)
    synthetic: bool = field(init=False)
    assumptions: tuple[str, ...] = field(init=False)
    model_hash: str = field(init=False)

    def __post_init__(self) -> None:
        if not isinstance(self.state, TermState):
            raise EngineValidationError("state", f"must be a TermState, got {type(self.state).__name__}")
        joint = self.state.joint
        shortfall = 1.0 - math.fsum(joint.probabilities.ravel().tolist())  # exactly E2's rule
        if joint.omitted_mass != 0.0 or shortfall > COMPLETE_SLACK:
            raise EngineValidationError(
                "state",
                "probability is missing from this table. It cannot be sampled, and it is never rescaled. "
                "Sample the event model itself instead.",
            )
        for name, value in (
            ("names", joint.names), ("unit", self.state.unit), ("term", self.state.term),
            ("source", self.state.source), ("synthetic", self.state.synthetic),
            ("assumptions", self.state.assumptions),
            ("model_hash", config_hash({"kind": "table_sampler", "state": self.state.input_hash})),
        ):
            object.__setattr__(self, name, value)

    def sample(self, count: int, rng: np.random.Generator) -> Losses:
        n = _require_count(count)
        table = self.state.joint.probabilities
        cells = inverse_cdf(np.cumsum(table.ravel()), _require_rng(rng).random(n))
        rows, columns = np.divmod(cells, table.shape[1])
        return self.state.joint.axes[0][rows], self.state.joint.axes[1][columns]


@dataclass(frozen=True, eq=False)
class UnitLossSampler:
    """SYNTHETIC multi-unit mixture model: each unit pays one bond; payouts are added and capped."""

    model: LatentMixtureModel
    names: tuple[str, str]
    unit: MoneyUnit
    term: Duration
    unit_bond: tuple[int, ...]
    payouts: tuple[npt.NDArray[np.int64], ...]
    caps: tuple[Money, Money]
    source: str = field(init=False)
    synthetic: bool = field(init=False)
    assumptions: tuple[str, ...] = field(init=False)
    model_hash: str = field(init=False)

    def __post_init__(self) -> None:
        if not isinstance(self.model, LatentMixtureModel):
            raise EngineValidationError("model", "must be a LatentMixtureModel")
        names = _require_names(self.names)
        _, _, unit = _require_caps(self.caps)
        if not isinstance(self.unit, MoneyUnit) or unit != self.unit or not isinstance(self.term, Duration):
            raise UnitMismatchError("a unit matching the caps, and a Duration, are required")
        shape = self.model.state_space.shape
        bonds = tuple(require_int("unit_bond", b, minimum=0, maximum=1) for b in self.unit_bond)
        payouts = tuple(readonly_copy(require_int64_array("payouts", p, ndim=1)) for p in self.payouts)
        if len(bonds) != len(shape) or len(payouts) != len(shape) or any(
            p.size != size or p.min() < 0 or p.max() > MAX_CAP for p, size in zip(payouts, shape)
        ):
            raise EngineValidationError("payouts", "need a bond and one amount in 0 .. 2**52 per level, per unit")
        for key, value in (
            ("names", names), ("unit_bond", bonds), ("payouts", payouts), ("caps", tuple(self.caps)),
            ("source", self.model.source), ("synthetic", self.model.synthetic),
            ("assumptions", ("Synthetic multi-unit model; not the ADB model.",
                             "Unit payouts are added per bond and capped.")),
            ("model_hash", config_hash({
                "kind": "unit_sampler", "model": self.model.model_hash, "names": list(names), "unit": self.unit,
                "term": self.term, "unit_bond": list(bonds), "payouts": list(payouts), "caps": list(self.caps),
            })),
        ):
            object.__setattr__(self, key, value)

    def losses(self, states: npt.NDArray[np.int64]) -> Losses:
        totals = [np.zeros(states.shape[0], dtype=np.int64), np.zeros(states.shape[0], dtype=np.int64)]
        for unit, (bond, values) in enumerate(zip(self.unit_bond, self.payouts)):
            cap = self.caps[bond].amount
            totals[bond] = np.minimum(totals[bond] + np.minimum(values[states[:, unit]], cap), cap)
        return totals[0], totals[1]

    def sample(self, count: int, rng: np.random.Generator) -> Losses:
        return self.losses(self.model.sample(_require_count(count), _require_rng(rng)))


@dataclass(frozen=True, eq=False)
class CombinedLossSampler:
    """Two loss sources **assumed** independent (not checked), added and then capped."""

    first: "LossSampler"
    second: "LossSampler"
    caps: tuple[Money, Money]
    names: tuple[str, str] = field(init=False)
    unit: MoneyUnit = field(init=False)
    term: Duration = field(init=False)
    source: str = field(init=False)
    synthetic: bool = field(init=False)
    assumptions: tuple[str, ...] = field(init=False)
    model_hash: str = field(init=False)

    def __post_init__(self) -> None:
        kinds = (ShockLossSampler, TableLossSampler, CombinedLossSampler)
        if not isinstance(self.first, kinds) or not isinstance(self.second, kinds):
            raise EngineValidationError("samplers", "both must be loss samplers of this module")
        _, _, unit = _require_caps(self.caps)
        if not self.first.unit == self.second.unit == unit:
            raise UnitMismatchError("both samplers and the caps must use the same unit")
        if self.first.term != self.second.term:
            raise EngineValidationError("term", "both samplers must cover the same term")
        if self.first.names != self.second.names:
            raise EngineValidationError("names", f"{self.first.names} and {self.second.names} differ")
        assumptions: Sequence[str] = [
            *self.first.assumptions, *self.second.assumptions,
            "The two loss sources are ASSUMED independent; this is not checked.",
        ]
        for name, value in (
            ("caps", tuple(self.caps)), ("names", self.first.names), ("unit", unit), ("term", self.first.term),
            ("source", " | ".join(dict.fromkeys([self.first.source, self.second.source]))),
            ("synthetic", self.first.synthetic or self.second.synthetic),
            ("assumptions", tuple(dict.fromkeys(assumptions))),
            ("model_hash", config_hash({
                "kind": "combined_sampler", "first": self.first.model_hash, "second": self.second.model_hash,
                "caps": list(self.caps),
            })),
        ):
            object.__setattr__(self, name, value)

    def sample(self, count: int, rng: np.random.Generator) -> Losses:
        a1, a2 = self.first.sample(count, rng)
        b1, b2 = self.second.sample(count, rng)
        return np.minimum(a1 + b1, self.caps[0].amount), np.minimum(a2 + b2, self.caps[1].amount)

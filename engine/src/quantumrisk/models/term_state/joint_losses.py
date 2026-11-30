"""Joint term state of two bonds' losses (formula reference F-D5, F-H7; [STD]).

**Candidate, additive models only.** ``(S1, S2) = (A1 + C1, A2 + C2)``: own
events A1, A2 and shared events C = (C1, C2), mutually independent, each
coordinate capped. Valid only when payments are **added** over the term.

The ADB "capped term-state convolution" is undefined (MI-22, MI-23); nothing
here claims to be it.

Import this module by its full name (``term_state/__init__`` does not export it,
to avoid an import cycle with the compound Poisson module).
"""

import math
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

import numpy as np
import numpy.typing as npt

from quantumrisk import __version__
from quantumrisk.core import (
    Duration,
    EngineValidationError,
    JointPMF,
    Money,
    MoneyUnit,
    UnitMismatchError,
    config_hash,
)
from quantumrisk.core.validation import require_identifier
from quantumrisk.models.dependence.common_shock import CommonShockModel, require_model
from quantumrisk.models.hazard.compound import EventAmount, EventFrequency, compound_poisson_direct
from quantumrisk.models.hazard.poisson import poisson_probability, poisson_tail, require_event_count
from quantumrisk.models.term_state.convolution import MAX_SUPPORT_VALUE

MAX_CELLS = 250_000
MAX_CELL_UPDATES = 2_000_000_000
SUM_TOLERANCE = 1e-12
MODEL_STATUS = "candidate"


def money_quantity(unit: MoneyUnit) -> str:
    """The label every payout distribution must carry to be added as money."""
    if not isinstance(unit, MoneyUnit):
        raise EngineValidationError("unit", "must be a MoneyUnit")
    return f"money counts of {unit}"


def _require_names(names: Any) -> tuple[str, str]:
    if isinstance(names, str) or len(tuple(names)) != 2:
        raise EngineValidationError("names", "must hold exactly two bond names")
    first, second = (require_identifier("bond name", n) for n in names)
    if first == second:
        raise EngineValidationError("names", "must differ")
    return first, second


def _require_flag(synthetic: Any) -> None:
    if not isinstance(synthetic, bool):
        raise EngineValidationError("synthetic", "must be True or False")


def _require_table(joint: Any) -> JointPMF:
    if not isinstance(joint, JointPMF) or joint.ndim != 2:
        raise EngineValidationError("joint", "must be a two-axis JointPMF")
    for axis in joint.axes:
        if int(axis[0]) < 0 or int(axis[-1]) > MAX_SUPPORT_VALUE:
            raise EngineValidationError("joint", f"amounts must lie in 0 .. {MAX_SUPPORT_VALUE}")
    total = math.fsum([*joint.probabilities.ravel().tolist(), joint.omitted_mass])
    if abs(total - 1.0) > SUM_TOLERANCE:
        raise EngineValidationError("joint", f"probabilities plus omitted mass sum to {total!r}")
    return joint


@dataclass(frozen=True, eq=False)
class SharedEventAmounts:
    """Joint payout of ONE shared event to the two bonds. The caller must choose it (MI-11)."""

    joint: JointPMF  # axes named after the bonds
    quantity: str
    source: str
    synthetic: bool

    def __post_init__(self) -> None:
        _require_table(self.joint)
        if self.joint.omitted_mass != 0.0:
            raise EngineValidationError("joint", "the per-event table must be complete")
        require_identifier("quantity", self.quantity)
        require_identifier("source", self.source)
        _require_flag(self.synthetic)

    @classmethod
    def independent(cls, first: EventAmount, second: EventAmount, names: Sequence[str]) -> "SharedEventAmounts":
        """The two payouts of a shared event are drawn independently."""
        if not isinstance(first, EventAmount) or not isinstance(second, EventAmount):
            raise EngineValidationError("amount", "both must be EventAmount")
        if first.quantity != second.quantity:
            raise EngineValidationError("quantity", f"{first.quantity!r} and {second.quantity!r} differ")
        joint = JointPMF(
            (first.pmf.support, second.pmf.support),
            np.outer(first.pmf.probabilities, second.pmf.probabilities),
            _require_names(names),
        )
        source = f"independent shared payouts: {first.source} | {second.source}"
        return cls(joint, first.quantity, source, first.synthetic or second.synthetic)

    @classmethod
    def same_payout(cls, amount: EventAmount, names: Sequence[str]) -> "SharedEventAmounts":
        """Both bonds receive the identical payout from a shared event."""
        if not isinstance(amount, EventAmount):
            raise EngineValidationError("amount", "must be an EventAmount")
        joint = JointPMF(
            (amount.pmf.support, amount.pmf.support), np.diag(amount.pmf.probabilities), _require_names(names)
        )
        return cls(joint, amount.quantity, f"same shared payout: {amount.source}", amount.synthetic)


@dataclass(frozen=True, eq=False)
class TermState:
    """Joint distribution of the two bond losses over the term, in counts of ``unit``."""

    joint: JointPMF  # axes 0 .. cap for each bond; omitted_mass is the truncation bound
    unit: MoneyUnit
    term: Duration
    source: str
    synthetic: bool
    assumptions: tuple[str, ...]
    input_hash: str
    model_status: str = MODEL_STATUS
    engine_version: str = __version__


def _shift(grid: npt.NDArray[np.float64], amount: int, axis: int) -> npt.NDArray[np.float64]:
    """Add ``amount`` to one coordinate; anything passing the cap (last index) stays at the cap."""
    if amount == 0:
        return grid
    moved = np.moveaxis(grid, axis, 0)
    result = np.zeros_like(moved)
    size = moved.shape[0]
    if amount >= size:
        result[-1] = moved.sum(axis=0)
    else:
        result[amount:] = moved[: size - amount]
        result[-1] += moved[size - amount :].sum(axis=0)
    return np.moveaxis(result, 0, axis)


def _entries(table: npt.NDArray[np.float64], first: npt.NDArray[np.int64], second: npt.NDArray[np.int64]):
    """(first amount, second amount, probability) for every non-zero cell."""
    for i, j in zip(*np.nonzero(table)):
        yield int(first[i]), int(second[j]), float(table[i, j])


def _add_pairs(grid: npt.NDArray[np.float64], pairs: list[tuple[int, int, float]]) -> npt.NDArray[np.float64]:
    """Distribution of the capped sum of ``grid`` and an independent pair of amounts."""
    result = np.zeros_like(grid)
    for a, b, probability in pairs:
        result += probability * _shift(_shift(grid, a, 0), b, 1)
    return result


def _add_one_coordinate(grid: npt.NDArray[np.float64], values, probabilities, axis: int) -> npt.NDArray[np.float64]:
    result = np.zeros_like(grid)
    for value, probability in zip(values.tolist(), probabilities.tolist()):
        if probability:
            result += probability * _shift(grid, value, axis)
    return result


def _combined_omitted(*tails: float) -> float:
    """1 - prod(1 - t), built by addition so that tiny tails are not lost."""
    total = 0.0
    for tail in tails:
        total += tail * (1.0 - total)
    return min(total, 1.0)


def _require_caps(caps: Any) -> tuple[int, int, MoneyUnit]:
    if not isinstance(caps, (tuple, list)) or len(caps) != 2 or not all(isinstance(c, Money) for c in caps):
        raise EngineValidationError("caps", "must be two Money amounts, one per bond")
    if caps[0].unit != caps[1].unit:
        raise UnitMismatchError(f"cap units differ: {caps[0].unit} and {caps[1].unit}")
    first, second = caps[0].amount, caps[1].amount
    if not (0 < first <= MAX_SUPPORT_VALUE and 0 < second <= MAX_SUPPORT_VALUE):
        raise EngineValidationError("caps", f"each must be in 1 .. {MAX_SUPPORT_VALUE} counts; use a coarser unit")
    if (first + 1) * (second + 1) > MAX_CELLS:
        raise EngineValidationError("caps", f"the grid needs more than {MAX_CELLS} cells; use a coarser unit")
    return first, second, caps[0].unit


def _make_state(
    grid: npt.NDArray[np.float64], omitted: float, names: tuple[str, str], unit: MoneyUnit, term: Duration,
    source: str, synthetic: bool, assumptions: tuple[str, ...], digest: str,
) -> TermState:
    clipped = np.where((grid > 1.0) & (grid <= 1.0 + SUM_TOLERANCE), 1.0, grid)
    joint = JointPMF((np.arange(grid.shape[0]), np.arange(grid.shape[1])), clipped, names, omitted)
    return TermState(joint, unit, term, source, synthetic, assumptions, digest)


def additive_shock_losses(
    model: CommonShockModel,
    names: Sequence[str],
    first_amount: EventAmount,
    second_amount: EventAmount,
    shared_amounts: SharedEventAmounts,
    caps: tuple[Money, Money],
    first_count_limit: int,
    second_count_limit: int,
    shared_count_limit: int,
) -> TermState:
    """F-D5: own and shared compound Poisson payments, added and capped per bond.

    ``first_amount`` and ``second_amount`` are the payout of one OWN event. Each count
    limit truncates its own event type; the omitted mass is ``1 - prod(1 - tail)``.
    """
    require_model("model", model)
    bond_names = _require_names(names)
    cap_first, cap_second, unit = _require_caps(caps)
    for name, value, expected in (
        ("first_amount", first_amount, EventAmount),
        ("second_amount", second_amount, EventAmount),
        ("shared_amounts", shared_amounts, SharedEventAmounts),
    ):
        if not isinstance(value, expected):
            raise EngineValidationError(name, f"must be {expected.__name__}, got {type(value).__name__}")
        if value.quantity != money_quantity(unit):
            raise EngineValidationError(
                name, f"quantity is {value.quantity!r}; payouts must be labelled {money_quantity(unit)!r}"
            )
    shared_joint = shared_amounts.joint
    if sorted(shared_joint.names) != sorted(bond_names):
        raise EngineValidationError("shared_amounts", f"names {shared_joint.names} do not match {bond_names}")
    limits = [
        require_event_count(name, value)
        for name, value in (("first_count_limit", first_count_limit), ("second_count_limit", second_count_limit),
                            ("shared_count_limit", shared_count_limit))
    ]

    # Shared payouts, ordered to match the bonds and capped before use.
    first_at = shared_joint.names.index(bond_names[0])
    table = shared_joint.probabilities if first_at == 0 else shared_joint.probabilities.T
    single: dict[tuple[int, int], float] = {}
    for a, b, probability in _entries(table, shared_joint.axes[first_at], shared_joint.axes[1 - first_at]):
        key = (min(a, cap_first), min(b, cap_second))
        single[key] = single.get(key, 0.0) + probability
    pairs = [(a, b, p) for (a, b), p in sorted(single.items())]
    cells = (cap_first + 1) * (cap_second + 1)
    if limits[2] * len(pairs) * cells > MAX_CELL_UPDATES:
        raise EngineValidationError("shared_count_limit", "this computation is too large; use a coarser unit")

    shared_mean = model.shared_mean
    power = np.zeros((cap_first + 1, cap_second + 1))
    power[0, 0] = 1.0
    shared = poisson_probability(shared_mean, 0) * power
    for n in range(1, limits[2] + 1):
        power = _add_pairs(power, pairs)
        shared = shared + poisson_probability(shared_mean, n) * power

    grid = shared
    tails = [poisson_tail(shared_mean, limits[2])]
    own_inputs = (
        (model.first_own, first_amount, cap_first, limits[0]),
        (model.second_own, second_amount, cap_second, limits[1]),
    )
    for axis, (rate, amount, cap, limit) in enumerate(own_inputs):
        own = compound_poisson_direct(
            EventFrequency(rate, model.term, model.source, model.synthetic), amount, limit, cap
        ).distribution
        grid = _add_one_coordinate(grid, own.support, own.probabilities, axis)
        tails.append(own.omitted_mass)

    inputs = (first_amount, second_amount, shared_amounts)
    digest = config_hash({
        "kind": "additive_shock_losses",
        "first_own": model.first_own, "second_own": model.second_own, "shared": model.shared, "term": model.term,
        "model_source": model.source, "model_synthetic": model.synthetic, "names": list(bond_names),
        "own_amounts": [
            [a.pmf.support, a.pmf.probabilities, a.source, a.synthetic] for a in (first_amount, second_amount)
        ],
        "shared_amounts": [
            list(shared_joint.names), shared_joint.axes[0], shared_joint.axes[1], shared_joint.probabilities,
            shared_amounts.source, shared_amounts.synthetic,
        ],
        "caps": list(caps), "limits": limits,
    })
    return _make_state(
        grid, _combined_omitted(*tails), bond_names, unit, model.term,
        " | ".join(dict.fromkeys([model.source, *(a.source for a in inputs)])),
        model.synthetic or any(a.synthetic for a in inputs),
        (
            "Common-shock Poisson counts (candidate, not confirmed as the ADB model).",
            "Event payouts are independent of each other and of the counts, and are added over the term.",
        ),
        digest,
    )


def term_state_from_joint(
    joint: JointPMF, unit: MoneyUnit, term: Duration, source: str, synthetic: bool
) -> TermState:
    """A caller-supplied joint distribution of the two bond losses, as one block."""
    table = _require_table(joint)
    names = _require_names(table.names)
    money_quantity(unit)
    if not isinstance(term, Duration):
        raise EngineValidationError("term", "must be a Duration")
    require_identifier("source", source)
    _require_flag(synthetic)
    shape = (int(table.axes[0][-1]) + 1, int(table.axes[1][-1]) + 1)
    if shape[0] * shape[1] > MAX_CELLS:
        raise EngineValidationError("joint", f"the grid needs more than {MAX_CELLS} cells")
    grid = np.zeros(shape)
    grid[np.ix_(table.axes[0], table.axes[1])] = table.probabilities
    digest = config_hash({
        "kind": "supplied", "axes": list(table.axes), "probabilities": table.probabilities, "names": list(names),
        "omitted": table.omitted_mass, "unit": unit, "term": term, "source": source, "synthetic": synthetic,
    })
    return _make_state(
        grid, table.omitted_mass, names, unit, term, source, synthetic,
        ("This block's joint distribution was supplied by the caller.",), digest,
    )


def add_independent_losses(first: TermState, second: TermState, caps: tuple[Money, Money]) -> TermState:
    """Add two blocks that are **assumed independent** (not checked), then cap each bond.

    Each block keeps whatever cap it was built with; ``caps`` applies to the sums.
    """
    for name, block in (("first", first), ("second", second)):
        if not isinstance(block, TermState):
            raise EngineValidationError(name, f"must be a TermState, got {type(block).__name__}")
    cap_first, cap_second, unit = _require_caps(caps)
    if not first.unit == second.unit == unit:
        raise UnitMismatchError(f"units differ: {first.unit}, {second.unit} and {unit}")
    if first.term != second.term:
        raise EngineValidationError("term", "both blocks must cover the same term")
    if first.joint.names != second.joint.names:
        raise EngineValidationError("names", f"{first.joint.names} and {second.joint.names} differ")

    base = np.zeros((cap_first + 1, cap_second + 1))
    for a, b, probability in _entries(first.joint.probabilities, *first.joint.axes):
        base[min(a, cap_first), min(b, cap_second)] += probability
    pairs = list(_entries(second.joint.probabilities, *second.joint.axes))
    if len(pairs) * base.size > MAX_CELL_UPDATES:
        raise EngineValidationError("second", "this computation is too large; put the smaller block second")
    digest = config_hash({
        "kind": "independent_sum", "first": first.input_hash, "second": second.input_hash, "caps": list(caps),
    })
    return _make_state(
        _add_pairs(base, pairs),
        _combined_omitted(first.joint.omitted_mass, second.joint.omitted_mass),
        first.joint.names, unit, first.term,
        " | ".join(dict.fromkeys([first.source, second.source])),
        first.synthetic or second.synthetic,
        tuple(dict.fromkeys([
            *first.assumptions, *second.assumptions,
            "The two loss blocks are ASSUMED independent; this is not checked.",
        ])),
        digest,
    )

"""Training: build a Born tensor train by two-site TT-cross.

``psi(x) = sqrt(p(x) * t(x))`` with the optional tail tilt
``t(x) = 1 + boost * 1{L1(x) + L2(x) >= level}``.

The probability model is read **only** through a ``CountingProbabilityModel``
in the TRAINING phase. Every evaluated entry is a query, repeats included. The
counter enforces the query limit. **TT-cross sees only the entries it samples:
it can miss rare regions entirely and gives no warning.**

Method: alternating sweeps over two-site blocks, each split by SVD, with pivot
rows chosen by a maximum-volume search (standard TT-cross; Oseledets and
Tyrtyshnikov 2010, not re-read for this implementation).
"""

from dataclasses import dataclass
from typing import Any

import numpy as np
import numpy.typing as npt

from quantumrisk.core import (
    CountingProbabilityModel,
    EngineValidationError,
    EvaluationLimit,
    Phase,
    SeedManager,
    config_hash,
)
from quantumrisk.core.validation import require_finite_float, require_int
from quantumrisk.engines.quantum_inspired.born_mps import BornMPS
from quantumrisk.engines.quantum_inspired.problem import StateLossProblem

CONSTRUCTION_STREAM = "tensor_train_construction"
MAX_BLOCK_ENTRIES = 4_000_000
MAXVOL_TOLERANCE = 1.01
MAXVOL_ITERATIONS = 200


@dataclass(frozen=True, slots=True)
class TrainingSettings:
    """All settings are required. Without a tilt, write ``tail_boost=0.0`` and ``tail_level=None``."""

    max_rank: int
    relative_tolerance: float  # singular values below this fraction of the largest are dropped
    sweeps: int  # forward-and-backward passes before the final pass
    max_queries: int
    tail_boost: float
    tail_level: int | None  # total loss L1 + L2, in money counts, from which the tilt applies

    def __post_init__(self) -> None:
        require_int("max_rank", self.max_rank, minimum=1, maximum=256)
        tolerance = require_finite_float("relative_tolerance", self.relative_tolerance, minimum=0.0, maximum=1.0)
        require_int("sweeps", self.sweeps, minimum=0, maximum=20)
        require_int("max_queries", self.max_queries, minimum=1)
        boost = require_finite_float("tail_boost", self.tail_boost, minimum=0.0)
        if boost > 0.0:
            require_int("tail_level", self.tail_level, minimum=0)
        elif self.tail_level is not None:
            raise EngineValidationError("tail_level", "write None when tail_boost is 0")
        object.__setattr__(self, "relative_tolerance", tolerance)
        object.__setattr__(self, "tail_boost", boost)


@dataclass(frozen=True, eq=False)
class TensorTrainProposal:
    mps: BornMPS
    settings: TrainingSettings
    training_queries: int  # states whose probability was computed, repeats included
    training_calls: int
    construction_seed: int
    problem_hash: str
    proposal_hash: str

    @property
    def tilted(self) -> bool:
        return self.settings.tail_boost > 0.0


def maxvol(basis: npt.NDArray[np.float64]) -> npt.NDArray[np.int64]:
    """Rows of a full-column-rank matrix forming a submatrix of locally maximal volume."""
    rows, rank = basis.shape
    work = basis.copy()
    chosen: list[int] = []
    for column in range(rank):  # greedy start: Gaussian elimination with row pivoting
        magnitude = np.abs(work[:, column])
        magnitude[chosen] = -1.0
        pivot = int(np.argmax(magnitude))
        chosen.append(pivot)
        if work[pivot, column] != 0.0:
            work = work - np.outer(work[:, column] / work[pivot, column], work[pivot])
    pivots = np.array(chosen, dtype=np.int64)
    for _ in range(MAXVOL_ITERATIONS):
        ratios = np.linalg.solve(basis[pivots].T, basis.T).T
        row, column = np.unravel_index(int(np.argmax(np.abs(ratios))), ratios.shape)
        if abs(ratios[row, column]) <= MAXVOL_TOLERANCE:
            break
        pivots[column] = row
    return pivots


def _products(left: npt.NDArray[np.int64], right: npt.NDArray[np.int64]) -> npt.NDArray[np.int64]:
    """Every row of ``left`` followed by every row of ``right``."""
    return np.hstack([np.repeat(left, right.shape[0], axis=0), np.tile(right, (left.shape[0], 1))])


def _levels(size: int) -> npt.NDArray[np.int64]:
    return np.arange(size, dtype=np.int64)[:, None]


class _Cross:
    def __init__(self, problem: StateLossProblem, counter: CountingProbabilityModel, settings: TrainingSettings,
                 rng: np.random.Generator) -> None:
        self.problem, self.counter, self.settings = problem, counter, settings
        self.sizes = problem.model.state_space.shape
        self.dimensions = len(self.sizes)
        empty = np.zeros((1, 0), dtype=np.int64)
        self.left: list = [empty] + [None] * self.dimensions
        self.right: list = [None] * self.dimensions + [empty]
        for k in range(self.dimensions - 1, 0, -1):  # random distinct suffixes to start from
            candidates = _products(_levels(self.sizes[k]), self.right[k + 1])
            count = min(settings.max_rank, candidates.shape[0])
            self.right[k] = candidates[np.sort(rng.choice(candidates.shape[0], size=count, replace=False))]

    def amplitudes(self, states: npt.NDArray[np.int64]) -> npt.NDArray[np.float64]:
        with self.counter.phase(Phase.TRAINING):
            probabilities = self.counter.probability(states)
        if self.settings.tail_boost > 0.0:
            first, second = self.problem.losses(states)
            probabilities = probabilities * (1.0 + self.settings.tail_boost * (first + second >= self.settings.tail_level))
        return np.sqrt(probabilities)

    def block(self, k: int):
        """The two-site block for variables k and k + 1: (row prefixes, column suffixes, values)."""
        rows = _products(self.left[k], _levels(self.sizes[k]))
        columns = _products(_levels(self.sizes[k + 1]), self.right[k + 2])
        if rows.shape[0] * columns.shape[0] > MAX_BLOCK_ENTRIES:
            raise EngineValidationError("max_rank", "a two-site block is too large; lower the rank")
        values = self.amplitudes(_products(rows, columns)).reshape(rows.shape[0], columns.shape[0])
        return rows, columns, values

    def split(self, values: npt.NDArray[np.float64]):
        u, singular, vt = np.linalg.svd(values, full_matrices=False)
        keep = int(np.sum(singular > self.settings.relative_tolerance * singular[0])) if singular[0] > 0 else 0
        keep = max(1, min(keep, self.settings.max_rank))
        return u[:, :keep], vt[:keep].T

    def forward(self) -> list:
        cores = []
        for k in range(self.dimensions - 1):
            rows, _, values = self.block(k)
            basis, _ = self.split(values)
            pivots = maxvol(basis)
            interpolation = np.linalg.solve(basis[pivots].T, basis.T).T
            cores.append(interpolation.reshape(self.left[k].shape[0], self.sizes[k], pivots.size))
            self.left[k + 1] = rows[pivots]
            if k == self.dimensions - 2:  # the last core holds the sampled values on the pivot rows
                cores.append(values[pivots].reshape(pivots.size, self.sizes[k + 1], 1))
        return cores

    def backward(self) -> None:
        for k in range(self.dimensions - 2, -1, -1):
            _, columns, values = self.block(k)
            _, basis = self.split(values)
            self.right[k + 1] = columns[maxvol(basis)]


def build_proposal(problem: StateLossProblem, settings: TrainingSettings, construction_seed: int) -> TensorTrainProposal:
    """Build the tensor train. Raises ``BudgetExceededError`` if the query limit would be exceeded."""
    if not isinstance(problem, StateLossProblem):
        raise EngineValidationError("problem", "must be a StateLossProblem")
    if not isinstance(settings, TrainingSettings):
        raise EngineValidationError("settings", "must be TrainingSettings")
    if problem.model.state_space.ndim < 2:
        raise EngineValidationError("problem", "a tensor train needs at least two variables")
    counter: Any = CountingProbabilityModel(
        problem.model, limits={Phase.TRAINING: EvaluationLimit(max_evaluations=settings.max_queries)}
    )
    rng = SeedManager(construction_seed).generator(CONSTRUCTION_STREAM, 0)
    cross = _Cross(problem, counter, settings, rng)
    for _ in range(settings.sweeps):
        cross.forward()
        cross.backward()
    mps = BornMPS(cross.forward())
    counts = counter.snapshot().training
    digest = config_hash({
        "kind": "tensor_train_proposal", "problem": problem.model_hash, "settings": settings,
        "construction_seed": construction_seed, "cores": list(mps.cores),
    })
    return TensorTrainProposal(
        mps, settings, counts.evaluations, counts.calls, construction_seed, problem.model_hash, digest
    )

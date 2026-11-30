"""Joint distributions of two counts (formula reference F-D1, F-D4; [STD]).

These are distributions of event **counts**, not of losses.
"""

import math
from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np

from quantumrisk import __version__
from quantumrisk.core import DiscretePMF, Duration, EngineValidationError, JointPMF, config_hash
from quantumrisk.core.validation import require_int
from quantumrisk.models.dependence.common_shock import CommonShockModel, require_model
from quantumrisk.models.hazard.poisson import poisson_probability, poisson_tail

MAX_COUNT_LIMIT = 600
MODEL_STATUS = "candidate"


@dataclass(frozen=True, eq=False)
class JointCountResult:
    joint: JointPMF  # omitted_mass = P(N1 > first limit or N2 > second limit)
    limits: tuple[int, int]
    marginal_means: tuple[float, float]
    covariance: float  # of the untruncated counts
    term: Duration
    source: str
    synthetic: bool
    input_hash: str
    model_status: str = MODEL_STATUS
    engine_version: str = __version__


def _omitted_mass(model: CommonShockModel, first_limit: int, second_limit: int) -> float:
    """P(N1 > a) + P(N1 <= a, N2 > b), using only sums of positive terms."""
    shared = model.shared_mean
    first_own, second_own = model.own_means
    first_pmf = [poisson_probability(first_own, j) for j in range(first_limit + 1)]
    pieces = [poisson_tail(model.marginal_means[0], first_limit)]
    tails: dict[int, float] = {}
    for k in range(first_limit + 1):
        weight = poisson_probability(shared, k) * math.fsum(first_pmf[: first_limit - k + 1])
        if weight == 0.0:
            continue
        left = second_limit - k  # N2 > b means M2 > b - k
        if left not in tails:
            tails[left] = 1.0 if left < 0 else poisson_tail(second_own, left)
        pieces.append(weight * tails[left])
    total = math.fsum(pieces)
    if total == 0.0 and model.marginal_means[1] > 0.0:
        total = math.ulp(0.0)  # positive but too small to store
    return min(total, 1.0)


def joint_counts(
    model: CommonShockModel, names: Sequence[str], first_limit: int, second_limit: int
) -> JointCountResult:
    """P(N1 = a, N2 = b) = sum_k P(M0 = k) P(M1 = a - k) P(M2 = b - k), for a, b up to the limits."""
    require_model("model", model)
    a_max = require_int("first_limit", first_limit, minimum=0, maximum=MAX_COUNT_LIMIT)
    b_max = require_int("second_limit", second_limit, minimum=0, maximum=MAX_COUNT_LIMIT)
    if isinstance(names, str) or len(tuple(names)) != 2:
        raise EngineValidationError("names", "must hold exactly two names")
    shared = model.shared_mean
    first_own, second_own = model.own_means
    first_pmf = np.array([poisson_probability(first_own, j) for j in range(a_max + 1)])
    second_pmf = np.array([poisson_probability(second_own, j) for j in range(b_max + 1)])
    table = np.zeros((a_max + 1, b_max + 1))
    for k in range(min(a_max, b_max) + 1):
        table[k:, k:] += poisson_probability(shared, k) * np.outer(first_pmf[: a_max - k + 1], second_pmf[: b_max - k + 1])
    omitted = _omitted_mass(model, a_max, b_max)
    joint = JointPMF(
        (np.arange(a_max + 1), np.arange(b_max + 1)), np.minimum(table, 1.0), tuple(names), omitted
    )
    digest = config_hash({
        "first_own": model.first_own, "second_own": model.second_own, "shared": model.shared,
        "term": model.term, "source": model.source, "synthetic": model.synthetic,
        "names": list(joint.names), "limits": [a_max, b_max],
    })
    return JointCountResult(
        joint, (a_max, b_max), model.marginal_means, model.covariance, model.term, model.source,
        model.synthetic, digest,
    )


def independent_joint(first: DiscretePMF, second: DiscretePMF, names: Sequence[str]) -> JointPMF:
    """F-D4: ``p(x1, x2) = p1(x1) p2(x2)``. Carries no source or synthetic label."""
    for name, pmf in (("first", first), ("second", second)):
        if not isinstance(pmf, DiscretePMF):
            raise EngineValidationError(name, f"must be a DiscretePMF, got {type(pmf).__name__}")
    if isinstance(names, str) or len(tuple(names)) != 2:
        raise EngineValidationError("names", "must hold exactly two names")
    a, b = first.omitted_mass, second.omitted_mass
    return JointPMF(
        (first.support, second.support), np.outer(first.probabilities, second.probabilities), tuple(names),
        min(a + b * (1.0 - a), 1.0),
    )

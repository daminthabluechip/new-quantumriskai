"""Common-shock Poisson counts for two countries (formula reference F-D1, F-D2; [STD]).

``N1 = M1 + M0`` and ``N2 = M2 + M0`` with independent Poisson ``M0, M1, M2``.

**Candidate only.** Whether ADB uses this form is unknown (MI-09, MI-10), and
removing the shared events is **not** the ADB "independent" scenario (MI-33).
"""

import math
from dataclasses import dataclass
from typing import Any

from quantumrisk.core import Duration, EngineValidationError, Rate
from quantumrisk.core.validation import require_identifier
from quantumrisk.models.hazard.poisson import poisson_mean, require_mean

MARGINAL_RELATIVE_TOLERANCE = 1e-12


@dataclass(frozen=True, eq=False)
class CommonShockModel:
    """Own and shared event rates over one term. Build with a named constructor."""

    first_own: Rate
    second_own: Rate
    shared: Rate
    term: Duration
    source: str
    synthetic: bool

    def __post_init__(self) -> None:
        for rate in (self.first_own, self.second_own, self.shared):
            poisson_mean(rate, self.term)  # validates the types and each component
        for mean in self.marginal_means:
            require_mean(mean)
        require_identifier("source", self.source)
        if not isinstance(self.synthetic, bool):
            raise EngineValidationError("synthetic", "must be True or False")

    @classmethod
    def from_components(
        cls, first_own: Rate, second_own: Rate, shared: Rate, term: Duration, source: str, synthetic: bool
    ) -> "CommonShockModel":
        """The own rates **exclude** shared events."""
        return cls(first_own, second_own, shared, term, source, synthetic)

    @classmethod
    def from_marginals(
        cls, first_total: Rate, second_total: Rate, shared: Rate, term: Duration, source: str, synthetic: bool
    ) -> "CommonShockModel":
        """Each country total **includes** the shared events (F-D2: 0 <= shared <= each total)."""
        shared_mean = poisson_mean(shared, term)
        own = []
        for name, total in (("first", first_total), ("second", second_total)):
            total_mean = poisson_mean(total, term)
            if shared_mean > total_mean:
                raise EngineValidationError(
                    "shared",
                    f"infeasible: shared mean {shared_mean!r} exceeds the {name} country's total mean {total_mean!r}",
                )
            # A rate per term: its mean over the term is exactly this difference.
            own.append(Rate(total_mean - shared_mean, term))
        return cls(own[0], own[1], shared, term, source, synthetic)

    @property
    def shared_mean(self) -> float:
        return poisson_mean(self.shared, self.term)

    @property
    def own_means(self) -> tuple[float, float]:
        return (poisson_mean(self.first_own, self.term), poisson_mean(self.second_own, self.term))

    @property
    def marginal_means(self) -> tuple[float, float]:
        first, second = self.own_means
        return (first + self.shared_mean, second + self.shared_mean)

    @property
    def covariance(self) -> float:
        """Cov(N1, N2) equals the shared mean."""
        return self.shared_mean


def require_model(name: str, value: Any) -> CommonShockModel:
    if not isinstance(value, CommonShockModel):
        raise EngineValidationError(name, f"must be a CommonShockModel, got {type(value).__name__}")
    return value


def marginals_match(first: CommonShockModel, second: CommonShockModel) -> bool:
    """Same term and the same two Poisson means, up to rounding."""
    require_model("first", first)
    require_model("second", second)
    return first.term == second.term and all(
        math.isclose(a, b, rel_tol=MARGINAL_RELATIVE_TOLERANCE, abs_tol=0.0)
        for a, b in zip(first.marginal_means, second.marginal_means)
    )


@dataclass(frozen=True, eq=False)
class DependenceChange:
    """A change from ``base`` to ``changed`` with a declaration that is checked, not trusted."""

    base: CommonShockModel
    changed: CommonShockModel
    preserves_marginals: bool

    def __post_init__(self) -> None:
        if not isinstance(self.preserves_marginals, bool):
            raise EngineValidationError("preserves_marginals", "must be True or False")
        actual = marginals_match(self.base, self.changed)
        if actual != self.preserves_marginals:
            raise EngineValidationError(
                "preserves_marginals",
                f"declared {self.preserves_marginals}, but the marginals "
                f"{'are' if actual else 'are not'} preserved: {self.base.marginal_means} -> "
                f"{self.changed.marginal_means}",
            )


def with_shared_keeping_marginals(model: CommonShockModel, shared: Rate) -> CommonShockModel:
    """Change the shared rate while keeping each country's total count distribution."""
    require_model("model", model)
    first, second = model.marginal_means
    return CommonShockModel.from_marginals(
        Rate(first, model.term), Rate(second, model.term), shared, model.term, model.source, model.synthetic
    )


def without_shared_events(model: CommonShockModel) -> CommonShockModel:
    """Independent counts with the same marginals. **Not** the ADB "independent" scenario."""
    return with_shared_keeping_marginals(model, Rate(0.0, require_model("model", model).term))

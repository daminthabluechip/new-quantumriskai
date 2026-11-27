"""PMF containers. All distributions here are synthetic test data."""

import numpy as np
import pytest

from quantumrisk.core import DiscretePMF, EngineValidationError, JointPMF, NumericalTolerances


def test_valid_pmf() -> None:
    pmf = DiscretePMF(np.array([0, 5, 10]), np.array([0.5, 0.3, 0.2]))
    assert len(pmf) == 3 and pmf.omitted_mass == 0.0
    assert pmf.probability_of(5) == 0.3 and pmf.probability_of(7) == 0.0 and pmf.probability_of(99) == 0.0
    assert pmf.represented_mass == pytest.approx(1.0, abs=1e-15)


@pytest.mark.parametrize(
    ("support", "probs", "match"),
    [
        ([0, 0, 1], [0.2, 0.3, 0.5], "strictly increasing"),
        ([2, 1], [0.5, 0.5], "strictly increasing"),
        (np.array([], dtype=np.int64), [], "empty"),
        ([0, 1], [1.0], "does not match"),
        ([0.0, 1.0], [0.5, 0.5], "integers"),
        ([0, 1], [-0.1, 1.1], "outside"),
        ([0, 1], [0.5, np.nan], "NaN"),
        ([0, 1], [0.5, 0.4], "sum to"),
    ],
)
def test_invalid_pmf(support: list, probs: list, match: str) -> None:
    with pytest.raises(EngineValidationError, match=match):
        DiscretePMF(np.asarray(support), np.array(probs))


def test_empty_plain_lists_report_emptiness() -> None:
    with pytest.raises(EngineValidationError, match="must not be empty"):
        DiscretePMF([], [])  # type: ignore[arg-type]


def test_omitted_mass_counts_towards_total() -> None:
    pmf = DiscretePMF(np.array([0, 1]), np.array([0.6, 0.39]), omitted_mass=0.01)
    assert pmf.omitted_mass == 0.01
    with pytest.raises(EngineValidationError):
        DiscretePMF(np.array([0]), np.array([1.0]), omitted_mass=-0.1)


def test_tolerance_is_configurable() -> None:
    probs = np.array([0.5, 0.5 + 1e-9])
    with pytest.raises(EngineValidationError, match="sum to"):
        DiscretePMF(np.array([0, 1]), probs)
    loose = NumericalTolerances(normalisation=1e-8)
    assert len(DiscretePMF(np.array([0, 1]), probs, tolerances=loose)) == 2
    with pytest.raises(EngineValidationError):
        NumericalTolerances(normalisation=0.5)


def test_many_small_masses_pass_with_exact_summation() -> None:
    n = 100_000
    pmf = DiscretePMF(np.arange(n), np.full(n, 1.0 / n))
    assert len(pmf) == n


def test_arrays_are_copied_and_readonly() -> None:
    support, probs = np.array([0, 1]), np.array([0.25, 0.75])
    pmf = DiscretePMF(support, probs)
    support[0], probs[0] = 9, 0.9
    assert pmf.support.tolist() == [0, 1] and pmf.probabilities.tolist() == [0.25, 0.75]
    with pytest.raises(ValueError):
        pmf.probabilities[0] = 0.5


def test_joint_pmf_and_marginals() -> None:
    table = np.array([[0.10, 0.20, 0.05], [0.15, 0.30, 0.20]])
    joint = JointPMF((np.array([0, 1]), np.array([0, 10, 20])), table, ("a", "b"))
    assert joint.ndim == 2 and joint.shape == (2, 3)
    a = joint.marginal("a")
    b = joint.marginal("b")
    assert a.probabilities.tolist() == pytest.approx([0.35, 0.65], abs=1e-15)
    assert b.probabilities.tolist() == pytest.approx([0.25, 0.50, 0.25], abs=1e-15)
    assert b.support.tolist() == [0, 10, 20]
    with pytest.raises(EngineValidationError, match="unknown axis"):
        joint.marginal("c")


def test_joint_pmf_marginal_carries_omitted_mass() -> None:
    joint = JointPMF((np.array([0, 1]),), np.array([0.5, 0.49]), ("a",), omitted_mass=0.01)
    assert joint.marginal("a").omitted_mass == 0.01


@pytest.mark.parametrize(
    ("axes", "table", "names", "match"),
    [
        ((np.array([0, 1]),), np.array([[0.5, 0.5]]), ("a",), "dimension"),
        ((np.array([0, 1]), np.array([0])), np.array([[0.5], [0.5]]), ("a",), "names"),
        ((np.array([0, 1]), np.array([0])), np.array([[0.5], [0.5]]), ("a", "a"), "unique"),
        ((np.array([0, 1]), np.array([0, 1])), np.array([[0.5], [0.5]]), ("a", "b"), "shape"),
        ((), np.array(1.0), (), "at least one"),
    ],
)
def test_invalid_joint_pmf(axes: tuple, table: np.ndarray, names: tuple, match: str) -> None:
    with pytest.raises(EngineValidationError, match=match):
        JointPMF(axes, table, names)

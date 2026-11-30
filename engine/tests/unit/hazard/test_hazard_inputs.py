"""E5 mean counts, exceedance bins, validation and labels (test plan §2). SYNTHETIC inputs."""

import dataclasses
import inspect
import itertools

import numpy as np
import pytest

from fixtures.synthetic_hazard import ONE_YEAR, amount, frequency
from quantumrisk.core import DiscretePMF, Duration, EngineValidationError, Rate
from quantumrisk.models.hazard import (
    CompoundMethod,
    EventAmount,
    EventFrequency,
    ExceedanceCurve,
    compound_poisson_direct,
    compound_poisson_panjer,
    compound_poisson_panjer_capped,
    poisson_mean,
    poisson_probability,
    poisson_tail,
    severity_bins,
    smallest_count_limit,
    truncated_poisson,
)
from quantumrisk.models.term_state import cap_distribution, capped_convolution

OK = amount("mix")


@pytest.mark.parametrize(
    ("value", "period", "term", "expected"),
    [(2.0, 1, 3, 6.0), (2.0, 5, 3, 1.2), (0.5, 0.25, 1, 2.0), (0.0, 1, 3, 0.0)],
)
def test_mean_count_uses_the_rates_own_period(value, period, term, expected: float) -> None:
    rate = Rate(value, Duration(period))
    assert poisson_mean(rate, Duration(term)) == pytest.approx(expected, rel=1e-15)
    assert EventFrequency(rate, Duration(term), "s", True).mean_count == pytest.approx(expected, rel=1e-15)


@pytest.mark.parametrize("bad", [(2.0, ONE_YEAR), (Rate(1, ONE_YEAR), 3), (None, None)])
def test_mean_count_needs_a_rate_and_a_term(bad) -> None:
    with pytest.raises(EngineValidationError):
        poisson_mean(*bad)


@pytest.mark.parametrize("mean", [-0.1, 200.0001, float("nan"), float("inf"), True, "1"])
def test_invalid_means(mean) -> None:
    for call in (lambda: poisson_probability(mean, 0), lambda: poisson_tail(mean, 3),
                 lambda: truncated_poisson(mean, 3)):
        with pytest.raises(EngineValidationError):
            call()


def test_mean_above_the_limit_is_rejected_for_a_frequency() -> None:
    with pytest.raises(EngineValidationError):
        frequency(201.0)


@pytest.mark.parametrize("n", [-1, 1.5, True, 10_001])
def test_invalid_count_limits(n) -> None:
    for call in (lambda: truncated_poisson(1.0, n), lambda: compound_poisson_direct(frequency(1.0), OK, n, None)):
        with pytest.raises(EngineValidationError):
            call()


@pytest.mark.parametrize("tolerance", [0.0, -1.0, 1.5, float("nan"), None])
def test_invalid_tolerances(tolerance) -> None:
    with pytest.raises(EngineValidationError):
        smallest_count_limit(1.0, tolerance)


def test_truncation_arguments_have_no_defaults() -> None:
    for function in (truncated_poisson, smallest_count_limit, compound_poisson_direct, compound_poisson_panjer,
                     compound_poisson_panjer_capped, poisson_tail, capped_convolution, cap_distribution):
        for name, parameter in inspect.signature(function).parameters.items():
            assert parameter.default is inspect.Parameter.empty, (function.__name__, name)


# ---------- exceedance curve ----------

def curve(thresholds=(5.0, 6.0, 7.0), rates=(0.5, 0.2, 0.05), period=ONE_YEAR, source="synthetic curve",
          synthetic=True) -> ExceedanceCurve:
    return ExceedanceCurve(thresholds, rates, period, source, synthetic)


def test_hand_exceedance_case() -> None:
    bins = severity_bins(curve())
    assert bins.lower_edges.tolist() == [5.0, 6.0, 7.0]
    assert bins.bin_rates.tolist() == pytest.approx([0.3, 0.15, 0.05], abs=1e-15)
    assert bins.probabilities.tolist() == pytest.approx([0.6, 0.3, 0.1], abs=1e-15)
    assert bins.total_rate == Rate(0.5, ONE_YEAR)
    assert (bins.source, bins.synthetic) == ("synthetic curve", True)


@pytest.mark.parametrize(
    "rates", [(1.0, 1.0, 0.25, 0.25, 0.1), (7.0, 3.0, 2.0, 0.5, 0.0), (0.3, 0.3, 0.3, 0.3, 0.3)]
)
def test_bins_add_back_to_the_curve(rates) -> None:
    bins = severity_bins(curve((1, 2, 3, 4, 5), rates, Duration(10), "other", False))
    assert bins.bin_rates.min() >= 0
    for k, rate in enumerate(rates):
        assert float(bins.bin_rates[k:].sum()) == pytest.approx(rate, abs=1e-14)
    assert float(bins.probabilities.sum()) == pytest.approx(1.0, abs=1e-14)
    assert bins.total_rate == Rate(rates[0], Duration(10)) and bins.synthetic is False


def test_a_rising_curve_names_the_offending_bins() -> None:
    with pytest.raises(EngineValidationError) as error:
        curve((5, 6, 7, 8), (0.5, 0.6, 0.1, 0.2))
    assert "bin 0 [5, 6)" in str(error.value) and "bin 2 [7, 8)" in str(error.value)
    assert "bin 1 " not in str(error.value)


@pytest.mark.parametrize(
    "kwargs",
    [{"thresholds": (5, 5, 7)}, {"thresholds": (7, 6, 5)}, {"thresholds": (5, 6)}, {"thresholds": ()},
     {"rates": (0.5, 0.2, -0.1)}, {"rates": (0.5, float("nan"), 0.1)}, {"rates": (True, True, True)},
     {"period": 1}, {"source": ""}, {"synthetic": 1}],
)
def test_invalid_curves(kwargs) -> None:
    with pytest.raises(EngineValidationError):
        curve(**kwargs)


def test_a_curve_with_no_events_has_no_probabilities() -> None:
    with pytest.raises(EngineValidationError, match="no probabilities"):
        severity_bins(curve(rates=(0.0, 0.0, 0.0)))


# ---------- compound inputs ----------

@pytest.mark.parametrize(
    "pmf",
    [DiscretePMF([-1, 1], [0.5, 0.5]), DiscretePMF([1], [0.9], 0.1), DiscretePMF([100_001], [1.0]),
     [1.0], None],
    ids=["negative", "omitted", "too large", "list", "none"],
)
def test_invalid_event_amounts(pmf) -> None:
    with pytest.raises(EngineValidationError):
        EventAmount(pmf, "units", "s", True)


def test_a_loose_tolerance_cannot_hide_missing_amount_probability() -> None:
    from quantumrisk.core import NumericalTolerances

    loose = DiscretePMF([1, 2], [0.5, 0.4999], 0.0, NumericalTolerances(1e-3))
    with pytest.raises(EngineValidationError, match="complete"):
        EventAmount(loose, "units", "s", True)


@pytest.mark.parametrize(
    "build",
    [lambda: EventAmount(OK.pmf, "", "s", True), lambda: EventAmount(OK.pmf, "u", "", True),
     lambda: EventAmount(OK.pmf, "u", "s", None), lambda: EventFrequency(Rate(1, ONE_YEAR), ONE_YEAR, "", True),
     lambda: EventFrequency(Rate(1, ONE_YEAR), ONE_YEAR, "s", 0),
     lambda: compound_poisson_panjer(1.0, OK, 3), lambda: compound_poisson_panjer(frequency(1.0), OK.pmf, 3),
     lambda: compound_poisson_panjer(frequency(1.0), OK, -1),
     lambda: compound_poisson_panjer(frequency(1.0), OK, 100_001),
     lambda: compound_poisson_panjer_capped(frequency(1.0), OK, -1),
     lambda: compound_poisson_direct(frequency(1.0), OK, 3, 1.5),
     lambda: compound_poisson_direct(frequency(1.0), amount({100: 1.0}), 10_000, None),  # total up to 1e6
     lambda: capped_convolution(OK.pmf, [1.0], 3), lambda: capped_convolution(OK.pmf, OK.pmf, 100_001),
     lambda: severity_bins(None)],
)
def test_invalid_calls(build) -> None:
    with pytest.raises(EngineValidationError):
        build()


# ---------- labels ----------

CALLS = {
    CompoundMethod.DIRECT: lambda f, a: compound_poisson_direct(f, a, 8, None),
    CompoundMethod.PANJER: lambda f, a: compound_poisson_panjer(f, a, 8),
    CompoundMethod.PANJER_CAPPED: lambda f, a: compound_poisson_panjer_capped(f, a, 8),
}


@pytest.mark.parametrize("method", CALLS, ids=lambda m: m.value)
@pytest.mark.parametrize("flags", list(itertools.product((True, False), repeat=2)))
def test_synthetic_if_any_input_is_synthetic(method, flags) -> None:
    result = CALLS[method](frequency(1.0, synthetic=flags[0]), amount("mix", synthetic=flags[1]))
    assert result.synthetic is any(flags)
    assert (result.method, result.model_status, result.engine_version) == (method, "candidate", "0.1.0")


@pytest.mark.parametrize("method", CALLS, ids=lambda m: m.value)
def test_sources_term_and_quantity_are_copied(method) -> None:
    freq = EventFrequency(Rate(0.4, Duration(2)), Duration(7), "rate label", False)
    result = CALLS[method](freq, amount("gaps", source="amount label", quantity="made-up counts"))
    assert (result.frequency_source, result.amount_source, result.quantity, result.term) == (
        "rate label", "amount label", "made-up counts", Duration(7))
    assert result.mean_count == pytest.approx(1.4)


def test_input_hash_changes_with_every_input() -> None:
    base_f, base_a = frequency(1.0), amount("mix")
    base = compound_poisson_direct(base_f, base_a, 8, None).input_hash
    assert base == compound_poisson_direct(frequency(1.0), amount("mix"), 8, None).input_hash
    variants = [
        compound_poisson_direct(frequency(1.0000001), base_a, 8, None),
        compound_poisson_direct(dataclasses.replace(base_f, term=Duration(2)), base_a, 8, None),
        compound_poisson_direct(frequency(1.0, source="x"), base_a, 8, None),
        compound_poisson_direct(frequency(1.0, synthetic=False), base_a, 8, None),
        compound_poisson_direct(base_f, amount({1: 0.5, 2: 0.3, 6: 0.2}), 8, None),
        compound_poisson_direct(base_f, amount({1: 0.5, 2: 0.2, 5: 0.3}), 8, None),
        compound_poisson_direct(base_f, amount("mix", source="x"), 8, None),
        compound_poisson_direct(base_f, amount("mix", synthetic=False), 8, None),
        compound_poisson_direct(base_f, amount("mix", quantity="x"), 8, None),
        compound_poisson_direct(base_f, base_a, 9, None),
        compound_poisson_direct(base_f, base_a, 8, 100),
        compound_poisson_panjer(base_f, base_a, 8),
        compound_poisson_panjer_capped(base_f, base_a, 8),
    ]
    hashes = [v.input_hash for v in variants]
    assert len({base, *hashes}) == len(hashes) + 1


def test_arrays_are_read_only() -> None:
    result = compound_poisson_panjer(frequency(1.0), OK, 5)
    bins = severity_bins(curve())
    for array in (result.distribution.probabilities, bins.probabilities, bins.bin_rates, bins.lower_edges):
        with pytest.raises(ValueError):
            array[0] = 0.5
    with pytest.raises(dataclasses.FrozenInstanceError):
        result.synthetic = False  # type: ignore[misc]


def test_changing_the_callers_arrays_changes_nothing() -> None:
    thresholds, rates = np.array([5.0, 6.0, 7.0]), np.array([0.5, 0.2, 0.05])
    kept = curve(thresholds, rates)
    thresholds[:] = 0
    rates[:] = 9
    assert severity_bins(kept).probabilities.tolist() == pytest.approx([0.6, 0.3, 0.1])

"""E7 boundaries of the severity-to-payout step. SYNTHETIC inputs.

Rule: whenever the step ACCEPTS a cover, its answer must agree with E4's own
payout rules, for severities anywhere in each bin and below the first bin.
"""

import itertools

import pytest

from fixtures.synthetic_contracts import GE, GT, cover
from quantumrisk.core import Duration, EngineValidationError
from quantumrisk.engines.classical import cover_event_amount
from quantumrisk.models.hazard import ExceedanceCurve, severity_bins
from quantumrisk.payout import FirstPayouts, LargestPayouts, SumOfPayouts, term_payouts

EDGES = (5.0, 6.0, 8.0)
PROBABILITIES = (0.6, 0.3, 0.1)
BINS = severity_bins(ExceedanceCurve(EDGES, (1.0, 0.4, 0.1), Duration(1), "synthetic", True))
INSIDE = ((5.0, 5.3, 5.999999), (6.0, 7.0, 7.999999), (8.0, 9.5, 1e9))  # severities within each bin
THRESHOLDS = (4.5, 5.0, 5.5, 6.0, 7.0, 8.0, 8.5)


def accepted(each):
    try:
        return cover_event_amount(BINS, each, "synthetic cover", True)
    except EngineValidationError:
        return None


@pytest.mark.parametrize("inclusivity", [GE, GT], ids=["at_or_above", "above"])
@pytest.mark.parametrize("threshold", THRESHOLDS)
def test_an_accepted_cover_pays_what_e4_pays_throughout_every_bin(threshold: float, inclusivity) -> None:
    each = cover("x", ((threshold, 4, inclusivity),), SumOfPayouts(), 40)
    result = accepted(each)
    if result is None:
        return
    for severities in itertools.product(*INSIDE):  # any severity may occur anywhere in its bin
        expected: dict = {}
        for value, probability in zip(each.schedule.event_payouts(list(severities)).tolist(), PROBABILITIES):
            expected[value] = expected.get(value, 0.0) + probability
        for amount, probability in expected.items():
            assert result.pmf.probability_of(amount) == pytest.approx(probability), (threshold, severities)


@pytest.mark.parametrize("inclusivity", [GE, GT], ids=["at_or_above", "above"])
@pytest.mark.parametrize("threshold", THRESHOLDS)
def test_an_accepted_cover_never_pays_for_events_the_curve_leaves_out(threshold: float, inclusivity) -> None:
    each = cover("x", ((threshold, 4, inclusivity),), SumOfPayouts(), 40)
    if accepted(each) is not None:
        assert each.schedule.event_payouts([-100.0, 0.0, 4.6, 4.9999999]).tolist() == [0, 0, 0, 0]


@pytest.mark.parametrize("rule", [SumOfPayouts(), FirstPayouts(1), LargestPayouts(1)], ids=repr)
def test_an_accepted_cover_accumulates_by_adding(rule) -> None:
    each = cover("x", ((5.0, 4, GE), (8.0, 9, GE)), rule, 40)
    if accepted(each) is None:
        return
    paid = each.schedule.event_payouts([5.0, 9.0, 6.0])
    assert term_payouts(paid, [0, 0, 0], 1, each.accumulation, 40).tolist() == [int(paid.sum())]


def test_some_covers_are_accepted_so_these_checks_are_not_empty() -> None:
    assert accepted(cover("x", ((6.0, 4, GE),), SumOfPayouts(), 40)) is not None
    assert accepted(cover("x", ((5.0, 4, GE),), SumOfPayouts(), 40)) is not None

"""Model access counts, checked against calls OBSERVED independently by intercepting the access functions."""

import numpy as np
import pytest

from fixtures.synthetic_e10 import NEYMAN, importance, mixed_proposal, run, stratified, syn_2_strata, syn_5_proposal
from fixtures.synthetic_exact import bond_pair, money
from fixtures.synthetic_monte_carlo import mixed_sampler, run as run_mc, syn_2, syn_5, table_sampler
from fixtures.synthetic_run_specs import spec, table_model
from fixtures.synthetic_sobol import sobol_run
from quantumrisk.analytics import TargetId
from quantumrisk.core import EngineValidationError, ModelAccess
from quantumrisk.engines.classical import importance as importance_module
from quantumrisk.engines.classical.samplers import CombinedLossSampler, ShockLossSampler, TableLossSampler
from quantumrisk.engines.classical.sobol import LossMapping
from quantumrisk.engines.classical.stratified import CountStrata, _Bound
from quantumrisk.tracking.execute import execute
from quantumrisk.tracking.spec import parse_spec


class Observer:
    """Counts what actually happens, without looking at what the estimators report."""

    def __init__(self, monkeypatch) -> None:
        self.shock_draws, self.table_draws, self.mapped, self.stratum_draws = [], [], [], []
        self.log_ratios, self.table_lookups = [], []
        self._patch(monkeypatch, ShockLossSampler, "draw", lambda a: self.shock_draws.append(a[1]))
        self._patch(monkeypatch, TableLossSampler, "sample", lambda a: self.table_draws.append(a[1]))
        self._patch(monkeypatch, LossMapping, "__call__", lambda a: self.mapped.append(a[1].shape[0]))
        self._patch(monkeypatch, _Bound, "draw", lambda a: self.stratum_draws.append(a[2]))
        self._patch(monkeypatch, importance_module, "_log_ratio", lambda a: self.log_ratios.append(a[3]))
        self._patch(monkeypatch, importance_module, "inverse_cdf", lambda a: self.table_lookups.append(a[1].size))

    @staticmethod
    def _patch(monkeypatch, owner, name, note) -> None:
        original = getattr(owner, name)

        def observed(*arguments, **keywords):
            note(arguments)
            return original(*arguments, **keywords)

        monkeypatch.setattr(owner, name, observed)


@pytest.mark.parametrize("samples", [1, 999, 100_001])
def test_plain_monte_carlo_counts_the_histories_it_draws_and_computes_no_probability(monkeypatch, samples) -> None:
    seen = Observer(monkeypatch)
    access = run_mc(mixed_sampler(), bond_pair(7, 5), money(4), samples=samples).access
    assert access == ModelAccess(histories_drawn=sum(seen.shock_draws))
    assert access.histories_drawn == samples and not seen.log_ratios


def test_table_sampling_reports_the_whole_table_it_reads(monkeypatch) -> None:
    sampler, bonds, threshold, _ = syn_2()
    seen = Observer(monkeypatch)
    access = run_mc(sampler, bonds, threshold, samples=500).access
    assert access == ModelAccess(histories_drawn=sum(seen.table_draws), full_table_cells_read=101 * 61)
    block = table_sampler([0, 2], [0, 3], [[0.7, 0.05], [0.15, 0.10]])
    combined = CombinedLossSampler(mixed_sampler(), block, (money(30), money(30)))
    together = run_mc(combined, bond_pair(30, 30), None, samples=200).access
    assert together == ModelAccess(histories_drawn=200, full_table_cells_read=3 * 4)


@pytest.mark.parametrize("samples", [2, 1024])
def test_sobol_counts_the_points_it_maps_to_histories(monkeypatch, samples: int) -> None:
    seen = Observer(monkeypatch)
    access = sobol_run(mixed_sampler(), bond_pair(7, 5), money(4), (3, 3, 3), samples=samples).access
    assert access == ModelAccess(histories_drawn=sum(seen.mapped))
    assert access.histories_drawn == samples


def test_stratified_puts_pilot_draws_in_training_and_the_rest_in_inference(monkeypatch) -> None:
    seen = Observer(monkeypatch)
    estimator = stratified(CountStrata("shared", 3), NEYMAN, 5, TargetId.EXPECTED_LOSS, 40)
    result = run(estimator, mixed_sampler(), bond_pair(7, 5), money(4), samples=2000)
    pilot, rest = seen.stratum_draws[:4], seen.stratum_draws[4:]
    assert result.training_access == ModelAccess(histories_drawn=sum(pilot)) == ModelAccess(histories_drawn=160)
    assert result.access == ModelAccess(histories_drawn=sum(rest), stratum_weights_computed=4)
    assert sum(pilot) + sum(rest) == 2000


def test_cell_strata_report_the_table_they_read() -> None:
    sampler, bonds, threshold, _ = syn_2()
    result = run(stratified(syn_2_strata()), sampler, bonds, threshold, samples=500)
    assert result.access == ModelAccess(histories_drawn=500, full_table_cells_read=101 * 61, stratum_weights_computed=3)
    assert result.training_access == ModelAccess()


@pytest.mark.parametrize("alpha", [0.25, 1.0])
@pytest.mark.parametrize("samples", [100, 100_001])
def test_importance_on_a_shock_model_counts_both_likelihoods_of_every_history(monkeypatch, alpha, samples) -> None:
    seen = Observer(monkeypatch)
    access = run(importance(mixed_proposal(), alpha), mixed_sampler(), bond_pair(7, 5), money(4),
                 samples=samples).access
    assert sum(seen.log_ratios) == samples == sum(seen.shock_draws)
    assert access == ModelAccess(histories_drawn=samples, model_probabilities_computed=sum(seen.log_ratios),
                                 proposal_probabilities_computed=sum(seen.log_ratios))


def test_importance_on_a_table_counts_one_lookup_per_history_in_each_model_and_both_tables(monkeypatch) -> None:
    sampler, bonds, threshold, _ = syn_5()
    seen = Observer(monkeypatch)
    access = run(importance(syn_5_proposal(), 0.1), sampler, bonds, threshold, samples=700).access
    assert access == ModelAccess(histories_drawn=700, model_probabilities_computed=sum(seen.table_lookups),
                                 proposal_probabilities_computed=sum(seen.table_lookups),
                                 full_table_cells_read=2 * 101 * 101)


def test_run_records_store_the_totals_over_all_replicates() -> None:
    counts = execute(parse_spec(spec("importance")))["counts"]["access"]
    assert counts["inference"]["histories_drawn"] == 768
    assert counts["inference"]["model_probabilities_computed"] == 768
    assert counts["inference"]["proposal_probabilities_computed"] == 768
    assert counts["training"]["histories_drawn"] == 0
    pilot = execute(parse_spec(spec("stratified")))["counts"]["access"]
    assert pilot["training"]["histories_drawn"] == 180 and pilot["inference"]["histories_drawn"] == 768 - 180
    exact = execute(parse_spec(spec("exact")))["counts"]["access"]
    assert exact["inference"]["full_table_cells_read"] == 11 * 11 and exact["inference"]["histories_drawn"] == 0


def test_access_counts_add_field_by_field() -> None:
    total = ModelAccess(1, 2, 3, 4, 5) + ModelAccess(10, 20, 30, 40, 50)
    assert total == ModelAccess(11, 22, 33, 44, 55)
    with pytest.raises(TypeError):
        ModelAccess() + 1  # type: ignore[operator]

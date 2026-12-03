# Tensor-Train Comparison: Plan and Pre-Registration

| | |
|---|---|
| Status | Written 2 December 2026, **before** the support code existed and before any result of the study. **The study has not been run** |
| Rules | [comparison-rules-v1.md](comparison-rules-v1.md), approved and committed (`fb382dd`) before this document |
| Study | `engine/examples/comparison_study_units_v1.json` |

## 1. What is added

Run records and the comparison tool must handle the multi-unit mixture model and the tensor train. Added: a loss sampler for that model, so that the four classical methods can use it; its exact reference (by convolving independent units within each regime); a tensor-train pipeline that **builds a new tensor train in every replicate**; and a function that applies rules §5.

## 2. The study

Synthetic. 12 units with 3 levels each (531,441 states), 6 per bond; 3 hidden regimes (calm 0.95, regional 0.035 which hits bond A harder, severe 0.015); payouts 0, 2, 5; caps and principals 15; T = 18.

**This model had never been run when this was written.** No exact value, tensor-train fit or sample from it had been computed. Its values were chosen before any run.

## 3. Method settings, fixed now

| Method | Settings | Reason |
|---|---|---|
| Plain Monte Carlo | Clopper-Pearson, Student-t | Defaults of earlier studies |
| Scrambled Sobol | One input for the regime and one per unit | Natural mapping |
| Stratified, proportional | One stratum per regime, at least 2 draws each | The regimes are the obvious strata |
| Stratified, Neyman | Same strata; allocation for R3; pilot of 256 per stratum, inside the budget | Standard |
| Importance | Regime weights changed to 0.3, 0.3, 0.4; defensive weight 0.1 | Draw the shock regimes more often |
| Tensor train | Rank 4, tolerance 1e-12, 1 sweep, no tail tilt, defensive weight 0.1 | Same defensive weight as importance |

**No pilot run on this study was used for any setting, so every declared tuning cost is 0.**

**Fairness, stated against the tensor train's favour and against the classical methods':**
- **In the tensor train's favour:** rank 4 reflects earlier exploration of a **related** 10-unit example, done with exact answers and not charged. The model is a low-regime mixture, which suits it.
- **In the classical methods' favour:** importance and stratified sampling are told the model's regime structure, which the tensor train is not.
- **One setting per method** (two for stratified). No setting will be changed after the run. A different setting would need a new study.
- Construction may need more than 4,096 queries. Then the tensor train **cannot run** at that budget, and that is reported; the settings are not lowered to avoid it.

## 4. Charging the tensor train

For the tensor train, a budget is the **total** allowance per replicate. Construction queries come out of it first (the query counter limits them to the allowance minus 1), and the rest are draws. Each replicate builds its own tensor train with its own seed, so construction randomness, including missed regions, is inside the RMSE. Time budgets likewise include construction.

## 5. How rules §5 is applied (readings fixed now)

- **Condition 1:** at each simulation budget where the tensor train ran, for R3 and R5: its **largest** RMSE ≤ 0.5 × the **smallest** RMSE value among classical methods that ran at that budget. If it ran at no budget, the condition fails. Budgets where it could not run are listed.
- **Condition 2:** "that classical method" is read as the best classical method **among those time-matched** at that budget, with the same conservative comparison (largest ≤ smallest). If no time budget has both matched, the condition **cannot be checked**: it does not fail, and this is reported beside the conclusion.
- **Condition 3:** every tensor-train entry's training queries plus draws must equal its allowance.
- **Condition 4:** every R3 and R5 value used must have an exact or narrow-enough reference.
- Direct contraction (the biased mode) is **not** part of this comparison.

## 6. What a result could and could not show

One synthetic study, one setting per method, one computer. Whatever the outcome, it says nothing about ADB or real data, and **it is never evidence of quantum advantage**. The tensor train is a classical algorithm.

## 7. Implementation record

**Implemented 2 December 2026; the study has not been run.**

- Added: `UnitLossSampler` (so the four classical methods accept the model: plain Monte Carlo, Sobol with one input for the regime and one per unit, `RegimeStrata`, importance with a regime-weight proposal); the exact reference (`models/term_state/unit_losses.py`); `engines/quantum_inspired/pipeline.py`; the model type `units` and method `tensor_train` in run specifications; `harness/criterion.py` and the `criterion` command.
- Run-record manifests now record training evaluations (they were fixed at 0) and write `probability_model_calls` as null for the tensor train.
- Reports now include `mean_draws_per_replicate`; the table column "draws/run" became "sims/run".
- The study was only parsed. All tests use a different, small model and other seeds.

**Not done:** the comparison itself; direct contraction is outside it.

## 8. Result (2 December 2026)

Run once, under the approved rules, from commit `9d9754b` with a clean tree. Report: `var/comparisons/20261201T201627Z-51f06bd4b621/` (git-ignored; fingerprints and all run records verified). The settings were not changed.

**Conclusion by rules section 5: no credible value shown on this study.**

| Condition | Result |
|---|---|
| 1. At equal simulations, largest tensor-train RMSE at most half the best classical smallest RMSE (R3 and R5) | **Failed at all three budgets.** Ratios (tensor train over best classical): R3 21.4, 5.0, 5.4; R5 22.7, 5.3, 5.9 (budgets 4,096, 16,384, 65,536) |
| 2. Not worse at matched time | **Failed** at 0.25 s (ratios 3.4 for R3, 2.8 for R5). At 1.0 s the tensor train used 143% of the budget, so no pair was matched |
| 3. Training charged | Passed |
| 4. References usable | Passed (all exact) |

**What stands out:**
- The tensor train **could run at 4,096** (construction used about 3,800 to 3,900 queries of the allowance, leaving a few hundred draws), but it was poor there.
- Importance sampling was best classical for R3, and stratified Neyman for R5. Both used the model's regime structure.
- At equal simulations the tensor train's R1 error was above plain Monte Carlo's at 4,096 and above Sobol's at every budget.
- **Stratified Neyman** (pilot-based, aimed at R3) gave poor R1 and R4 and an R3 error that did not shrink with the budget. Its pilot sees no exceedance in the calm regime, so that regime gets only the minimum draws. This follows from the pre-registered setting and is a known weakness of pilot-based allocation, not something changed afterwards.
- Time use varied from 84% to 219% of the budget. Only some entries counted as time-matched.

**Limits:** one synthetic study, one setting per method, one computer, other programs running. The result says nothing about the tensor train on other models or settings, and nothing about ADB. A different rank, sweep count or tail tilt would need a new study.

# E8 Plain Monte Carlo: Implementation Plan

| | |
|---|---|
| Status | Written 1 December 2026. E8 was planned and built in one request. **The developer approved it, including the choices in §4, on 1 December 2026** |
| Depends on | E1 to E7 (E7 committed in `cd28faa`) |
| Formulas | [formula reference](mathematical-formula-reference.md): F-S1, F-S2; intervals from E3 |
| Test plan | [../testing/e8-monte-carlo-test-plan.md](../testing/e8-monte-carlo-test-plan.md) |

## 1. Scope

Plain Monte Carlo for R1 to R5 on **candidate, synthetic** models. Not built: Sobol (E9), stratification and importance sampling (E10), comparisons, budgets in wall time, run manifests. **Nothing here reproduces ADB.**

## 2. What it does

1. A **loss sampler** draws whole terms and returns the two bond losses for each draw.
2. E2's per-outcome functions give the five values for each draw.
3. The estimate is their plain average (F-S1). Each estimate carries an E3 interval.

| Sampler | Draws from |
|---|---|
| `ShockLossSampler` | The E7 additive common-shock model: Poisson counts, then one payout per event; a shared event draws **one pair** from the shared table; payments added, then capped. **Counts are not cut off** |
| `TableLossSampler` | A complete joint loss table. A table with missing probability is **rejected**, never rescaled |
| `CombinedLossSampler` | Two samplers **assumed** independent, added and capped (as E7's second block) |

## 3. Modules

| Module | Content |
|---|---|
| `core/interfaces.py` | The shared `Estimator` interface required by `PROJECT_RULES.md` (deferred by E1 and E7) |
| `engines/classical/samplers.py` | The three loss samplers |
| `engines/classical/monte_carlo.py` | `MonteCarloEstimator`, its results, and the link to E3's replicate intervals |

`monte_carlo` imports E3 intervals, which need SciPy. It is **not** exported from `engines/classical/__init__.py`, so importing the exact engine still loads no SciPy. It never imports `accuracy`.

## 4. Choices made (approved with E8)

| ID | Choice | Reason |
|---|---|---|
| E8-1 | The caller **names both interval methods**: Clopper-Pearson or Wilson for probabilities; Student-t or Hoeffding for amounts. No default, no automatic switching | E3 decisions E3-2 and "methods are never switched" |
| E8-2 | For Hoeffding, the bound `B` is `s_f` from the bonds | Every loss lies within the principals, so it is a valid bound fixed before sampling |
| E8-3 | The budget is a number of samples, met exactly | Wall-time budgets belong to the comparison protocol (MI-43) |
| E8-4 | One run uses one stream, keyed `("monte_carlo", replicate)` under a root seed | Reproducible; lets E3 check that replicates use different streams |
| E8-5 | Samples are drawn in fixed batches of 100,000. The batch size is part of the configuration hash | Results depend on the draw order |
| E8-6 | Inverse CDF as "first value whose cumulative probability is **greater than** `u`" | F-S2 writes `>=`; with `u` in `[0, 1)`, `>=` could pick a zero-probability value at `u = 0` |
| E8-7 | Sums of values and of squares are kept as exact integers | Mean and variance then have no cancellation error |
| E8-8 | The configuration hash covers the model, bonds, `T`, budget and interval settings, **not** the seed | E3 requires replicates to share a configuration hash |
| E8-9 | Without `T`, R3 and R4 are *not computed* | As E2 |

## 5. Deliberately not decided

| Item | What E8 does |
|---|---|
| **What counts as a query** (MI-42) | Records `samples_drawn`, and `probability_model_evaluations = 0` because sampling never evaluates `p(x)`. **Neither is declared to be the query count.** The engine test plan's "query count equals the samples drawn" is **not** adopted. Equal-effort comparisons cannot be made until this is decided |
| **Accuracy against bounded references** | E3 is unchanged. E8 reports no accuracy figures |
| **Statistical test limits** (MI-48) | The tests use the **proposed** limits in the engine test plan §2. They are **not approved**; passing them is a development check, not an acceptance result |
| **Run manifests** | `PROJECT_RULES.md` requires every run to write an immutable manifest. Tracking is not built. An E8 result records seed, hashes, sample count, versions and time, but **no git commit, lock hash, hardware or memory**. It is not a manifested run and must not be reported as one |

## 6. Implementation record (1 December 2026)

**E8 is implemented and was approved on 1 December 2026.** The approval message did not mention the proposed statistical test limits, so MI-48 for E8 is still recorded as **not explicitly approved**.

- The modules in §3 were added. Nothing was installed. `core/interfaces.py` gained the `Estimator` interface and `core` exports it; no existing behaviour changed.
- **A defect was found by the tests and fixed:** a method passed as plain text, such as `"clopper_pearson"`, was accepted, and **Wilson was then used silently**, because `IntervalMethod` is also a `str`. The estimator now requires the enum itself.
- **The shared interface differs from the architecture document**, which sketches `(model, payout, targets, budget, seed)`. E8 takes a loss sampler (which holds the model and payouts), the bonds and `T`, and always returns all five targets.
- **Existing tests edited:** the two planned changes in test plan §4, **and one that was not planned:** the E7 "exact engine uses no randomness" test scanned every file under `engines/`, so it now excludes `monte_carlo.py` and `samplers.py`, whose randomness rules are tested separately.
- The full engine test run became noticeably slower because of the statistical tests. **Estimator speed and memory were not measured.**

Results: [test plan §6](../testing/e8-monte-carlo-test-plan.md).

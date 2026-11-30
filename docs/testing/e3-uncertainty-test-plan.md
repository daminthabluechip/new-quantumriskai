# E3 Confidence Intervals and Uncertainty: Test Plan

| | |
|---|---|
| Status | **Approved 30 November 2026** (design revision 3). Results in §17 |
| Date | 27 November 2026; revised 30 November 2026 |
| Design | [../research/e3-uncertainty-implementation-plan.md](../research/e3-uncertainty-implementation-plan.md) |

## 0. Rules

- **All data are synthetic.** No ADB value, threshold, sample size or reference appears. No result is a benchmark result.
- **95% two-sided** unless a row says otherwise.
- The expected values below were calculated with throwaway NumPy and SciPy runs (design §13). **They are not trusted because SciPy produced them**: each method has an independent check (§1).
- Tests that depend on E3 decisions (design §12) follow the recommended option. A different decision changes those rows.

## 1. Independent checks used as oracles

| Method | Independent oracle |
|---|---|
| Clopper–Pearson | Solve the **definition** by bisection on binomial tail sums, using only `math` (`lgamma`, `fsum`). Second check: `scipy.stats.binomtest(...).proportion_ci(method="exact")` |
| Wilson | Check that each limit satisfies the score equation `(p̂ − p)² = z²·p(1−p)/n`. Second check: `binomtest(..., method="wilson")` |
| Normal quantile | `z = 1.959963984540054` (95%) |
| Student-t quantiles | Closed forms: 1 d.f. `tan(π(q − ½))`; 2 d.f. `(2q−1)·√(2/(4q(1−q)))`. Second check: `scipy.stats.t.ppf` |
| Coverage | **Exact enumeration** over all possible data (deterministic, no random numbers) |
| Hoeffding, bounded hit | Hand formulas, and exact enumeration over two- and three-valued distributions |
| Accuracy measures | Hand calculations; a fine grid over the reference range for bounded RMSE |

The engine uses `scipy.special`. `scipy.stats` is used **only in tests**. They share some numerical code, so the definition-based oracles above are the primary checks.

### 1.1 Tolerances (internal, not ADB tolerances)

| Quantity | Comparison |
|---|---|
| Closed forms (`x = 0`, `x = n`), `z`, Wilson, Hoeffding, hand means and variances | Relative 1e-12 (absolute 1e-12 near 0) |
| t-based limits | Relative 1e-12 |
| Clopper–Pearson through the Beta quantile, `n ≤ 10⁵` | Absolute 1e-12 |
| Clopper–Pearson, `10⁵ < n ≤ 10⁶` | Relative 1e-10, as in the engine test plan §2 (observed error about 9.5 × 10⁻¹³ at `n = 10⁶`) |
| Clopper–Pearson, `10⁶ < n ≤ 10⁹` | **Relative 1e-7** (the library's observed upper-limit error reached about 9 × 10⁻⁹ at `n = 10⁹`). The limits here are below 10⁻⁶, where the engine test plan allows absolute 1e-12, so this is the stricter test |
| Counts, statuses, flags, level, sidedness, errors | Exact |

---

## 2. Confidence level and recording

| Test | Expected |
|---|---|
| Default | Every method records `confidence_level == 0.95` and `sidedness == "two_sided"` |
| **Non-default levels** | For each method at 0.90 and 0.99, the result records **that** level, and its limits differ from the 95% limits in the right direction (wider at 0.99, narrower at 0.90) |
| `NOT_AVAILABLE` results | Also record level and sidedness |
| Invalid levels | `0`, `1`, `1.5`, `-0.1`, `95`, NaN, `True`, `"0.95"`, `None` are rejected; the message for `95` says to pass a fraction |
| No one-sided option | No function has a sidedness parameter |
| Provenance | `engine_version` and `input_hash` present; the hash changes with data, method, level, estimand and bound |

Checking **non-default** values everywhere guards against a hard-coded 95%. (In the E2 review, hard-coded report labels went undetected because only one value was ever tested.)

## 3. Clopper–Pearson and Wilson: hand table (95%)

| `x`, `n` | CP lower | CP upper | Wilson lower | Wilson upper |
|---|---|---|---|---|
| 0, 10 | 0 | 0.3084971078 | 0 | 0.2775327999 |
| 10, 10 | 0.6915028922 | 1 | 0.7224672001 | 1 |
| 1, 10 | 0.002528578544 | 0.445016117 | 0.0178762131 | 0.4041500268 |
| 5, 10 | 0.1870860284 | 0.8129139716 | 0.2365930905 | 0.7634069095 |
| 0, 100 | 0 | 0.03621669265 | 0 | 0.03699349821 |
| 0, 1000 | 0 | 0.003682083897 | 0 | 0.003826758486 |
| 1, 1000 | 0.00002531748749 | 0.00555892428 | 0.0001765463706 | 0.005642558598 |
| 3, 1000 | 0.0006190999316 | 0.008742023238 | 0.001020783881 | 0.008783014054 |

Quoted to 10 significant figures; compare to relative 1e-9 here, and to the §1.1 tolerances against the oracles.

**Other levels, `x = 3`, `n = 1000`:**

| Level | CP | Wilson |
|---|---|---|
| 0.90 | (0.000818175398, 0.007735244718) | (0.001199562478, 0.007482491302) |
| 0.99 | (0.000338144529, 0.010933777420) | (0.000758101231, 0.011793516683) |

**Grid:** every `x` for `n` ∈ {1, 2, 5, 17, 50, 200} against both oracles.

## 4. Zero hits and all hits

Under E3-4 there is no one-sided function, so the one-sided column below is documentation only. The engine test plan's C10 row has been amended to two-sided bounds.

| `n` | CP two-sided upper | `3.689/n` | One-sided 95% (for documentation) | `2.996/n` | Wilson two-sided upper |
|---|---|---|---|---|---|
| 10 | 0.308497 | 0.368888 | 0.258866 | 0.299573 | 0.277533 |
| 30 | 0.115703 | 0.122963 | 0.095034 | 0.099858 | 0.113513 |
| 100 | 0.036217 | 0.036889 | 0.029513 | 0.029957 | 0.036993 |
| 1,000 | 0.003682 | 0.003689 | 0.002991 | 0.002996 | 0.003827 |
| 100,000 | 3.68881e-5 | 3.68888e-5 | 2.99569e-5 | 2.99573e-5 | 3.84131e-5 |

| Test | Expected |
|---|---|
| CP upper at `x = 0` | Equals `1 − 0.025^(1/n)`, **not** the one-sided `1 − 0.05^(1/n)` |
| CP lower at `x = n` | Equals `0.025^(1/n)` |
| Ends | `lower` is exactly `0.0` at `x = 0`; `upper` exactly `1.0` at `x = n`; both methods |
| Non-zero width | At `x = 0` and `x = n`, `width > 0` for every `n` up to 10¹² |
| Estimate | `estimate == 0` (or 1) with a non-zero width; `relative_width` absent when the estimate is 0 |
| Symmetry | `lower(x) = 1 − upper(n−x)` on the grid, both methods |
| Level 0.99, `x = 0`, `n = 1000` | CP upper = 0.0052843060 |
| Large `n` | `n` = 10⁶, 10⁹, 10¹²: `x = 0` matches the closed form to 1e-12; `x = 1` within the §1.1 tolerance of a high-precision (`decimal`) oracle |

## 5. Rare events: exact coverage (deterministic)

| Test | Pass condition |
|---|---|
| **CP guarantee** | For `n` ∈ {1, 10, 100, 1000} on a fine grid of `p` including very small and very large values, and for `n = 10,000` with `np` from 0.02 to 60: exact coverage ≥ 0.95 − 1e-12 |
| CP guarantee at other levels | The same at 0.90 and 0.99 on the small-`n` grid |
| **Wilson's low point is real** | `n = 1000`, `p = 0.00017654637` (just below the one-hit lower limit): exact coverage 0.838 ± 0.001. This documents a property; it is not a defect to fix |
| Coverage table | `n = 10,000`, `np` ∈ {0.1, 0.17, 1, 5, 10, 100}: CP and Wilson match design §6.3 to ±0.001 |
| No normal interval | No public function computes `p̂ ∓ z·√(p̂(1−p̂)/n)` |

## 6. Student-t, iid mean

| Case | Data (synthetic) | Expected |
|---|---|---|
| Hand 1 | `[2,4,4,4,5,5,7,9]` | mean 5; `s² = 32/7`; standard error `√(4/7)` = 0.755928946; half-width 1.787487918; limits (3.212512082, 6.787487918) |
| Standard error only where defined | every method | `standard_error` is set for the two Student-t methods (hand 2: 2; replicate hand case: `0.1/√3` = 0.057735027) and `None` for the others |
| Hand 2, with clipping | `[0,0,0,0,10]`, feasible range [0, 10] | mean 2; `s² = 20`; half-width 5.552890210; raw lower −3.552890210; reported (0, 7.552890210), `clipped_lower = True`, `clipped_upper = False` |
| Level | Hand 2 at 0.99 | uses `t₄ = 4.604094871` |
| Divisor | Hand 1 | variance uses `n − 1` (a divisor of `n` gives 4, not 32/7) |
| All zeros | `[0]*100` | `NOT_AVAILABLE`, reason given, no limits |
| Constant non-zero | `[0.1]*1000` | `NOT_AVAILABLE`. **Must be detected by `minimum == maximum`**, even if the computed variance is a tiny positive number |
| `n = 1` | one value | `NOT_AVAILABLE` |
| Few non-zero | 9 non-zero values, then 10 | Warning at 9, none at 10; the warning says it is a heuristic |
| Probability estimand | indicator data | Rejected, pointing to the binomial methods |
| Invalid data | NaN, infinity, negative, empty, two-dimensional, boolean | Rejected |
| Streaming summary | A direct `IidSummary` equal to `from_values` | Same interval; inconsistent summaries (variance < 0, mean outside [min, max], `nonzero_count > count`) rejected |

## 7. Independent repeated runs

| Case | Data | Expected |
|---|---|---|
| Hand | replicates `[0.9, 1.0, 1.1]` | mean 1.0; sd 0.1; half-width 0.248413771; (0.751586229, 1.248413771); `n_kind = replicates`, `n = 3` |
| Level 0.90 | same | uses `t₂ = 2.919985580` |
| `R = 2` | two values | uses `t₁ = 12.706204736` |
| `R = 1` | one value | `NOT_AVAILABLE`; variability summary has no standard deviation |
| Identical replicates | `[0, 0, 0]`; `[0.3, 0.3, 0.3]` | `NOT_AVAILABLE` |
| Duplicate streams | two equal `(root_seed, key)` pairs | Rejected |
| Same key, different root seeds | for example `("monte_carlo", 0)` under seeds 1, 2, 3 | **Accepted** (design V1) |
| Why the pair matters | two `SeedManager` objects with the same root seed and key | They produce identical draws, so the pair is rejected |
| Configuration hash and seeds | runs differing only in root seed | Share one configuration hash |
| Mismatched or missing configuration hash | | Rejected |
| Clipping | probability replicates whose interval would go below 0 | Clipped and flagged |
| Wording | any result | Assumptions say the interval is for the **mean of the replicate estimator** and does not include bias |
| Variability summary | hand data | `R = 3`, mean 1.0, sd 0.1, min 0.9, max 1.1; it has **no** confidence-level field |

## 8. Bounded-support methods

| Case | Expected |
|---|---|
| Hoeffding, `B = 10`, `n = 100` | half-width 1.358101516 |
| Hoeffding, values above `B`, or `B ≤ 0`, NaN or missing | Rejected |
| `B` is never inferred | No default for `B`; no function derives it from data |
| `s_f` from E2 (E3-12) | The public function equals brute-force maxima of the five per-outcome values over all losses in `0 … P_i`, on small synthetic bonds, for thresholds below, at and above `P1 + P2`; E2's own bounds still use it |
| Bounded hit, zero hits: `B = 160`, `n = 1000` | (0, 0.589133423) |
| Hoeffding on the same data | half-width 6.871510534 (wider) |
| Bounded hit, all at maximum: `B = 10`, `n = 20` | (8.315665290, 10) |
| **Reduction to Clopper–Pearson** | `B = 1`, `at_bound = nonzero = x`: identical to CP for every `x` on the grid |
| Invalid counts | `at_bound > nonzero`, `nonzero > trials`, floats, negatives: rejected |
| `B` larger than the estimand maximum | Allowed (weighted case); the interval is clipped to the estimand range and flagged |
| **Guarantee, two-valued data** | Exact enumeration: coverage ≥ level for Hoeffding and bounded hit, `n` ∈ {1, 10, 50, 500}, a grid of `p`, levels 0.90, 0.95, 0.99 |
| **Guarantee, three-valued data** | `Y ∈ {0, B/3, B}` with several probability triples, `n ≤ 12`: exact multinomial enumeration; coverage ≥ level for both |

## 9. Weighted samples

| Test | Expected |
|---|---|
| No weight handling | No E3 function has a weight parameter, and E3 computes no `f·w` |
| Bounded zero hits | `s_f = 1`, `α_mix = 0.25` so `B = 4`; `n = 1000`, no hits: (0, 0.014728336), feasible range [0, 1] |
| Weighted terms above `s_f` | Accepted by the iid methods when the bound is `s_f·W` |
| Unbounded weights, all zeros | The iid method returns `NOT_AVAILABLE`; Hoeffding and bounded hit cannot be called without `B` |
| Binomial misuse | Binomial functions reject floats such as an effective sample size or a weighted hit total |
| Exact enumeration | A small synthetic `p`, `q` with `w` bounded by a defensive mixture: exact coverage of the bounded-hit interval for the true `θ` is ≥ level |

The enumeration computes `Y = f·w` **inside the test**, not in the engine.

## 10. Separation of truncation bounds and confidence intervals

| Test | Expected |
|---|---|
| Field names | `ConfidenceInterval` has `ci_lower` and `ci_upper`, and no `lower`, `upper` or `omitted_mass` field |
| `MetricResult` | Still has no confidence field (existing E2 test, **unchanged**) |
| No conversion | No function in `intervals` accepts a `MetricResult` (signature check and a rejection test) |
| `EVALUATED` is not a zero-width interval | Nothing in E3 yields `[v, v]`; `status = COMPUTED` always has `width > 0` |
| No combining | No E3 function takes both an omitted mass and sample data |

## 11. Accuracy measures

**Exact references only (R1 fix).** Every reference is a `ReferenceProblem` holding a synthetic distribution, bonds, `T` and a `problem_id`. E3 runs E2 itself.

**Hand case:** estimates `[0.9, 1.0, 1.3]` against a distribution whose R1 is exactly 1.0 (all probability on losses `(1, 0)`).

| Measure | Expected |
|---|---|
| Absolute errors | 0.1, 0, 0.3 |
| Relative errors | 0.1, 0, 0.3 |
| Bias | 0.066666667 |
| RMSE | 0.182574186 |
| Reference 0 (all probability on `(0, 0)`) | Relative error absent (not infinity, not 0) |

**Only a final E2 result may be used:**

| Test | Expected |
|---|---|
| Declared omitted mass | `NOT_AVAILABLE` with a reason. No reference value, error, bias, RMSE or coverage number |
| **Undeclared** missing probability beyond rounding (the H1 case) | The same |
| Bounded result whose lower bound is 0 | The same: the lower bound is never used as the answer |
| R3 or R4 reference without `T` | The estimand requires `T`, so a reference without it is a threshold mismatch and is rejected |
| R3 and R4 at `T ≥ P1 + P2` with missing mass | E2 marks them final at 0, so they may be used |
| Fresh evaluation | E2's `evaluate_distribution` is run by every accuracy call |
| Nothing ready-made gets in | A `MetricResult` (including a bounded one relabelled as final), a `MetricsReport`, a number or a tuple passed as the reference is rejected. No accuracy function or `ReferenceProblem` field accepts a reference value |

| Test | Expected |
|---|---|
| Coverage counts | Of a set containing covering, missing and unavailable intervals: three exact counts; their sum equals the total; the rate among available intervals has a CP interval |
| **Unavailable never dropped** | A set that is 90% unavailable reports that count, and never a lone coverage rate |
| No available intervals | The rate is absent |
| Labels carried | `source`, `synthetic` (**tested with both `True` and `False`**), `term` and `input_hash` of the freshly computed report appear in every accuracy output, including `NOT_AVAILABLE` ones |
| Mismatches | Different **bonds**, **threshold** or **`problem_id`** between estimand and reference: rejected. So are intervals with different estimands, confidence levels or methods in one coverage set |
| What a matching identifier proves | A test records that two different distributions with the same `problem_id` are **accepted**: E3 cannot verify the identifier |
| Threshold on the estimand | Required for R3 and R4; rejected for R1, R2 and R5 |
| Inclusive containment | `θ` equal to `ci_lower` or `ci_upper` counts as covered, including `θ = 0` with `ci_lower = 0` |

## 12. One seeded statistical test (marked `slow`)

The exact enumerations above need no randomness. One end-to-end check of the replicate interval on normal data (where coverage is exactly 95% in theory):

| | |
|---|---|
| Setup | `M = 2000` independent sets of `R = 5` normal replicates (mean 50, standard deviation 1). Each replicate draws from its own stream `("mi48", set, replicate)` |
| **Root seed (fixed before the test was written)** | `20261130` |
| Pass | The number of covering intervals is **at least 1862** (**approved**, MI-48, 30 November 2026) |
| False-failure probability | About 8.6 × 10⁻⁵ when true coverage is 95% |
| Policy | Neither the seed nor the limit is changed to make the test pass. A failure is investigated and reported |

**What it can detect** (probability of failing): `z` used instead of `t` (coverage 87.8%) essentially 100%; coverage 92% about 96%; coverage 93% about 55%; one degree of freedom too many (93.8%) only about 9%. Hand cases catch that last error. A lower limit also cannot detect intervals that are too wide; the hand cases in §7 cover that.

## 13. Reproducibility

Identical inputs give identical results, also in a separate Python process; results and input types are immutable; changing the caller's arrays afterwards changes nothing; E3 consumes no random state.

## 14. Integrity (design §10)

| Test | Expected |
|---|---|
| Exact `analytics/` file list | E2 files plus `intervals.py` and `accuracy.py` only |
| SciPy limited to one file | Only `intervals.py` imports SciPy, and only `scipy.special` |
| E2 stays SciPy-free | The existing clean-interpreter test, **unchanged**, passes |
| New clean-interpreter test | Importing `intervals` and `accuracy` loads only `numpy`, `scipy`, `quantumrisk` (ignoring `__main__`, `_cython*`, `cython_runtime`, `_cyutility`) |
| No sampling in E3 | No random-generator or weight parameters; no sampler names |
| Estimator isolation | No module under any future `engines/` folder may import `analytics.accuracy` |
| Edited E1 test | Still forbids SciPy everywhere except the one named file |
| **Where averaging is allowed** (E3-8, new test) | E2 modules call no mean, average, variance, standard-deviation or median function and import neither `intervals` nor `accuracy`; averaging calls appear only in `intervals.py` and `accuracy.py`; per-outcome values keep one entry per outcome, including repeated outcomes |
| **Negative check** (one-off, in a scratch copy) | Planted `import scipy` in `core/` and in an E2 file, and a planted averaging call in an E2 file, make the integrity tests fail |

## 15. Planted-bug check (one-off, before approval of the implementation)

In a scratch copy, each of these must make at least **two** independent tests fail, so that no behaviour rests on a single test:

| # | Planted bug |
|---|---|
| 1 | One-sided limit used instead of two-sided (`α` instead of `α/2`) |
| 2 | `z` used instead of `t` |
| 3 | Variance divisor `n` instead of `n − 1` |
| 4 | `R` instead of `R − 1` degrees of freedom |
| 5 | Beta parameters swapped or off by one |
| 6 | Zero-hit lower limit not exactly 0 |
| 7 | Zero-width interval returned instead of `NOT_AVAILABLE` |
| 8 | Constant data detected by `variance == 0` |
| 9 | Clipping done but not recorded |
| 10 | Result records 0.95 whatever level was requested |
| 11 | `ln(1/α)` instead of `ln(2/α)` in Hoeffding |
| 12 | Bounded-hit lower limit computed from `nonzero` instead of `at_bound` |
| 13 | Unavailable intervals dropped from coverage |
| 14 | A non-final (bounded) reference used anyway, through its lower bound |
| 15 | Duplicate streams not checked, or compared by key alone |
| 16 | Method or `n_kind` mislabelled in the result |
| 17 | Threshold or `problem_id` not compared with the reference |
| 18 | Accuracy output hard-codes the synthetic flag |

## 16. Layout and completion

```text
engine/tests/
  unit/uncertainty/      levels, hand tables, degenerate cases, inputs, accuracy
  numerical/             test_uncertainty_oracles.py, test_uncertainty_coverage.py
  statistical/           test_uncertainty_statistical.py            (marker: slow)
  reproducibility/       test_uncertainty_reproducibility.py
  integrity/             test_uncertainty_independence.py
```

The `slow` marker already exists in `engine/pyproject.toml`.

```powershell
cd engine
..\backend\.venv\Scripts\python.exe -m pytest
```

**E3 is complete when:**
1. All tests above pass, including the slow one.
2. Every existing engine test still passes. The **only** edits to existing tests are those listed in design §10, shown in the review.
3. Backend and frontend tests pass, with no source changes.
4. The planted-bug and negative checks are reported.
5. The documentation records what was built and any difference from this plan.
6. You have reviewed it. No sampling stage is started.

**Not covered by E3 tests:** the behaviour of real samplers, self-normalised and stratified intervals, runtime and memory, and any ADB comparison.

## 17. Results (30 November 2026)

| Suite | Result |
|---|---|
| Engine | **1,007 passed**: 519 existing, 8 new E2 label tests (M1), 480 new E3 tests |
| Backend | 26 passed |
| Frontend | Type check passed; 29 tests passed; production build succeeded (existing warning: one bundle above 500 kB) |

| E3 test file | Tests |
|---|---|
| `unit/uncertainty/test_uncertainty_intervals.py` | 225 |
| `unit/uncertainty/test_uncertainty_accuracy.py` | 65 |
| `numerical/test_uncertainty_oracles.py` | 52 |
| `numerical/test_uncertainty_coverage.py` | 121 |
| `statistical/test_uncertainty_statistical.py` | 1 |
| `reproducibility/test_uncertainty_reproducibility.py` | 7 |
| `integrity/test_uncertainty_independence.py` | 9 |

**MI-48:** **1,908 of 2,000** intervals contain the true value (minimum 1,862). It passed on its first run. The seed and limit were not changed.

**During the first runs** two tests failed because of wrong test assertions, not engine errors: a margin between one- and two-sided bounds that does not hold at `n = 10`, and a tolerance tighter than the printed expected value.

**Planted bugs** (scratch copies, E3 tests only; count of distinct failing test functions):

| Bug | Failing | Bug | Failing |
|---|---|---|---|
| 1 one-sided | 23 | 11 `ln(1/α)` | 2 |
| 2 `z` for `t` | 7 | 12 hit lower from `nonzero` | 3 |
| 3 divisor `n` | 8 | 13 unavailable dropped | 3 |
| 4 degrees of freedom (both methods / replicates only) | 6 / 3 | 14 bounded reference used | 2 |
| 5 Beta off by one / swapped | 11 / 10 | 15 duplicates unchecked / key alone | 2 / 2 |
| 6 zero-hit lower not 0 | 4 | 16 method / `n_kind` mislabelled | 3 / 2 |
| 7 zero width returned | 10 | 17 threshold / `problem_id` not compared | 2 / 2 |
| 8 constant data by `variance == 0` | 2 | 18 synthetic hard-coded | 2 |
| 9 clipping not recorded | 3 | | |
| 10 always records 0.95 | 3 | | |

The first run found weaknesses. **Bug 8 was caught by no test**: the existing test used a variance so small that the interval had zero width, which another rule rejects. Parts of bugs 15, 16, 17 and 18 were caught by only one test. Tests were added and those variants rerun; the table shows the final counts. "Independent" here means separate test functions; some share fixtures.

**Negative check:** planted `import scipy` in `core/` and in an E2 file each failed 4 integrity tests. A planted `np.mean` and a hand-written `sum(x)/len(x)` in E2 each failed 2. A planted import of `intervals` into E2 creates an import cycle, so two integrity test files fail to load.

**Added after comparing the tests with this plan:** the brute-force check of `largest_feasible_value` (§8), Hoeffding with weighted values above `s_f` (§9), the no-combining signature check (§10), and the definition-based Clopper-Pearson check over the full §3 grid at absolute 1e-12.

**Tolerances that differ from §1.1:** comparisons with printed values use relative 1e-9 (or the printed precision); the t closed-form half-width uses relative 1e-9 because the limits are near 500,000, while the standard error uses 1e-12.

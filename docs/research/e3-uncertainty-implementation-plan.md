# E3 Confidence Intervals and Uncertainty: Implementation Plan

| | |
|---|---|
| Status | **Approved 30 November 2026** (revision 3). Implementation record in §16 |
| Date | 27 November 2026; revised 30 November 2026 |
| Depends on | E1 (engine core), E2 (risk targets, including the H1 fix). Both are committed in `495faa9` |
| Test plan | [../testing/e3-uncertainty-test-plan.md](../testing/e3-uncertainty-test-plan.md) |
| Inputs reviewed | `PROJECT_SPECIFICATION.pdf` (concept v1.0); all documents in `docs/research/` and `docs/testing/`; all source in `engine/src/quantumrisk/core/` and `analytics/`. The engine integrity tests were checked by search at their relevant lines |

**Revision of 30 November 2026.** The first version relied partly on earlier knowledge and searches. A full reading found these errors, now corrected:

| # | Correction | Where |
|---|---|---|
| V1 | A random stream is identified by **root seed and key together**, not by key alone (`core/rng.py`). The old rule would have rejected independent runs that reuse a key under different root seeds | §4.1, §8 |
| V2 | The threshold `T` was missing from the estimand. An estimate at one `T` could have been scored against a reference at another | §4.1, §9 |
| V3 | A single E2 `MetricResult` carries no source, synthetic flag, term or hash, so a reference must be built from a `MetricsReport`. Reports do not record bonds either, so a problem identifier is needed | §4.1, §9, decision E3-13 |
| V4 | `s_f` comes from a **private** E2 function (`_largest_feasible_value`) | §6.4, decision E3-12 |
| V5 | The engine plan (C10) includes **standard errors**; the output had none | §4.3 |
| V6 | The engine test plan (C10) expects tests of **one-sided** zero-hit bounds, which conflicts with E3-4 | §12, decision E3-4 |
| V7 | Interval containment must be stated as inclusive; mean intervals should be cross-checked by replicates (mathematical requirements §9.1) | §6.4, §9 |

**Revision 3 (approval, 30 November 2026).** Where revision 3 differs from V1 to V7, revision 3 applies:
- **R1 fix:** an exact reference is built **only** from the original loss distribution, the bonds and `T`. E3 runs E2 itself. Ready-made reports, ready-made results and typed-in reference values are **removed** (this replaces V3).
- **Only a final reference may be used.** If E2 marks the freshly computed result bounded or not computed, no accuracy measure is produced. The bounded-range measures of earlier revisions are removed (§9).
- **The estimand carries the bonds.** Its unit and feasible maximum are derived from them through E2, never typed in (§4.1).
- **H1 is fixed** (§0).
- **MI-48 is approved** for the one seeded test.

## Approved decisions

| ID | Decision |
|---|---|
| A1 | Default confidence level: **95% two-sided**, configurable, **recorded with every result** |
| A2 | E3 lives in **`analytics/`**, following the approved [project structure](../architecture/project-structure.md). This replaces the `uncertainty/` folder named in the [engine plan](engine-implementation-plan.md) §2.2 |
| E3-1, E3-2 | The six methods, without empirical Bernstein. Clopper–Pearson is the preferred method for probabilities |
| E3-3 | Student-t for means |
| E3-4 | Two-sided intervals only. The engine test plan (C10) is amended to match |
| E3-5 to E3-7 | Unusable cases are "not available"; warn below 10 non-zero values; trim to the feasible range |
| E3-8 | E3 may average independent values. E2 stays free of averaging, and a test covers where averaging is allowed |
| E3-9, E3-10 | SciPy is a declared engine dependency; only the planned changes to the E1 and E2 integrity tests |
| E3-11 | Error and coverage measures are included |
| E3-12 | E2's largest-feasible-value function becomes public, with unchanged behaviour |
| E3-13 | The user supplies an identifier covering bonds, contract term and model. E3 checks that it matches. **A match does not prove the identifier is correct** |
| H1 limit | The E2 rounding limit is accepted and stays documented |
| MI-48 | At least 1,862 of 2,000 intervals must contain the true value, fixed seed. Neither is changed to make the test pass |

## Labels

| Label | Meaning |
|---|---|
| **[SPEC]** | Explicitly in the specification |
| **[STD]** | Published statistical method |
| **[DERIVED]** | Derived in this document from stated premises |
| **[PROPOSED]** | A design choice that needs approval |
| **[HEURISTIC]** | A rule of thumb with no guarantee |

**About references.** The works in §14 are cited from general knowledge. **They were not re-read while writing this plan.** What was checked numerically, and how, is listed in §13. Items that could not be checked that way are marked.

---

## 0. Prerequisites

| ID | Prerequisite | State |
|---|---|---|
| P1 | E2 committed | **Done**: `495faa9` |
| P2 | H1 fixed | **Done**: in `495faa9` (E2 plan §14.4) |

### 0.1 How E2 treats missing probability since the H1 fix

- E2 sums the listed probabilities. Let `gap = 1 − sum`.
- **Any probability the table does not list is missing, whether or not `omitted_mass` declares it.** The result is `EVALUATED` only if `omitted_mass = 0` **and** `gap ≤ 4` machine epsilons (about 8.9 × 10⁻¹⁶), or if the missing mass cannot change the target (R3 and R4 with `T ≥ P1 + P2`). Otherwise it is `BOUNDED`.
- The allowance is fixed and does not follow the `JointPMF` sum tolerance. Tables listing more than `1 + 1e-12` are rejected.
- **Accepted limit:** an undeclared gap within the allowance cannot be told apart from float64 rounding. So "final" is trustworthy for targets of about 10⁻¹⁵ or smaller only if the table really is complete.

**Consequence for E3:** more distributions give `BOUNDED` results than before, and **a bounded result is never used as a reference** (§9). A future exact engine that truncates event counts (E5 to E7) will normally produce bounded results. For those, E3 will report accuracy as not available. How to measure accuracy against truncated references must be decided then.

### 0.2 R1: fixed on 2 December 2026

**Resolved** by the result seal and `check_report`; see the [backend connection plan](backend-connection-plan.md). The text below is the original description.

E2's `MetricResult` and `MetricsReport` accept hand-altered states, for example a bounded result relabelled as final. E2 itself does not produce them. **E3 is protected** because it accepts only inputs and runs E2 itself. **R1 stays open for every other consumer of E2 results and must be resolved before backend integration.**

---

## 1. What the specification requires [SPEC]

| § | Requirement |
|---|---|
| 3 | Risk analytics includes "confidence intervals". Experiment tracking logs "accuracy" |
| 4 | "Uncertainty and efficiency": interval width; error; samples; time; memory |
| 5.2 | Estimate all five targets "with repeated independent trials and comparable budgets" |
| 5.4 | Report "the exact reference error, confidence intervals or repeated-run variability, runtime, peak memory and total probability-model evaluations" |
| 9 | Classical estimators "with repeated-run statistics" |
| 13 | Label each output with model version, assumptions, data source and **uncertainty**; never present stochastic estimates as guaranteed payouts |

**The specification names no interval method, confidence level, replicate count or tolerance.** Every method below is therefore [STD], [DERIVED] or [PROPOSED].

**E3's share:** interval width, error against a supplied reference, sample count and repeated-run variability. Time and memory belong to experiment tracking and the sampling stages.

---

## 2. Four things that must not be confused

| Kind | Meaning | Has a confidence level? | Owner |
|---|---|---|---|
| **Truncation bounds** | Probability mass is missing from the supplied distribution. The bounds are deterministic, given their stated conditions | **No** | E2 (`MetricResult.lower` / `upper`) |
| **Confidence interval** | Sampling variability of an estimate from random draws | **Yes** | E3 |
| Floating-point rounding | Arithmetic error. Neither of the above encloses it | No | Documented tolerances |
| Model uncertainty | Wrong parameters or a wrong model. **Neither of the above covers it** | No | Out of scope; must be stated on outputs |

### 2.1 Separation rules [PROPOSED]

1. **Different types and field names.** E2 keeps `MetricResult.lower` and `upper`. E3 uses `ConfidenceInterval.ci_lower` and `ci_upper`.
2. **No conversion in either direction.** No E3 function accepts a `MetricResult` to produce a confidence interval.
3. **No zero-width interval for computed results.** An `EVALUATED` E2 result has **no sampling uncertainty**. Outputs say so in words; E3 never emits `[v, v]` for it.
4. **No combining.** E3 never adds, merges or takes the hull of the two.
5. The existing E2 test that forbids confidence-interval fields on `MetricResult` **stays unchanged**.

### 2.2 When both apply

A future sampler might draw from a truncated model, so that it estimates `θ_rep`, the sum over the represented mass only. Then:
- a confidence interval `[a, b]` covers `θ_rep`;
- E2's argument gives `θ ∈ [θ_rep, θ_rep + ε · s_f]`;
- so `[a, b + ε · s_f]` would cover the full `θ` with at least the same confidence [DERIVED].

**E3 does not build this combined statement.** It is valid only if the sampler's expectation really is `θ_rep`, the unrenormalised sum. A sampler that renormalises the truncated model estimates something else. That depends on the sampler design, so it is decided at the sampling stages, and the two parts must still be shown separately.

---

## 3. Scope: E3 now, and what waits for the sampling stages

| Topic | **E3** | **Sampling stages (E8 to E10)** |
|---|---|---|
| Binomial intervals from counts | ✔ | Produce the counts |
| Interval for the mean of values **declared** independent and identically distributed (iid) | ✔ | Draw the samples and form each value |
| Interval from independent replicate estimates | ✔ | Run the replicates with independent streams |
| Bounded-support intervals | ✔ | Supply the bound `B` and justify it |
| Repeated-run variability summary | ✔ | |
| Error, bias, RMSE, empirical coverage against a **supplied** reference | ✔ | Run the experiments |
| Drawing samples, random numbers, Sobol scrambling | | ✔ |
| Importance weights, support condition, defensive mixtures | | ✔ |
| Self-normalised importance sampling and its interval | | ✔ (§7.3) |
| Combining strata, allocation, stratified interval | | ✔ (§7.4) |
| Effective sample size and weight diagnostics | | ✔ |
| Counting evaluations, budgets, stopping rules | | ✔ |
| Runtime and memory | | ✔ and tracking |
| An estimator result combining estimate, interval and cost | | ✔ |
| Coverage studies of real samplers | | ✔ (using E3's coverage measure) |
| Intervals for differences between paired runs (common random numbers) | | ✔ |
| Reference problems (distribution, bonds, `T`) | Passed in by the caller; E3 runs E2 itself. Reference values are **never typed in or imported** | |

E3 uses **no random numbers**. All its functions are pure.

---

## 4. Module and types [PROPOSED]

```text
engine/src/quantumrisk/analytics/
  intervals.py     input summaries, ConfidenceInterval, the interval methods
  accuracy.py      error, bias, RMSE, empirical coverage against a supplied reference
```

These are exactly the two files the approved project structure lists for this purpose. `curves.py` is not created.

**Import rule:** `analytics/__init__.py` does **not** import `intervals` or `accuracy`. Callers import `quantumrisk.analytics.intervals` explicitly. So E2 stays importable without SciPy.

### 4.1 Inputs

| Type | Fields | Validation |
|---|---|---|
| `BinomialCounts` | `successes`, `trials` | Integers (no floats or booleans); `trials ≥ 1`; `0 ≤ successes ≤ trials ≤ 2⁵³` |
| `IidSummary` | `count`, `mean`, `sample_variance` (divisor `n−1`; absent if `n = 1`), `nonzero_count`, `minimum`, `maximum`, `only_zero_or_one` | Built with `from_values(1-D array)`, or directly (for streaming) with consistency checks. Values finite and `≥ 0`. The hash of a result covers this summary, not the raw values |
| `BoundedCounts` | `nonzero`, `at_bound`, `trials` | `0 ≤ at_bound ≤ nonzero ≤ trials` |
| `ReplicateEstimates` | `values`, `streams` (one `(root_seed, key)` pair per value), `configuration_hashes` (one per value) | At least 1 value, finite; **`(root_seed, key)` pairs distinct** (V1). The same key under different root seeds is allowed. All configuration hashes must be equal; the caller computes them **without** the seed |
| `Estimand` | `target`, `bonds`, `problem_id`, `threshold` | `threshold` is a `Money`, **required for R3 and R4 and forbidden for the others** (V2). `unit`, `quantity` and the feasible range `[0, maximum]` are **derived**: 1 for probabilities; for amounts, E2's `s_f` in counts. `problem_id` is the user's identifier covering bonds, contract term and model (E3-13). **E3 checks that identifiers match; a match does not prove an identifier is correct** |
| `observation_bound` `B` | float `> 0` | An upper bound on **each observation**, known before sampling |

**`B` and `maximum` are different.** The estimand lies in `[0, s_f]`. A single observation can be larger: for an importance-sampling term `f·w`, `B = s_f · sup w`.

**"Constant data" is detected by `minimum == maximum`, not by `variance == 0`.** Rounding can give identical values a tiny non-zero computed variance.

### 4.2 Confidence level (A1)

- `confidence_level: float = 0.95`, with a named constant for the default.
- Must satisfy `0 < level < 1`. Booleans, NaN and percentages such as `95` are rejected with a clear message.
- `alpha = 1 − level`. Two-sided methods put `alpha/2` in each tail.
- **Every result stores `confidence_level` and `sidedness = "two_sided"`**, including `NOT_AVAILABLE` results.

### 4.3 `ConfidenceInterval` (output)

| Field | Content |
|---|---|
| `status` | `COMPUTED` or `NOT_AVAILABLE` |
| `method` | `CLOPPER_PEARSON`, `WILSON`, `STUDENT_T_IID`, `STUDENT_T_REPLICATE`, `HOEFFDING`, `BOUNDED_HIT` (and `EMPIRICAL_BERNSTEIN` if E3-1 includes it) |
| `coverage_basis` | `FINITE_SAMPLE_GUARANTEE` (given the assumptions) or `APPROXIMATE` |
| `confidence_level`, `sidedness` | As above |
| `estimate` | The plain mean of the supplied data (`x/n`, the iid mean, or the replicate mean). The bounded-hit method sees only counts, so its estimate is 0 when no value is non-zero, `B` when every value equals `B`, and otherwise absent |
| `standard_error` | `s/√n` for the iid Student-t method and `s_R/√R` across replicates (V5). `None` for the other methods, whose intervals are not built from a standard error |
| `ci_lower`, `ci_upper` | `None` when not available |
| `width` | `ci_upper − ci_lower` (spec §4 "interval width"). Intervals need not be symmetric |
| `relative_width` | `width / abs(estimate)`; `None` if the estimate is 0 |
| `n`, `n_kind` | Sample count or replicate count, and which |
| `nonzero_count` | Where known |
| `clipped_lower`, `clipped_upper` | Whether an end was cut to the feasible range |
| `estimand`, `unit` | What the interval is for |
| `assumptions`, `warnings`, `reason` | Text carried to outputs |
| `engine_version`, `input_hash` | Traceability [SPEC §13] |

**Clipping [PROPOSED].** Each interval is intersected with the feasible range of the estimand. This cannot reduce coverage, because the true value lies inside that range [DERIVED]. Clipping is always recorded.

**Never zero width [PROPOSED].** If a method cannot give a meaningful interval, the result is `NOT_AVAILABLE` with a reason. If clipping would leave zero width, the same applies. If E2's largest feasible value `s_f` is 0 (R3 or R4 with `T ≥ P1 + P2`), the target is certainly 0 and no sampling interval is given.

**Student-t and probability estimands.** Data consisting only of 0s and 1s are rejected for a probability estimand, which must use the binomial methods. Other non-negative values, such as weighted terms, are allowed. All-zero data are constant, so the result is not available.

---

## 5. Methods

Notation: `n` trials or values; `x` successes; `p̂ = x/n`; `Ȳ` and `s²` the sample mean and variance (divisor `n−1`); `z = Φ⁻¹(1 − α/2)`; `t_{ν}` the `1 − α/2` quantile of Student's t with `ν` degrees of freedom.

### 5.1 Clopper–Pearson [STD] (formula reference F-U3)

| | |
|---|---|
| **Use** | A probability (R2, R3, R5) from **iid unweighted** yes/no trials |
| **Inputs** | `BinomialCounts`, level |
| **Outputs** | Interval within [0, 1]; basis `FINITE_SAMPLE_GUARANTEE` |
| **Formula** | `lower = 0` if `x = 0`, else `BetaQuantile(α/2; x, n−x+1)`. `upper = 1` if `x = n`, else `BetaQuantile(1−α/2; x+1, n−x)` |
| **Closed forms** | `x = 0`: `upper = 1 − (α/2)^(1/n)`. `x = n`: `lower = (α/2)^(1/n)`. Compute these with `expm1` and `exp` for accuracy |
| **Derivation** | For `X ~ Binomial(n, p)`, `lower` is the `p` at which `P(X ≥ x) = α/2`, and `upper` is the `p` at which `P(X ≤ x) = α/2`. The identity `P(X ≥ x) = I_p(x, n−x+1)` (regularised incomplete beta) gives the Beta quantiles. Each tail errs with probability at most `α/2`, so coverage is **at least** `1 − α` for every `p` |
| **Assumptions** | Trials iid Bernoulli with the same `p`; `n` fixed independently of the outcomes |
| **Cost** | Conservative: often wider than needed, with actual coverage above the level |
| **Reference** | Clopper & Pearson (1934) |

### 5.2 Wilson score [STD] (F-U2)

| | |
|---|---|
| **Use** | The same data as §5.1, where a narrower approximate interval is acceptable |
| **Inputs / Outputs** | As §5.1; basis `APPROXIMATE` |
| **Formula** | `d = 1 + z²/n`; `centre = (p̂ + z²/(2n))/d`; `half = (z/d)·√(p̂(1−p̂)/n + z²/(4n²))`; interval `centre ∓ half` |
| **Edges** | Set `lower = 0` exactly when `x = 0`, and `upper = 1` exactly when `x = n` (rounding can otherwise leave a tiny non-zero value). Then `x = 0` gives `upper = z²/(n + z²)` |
| **Derivation** | Invert the score test: keep every `p` with `(p̂ − p)² ≤ z² p(1−p)/n`. This is the quadratic `(1 + z²/n)p² − (2p̂ + z²/n)p + p̂² ≤ 0`, whose roots are the formula |
| **Assumptions** | As §5.1, plus a normal approximation |
| **Warning** | **No coverage guarantee.** For rare events the computed exact coverage of the nominal 95% interval falls to about **83.8%**, when the expected number of hits is about 0.177 (§6.3) |
| **References** | Wilson (1927); Brown, Cai & DasGupta (2001) |

### 5.3 Must not use Clopper–Pearson or Wilson when

| Situation | Why |
|---|---|
| Weighted samples (importance sampling) | The data are not yes/no counts with probability `p` |
| Stratified samples with unequal allocation | Trials do not share one `p` |
| Points within one Sobol or other quasi-Monte Carlo sequence | Points are not independent |
| Any dependent draws | The binomial model fails |
| Outcome-dependent stopping ("sample until `k` hits", "stop when the interval is narrow enough") | `n` is no longer fixed independently of outcomes |
| A wall-time budget where a hit costs more time than a miss | Stopping then depends on outcomes. (If per-sample cost does not depend on the outcome, conditioning on `n` is reasonable; this must be stated) |
| Pooling counts across different models, scenarios or configurations | There is no single `p` |
| Non-integer "effective counts" such as an effective sample size | Not a binomial experiment |
| An exact or deterministic result | There is no sampling |

**E3 cannot detect most of these from two integers.** They are recorded as assumptions on every result and are the caller's responsibility.

### 5.4 Student-t interval for an iid mean [STD] (F-U1, changed: see decision E3-3)

| | |
|---|---|
| **Use** | Expected amounts (R1, R4), or another mean of iid non-negative values |
| **Inputs** | `IidSummary`, `Estimand`, level |
| **Outputs** | Interval clipped to the feasible range; basis `APPROXIMATE` |
| **Formula** | `Ȳ ∓ t_{n−1} · s/√n` |
| **Derivation** | For normal data, `(Ȳ − μ)/(s/√n)` follows Student's t exactly. For any iid data with finite variance, the central limit theorem and Slutsky's theorem make it approximately normal for large `n`, and `t_{n−1}` approaches `z` |
| **Why t, not z** | Slightly wider, equal in the limit, exact in the normal case. The formula reference currently says `z` (F-U1) |
| **Not available** | `n < 2`; or `minimum == maximum` (including all zeros) |
| **Assumptions** | iid values; finite variance; `n` large enough for the skew present |
| **Must not use** | Probability targets (use §5.1 or §5.2); few non-zero values (§6.3); heavy-tailed or unbounded importance weights; dependent values; points within one quasi-Monte Carlo sequence; pooled stratified data; outcome-dependent stopping |
| **Warning [HEURISTIC]** | Attach "approximation may be poor" when fewer than 10 values are non-zero. The number 10 is a rule of thumb, not a guarantee (decision E3-6) |
| **Reference** | Student (1908) |

### 5.5 Student-t across independent repeated runs [STD] (F-U4)

| | |
|---|---|
| **Use** | `R` independent replicate estimates of one target: scrambled-Sobol randomisations, repeated importance-sampling or stratified runs, repeated tensor-network sampling runs |
| **Inputs** | `ReplicateEstimates`, `Estimand`, level |
| **Outputs** | Interval for **the mean of the replicate estimator**; `n_kind = replicates`; basis `APPROXIMATE` (exact if replicate estimates are normal) |
| **Formula** | `θ̄ ∓ t_{R−1} · s_R/√R` |
| **Derivation** | §5.4 applied to the replicate estimates, which are iid when runs are independent and identically configured |
| **Assumptions** | Replicates independent (distinct random streams); same configuration and budget; approximately normal replicate estimates |
| **Covers** | `E[θ̂_r]`. This equals the true `θ` **only if each replicate is unbiased.** It does **not** include bias (self-normalised weighting, a truncated or approximated model) |
| **Not available** | `R < 2`; or all replicate values identical (for example all zero) |
| **Must not use** | Reused seeds; points or blocks of one Sobol sequence presented as replicates; repeated runs of a deterministic method (for example direct tensor contraction); mixed budgets or configurations |
| **Small `R`** | Legitimate but wide: `t_1 = 12.71`, `t_2 = 4.30`, `t_4 = 2.78` at 95%. `R` is always recorded. The project's replicate count is open (MI-41) |
| **Rare targets** | If most replicates are zero, their distribution is far from normal and the interval is unreliable |

### 5.6 Hoeffding [STD]

| | |
|---|---|
| **Use** | A mean of iid values in a **known** range `[0, B]`, when a guaranteed interval is needed |
| **Inputs** | `IidSummary`, `B`, `Estimand`, level |
| **Outputs** | Interval clipped to the feasible range; basis `FINITE_SAMPLE_GUARANTEE` |
| **Formula** | `Ȳ ∓ B · √( ln(2/α) / (2n) )` |
| **Derivation** | Hoeffding's inequality: `P( abs(Ȳ − μ) ≥ h ) ≤ 2·exp(−2nh²/B²)`. Set the right side to `α` and solve for `h` |
| **Assumptions** | iid; every value in `[0, B]`; `B` fixed **before** looking at the data |
| **Must not use** | `B` taken from the observed maximum; unbounded importance weights; dependent values. E3 rejects data with values above `B` |
| **Cost** | Width shrinks like `1/√n` and ignores the variance, so it is very wide for rare targets. For `B = 160`, `n = 1000` and all zeros, the half-width is 6.87, against 0.589 from §5.7 |
| **Reference** | Hoeffding (1963) |

### 5.7 Bounded-support hit interval [DERIVED]

| | |
|---|---|
| **Use** | Zero or very few non-zero values for a bounded amount (R1, R4), or for bounded weighted terms |
| **Inputs** | `BoundedCounts` (`K` = values `> 0`, `K_B` = values `= B`, `n`), `B`, `Estimand`, level |
| **Outputs** | Interval clipped to the feasible range; basis `FINITE_SAMPLE_GUARANTEE` |
| **Formula** | `lower = B · CP_lower(K_B, n)`; `upper = B · CP_upper(K, n)` (two-sided Clopper–Pearson ends at the same level) |
| **Derivation** | Take `0 ≤ Y ≤ B`. **Upper:** `Y ≤ B·1{Y>0}`, so `E[Y] ≤ B·P(Y>0)`, and `K ~ Binomial(n, P(Y>0))`. **Lower:** `Y ≥ B·1{Y=B}`, so `E[Y] ≥ B·P(Y=B)`, and `K_B ~ Binomial(n, P(Y=B))`. Each Clopper–Pearson end fails with probability at most `α/2`, so coverage is at least `1 − α` |
| **Zero hits** | `[0, B·(1 − (α/2)^(1/n))]`, about `3.69·B/n` at 95% |
| **All at the maximum** | `[B·(α/2)^(1/n), B]` |
| **Check** | For `Y ∈ {0, 1}` and `B = 1` it is **exactly** Clopper–Pearson |
| **Assumptions** | As §5.6 |
| **Cost** | Loose when non-zero values are usually much smaller than `B`. The lower end is 0 unless some values equal `B` |

### 5.8 Empirical Bernstein [STD] — optional (decision E3-1)

| | |
|---|---|
| **Formula** | `Ȳ ∓ [ √( 2 s² ln(4/α) / n ) + 7 B ln(4/α) / (3(n−1)) ]` (the one-sided bound at `α/2` applied to both sides) |
| **Idea** | Guaranteed like Hoeffding, but uses the variance |
| **Observed** | For all zeros its half-width is about `10.2·B/n` at 95%, wider than §5.7's `3.69·B/n` |
| **Reference** | Maurer & Pontil (2009). **The theorem and its constants must be checked against the paper before implementation.** Only coverage on two-point data was checked numerically |
| **Recommendation** | Leave out of the first E3. §5.4 and §5.7 cover the immediate needs |

### 5.9 Repeated-run variability (not a confidence interval)

For spec §5.4's "repeated-run variability": `R`, mean, standard deviation, minimum, maximum. It has **no confidence level** and is a separate type. For `R = 1` the standard deviation is absent.

---

## 6. The special cases

### 6.1 Zero hits and all hits (probabilities, 95% two-sided unless stated)

| Case | Clopper–Pearson | Wilson | Normal or t |
|---|---|---|---|
| `x = 0` | `[0, 1 − 0.025^(1/n)]` ≈ `[0, 3.69/n]` | `[0, z²/(n+z²)]` ≈ `[0, 3.84/n]` | Zero width: **forbidden** |
| `x = n` | `[0.025^(1/n), 1]` | `[n/(n+z²), 1]` | Zero width: **forbidden** |
| One-sided 95%, `x = 0` (for comparison only) | `≤ 1 − 0.05^(1/n)` ≈ `3.00/n` | — | — |

- **Symmetry:** `lower(x) = 1 − upper(n − x)` for both methods.
- **A zero-hit result is not an estimate of zero.** It reports `estimate = 0` **with** a non-zero upper bound, and `relative_width` is absent.
- **One-sided bounds are not offered** (decision E3-4). The one-sided formula appears only to explain MI-54.

### 6.2 Zero and degenerate cases for the other methods

| Data | Student-t (iid) | Replicate t | Hoeffding | Bounded hit |
|---|---|---|---|---|
| All zero | Not available | Not available | Available if `B` is known | **Available**, and tighter than Hoeffding in the checked example |
| All equal to the same non-zero value | Not available | Not available | Available if `B` known | Available (lower > 0 only if the value is `B`) |
| One value (`n = 1`, `R = 1`) | Not available | Not available | Available | Available |
| No known bound, all zero | **No interval can be given** | Not available | Not allowed | Not allowed |

The last row is real: with unbounded weights and no hits, the data cannot limit the answer. E3 reports `NOT_AVAILABLE`.

### 6.3 Rare events

**Exact coverage of nominal 95% intervals**, computed by summing over all hit counts (`n = 10,000`; `np` is the expected number of hits):

| `np` | Clopper–Pearson | Wilson | Normal (`p̂ ∓ z·se`) | t on 0/1 data, when available | t unavailable with probability |
|---|---|---|---|---|---|
| 0.1 | 0.995 | 0.905 | 0.095 | 1.000 | 0.905 |
| 0.17 | 0.987 | **0.844** | 0.156 | 1.000 | 0.844 |
| 1 | 0.981 | 0.920 | 0.631 | 0.999 | 0.368 |
| 5 | 0.980 | 0.961 | 0.870 | **0.876** | 0.007 |
| 10 | 0.976 | 0.963 | 0.926 | 0.926 | < 0.0001 |
| 100 | 0.956 | 0.950 | 0.946 | 0.946 | < 0.0001 |

- On a grid of `np` from 0.02 to 60, the lowest Clopper–Pearson coverage found was 0.9506.
- Wilson's low point is `p` just below its lower limit for one hit (`np ≈ 0.1765`), where coverage is about **0.838** for `n` from 100 to 10⁶.
- **The normal interval is not implemented.**
- The "t when available" column can read 1.000 while the interval is almost never available. **Coverage that silently drops unavailable cases is misleading** (see §9).

**Sample sizes** (a hypothetical `p`, not an ADB value):

| `p` | Trials for a 95% chance of at least one hit | Trials for 10% relative standard error |
|---|---|---|
| 10⁻³ | 2,995 | about 1.0 × 10⁵ |
| 10⁻⁵ | 299,572 | about 1.0 × 10⁷ |

E3 reports `nonzero_count` and `relative_width`. It sets **no threshold for "precise enough"**; that is a project or official decision (MI-31).

### 6.4 Expected-value metrics (R1 and R4)

| Situation | Method |
|---|---|
| iid values with many non-zero observations | Student-t (§5.4) |
| Few non-zero values | Student-t carries a warning; use §5.7 or §5.6 where a guarantee is needed |
| All zero (common for R4 with a high threshold) | §5.7 |
| Guaranteed coverage required | §5.6 or §5.7, with `B = s_f` for unweighted sampling |
| Independent replicates | §5.5 |

For unweighted sampling, `B` is E2's `s_f`: `P1 + P2` for R1 and `max(P1 + P2 − T, 0)` for R4. If `s_f = 0`, the target is certainly 0 and no sampling interval is needed. Binomial intervals are **never** used for amounts.

**Where `s_f` comes from (V4).** E2 computes it in the private function `_largest_feasible_value` in `expectation.py`. A guarantee is lost if `B` is too small, so it should not be typed in by hand or computed a second time. The proposal is to **expose it as a public E2 function** (decision E3-12). This is a small change to approved E2 code.

Where the budget allows, Student-t intervals for mean targets are also **cross-checked with replicates** (mathematical requirements §9.1).

**No automatic method switching [PROPOSED].** The caller names the method. If it is not available, the result says why and which methods could apply.

---

## 7. Weighted samples

### 7.1 What E3 can do

For importance sampling with **independent** draws from `q` and **exactly normalised** `p` and `q`, the terms `Y_k = f(X_k)·w(X_k)` are iid with mean `θ`. So E3's iid methods apply to the `Y_k` **after the sampling stage has formed them**. E3 never sees `f` or `w` separately.

| Condition | Methods available |
|---|---|
| No bound on `w` | §5.4 only, `APPROXIMATE`. Heavy-tailed weights can make it badly wrong. **All zeros gives no interval** |
| Known bound `w ≤ W` (a defensive mixture gives `W = 1/α_mix`) | §5.4, §5.6, §5.7 with `B = s_f · W` |
| No draws hit the target, bounded weights | §5.7: `[0, (s_f/α_mix) · (1 − (α/2)^(1/n))]` |

Synthetic example: `s_f = 1`, `α_mix = 0.25`, `n = 1000`, no hits gives `[0, 4 × 0.0036821 = 0.0147283]`.

§5.7 here bounds `E_q[Y]`, so its "hits" are draws **from `q`** with `Y > 0`.

### 7.2 Never for weighted data

Clopper–Pearson and Wilson, with counts of weighted hits or an effective sample size used as `n`.

### 7.3 Self-normalised importance sampling (sampling stage) [STD]

`θ̂ = Σ f_k w_k / Σ w_k`. An approximate (delta-method) variance is `Σ w_k² (f_k − θ̂)² / (Σ w_k)²`. The estimator is **biased** in finite samples, and its terms are not iid values, so **E3's iid methods do not apply**. Across independent replicates, §5.5 covers its **mean**, bias included. (Owen, ch. 9.)

### 7.4 Stratified sampling (sampling stage) [STD]

Variance estimate `Σ_h W_h² s_h² / n_h`. Approximate degrees of freedom (Satterthwaite): `(Σ g_h s_h²)² / Σ ( g_h² s_h⁴ / (n_h − 1) )`, with `g_h = W_h²/n_h`. **A stratum with no hits has `s_h = 0`**, which understates the variance. That case needs its own treatment, designed with the sampler. (Cochran, ch. 5.)

The formulas in §7.3 and §7.4 are recorded for later. **They were not verified here and are not E3 work.**

---

## 8. Independent repeated runs

| Question | Answer |
|---|---|
| What counts as independent? | Distinct random streams from `SeedManager`, the same configuration and budget, and no information shared between runs. A stream is fixed by **its root seed and key together**: `SeedManager` refuses a repeated key only **within one manager**, so two managers with the same root seed and key give identical streams. E3 therefore checks that the `(root_seed, key)` pairs differ, and that there is one configuration hash. **It cannot verify independence** |
| Interval | §5.5 |
| Variability | §5.9 |
| Plain Monte Carlo probabilities | Because all trials across replicates are iid from one model, **pooled counts** (`Σx` of `Σn`) with §5.1 are valid, and preferable to a replicate t-interval for rare targets. Pooling is valid **only** for plain iid sampling. Replicates are still reported for variability |
| Scrambled Sobol | **Only** §5.5 across independent scramblings, never within one sequence |
| Deterministic methods | No sampling interval; say so |
| Bias | A replicate interval cannot reveal bias. Compare with an exact reference (§9) |

**Several intervals at once.** Each interval is **marginal**. With five targets in five scenarios, the chance that all 25 intervals cover simultaneously is **not** 95%. E3 adjusts nothing automatically. A caller needing joint coverage can use Bonferroni (level `1 − α/m` for `m` intervals), which remains valid even though targets computed from the same samples are dependent. The configurable level supports this.

---

## 9. Accuracy measures (`accuracy.py`)

**Inputs:** estimates or intervals, plus a `ReferenceProblem`.

**`ReferenceProblem` holds inputs only:** the `LossDistribution`, the `BondPair`, the threshold `T` (or none) and the `problem_id`. **It has no value field.** Every accuracy function calls E2's `evaluate_distribution` itself and reads the freshly computed result. No ready-made report, ready-made result or typed-in reference value is accepted (the R1 fix).

| Freshly computed E2 result | Accuracy output |
|---|---|
| `EVALUATED` | Computed, using that value |
| `BOUNDED` | **Not available**, with the reason. No number is derived from the bounds |
| `NOT_COMPUTED` | **Not available**, with the reason |

`source`, `synthetic`, `term` and `input_hash` come from the freshly computed report and are copied into every accuracy output [SPEC §13].

**Matching rules.** An estimand is compared with a reference problem only if they have the same **bonds**, **`threshold`** (for R3 and R4) and **`problem_id`**; the target comes from the estimand. Anything else is rejected, following the rule that comparisons refuse mismatched configurations (engine test plan §5; testing strategy §4). The `problem_id` also stands for the term and the model, which E3 cannot check. **Matching identifiers do not prove that either is correct** (E3-13).

**Containment is inclusive:** an interval covers `θ` when `ci_lower ≤ θ ≤ ci_upper`. An `EVALUATED` reference still carries floating-point rounding, which E3 does not enclose, and the H1 rounding limit (§0.1) applies to it.

What this does not prove: that the supplied distribution is a correct model. Engine estimators must never import `accuracy.py` [SPEC §5.4 integrity].

**With a point reference `θ`:**

| Measure | Formula [STD] |
|---|---|
| Signed and absolute error | `θ̂ − θ`; `abs(θ̂ − θ)` |
| Relative error | `abs(θ̂ − θ) / abs(θ)`; **absent** if `θ = 0` |
| Bias over `R` runs | `mean(θ̂_r) − θ` |
| RMSE | `√( (1/R) Σ (θ̂_r − θ)² )` |
| Empirical coverage | Counts of intervals that **cover**, **miss**, and are **unavailable**; plus a Clopper–Pearson interval for the coverage rate among available intervals |

**The three counts are always reported together.** Unavailable intervals are never dropped silently, and never merged into a single rate (see §6.3).

A coverage set must share one estimand, one method and one confidence level. The coverage-rate interval uses Clopper–Pearson at its own recorded level.

---

## 10. Changes to the integrity tests

E3 cannot pass the current integrity tests. Each change below is deliberately narrow.

### 10.1 `tests/integrity/test_analytics_independence.py` (E2)

| Test (line) | Effect of E3 | Proposed change |
|---|---|---|
| `test_only_e2_modules_exist` (24) | **Fails**: the file list is exact | Rename to "the approved set"; add `accuracy.py` and `intervals.py`. **Keep an exact list**, so `curves.py` or sampler modules are still blocked |
| `test_analytics_imports_only_core_itself_and_the_package_version` (31) | **Fails** on `import scipy` | Per-file allow-list: **only `intervals.py`** may import **only `scipy.special`**. All E2 files and `accuracy.py` stay stdlib and NumPy. `scipy.stats` stays out of engine source, so it can serve as a second reference in tests |
| `test_analytics_imports_in_a_clean_interpreter_without_fastapi` (52) | **Unchanged**, because `__init__.py` does not import the new modules | Keep as proof that E2 does not load SciPy. **Add** a test that imports `intervals` and `accuracy` and allows only `numpy`, `scipy` and `quantumrisk`, ignoring interpreter extension modules. A probe showed `scipy.special` registers `_cyutility` besides the `_cython*` and `cython_runtime` modules already ignored |
| `test_no_sample_averaging_is_offered` (102) | Passes unchanged, since it reads `analytics.__all__` | Keep. **Add** an E3 guard: no function in `intervals` or `accuracy` has a weight or random-generator parameter, and no names mention drawing, Sobol, stratification or importance weighting |
| `test_labels_present_and_no_confidence_interval_fields` (95) | Unaffected | **Must stay unchanged**: it enforces the separation of §2 |
| Threshold tests (69, 77, 82) | Unaffected | None |

### 10.2 `tests/integrity/test_independence.py` (E1)

| Test (line) | Effect | Proposed change |
|---|---|---|
| `test_engine_core_uses_only_stdlib_and_numpy` (39) | **Fails.** Despite its name, it scans **every** file in the package | **This would be the first edit to an E1 test.** Keep stdlib and NumPy as the rule for every file, with one explicit, named exception: `analytics/intervals.py` may import `scipy`. Do not widen the global list |
| `test_engine_imports_in_a_clean_interpreter_without_fastapi` (46) | Unaffected: it imports only the core | None |
| Randomness and benchmark-amount tests | Unaffected | None |

**Where averaging is allowed (E3-8).** The existing E2 guard reads only public names. A **new** test, in the new E3 integrity file, checks that the E2 modules (`inputs`, `targets`, `results`, `expectation`) call no averaging or variance function, do not import `intervals` or `accuracy`, and that per-outcome values keep one entry per outcome. It also checks that averaging calls appear only in `intervals.py` and `accuracy.py`.

**Proof that nothing was weakened:** after the change, plant `import scipy` in a core file and in an E2 file, and an averaging call in an E2 file, and confirm the tests fail.

---

## 11. Dependencies

| On | Use |
|---|---|
| E1 `core` | Validation helpers, errors, `MoneyUnit`, `config_hash`; `SeedManager` in tests only |
| E2 `analytics` | `TargetId`, `QuantityKind`, `BondPair`, `LossDistribution`; `evaluate_distribution`, which `accuracy.py` runs itself; `largest_feasible_value`, made public under E3-12 |
| MI-41 | Level decided (A1). Replicate count is not needed until the sampling stages |
| MI-42 (query definition) | Not needed: E3 counts no evaluations |
| MI-26 (threshold) | Not needed: E3 works on whatever target values it is given |
| MI-31, W3 (tolerances) | E3 sets no acceptance tolerance. Its test tolerances are internal |
| W2 | Not affected |
| MI-48 (statistical test limits) | **Approved** for the single seeded test (test plan §12). Limits for later sampling stages remain open |
| D4 (Hypothesis) | Not needed |

### 11.1 Packages

| Package | Need | Install? |
|---|---|---|
| **SciPy** | A **new declared dependency of the engine** (`engine/pyproject.toml`), used only through `scipy.special` in `intervals.py`: Beta quantiles and Student-t quantiles. The specification lists SciPy in the modelling runtime [SPEC §6] | **No installation:** 1.18.1 is already in `backend\.venv` and pinned in the backend requirements. Only 1.18.1 has been tried; any minimum version must be confirmed |
| Normal quantile | `statistics.NormalDist` (standard library) | No |
| Anything else | None | No |

**Why SciPy rather than own code:** the Beta and t quantiles are not in the standard library or NumPy. Writing them would add numerical code that needs its own validation.

**Known accuracy limit.** Checked against 60-digit reference calculations: the SciPy Beta quantile for the **upper** limit with `x ≥ 1` had relative error up to about `9 × 10⁻⁹` at `n = 10⁹`, and about `1 × 10⁻¹²` at `n = 10⁶`. `scipy.special.betainccinv` and `scipy.stats.beta.isf` behaved the same. At `n = 10¹²` and in the other cases tried, it agreed to about `10⁻¹⁶`. This is statistically immaterial, but it sets the test tolerances. The closed forms for `x = 0` and `x = n` avoid the quantile function altogether.

---

## 12. Decisions

### 12.1 Decisions as proposed (all settled on 30 November 2026; the approved form is in "Approved decisions" above)

| ID | Decision | Recommendation at the time |
|---|---|---|
| **P1** | Commit E2, or locate the commit | Commit before E3 |
| **P2** | Fix H1 first | Yes |
| **E3-1** | Method set: Clopper–Pearson, Wilson, t (iid), t (replicates), Hoeffding, bounded hit. Include empirical Bernstein? | Those six; leave out empirical Bernstein |
| **E3-2** | Recommended method for plain Monte Carlo probabilities | Clopper–Pearson (guaranteed coverage); Wilson available. The caller always names the method |
| **E3-3** | Student-t instead of `z` for means (changes F-U1) | Yes |
| **E3-4** | Two-sided intervals only; no one-sided function. **Conflict (V6):** the engine test plan, C10, expects zero-hit tests for **both** one-sided and two-sided bounds, and that plan makes "C10 all" the completion rule for E3 | Yes, two-sided only, **and amend that C10 row** to two-sided. If you want one-sided bounds, they become a separate, explicitly named function |
| **E3-5** | Degenerate cases give `NOT_AVAILABLE`, never zero width; no automatic switching | Yes |
| **E3-6** | Warning when fewer than 10 values are non-zero (heuristic) | Yes, labelled as a heuristic |
| **E3-7** | Clip intervals to the feasible range and record it | Yes |
| **E3-8** | E3 may compute the plain mean and variance of values the caller declares iid (`IidSummary.from_values`). The E2 decision kept sample averaging out of E2; **confirm that this is acceptable in E3.** E3 still forms no `f·w` terms and draws nothing | Yes |
| **E3-9** | SciPy as an engine dependency, only `scipy.special`, only in `intervals.py`; E2 stays SciPy-free | Yes |
| **E3-10** | The integrity-test changes in §10, including **editing one E1 test** | Yes |
| **E3-11** | `accuracy.py` is part of E3, with bounded references and three-way coverage counts | Yes |
| **E3-12** | Make E2's largest-feasible-value function public (a small change to approved E2 code, with tests) | Yes, rather than typing or recomputing `B` |
| **E3-13** | How a problem is identified when matching estimates to references: a `problem_id` hash supplied by the caller, covering bonds, term and model configuration. The alternative is to extend E2's report to record bonds | Caller-supplied `problem_id`; no further E2 change. E3 cannot verify that it is correct |

### 12.2 Can stay open

Replicate count and budgets (MI-41 remainder, MI-43), MI-31, MI-42, W2, W3, whether to adjust for several intervals at once, the formulas in §7.3 and §7.4, and any combined sampling-plus-truncation statement (§2.2).

---

## 13. What was checked numerically while writing this plan

These were throwaway calculations run from standard input. They are **not** project code or tests, and no file was saved.

| Item | Check | Result |
|---|---|---|
| Clopper–Pearson | `betaincinv` formula against solving the defining tail equations by bisection (standard-library arithmetic), 8 cases; against `scipy.stats.binomtest` over all `x` for `n` ∈ {1, 2, 5, 17, 50, 200} | Agrees within 4 × 10⁻¹⁵ |
| Wilson | The §5.2 formula against `binomtest` Wilson on the same grid | Agrees within 10⁻¹² |
| Student-t quantiles | Closed forms for 1 and 2 degrees of freedom against `scipy.special.stdtrit` | Agree to about 10⁻¹⁵ |
| Coverage table and Wilson low point (§6.3) | Exact enumeration over hit counts (SciPy binomial probabilities) | As shown |
| Hoeffding, empirical Bernstein | Exact coverage on two-point data, 999 values of `p`, `n` ∈ {10, 50, 500} | Lowest 0.992 and 0.9999 (both conservative). **Two-point data only** |
| Beta-quantile accuracy | Against 60-digit decimal arithmetic | §11.1 |
| Examples in the test plan | Calculated with NumPy and SciPy; bounded-reference RMSE range confirmed by a fine grid | As quoted |

**Not checked:** the self-normalised and stratified formulas (§7.3, §7.4), the published statements in §14, and the bounded-hit interval on data with three or more distinct values (it rests on the §5.7 derivation; the test plan adds exact checks).

---

## 14. References (not re-read for this plan)

1. Wilson, E. B. (1927). Probable inference, the law of succession, and statistical inference. *JASA* 22, 209–212.
2. Clopper, C. J. & Pearson, E. S. (1934). The use of confidence or fiducial limits illustrated in the case of the binomial. *Biometrika* 26, 404–413.
3. Student (1908). The probable error of a mean. *Biometrika* 6, 1–25.
4. Brown, L. D., Cai, T. T. & DasGupta, A. (2001). Interval estimation for a binomial proportion. *Statistical Science* 16, 101–133.
5. Hoeffding, W. (1963). Probability inequalities for sums of bounded random variables. *JASA* 58, 13–30.
6. Maurer, A. & Pontil, M. (2009). Empirical Bernstein bounds and sample variance penalization. *COLT*.
7. Hanley, J. A. & Lippman-Hand, A. (1983). If nothing goes wrong, is everything all right? *JAMA* 249, 1743–1745.
8. Cochran, W. G. (1977). *Sampling Techniques*, 3rd ed.
9. Owen, A. B. *Monte Carlo Theory, Methods and Examples*, ch. 9.

---

## 15. Implementation steps

1. M1 tests for E2's report labels (tests only).
2. Integrity-test changes (§10), with the negative check.
3. Input types, `ConfidenceInterval` and level validation.
4. Clopper–Pearson and Wilson, with exact coverage tests.
5. Student-t (iid and replicates) and the variability summary.
6. Hoeffding and the bounded-hit interval.
7. `accuracy.py`.
8. Documentation, full test run, **stop for review**. The sampling stages are not started. The package descriptions in `quantumrisk/__init__.py` and `analytics/__init__.py` say uncertainty is not implemented or not computed, and must be updated. Under E3-12, step 3 also exposes `s_f`.

**No ADB values are used anywhere in E3. The backend is not connected.**

## 16. Implementation record (30 November 2026)

**E3 is implemented and was approved on 30 November 2026.**

| Planned | Implemented |
|---|---|
| Interval types and the six methods | `engine/src/quantumrisk/analytics/intervals.py` |
| Errors and coverage against an exact reference (R1 fix, §9) | `engine/src/quantumrisk/analytics/accuracy.py` |
| E3-12: public `s_f` | `largest_feasible_value` in `expectation.py`. Behaviour unchanged. For R3 and R4 the threshold must be passed; the value returned without it is not meaningful |
| SciPy dependency | `scipy>=1.18.1` declared in `engine/pyproject.toml`. Only 1.18.1 was tested. The backend already pins it; nothing was installed |
| M1 tests | Added to the E2 tests; E2 behaviour unchanged |
| Edits to existing integrity tests | Only those in §10: the approved file list, one SciPy exception in the E2 test and one in the E1 test |

**Notes on the code:**
- `wilson_limits` computes the lower limit from the product of the two roots, to avoid loss of precision. It is the same formula.
- `Estimand` takes the bonds, so the unit and feasible range cannot be typed in.
- The check for where averaging is allowed reads the source. It finds calls to named mean and spread functions, and divisions by `len(...)`, `.size`, `.count`, `.trials` or a variable named `count`, `runs` or `trials`. Averaging written another way (for example multiplying by `1/n`) would not be found.

Test results, planted bugs and open items: [test plan §17](../testing/e3-uncertainty-test-plan.md).

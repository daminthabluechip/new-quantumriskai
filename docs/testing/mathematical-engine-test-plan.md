# QuantumRisk AI: Mathematical Engine Test Plan

| | |
|---|---|
| Status | Proposed. No engine tests exist yet, because no engine code exists |
| Date | 27 November 2026 |
| Applies to | Components C0 to C10 in [../research/engine-implementation-plan.md](../research/engine-implementation-plan.md) |
| Formula IDs | Refer to [../research/mathematical-formula-reference.md](../research/mathematical-formula-reference.md) |
| Extends | [testing-strategy.md](testing-strategy.md) (general policy) |

## 1. Principles

1. **Every formula is checked against something independent.** Acceptable checks are:
   - a hand calculation
   - brute-force enumeration
   - a different algorithm (for example Panjer against direct convolution)
   - a SciPy reference implementation
   - a known closed-form moment
   
   A test never compares an implementation only with itself.
2. **Synthetic fixtures are labelled synthetic.** Their names start with `SYN-`, and their docstrings say "synthetic test model, not ADB". No ADB value is ever used or approximated.
3. **ADB reference tests exist but are skipped** with the reason "awaiting official reference values (MI-28 to MI-31)". They are never filled with guesses.
4. **Statistical tests have pre-set limits** with a stated false-failure probability. A failing seed is investigated, never replaced (PROJECT_RULES.md).
5. **Money comparisons are exact integer comparisons.** Probability comparisons use stated absolute or relative tolerances.
6. **Tests use only installed packages:** pytest, NumPy, SciPy. Property-based tests with Hypothesis are added only if you approve that dependency (MI-50). Until then, the same properties are checked with parametrised pytest over generated cases.

## 2. Proposed statistical test limits [PROPOSED; decision MI-48]

| Test type | Rule | False-failure probability |
|---|---|---|
| Unbiasedness | `R` independent replicates; `t = (θ̄ − θ_exact) / (s_R/√R)`; pass if `\|t\| ≤ 4` with `R ≥ 100` | ≈ 6×10⁻⁵ per test under approximate normality |
| Interval coverage (exact or conservative intervals) | `M ≥ 1000` intervals; pass if the covering count is not below the 10⁻⁴ lower quantile of `Binomial(M, 1−α)` | ≤ 10⁻⁴ |
| Interval coverage (approximate intervals: Wilson, CLT) | Only in regimes where the approximation is known to hold (e.g. `np(1−p) ≥ 10`); one-sided rule as above, with an extra stated slack | Stated in each test |
| Variance scaling | Fit log RMSE against log `n` over at least 4 sample sizes; Monte Carlo slope must lie in `[−0.6, −0.4]` | Checked with a fixed seed set |
| Deterministic algorithms | Absolute tolerance `1e-12`, or relative `1e-10` for probabilities above `1e-6` | 0 |

Large statistical tests are marked `slow` and run before each increment is approved, not on every change.

## 3. Synthetic fixtures (test models only, not ADB)

| ID | Purpose | Why it is checkable |
|---|---|---|
| SYN-1 | Two independent all-or-nothing bonds | All five targets have one-line hand calculations (example below) |
| SYN-2 | Small dependent joint PMF (e.g. 3 × 3 states) | Brute-force enumeration in the test |
| SYN-3 | Compound Poisson with small integer severities | Panjer, direct convolution and event-level enumeration must agree |
| SYN-4 | Common-shock Poisson pair | Marginals and covariance have closed forms (F-D1) |
| SYN-5 | Rare tail (target probability around 10⁻⁴) | For importance-sampling and zero-hit tests; exact value from enumeration |
| SYN-6 | Step-payout contract with thresholds on both sides of every step | Boundary tests |

**Example, SYN-1 (synthetic numbers chosen only for the test).** Two bonds each have principal 100. Bond 1 pays in full with probability 0.1 and otherwise 0; bond 2 does the same with probability 0.2, independently. With `T = 100`:

| Target | Calculation | Value |
|---|---|---|
| R1 | 10 + 20 | 30 |
| R2 | 0.1 × 0.2 | 0.02 |
| R3 | `P(L > 100) = P(both pay)` | 0.02 |
| R4 | 0.02 × 100 | 2 |
| R5 | | 0.02 |

These numbers say nothing about the ADB benchmark.

---

## 4. Tests by component

Each component has three kinds of test:
- **Unit:** behaviour and validation.
- **Numerical:** correctness against an independent check.
- **Reproducibility:** the same inputs and seed give the same result.

### C0. Engine core

| Kind | Tests |
|---|---|
| Unit | `Money` rejects floats and overflow; `Probability` rejects values outside [0, 1] and NaN; `Rate` requires a time basis; `DiscretePMF` rejects negative masses and sums ≠ 1 (outside tolerance); `omitted_mass` is carried through |
| Numerical | PMF normalisation with many tiny masses uses a stable summation (`math.fsum` comparison) |
| Reproducibility | `make_rng_streams(seed, k)` returns identical streams for the same seed and different streams for different seeds; spawned streams are not reused |
| Integrity | `QueryCounter` counts every evaluation; training and inference counts are separate; a model wrapped by the counter cannot be evaluated through another route (checked by a test model that fails if called directly) |

### C1. Probability and hazard modelling

| Kind | Tests |
|---|---|
| Unit | Rates must be non-negative with a time basis; exceedance curves must be non-increasing [SPEC §7], and a non-monotonic curve raises an error naming the offending bins; bin rates are non-negative (F-H5) |
| Numerical | Poisson PMF against `scipy.stats.poisson.pmf` (F-H1). Truncation bound `ε` (F-H6) equals the true omitted mass and decreases as `n_max` grows. Compound Poisson (SYN-3): Panjer (F-H4), direct convolution and event-level enumeration agree to 1e-12; mean equals `m·E[Y]` and variance equals `m·E[Y²]`. Capped convolution (F-H7) is associative and equals terminal capping (F-H8) for non-negative increments |
| Reproducibility | Deterministic: identical outputs on repeated calls |
| Not tested here | Any ADB hazard parameter (MI-01 to MI-08). Configuration-loading tests are added once official files exist |

### C2. Dependence and common-shock modelling

| Kind | Tests |
|---|---|
| Unit | Feasibility check (F-D2) rejects negative component means and shared rates above either marginal; every model declares whether marginals are preserved |
| Numerical | SYN-4: summing the joint PMF over one coordinate gives the Poisson marginal (`scipy.stats.poisson`) to 1e-12; covariance equals `μ_0`; with `μ_0 = 0` the joint PMF equals the product of marginals (F-D4). Where marginals are declared preserved, `E[L]` is identical with and without dependence (F-D6) |
| Reproducibility | Deterministic |
| Not tested here | Whether the ADB scenarios use this form (MI-09 to MI-13, MI-33, MI-34) |

### C3. Contract and payout modelling

| Kind | Tests |
|---|---|
| Unit | Invalid contracts rejected: unordered thresholds, negative amounts, step amounts above the cap, missing inclusivity |
| Boundary | For every threshold `t` in SYN-6: values `t − 1u`, `t`, `t + 1u`, under both inclusivity options; zero events; one event exactly at the cap; several events whose sum crosses the cap; a second precipitation trigger in the same term pays nothing more (F-C3, [DERIVED]) |
| Property | Payout is integer, `0 ≤ payout ≤ cap`; non-decreasing in severity; non-decreasing when events are added. Checked over generated cases; Hypothesis if approved |
| Reproducibility | Pure functions: same input, same output; no randomness used |
| Not tested here | The ADB step table and accumulation rule (MI-14 to MI-21). These are boundary-tested as soon as they arrive |

### C4. Portfolio loss calculation

| Kind | Tests |
|---|---|
| Unit | `L1`, `L2`, `L` are exact integer sums; values above the principal raise an error |
| Numerical | `L = L1 + L2` elementwise; `L_i = P_i` only when both peril payouts are at their caps (if MI-20 confirms no transfer between perils; parametrised for both readings until then) |
| Reproducibility | Deterministic |

### C5. Classical benchmark algorithms (exact)

| Kind | Tests |
|---|---|
| Unit | Requires a finite or truncated distribution; always reports a truncation bound |
| Numerical | SYN-1: matches the hand calculation exactly. SYN-2: matches brute-force enumeration written independently in the test. SYN-3 and SYN-4: convolution path equals enumeration path. Truncation convergence: as `n_max` grows, each result changes by no more than the reported bound |
| Consistency | All identities F-M7a to F-M7g on every fixture |
| Reproducibility | Deterministic; identical results across repeated runs |
| Reference (skipped) | ADB scenarios × targets against official values with official tolerances (MI-28 to MI-31) |

### C6. Monte Carlo simulation

| Kind | Tests |
|---|---|
| Unit | Budget respected exactly; query count equals the samples drawn; every result has an interval and an interval method |
| Statistical | Unbiasedness for R1 to R5 against C5 exact values on SYN-1, SYN-2, SYN-5 (§2 rule). Interval coverage for Wilson and Clopper–Pearson. Variance scaling slope (§2). Zero hits on SYN-5 at small `n`: the interval is a bound (F-U5), never zero width |
| Reproducibility | Same seed gives bit-identical estimates; different seeds give different estimates; replicate streams are independent (`SeedSequence.spawn`) |

### C7. Scrambled Sobol sampling

| Kind | Tests |
|---|---|
| Unit | Rejects `n` that is not a power of two; rejects fewer than 2 scramblings; requires a fixed-dimension sampler; dimension recorded |
| Numerical | The inverse-CDF map (F-S2) reproduces each discrete marginal exactly when fed a fine uniform grid |
| Statistical | Unbiasedness across scramblings against C5 exact values; Student-t coverage over many independent scrambling sets (F-U4) |
| Reproducibility | Same seed gives bit-identical points and estimates; scramblings use independent seeds |
| Not asserted | That Sobol is more accurate than Monte Carlo. Accuracy comparisons are experiment results, not test conditions |

### C8. Stratification and importance sampling

| Kind | Tests |
|---|---|
| Unit (stratified) | Stratum weights `W_h` are exact and sum to 1; every stratum receives at least the stated minimum samples; pilot samples for Neyman allocation count against the budget |
| Numerical (stratified) | On SYN-2 the analytic stratified variance (F-S4) equals the variance computed by enumeration; proportional allocation variance ≤ plain Monte Carlo variance |
| Unit (importance) | Support condition: a proposal that is zero where `f·p ≠ 0` is rejected; defensive mixture weights ≤ `1/α` (F-S9); estimator type (unbiased or self-normalised) is recorded |
| Numerical (importance) | With `q = p` all weights are 1 and results equal plain Monte Carlo on the same seed; ESS equals `n` for equal weights and matches F-S10 on hand-made weight vectors |
| Statistical | Unbiasedness on SYN-5 against the exact rare-tail value; weighted variance estimate (F-S7) agrees with replicate variance within §2 limits |
| Reproducibility | Same seed gives identical results; tuning runs are seeded and their cost recorded |

### C9. Risk metric calculations

| Kind | Tests |
|---|---|
| Unit | Strict inequality in R3 (`L = T` is not counted); exact integer equality in R5; `T` is required (no default); invalid inputs rejected |
| Numerical | SYN-1 hand values; SYN-2 brute force; the same values whether computed from an exact PMF, from enumerated samples with probabilities as weights, or from unit-weight samples of a fully enumerated population |
| Consistency | F-M7a to F-M7g on every fixture; exceedance curve non-increasing; stop-loss equals the sum of the exceedance curve (F-M7c) |
| Reproducibility | Deterministic |

### C10. Confidence intervals and uncertainty estimation

| Kind | Tests |
|---|---|
| Unit | Wilson and Clopper–Pearson handle `x = 0` and `x = n`; binomial intervals refuse weighted input; confidence level recorded |
| Numerical | Wilson and Clopper–Pearson match `scipy.stats.binomtest(x, n).proportion_ci(method="wilson" / "exact")` to 1e-12 over a grid of `(x, n)`; zero-hit bounds match the **two-sided** form of F-U5 (amended 30 November 2026, E3-4: intervals are two-sided only); Student-t intervals match `scipy.stats.t`. Detail: [e3-uncertainty-test-plan.md](e3-uncertainty-test-plan.md) |
| Statistical | Coverage tests under §2 rules |
| Accuracy measures | Bias, RMSE and relative error match hand calculations; relative error is reported as undefined when the reference is 0 |

---

## 5. Integrity tests [SPEC §5.4]

| Test | Purpose |
|---|---|
| No uncounted evaluation | Every estimator runs against a test model that records all calls; the count must equal `QueryCounter`'s count |
| Reference isolation | A test parses the imports of every module under `engines/` and fails if any imports reference fixtures. import-linter would do this more completely, but it is not installed, so this is a stdlib `ast` check |
| No FastAPI in the engine | The same import check forbids `fastapi`, `sqlalchemy` and `app.` imports inside `quantumrisk` |
| Training and inference separated | Tuning and pilot runs are counted as training; estimation runs as inference |
| Same scenario | Comparison utilities refuse results whose configuration hashes differ |

## 6. Reproducibility tests

| Test | Pass condition |
|---|---|
| Same seed, same environment | Bit-identical estimates, intervals and query counts |
| Different seeds | Results differ (guards against ignored seeds) |
| Replicate independence | Replicate seeds come from `SeedSequence.spawn` and never repeat |
| Configuration hash | The same configuration gives the same hash; any parameter change gives a different hash |
| Thread settings | BLAS thread count is recorded; tests pin it to one thread |
| Manifest replay (later, with tracking) | Re-running from a saved manifest reproduces stored results |

## 7. Numerical stability tests

| Case | Check |
|---|---|
| Probabilities near 10⁻¹² | No underflow to 0 in normalisation; log-space path agrees with direct path |
| Many small masses | Stable summation agrees with `math.fsum` |
| Large Poisson means | PMF via `scipy.stats.poisson` remains normalised within tolerance |
| Integer money near large totals | No int64 overflow at `P1 + P2` scaled by the minimum unit |
| Truncation | Bound monotonically decreases with `n_max` |

## 8. ADB reference tests (skipped until materials arrive)

```text
engine/tests/reference/test_adb_reference.py
  parametrised over: 5 scenarios × 5 targets (only those with published values)
  skip reason: "awaiting official reference values and tolerances (MI-28 to MI-31)"
  tolerance:   taken only from official material (MI-31); never chosen by the project (review W3)
  source:      every expected value cites its document and section
```

When official values arrive, these tests become acceptance test AC-1 [SPEC §9].

## 9. Test layout and commands [PROPOSED]

```text
engine/tests/
  unit/            C0-C4, C9, C10 behaviour and validation
  boundary/        C3 thresholds and caps
  property/        generated-case properties (Hypothesis if approved)
  numerical/       independent-check comparisons
  statistical/     unbiasedness, coverage, scaling      (marker: slow)
  integrity/       query counting, import rules
  reproducibility/ seeds, hashes
  reference/       ADB reference tests                   (skipped)
  fixtures/        SYN-1 ... SYN-6 (synthetic, labelled)
```

```powershell
cd engine
..\backend\.venv\Scripts\python.exe -m pytest -m "not slow"   # fast suite
..\backend\.venv\Scripts\python.exe -m pytest                 # full suite
```

Using the existing backend environment avoids installing anything new. A separate engine environment can be created later with approval. `scripts\test.ps1` would gain an engine step at that point.

## 10. Completion criteria per implementation step

| Step | Required tests passing |
|---|---|
| E1 | C0 unit, integrity, reproducibility |
| E2 | C9 all |
| E3 | C10 all |
| E4 | C3, C4 all (boundary included) |
| E5 | C1 all |
| E6 | C2 all |
| E7 | C5 all; consistency identities on all fixtures |
| E8 | C6 all, including slow statistical tests |
| E9 | C7 all |
| E10 | C8 all; integrity tests across all estimators |
| E11 | ADB reference tests unskipped and passing within official tolerances (AC-1) |

## 11. Implemented tests: E1 engine core (27 November 2026)

**Result: 233 passed, 0 failed, 0 skipped.** The suite ran twice with identical results. Command:

```powershell
cd engine; ..\backend\.venv\Scripts\python.exe -m pytest
```

| File | Tests | What is checked |
|---|---|---|
| `unit/test_validation.py` | 37 | Bool and float rejected as integers; NaN and infinity rejected; bounds; int64 arrays (floats, bools, unsigned overflow rejected; empty sequence accepted; read-only copies); probability arrays |
| `unit/test_money.py` | 56 | Currency codes; unit values (floats, zero, negative, NaN rejected; normalisation); exact conversion in USD 1, USD 0.01 and USD 1000 units; non-multiples rejected instead of rounded; floats rejected; no floating-point drift (0.1 + 0.2, 1000 × 0.01); int64 limits and overflow on add and multiply; unit mismatch; integer-only multiplication; immutability and hashing; `exact_sum` against Python integers over 4 seeds and against NumPy's silent wrap-around |
| `unit/test_quantities_and_state_space.py` | 31 | `Probability`, `Duration`, `Rate` validation; `Rate` has no conversion methods; `StateSpace` structure, uniqueness, state validation (dimension, columns, range, dtype), row-major flat index, exact size of a 10²⁴-state space |
| `unit/test_pmf.py` | 21 | Valid PMF; ordering, duplicates, emptiness, length, range, NaN and sum violations; omitted mass; configurable tolerance; 100,000 equal masses pass with exact summation; arrays copied and read-only; joint PMF shape, names, marginals and omitted mass |
| `unit/test_config.py` | 13 | Exact canonical JSON text (hand-written expectation); key-order independence; change detection including the next representable float; type separation (`1` vs `1.0`, string vs enum, list vs array, int vs float arrays); Decimal normalisation; hashing of `Money` and `Rate`; invalid values rejected |
| `unit/test_counters.py` | 20 | Counts per phase match an **independent tally kept by the synthetic model**, in a fixed case and in 200-call random workloads over 6 seeds; evaluation outside a phase refused and uncounted; nested phases refused; phase cleared after errors; invalid states uncounted; failing calls counted; invalid model output rejected; call and evaluation limits exact (refused calls never reach the model); no reset; snapshots immutable |
| `reproducibility/test_rng.py` | 49 | Over 6 seeds (0 to 2¹²⁸ − 1): identical streams for the same seed and key, **including in a separate Python process**; independence from request order; distinct streams for distinct keys and seeds; replicate streams distinct with off-diagonal correlation below 0.1; key reuse refused; streams equal an independent re-derivation of the documented construction; PCG64; invalid seeds and keys rejected; `describe()` replays exactly |
| `integrity/test_independence.py` | 6 | No web, database or backend imports; only stdlib and NumPy imported; importing the engine in a clean interpreter loads no FastAPI or Pydantic; no global or legacy NumPy random functions or stdlib `random`; the specification's benchmark amounts (USD 80M, 70M, 10M) do not appear as constants |

Not run, and why:
- **Hypothesis property tests:** not installed (MI-50).
- **ruff and mypy:** not installed.
- **Statistical-limit tests:** E1 has no estimators.

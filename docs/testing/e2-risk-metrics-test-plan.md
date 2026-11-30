# E2 Risk Metrics: Test Plan

| | |
|---|---|
| Status | **Approved with final decisions on 27 November 2026 (revision 2). H1 changes on 30 November 2026** (§3.5, §3.6, §5, §6, §8, §13) |
| Design | [../research/e2-risk-metrics-implementation-plan.md](../research/e2-risk-metrics-implementation-plan.md) |

**Revision 2 changes:** the folder is `analytics/`; there is **one** shared optional threshold `T`; the separate-threshold test is replaced by a shared-threshold test; a missing `T` gives `NOT_COMPUTED` everywhere; tests for threshold equality, exact exhaustion equality and status determination are made explicit.

## 0. Rules

- **Every number here is synthetic.** None is an ADB parameter, threshold or reference value, and none may be quoted as a benchmark result.
- **Currency code `XTS`** (the ISO 4217 code reserved for testing) marks synthetic money, with a unit of `1 XTS` unless stated.
- **Expected values are independent of the code under test.** Sections 1 to 3 are hand calculations. The results in 1.1, 1.2, 2 and 3.1 to 3.3 were also checked by a separate throwaway script using Python's exact `Fraction` arithmetic, which imports no engine code. That script is not part of the repository.
- **Tolerances** are internal numerical tolerances, **not** ADB acceptance tolerances (W3):

| Quantity | Comparison |
|---|---|
| Per-outcome values | Exact integer or boolean equality |
| Probabilities | Absolute 1e-12; for the rare case in section 5, relative 1e-12 |
| Expected amounts | Relative 1e-12; absolute 1e-12 when the expected value is 0 |
| Statuses, units, thresholds, errors | Exact |

---

## 1. SYN-A: asymmetric joint distribution

Bonds `A` (principal 100 XTS) and `B` (principal 60 XTS). Unequal principals and values reveal swapped axes.

**Joint probabilities, in hundredths:**

| `L1` \ `L2` | 0 | 25 | 60 | Row total |
|---|---|---|---|---|
| **0** | 50 | 10 | 5 | 65 |
| **40** | 10 | 8 | 2 | 20 |
| **100** | 5 | 6 | 4 | 15 |
| Column total | 65 | 24 | 11 | **100** |

**Atoms:**

| `(L1, L2)` | `L` | `p` | `L · p` |
|---|---|---|---|
| (0, 0) | 0 | .50 | 0 |
| (0, 25) | 25 | .10 | 2.5 |
| (0, 60) | 60 | .05 | 3.0 |
| (40, 0) | 40 | .10 | 4.0 |
| (40, 25) | 65 | .08 | 5.2 |
| (40, 60) | 100 | .02 | 2.0 |
| (100, 0) | 100 | .05 | 5.0 |
| (100, 25) | 125 | .06 | 7.5 |
| (100, 60) | 160 | .04 | 6.4 |

### 1.1 Threshold-independent targets

| Target | Working | Expected |
|---|---|---|
| R1 | Sum of the last column. Cross-check: `E[L1] + E[L2]` = (40×.20 + 100×.15) + (25×.24 + 60×.11) = 23 + 12.6 | **35.6** |
| R2 | (40,25) + (40,60) + (100,25) + (100,60) = .08 + .02 + .06 + .04 | **0.20** |
| R5 | (100,60) only | **0.04** |

### 1.2 Threshold `T` (shared by R3 and R4)

| `T` | R3 working | R3 | R4 working | R4 | What it checks |
|---|---|---|---|---|---|
| 0 | 1 − .50 | 0.50 | equals R1 | 35.6 | `T = 0` |
| 99 | `L` ∈ {100, 125, 160}: .07 + .06 + .04 | 0.17 | 1×.07 + 26×.06 + 61×.04 | 4.07 | One unit below an atom |
| 100 | `L` ∈ {125, 160}: .06 + .04 | **0.10** | 25×.06 + 60×.04 | 3.9 | **`L = T` is excluded** from R3 (`P(L ≥ 100)` would be 0.17) and contributes `max(0, 0) = 0` to R4 |
| 101 | .06 + .04 | 0.10 | 24×.06 + 59×.04 | 3.8 | One unit above an atom |
| 159 | `L` = 160 | 0.04 | 1×.04 | 0.04 | One unit below the maximum |
| 160 | none | 0 | none | 0 | `T = P1 + P2` |
| 200 | none | 0 | none | 0 | Above the maximum; note attached |

Checks between rows: `R4(99) − R4(100) = 0.17 = R3(99)`, and `R4(100) − R4(101) = 0.10 = R3(100)`.

### 1.3 One shared threshold

- The report records the same `T` on both the R3 and R4 results.
- `evaluate_distribution`, `exceedance`, `stop_loss` and `evaluate_pointwise` accept **one** threshold parameter and no other threshold parameter.

---

## 2. SYN-B: same marginals, different dependence

Bonds `A` and `B`, principal 10 XTS each. Each loses everything with probability 0.1, otherwise nothing.

| Case | `P(both lose)` | Atoms (10,10), (10,0), (0,10), (0,0) |
|---|---|---|
| Independent | .01 | .01, .09, .09, .81 |
| Comonotone | .10 | .10, 0, 0, .90 |
| Mutually exclusive | 0 | 0, .10, .10, .80 |

| Case | R1 | R2 | R5 | R3 (`T=10`) | R4 (`T=10`) | R3 (`T=0`) | R4 (`T=0`) |
|---|---|---|---|---|---|---|---|
| Independent | 2 | .01 | .01 | .01 | .1 | .19 | 2 |
| Comonotone | 2 | .10 | .10 | .10 | 1 | .10 | 2 |
| Exclusive | 2 | 0 | 0 | 0 | 0 | .20 | 2 |

Checks: R1 is the same in all three, while R2 to R5 differ. This is why marginals alone are not accepted as input. These names describe synthetic test cases only; they are **not** the ADB scenarios of the same or similar names.

---

## 3. SYN-C: incomplete distributions

Each case removes one atom from SYN-A, sets its cell to 0, and sets `omitted_mass` to its probability. The **true** value is the SYN-A value, which must lie within the bounds.

`s_f`: R1 = 160, R2 = 1, R3 = 1 when `T < 160`, R4 = `160 − T`, R5 = 1.

### 3.1 Remove (100,60), `ω = .04` (the maximum outcome; truth lies on the upper edge)

| Target | Lower (working) | Upper (working) | Truth |
|---|---|---|---|
| R1 | 35.6 − 160×.04 = **29.2** | 29.2 + .04×160 = **35.6** | 35.6 |
| R2 | .20 − .04 = **.16** | **.20** | .20 |
| R3 (100) | .10 − .04 = **.06** | **.10** | .10 |
| R4 (100) | 3.9 − 60×.04 = **1.5** | 1.5 + .04×60 = **3.9** | 3.9 |
| R5 | **0** | **.04** | .04 |

All five must have status `BOUNDED`, and reading `value` must raise. R5 shows that a result of 0 on the represented mass is **not** reported as 0.

### 3.2 Remove (0,0), `ω = .50` (the zero outcome; truth lies on the lower edge)

| Target | Lower | Upper | Truth |
|---|---|---|---|
| R1 | 35.6 | 35.6 + .5×160 = 115.6 | 35.6 |
| R2 | .20 | .70 | .20 |
| R3 (100) | .10 | .60 | .10 |
| R4 (100) | 3.9 | 3.9 + .5×60 = 33.9 | 3.9 |
| R5 | .04 | .54 | .04 |

### 3.3 Remove (40,25), `ω = .08` (a middle outcome; truth lies inside)

| Target | Lower | Upper | Truth |
|---|---|---|---|
| R1 | 35.6 − 65×.08 = 30.4 | 30.4 + .08×160 = 43.2 | 35.6 |
| R2 | .12 | .20 | .20 |
| R3 (100) | .10 | .18 | .10 |
| R4 (100) | 3.9 | 3.9 + .08×60 = 8.7 | 3.9 |
| R5 | .04 | .12 | .04 |

### 3.4 Determined despite omitted mass

For each of the three removals at `T = 160`: R3 and R4 have `lower = upper = 0`, status **`EVALUATED`**, value 0, with a note. R1, R2 and R5 remain `BOUNDED`.

### 3.5 Other incomplete cases

| Case | Expected |
|---|---|
| No renormalisation: case 3.2, R5 lower bound | .04, **not** .04 / .50 = .08. The input probabilities are unchanged afterwards |
| `ω = 0` and represented total 1 − 5e-13 (within the sum tolerance, far beyond rounding) | All `BOUNDED` (**changed by H1**; this row used to require `EVALUATED`) |
| `ω > 0` and `S + ω` = 1 − 5e-13 | `ε = 1 − S`, so the upper bound uses the larger value |
| `ω = 1` with all cells zero | Valid but uninformative: lower 0, upper `s_f`; `BOUNDED` |
| Upper bound would exceed a limit through rounding | Capped |
| **Tiny `ω`** (1e-300) so that the float bounds coincide | Status stays `BOUNDED` and `value` is unavailable |

### 3.6 H1: probability missing but not declared (`ω = 0`)

Synthetic two-outcome tables, `(0,0)` and `(100,60)`, with `T = 100`:

| Case | `P(0,0)`, `P(100,60)` | Sum tolerance | Missing |
|---|---|---|---|
| Loose tolerance | 0.9991, 0 | 1e-3 | 9e-4 |
| Default tolerance | `1 − 1e-12`, `1e-13` | 1e-12 | about 9e-13 |
| Just above rounding | 0.5, `0.5 − 9·2⁻⁵³` | 1e-12 | about 1e-15 |

| Test | Expected |
|---|---|
| Every case × **each of the five metrics**, through both the report and the single-metric function | `BOUNDED`; `value` raises; `lower` is the plain sum over listed outcomes (no rescaling); `upper = lower + gap · s_f` and `upper > lower`; `omitted_mass_used = gap`; a note says the shortfall was not declared; the table is unchanged |
| Same tables at `T = 160` | R3 and R4 stay `EVALUATED` at 0, because the missing mass cannot change them; R1, R2 and R5 are `BOUNDED` |
| Rounding guard: shortfall of 0, 1 or 8 times `2⁻⁵³` (up to 4 machine epsilons) | All `EVALUATED`. With 9 times `2⁻⁵³` (case 3) they are `BOUNDED`, so the boundary is fixed from both sides |
| Listed probabilities above 1: 1.0009; `1 + 2e-12`; 1.0004 with `ω = 0.0001` (all with sum tolerance 1e-3) | Rejected for every single-metric function and for the report |

---

## 4. SYN-D: per-outcome values

Principals `A` = 100, `B` = 60, `T = 100`.

| `l1` | `l2` | R1 | R2 | R3 | R4 | R5 | Reason for the row |
|---|---|---|---|---|---|---|---|
| 0 | 0 | 0 | F | F | 0 | F | Nothing paid |
| 1 | 0 | 1 | F | F | 0 | F | One bond only |
| 0 | 1 | 1 | F | F | 0 | F | The other bond only |
| 1 | 1 | 2 | **T** | F | 0 | F | Smallest joint attachment |
| 40 | 60 | 100 | T | **F** | 0 | F | `L = T` |
| 100 | 0 | 100 | F | F | 0 | F | `L = T`, one bond |
| 41 | 60 | 101 | T | **T** | 1 | F | One unit above `T` |
| 100 | 59 | 159 | T | T | 59 | **F** | One unit below both exhausted |
| 99 | 60 | 159 | T | T | 59 | **F** | The same, other bond |
| 100 | 60 | 160 | T | T | 60 | **T** | Both exhausted |
| 60 | 60 | 120 | T | T | 20 | F | `B` exhausted; `A`'s loss equals `B`'s principal |

With a missing `T`, R3 and R4 are reported absent with a reason, **not** as arrays of `False` or zeros.

### 4.1 Exact equality with the money representation

With unit `0.01 XTS` and principals built from decimal strings (`Money.of("100.00", unit)` and `Money.of("0.30", unit)`):

| Losses | R5 | Why |
|---|---|---|
| Both equal to principal | T | Exact |
| One bond one minor unit (0.01) short | F | No tolerance in R5 |
| A bond loss built as `Money.of("0.10") + Money.of("0.20")` against principal 0.30 | T | In binary floating point `0.1 + 0.2 != 0.3`; integer money must give equality |
| Same pattern for R3 with `T` = the exact total | F | `L = T` exactly, so not exceeded |

---

## 5. SYN-E: numerical edge cases

| Case | Setup | Expected |
|---|---|---|
| Rare event | Principals 1 and 1; (0,0) with `1 − 1e-12`, (1,1) with `1e-12`; `T = 1` | R1 = 2e-12; R2 = R3 = R5 = 1e-12; R4 = 1e-12, each to relative 1e-12 |
| Sum rounds above 1 | Every atom has both bonds paying; probabilities `.5, .25, .25 + 5e-13` | R2 is exactly 1.0, with no error |
| Excess beyond rounding | The internal limit helper is tested directly. A table above `1 + 1e-12` can be built with a loose tolerance, and E2 rejects it (§3.6) | The helper raises; E2 rejects the table |
| Single atom | One cell with probability 1 | All five equal the per-outcome values |
| Zero cells | Extra zero-probability losses inside the range | No effect on the results |
| Large amounts | Principals 2⁵² each (sum exactly 2⁵³); one atom with both exhausted | Accepted; R1 = 2⁵³ exactly; R5 = 1 |
| Large amounts, one unit apart | Principals 2⁵²; one loss is 2⁵² − 1 | R5 = 0 |
| Too large | Principals 2⁵² and 2⁵² + 1 | Rejected |
| Many atoms | A 300 × 300 grid with equal probabilities | Matches the closed-form values |

---

## 6. Rejection tests

Each case must raise the stated error, and no result may be returned.

| Area | Case | Error |
|---|---|---|
| Distribution | A one-axis or three-axis `JointPMF` | validation |
| | Not a `JointPMF`, for example two marginal PMFs | validation |
| | Axis names differ from the bond names | validation |
| | Support contains a negative loss, with positive **or zero** probability | validation |
| | Support contains `P_i + 1`, **with probability 0**, on either axis | validation |
| | `term` not a `Duration`; `source` empty; `synthetic` is `1`, `0` or `None` | validation |
| | `term`, `source` or `synthetic` omitted | TypeError |
| | Probabilities not summing to 1; NaN; negative | rejected by E1 |
| | Listed probabilities above 1 by more than 1e-12, accepted by a loose E1 tolerance (H1) | validation |
| Bonds | Principal 0 or negative | validation |
| | Principal is a plain int or float | validation |
| | Two bonds with the same name | validation |
| | Principals in different units | unit mismatch |
| Axes swapped | SYN-A table with bond principals exchanged (`A` = 60, `B` = 100) | validation, because `L1 = 100 > 60` |
| Units | Distribution in `XTS`, principals in another currency | unit mismatch |
| | Distribution in `1 XTS`, principals in `0.01 XTS` | unit mismatch |
| | Threshold in another currency or granularity | unit mismatch |
| | Pointwise outcomes in a different unit | unit mismatch |
| Threshold | Negative | validation |
| | Plain int, float or string | validation |
| Pointwise | Arrays of different length; empty; float or bool dtype; two-dimensional; out of range | validation |

### 6.1 Missing threshold

| Call | R1 | R2 | R3 | R4 | R5 |
|---|---|---|---|---|---|
| `evaluate_distribution` without `T` | evaluated | evaluated | `NOT_COMPUTED` | `NOT_COMPUTED` | evaluated |
| `evaluate_distribution` with `T` | evaluated | evaluated | evaluated | evaluated | evaluated |
| `exceedance` without `T` | — | — | `NOT_COMPUTED` | — | — |
| `stop_loss` without `T` | — | — | — | `NOT_COMPUTED` | — |

The report always holds five results in order R1 to R5. The reason text says the threshold was not supplied. A `NOT_COMPUTED` result has no bounds, and reading `value` raises.

---

## 7. Consistency properties

Checked on SYN-A, SYN-B and randomly generated distributions (complete ones, unless stated).

| Property | Source |
|---|---|
| `R5 ≤ R2` | F-M7a |
| `R4(T) ≤ (P1+P2 − T) · R3(T)` for `T ≤ P1+P2` | F-M7b |
| `R4(T) = Σ_{t=T}^{P1+P2−1} R3(t)`, for all `T` in 0..160 on SYN-A | F-M7c |
| `R4(0) = R1` | F-M7d |
| R3 and R4 are non-increasing in `T` | F-M7e |
| `R1 = E[L1] + E[L2]` from the marginals | F-M7f |
| Ranges as in design §3 | F-M7g |
| Swapping the bond order (names, principals and transposed table together) leaves every result unchanged | Symmetry |
| Re-expressing everything in a `0.01 XTS` unit (counts × 100) leaves probabilities unchanged; amounts in counts are × 100 | Unit invariance |
| Mixture: results for `w·D1 + (1−w)·D2` equal `w·θ(D1) + (1−w)·θ(D2)` on a shared grid | Linearity of expectation |
| Complete distributions: `lower == upper` and `EVALUATED` for all five | §8 of the design |

---

## 8. Randomised cross-check against an independent brute-force oracle

**Oracle** (written inside the test file, standard library only):
- it loops over atoms in plain Python, applying the five definitions directly
- it uses `fractions.Fraction` for probabilities and Python integers for losses
- it imports nothing from `quantumrisk.analytics`

**Generator:** for each seed in the engine's shared `SEEDS` list, 60 tables:
- 1 to 8 support values per bond, drawn within random principals up to 1,000, always including 0 and the principal
- integer weights from 0 to 1,000, not all zero
- probabilities `w / W` as floats; the oracle uses `Fraction(w, W)`
- thresholds that include 0, an attained `L`, one unit either side of it, `P1 + P2`, and above it
- the random streams come from `SeedManager`

| Test | Pass condition |
|---|---|
| Complete distributions | Every target matches the oracle within the section 0 tolerances |
| Truncated distributions | Random atoms removed and `ω` set to their total: the oracle's **full-distribution** value lies in `[lower − tol, upper + tol]`, and the lower bound equals the oracle's value on the remaining atoms |
| Pointwise | `evaluate_pointwise` on all atoms equals the oracle exactly; probability-weighting those values **in the test** reproduces `evaluate_distribution` |
| Undeclared shortfall (H1) | `5e-13` (default tolerance) or `5e-4` (loose tolerance) is taken from one cell with `ω = 0`: the oracle's full-distribution value lies within the bounds, and a result is `EVALUATED` only for R3 and R4 with `T ≥ P1 + P2` |

---

## 9. Reproducibility tests

| Test | Pass condition |
|---|---|
| Repeated evaluation | Equal reports |
| Separate Python process | Identical results and `input_hash` for SYN-A |
| Input hash | The same inputs give the same hash. A change to a probability, support value, principal, unit, threshold, term, source or synthetic flag gives a different hash |
| Immutability | Inputs and results cannot be modified; changing the caller's arrays afterwards changes nothing |
| No randomness | Evaluation consumes no random state and the module uses no random generator |

The known `-0.0` / `0.0` hashing quirk in E1 (design §12) is not asserted either way.

---

## 10. Independence and integrity tests

| Test | How |
|---|---|
| No FastAPI, Pydantic, SQLAlchemy or backend imports; only stdlib and NumPy | Covered automatically by the existing E1 test, which scans every package file |
| No global or legacy randomness | Same |
| No benchmark amounts hard-coded in the engine | Same |
| `quantumrisk.analytics` imports in a clean interpreter without FastAPI | **New** test, in a new file; existing E1 tests are not edited |
| `analytics` imports only `quantumrisk.core`, itself and the package version from the engine | New `ast` check |
| No numeric threshold default | Every `threshold` parameter defaults to `None` and nothing else; no other threshold parameter exists |
| Only E2 files exist in `analytics/` (no intervals or accuracy modules: E3 not started) | New check |
| Result labelling | Every report carries `source`, `synthetic`, `term`, `engine_version` and `input_hash` |
| Truncation bounds are not confidence intervals | `MetricResult` has no confidence-level or interval-method field |

---

## 11. ADB reference tests

**None in E2.** E2 has no ADB distribution, threshold or reference values. ADB reference tests belong to E11 (engine test plan §8).

---

## 12. Layout, commands and completion

```text
engine/tests/
  unit/analytics/        inputs, hand-calculated distributions, bounds, pointwise
  numerical/             consistency properties, brute-force oracle cross-checks
  reproducibility/       test_analytics_reproducibility.py
  integrity/             test_analytics_independence.py
  fixtures/              synthetic_distributions.py (SYN-A, SYN-B, labelled synthetic)
```

The shared `SEEDS` list stays in `tests/conftest.py`.

```powershell
cd engine
..\backend\.venv\Scripts\python.exe -m pytest
```

No new dependencies. Hypothesis is not required; section 8 provides generated-case coverage.

### E2 is complete when

1. All tests in sections 1 to 10 pass.
2. All 233 existing engine tests still pass, **without being edited**.
3. The backend (26) and frontend (29) tests still pass, with no source changes.
4. The documentation records what was implemented and any differences from the design.
5. You have reviewed it. E3 is not started.

## 13. Implementation record (27 November 2026)

§13.1 to §13.4 record the first implementation. **Current totals are in §13.5.**

### 13.1 Results

| Suite | Result |
|---|---|
| Engine, total | **471 passed**, 0 failed, 0 skipped (run twice) |
| of which E1, unchanged | 233 passed (also run on their own) |
| of which E2, new | 238 passed |
| Backend | 26 passed |
| Frontend | type check passed; 29 passed; production build succeeded |

### 13.2 E2 tests by file

| File (under `engine/tests/`) | Tests | Plan sections |
|---|---|---|
| `unit/analytics/test_analytics_hand_calculated.py` | 30 | 1, 2, 5, 6.1 |
| `unit/analytics/test_analytics_bounds.py` | 15 | 3 |
| `unit/analytics/test_analytics_pointwise.py` | 10 | 4, 4.1 |
| `unit/analytics/test_analytics_inputs.py` | 113 | 6 |
| `numerical/test_analytics_properties.py` | 39 | 7 |
| `numerical/test_analytics_oracle.py` | 18 | 8 |
| `reproducibility/test_analytics_reproducibility.py` | 5 | 9 |
| `integrity/test_analytics_independence.py` | 8 | 10 |
| `fixtures/synthetic_distributions.py` | (fixtures) | 1, 2 |

The oracle tests cover 6 seeds × 60 tables in each of three modes: complete, truncated and per-outcome. The complete and truncated modes each make over 10,000 target comparisons.

No existing E1 test was edited.

### 13.3 Check that the tests can fail

All E2 tests passed on their first run, so their ability to detect bugs was checked separately. In a **scratch copy** of the engine, one bug at a time was planted and the E2 tests run. **All 16 planted bugs made tests fail:**

| Planted bug | Failing tests |
|---|---|
| R3 uses `>=` | 37 |
| R4 without `max(…, 0)` | 69 |
| R4 off by one | 57 |
| R5 accepts one unit short | 22 |
| R2 uses `or` | 34 |
| Missing probability renormalised | 11 |
| Status decided by float equality of bounds | 1 |
| Implied omitted mass ignored | 1 |
| Upper bound not capped | 1 |
| Axes matched by position instead of name | 3 |
| No loss-range check on the second bond | 14 |
| Negative losses allowed | 15 |
| Threshold unit not checked | 8 |
| Negative threshold allowed | 4 |
| Missing threshold treated as zero | 4 |
| `synthetic` flag not checked | 4 |

This was a one-off check with a throwaway script; it is not part of the repository. The counts were taken before the last test addition (the per-outcome weighting check on random tables), which only adds assertions.

### 13.4 Not run

- Hypothesis property tests (not installed; section 8 gives generated coverage).
- ruff and mypy (not installed).
- ADB reference tests (none exist for E2).

### 13.5 H1 fix (30 November 2026)

**Tests were written first.** Against the unfixed code, **45 of the 48 new tests failed**. The 3 that passed are the rounding guard, which must pass both before and after.

| New tests | Count | Failed before the fix |
|---|---|---|
| Undeclared shortfall, 3 cases × 5 metrics | 15 | 15 |
| Listed probabilities above 1, 3 tables × 5 metrics | 15 | 15 |
| Metrics the shortfall cannot change stay final | 3 | 3 |
| Rounding guard | 3 | 0 (as intended) |
| Brute-force oracle with an undeclared shortfall, 6 seeds × 2 sizes | 12 | 12 |

**One existing test was changed.** `test_zero_omitted_mass_with_rounding_gap_is_complete` required a table missing 5e-13 to be `EVALUATED`, which was the defect. It is now `test_gap_within_the_pmf_tolerance_but_beyond_rounding_is_missing_mass` and requires `BOUNDED`. No E1 test was edited.

| Suite after the fix | Result |
|---|---|
| Engine | **519 passed**: 233 E1 (also run alone) and 286 E2 |
| Backend | 26 passed |
| Frontend | type check passed; 29 passed; production build succeeded |

E2 tests by file now: bounds 51 and oracle 30; the other files are unchanged from §13.2.

**Planted bugs in the fix** (one-off, injected in memory): all 10 made tests fail.

| Planted bug | Failing tests |
|---|---|
| H1 restored (trust `omitted_mass = 0`) | 31 |
| Allowance loosened to 1e-12 | 19 |
| Allowance doubled | 6 |
| No rounding allowance | 13 |
| A tiny declared omitted mass ignored | 1 |
| Undeclared shortfall ignored | 32 |
| Over-1 check removed | 15 |
| Over-1 limit loosened to 1e-3 | 15 |
| Table rescaled to sum to 1 | 17 |
| Undeclared-shortfall note dropped | 15 |

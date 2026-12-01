# E9 Scrambled Sobol: Test Plan

| | |
|---|---|
| Status | Written, with all seeds and limits, **before** the E9 code and before any E9 test was run. Results in §5 |
| Design | [../research/e9-sobol-implementation-plan.md](../research/e9-sobol-implementation-plan.md) |

## 1. Statistical limits: the PROPOSED ones, **not explicitly approved** (MI-48)

From the [engine test plan](mathematical-engine-test-plan.md) §2. **No seed or limit is changed to make a test pass.**

| Test | Rule | Root seed |
|---|---|---|
| Unbiasedness across scramblings | `R = 200` scramblings of `2^10` points; `abs(t) <= 4`. If all 200 estimates are identical, the mean must equal the exact value within 1e-12 | 20261211 |
| Unbiasedness for the **capped** model | The same rule, with small limits `(1, 1, 1)` that make the bias large, against the exact capped expectation | 20261211 (its own model) |
| Student-t coverage (approximate) | `M = 1000` sets of `R = 10` scramblings of `2^8` points; **slack 0.01**: covering count not below the 10⁻⁴ quantile of `Binomial(M, 0.94)`. Shock model of worked-example case B, targets R1, R2 and R4 only (each is non-zero in at least 10 of 256 points on average) | 20261212 |

**Not tested for coverage, on purpose:** R5 on this model (about 2.4 non-zero points per scrambling), and one-input table models. With one input, scrambled estimates take very few distinct values, and the Student-t assumption may be poor. Any measurement of that is exploratory.

## 2. Exact references (synthetic; used only in tests)

SYN-1, SYN-2, SYN-5 (complete tables, as in E8); worked-example case B from the E7 exact engine with bound width below 1e-14; and the exact **capped** expectation, enumerated in the test by moving all probability above a limit onto the limit.

## 3. Other tests

| Area | Expected |
|---|---|
| Mapping (F-S2) | A fine uniform grid in one input reproduces each discrete distribution it controls: table cells, each capped count, each payout and the shared pair. Hand-written points give hand-worked losses |
| Input layout | Dimension and order as in design §3; each input affects only what it should |
| Capping bound | `capped expectation <= exact <= capped expectation + ε·s_f` for several limits; the bound shrinks; zero for tables |
| Points | In `[0, 1)`; the same seed gives identical points; different replicates differ; chunked generation equals one block |
| Rejections | Not a power of two; fewer than 2 scramblings; limits missing or given when not applicable; too many inputs; repeated or mismatched runs |
| Intervals | None on one scrambling; combined interval equals E3's replicate interval; nothing computes an interval from points within a sequence; the bias bound is separate from the interval |
| Arithmetic | Estimates equal plain-Python values on the mapped losses; the budget is met exactly |
| Labels, reproducibility, integrity | As in E8; hashes exclude the seed and include limits and layout; no reference or accuracy imports; SciPy in the named files only; exact engine still loads no SciPy |

**Not asserted:** that Sobol beats Monte Carlo.

**Planned edits to existing tests:** the two E3-9 import tests gain the single `sobol.py` exception; the E7 integrity test gains `sobol.py` in its file list, its allowed intervals import and its randomness exclusion. Nothing else changes.

## 4. Planted-bug check (one-off, scratch copy)

Each must fail at least two separate test functions: shared pair drawn with two inputs or the wrong input; own payout inputs swapped between bonds; one input reused for all events; counts capped one below the limit; counts rescaled instead of capped; shared events not paid to the second bond; cap not applied; truncation bound from one count only; bound reported as zero; scrambling switched off; replicate ignored in the stream; power-of-two check removed; single scrambling accepted for an interval; one point short; hash includes the seed; hash ignores the limits; synthetic flag hard-coded.

## 5. Results (1 December 2026)

| Suite | Result |
|---|---|
| Engine | **2,049 passed**: 1,945 earlier tests and 104 new E9 tests; the run took 3 min 48 s |
| Backend | 26 passed |
| Frontend | Type check and 29 tests passed; production build succeeded |

| E9 test file | Tests |
|---|---|
| `unit/sobol/` | 58 |
| `numerical/test_sobol_mapping.py` | 25 |
| `boundary/test_sobol_boundaries.py` | 8 |
| `statistical/test_sobol_statistical.py` | 6 |
| `reproducibility/test_sobol_reproducibility.py` | 4 |
| `integrity/test_sobol_independence.py` | 3 |

**Statistical results, seeds and limits unchanged** (limits **proposed, not explicitly approved**):

| Test | Result |
|---|---|
| Unbiasedness: tables, case B, and the capped model | 25 statistics, all within `abs(t) <= 4`; the largest was 1.66. Some are not independent (targets that count the same points) |
| Coverage (minimum 910 of 1,000) | R1 950; R2 967; R4 941 |

**Failures during the first runs, both mistakes in the tests:**
1. A table lookup used list positions where the stored grid is indexed by loss amount.
2. The coverage test failed on its **precondition**, before computing any coverage. It estimated how often R4 is non-zero from a loose lower bound (R4 divided by its largest value, giving 7.6 of 256 points). R4 is non-zero exactly when R3 happens, which is 12.8 of 256, so the plan's statement was correct. **Only that check was changed**; the seed, limit, sizes and targets were not.

**Planted bugs** (scratch copies, coverage test excluded for speed; distinct failing test functions): shared pair wrong input 4; own inputs swapped 3; one input for all events 4; capped one below 6; rescaled instead of capped 3; shared not paid to B 6; cap not applied 12; bound from one count 2; bound zero 2; scrambling off 6; replicate ignored 5; power-of-two check removed 2; single scrambling accepted 2; one point short 6; hash includes seed 11; hash ignores limits 2; synthetic hard-coded 2. Three (power of two, single scrambling, hash ignores limits) were first caught by one test each.

**Exploratory, not a pass/fail test** (one-input tables; 1,000 sets of 10 scramblings of 256 points; seed 777):

| Model and target | Sets with **no interval** | Of the intervals available, contain the exact value |
|---|---|---|
| SYN-5 R2 to R5 (probability 1e-4) | 766 | 234 of 234 |
| SYN-5 R1 | 293 | 704 of 707 |
| SYN-1 R2 to R5 (probability 0.02) | 290 | 706 of 710 |
| SYN-1 R1 | 12 | 942 of 988 |
| SYN-2, all targets | 0 to 58 | between 926 of 997 and 940 of 942 |

The containment figures cover **only the sets where an interval existed**, a selected group, so they are not coverage rates. The practical point is that an interval is often missing for rare outcomes.

Nothing here compares the accuracy of Sobol with Monte Carlo.

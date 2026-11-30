# E8 Plain Monte Carlo: Test Plan

| | |
|---|---|
| Status | Written, with all seeds and limits, **before** the E8 code and before any E8 test was run. Results in §6 |
| Design | [../research/e8-monte-carlo-implementation-plan.md](../research/e8-monte-carlo-implementation-plan.md) |

## 1. Statistical limits: PROPOSED, **not approved** (MI-48)

Taken from the [engine test plan](mathematical-engine-test-plan.md) §2. **No seed or limit is changed to make a test pass.** A failure is investigated and reported.

| Test | Rule | Root seed |
|---|---|---|
| Unbiasedness | `R = 200` replicates; `t = (mean − exact) / (s_R/√R)`; pass if `abs(t) <= 4`. The rule needs `R >= 100` | 20261201 |
| Coverage, guaranteed methods (Clopper-Pearson, Hoeffding) | `M = 2000` intervals; covering count not below the 10⁻⁴ quantile of `Binomial(M, 0.95)` | 20261202 |
| Coverage, approximate methods (Wilson, Student-t) | `M = 2000`; only where `n·p·(1−p) >= 10`; **slack 0.01**: not below the 10⁻⁴ quantile of `Binomial(M, 0.94)` | 20261203 |
| Variance scaling | RMSE of R1 at `n` = 100, 400, 1600, 6400, 200 replicates each; log-log slope in `[−0.6, −0.4]` | 20261204 |

**Unbiasedness covers 5 targets on 4 models: 20 tests.** If each false-failed at about 6 × 10⁻⁵ (normal approximation), the chance of at least one false failure is about 0.0012. For rare targets the normal approximation is weaker. `n` per replicate is 20,000.

**What these can detect.** With these sizes, a bias of a few standard errors of the 200-run mean is detected. A much smaller bias is **not**.

## 2. Exact references (all synthetic)

| Model | Reference |
|---|---|
| SYN-1: independent all-or-nothing bonds | Hand values 30, 0.02, 0.02, 2, 0.02 |
| SYN-2: dependent 3 × 3 table (E2's SYN-A) | Hand values 35.6, 0.20, 0.10, 3.9, 0.04 |
| SYN-5: rare tail, `p = 0.01` per bond, independent | `P(both) = 1e-4`; R1 = 2, R4 = 0.01 |
| E7 worked example case B (shared events) | E7 exact bounds with a width below 1e-14 |

The first three are complete tables, so their exact values are final. References are used **only in tests**.

## 3. Other tests

| Area | Expected |
|---|---|
| Sampler against exact | Frequencies of a shock model with a **linked** shared table match the E7 joint table (every cell, 5 standard errors, root seed 20261205); the same for a combined sampler |
| Deterministic sampling | With certain payouts and zero rates the draws are exactly as expected; zero-probability cells are never drawn, including at `u = 0` and just below 1 |
| Exact arithmetic | Estimate, variance and hit counts equal those computed in the test from the same drawn losses |
| Budget | Exactly the requested number of draws, across batch boundaries |
| Intervals | The named method is used and recorded for each target; Hoeffding uses `s_f`; zero hits give a bound with positive width, never zero width; no default method |
| Reproducibility | Same seed bit-identical, also in a separate process; different seeds or replicates differ; replicate sets pass E3's stream and configuration checks |
| Inputs and labels | Truncated tables rejected, never rescaled; invalid budgets, seeds and methods rejected; synthetic if any input is; hashes change with every input and not with the seed |
| Integrity | No global randomness; only `SeedManager` streams; never imports `accuracy` or the exact engine; importing the exact engine still loads no SciPy |

## 4. Planned edits to existing tests

The E7 integrity test: its file list gains `samplers.py` and `monte_carlo.py`, and `monte_carlo.py` alone may import `analytics.intervals`. Nothing else changes.

## 5. Planted-bug check (one-off, scratch copy)

Each must fail at least two separate test functions: inverse CDF off by one; shared payouts drawn separately for each bond; shared events not paid to the second bond; cap not applied; own rates swapped; Poisson replaced by its rounded mean; replicate number ignored in the stream; one sample short; probability interval method ignored; Hoeffding bound too small; variance divisor `n`; truncated table accepted; configuration hash includes the seed; hash ignores the model; synthetic uses "all"; combined sampler ignores the second block.

## 6. Results (1 December 2026)

| Suite | Result |
|---|---|
| Engine | **1,945 passed**: 1,835 earlier tests and 110 new E8 tests |
| Backend | 26 passed |
| Frontend | Type check and 29 tests passed; production build succeeded |

| E8 test file | Tests |
|---|---|
| `unit/monte_carlo/` | 82 |
| `statistical/test_monte_carlo_statistical.py` | 9 |
| `reproducibility/test_monte_carlo_reproducibility.py` | 8 |
| `numerical/test_sampler_distribution.py` | 4 |
| `integrity/test_monte_carlo_independence.py` | 4 |
| `boundary/test_monte_carlo_boundaries.py` | 3 |

**Statistical results, first run, seeds and limits unchanged** (limits **proposed, not approved**):

| Test | Result |
|---|---|
| Unbiasedness, 20 statistics | All within `abs(t) <= 4`; the largest was 2.13 |
| Guaranteed coverage (minimum 1,862 of 2,000) | SYN-2: R1 2,000; R2 1,932; R3 1,928; R4 2,000; R5 1,927. SYN-5: R2 and R5 1,971 |
| Approximate coverage (minimum 1,839) | R1 1,906; R2 1,911; R3 1,924; R4 1,884; R5 1,910 |
| Error scaling | Slope −0.462 (allowed −0.6 to −0.4) |

**The 20 unbiasedness statistics are not independent.** On SYN-1 and SYN-5, R2, R3 and R5 count the same draws, so their statistics are identical. Hoeffding covering all 2,000 shows how conservative it is, not extra accuracy.

**First run of the other tests:** three failures: the plain-text defect (implementation record), a large-number test whose numbers were not large enough, and the E7 randomness test.

**Planted bugs** (scratch copies; distinct failing test functions): inverse CDF off by one 9; shared drawn per bond 4; shared not paid to B 6; cap not applied 11; own rates swapped 5; counts not random 7; replicate ignored 5; one sample short 2; probability method ignored 3; Hoeffding bound too small 2; variance divisor 2; truncated table accepted 3; hash includes seed 2; hash ignores model 2; synthetic uses "all" 2; combined ignores second 2; text accepted as method 2.

**One bug was caught by no test at first:** a Hoeffding bound taken from the largest loss **drawn** instead of the largest **possible**. That would give intervals that are too narrow yet labelled as guaranteed. The only test used so many samples that the two were equal, and the statistical coverage tests did not notice either. Two tests were added. Four other bugs were first caught by one test each.

**Limits.** The statistical tests can miss small biases. They show behaviour on these small synthetic models only, and nothing about how many samples a realistic rare target would need.

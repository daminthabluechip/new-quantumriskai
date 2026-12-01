# E10 Stratified and Importance Sampling: Test Plan

| | |
|---|---|
| Status | Written, with all seeds and limits, **before** the E10 code and before any E10 test was run. Results in §5 |
| Design | [../research/e10-stratified-importance-implementation-plan.md](../research/e10-stratified-importance-implementation-plan.md) |

## 1. Statistical limits: **not approved**

**No seed or limit is changed to make a test pass.**

| Test | Rule | Root seed | Origin |
|---|---|---|---|
| Unbiasedness | `R = 200` runs; `abs(t) <= 4`; if all runs are identical the mean must equal the exact value within 1e-12 | 20261221 | engine test plan §2, proposed (MI-48) |
| Coverage, guaranteed (importance bounded interval) | `M = 2000` runs; not below the 10⁻⁴ quantile of `Binomial(M, 0.95)` | 20261222 | proposed (MI-48) |
| Coverage, replicate Student-t (approximate) | `M = 1000` sets of `R = 10`; slack 0.01: not below the 10⁻⁴ quantile of `Binomial(M, 0.94)` | 20261223 | proposed (MI-48) |
| **Variance formulas** (F-S4, F-S7) agree with the spread of the estimates | `R = 200` runs; mean of the squared standard errors ÷ sample variance of the estimates lies in **[0.70, 1.40]** | 20261224 | **new, proposed here.** The engine test plan asks for agreement "within §2 limits", but §2 has no variance rule. With 200 roughly normal estimates the sample variance has a relative standard error near 0.1, so the range is about ±3 of those |

**Unbiasedness cases** (5 targets each): SYN-2 stratified, proportional and Neyman (cell strata); case B stratified by shared count, proportional and Neyman; SYN-5 importance with a table proposal, `α = 0.1` and `α = 0`; case B importance with a shock proposal, `α = 0.25`. That is 35 statistics, not all independent. With about 6 × 10⁻⁵ each under approximate normality, the chance of at least one false failure is about 0.002; rare targets are less normal.

**Coverage cases:** guaranteed: SYN-5 importance (`α = 0.1`). Replicate: case B stratified (R1, R2) and case B importance (R1, R2, R5), only where each run has many non-zero terms.

## 2. Exact references (synthetic; tests only)

SYN-2, SYN-5, worked-example case B from the E7 exact engine (bound width below 1e-14).

## 3. Other tests

| Area | Expected |
|---|---|
| **E8 unchanged** | A SHA-256 fingerprint of E8 samples and one E8 result, recorded **before** the restructuring, is identical afterwards (one-off check) |
| Strata | Weights exact and summing to 1, including the open last stratum; draws land in their stratum; the open stratum follows the conditional Poisson, with no cap |
| Allocation | Totals the budget exactly; every stratum gets the minimum; proportional when the minimum does not bind; Neyman follows `W σ`; pilot counted; fallback recorded; budgets too small rejected |
| Stratified variance | On SYN-2, F-S4 equals the variance found by **enumerating every possible stratified sample**; exact proportional variance ≤ plain Monte Carlo variance |
| Stratified arithmetic | Estimate and standard error equal plain-Python values from the same draws |
| Weights | Table weights equal `p/q_α`; shock weights equal the ratio of whole-history likelihoods computed independently in the test; `w ≤ 1/α`; mean weight near 1 |
| `q = p` | All weights 1; estimates equal plain averages of E8's sampler on the same generator |
| Support | A table proposal zero where `f·p ≠ 0` is rejected, per target; zero only where no target needs the cell is accepted with `α = 0`; mismatched shock supports rejected |
| Diagnostics | ESS equals `n` for equal weights and F-S10 on hand-made weights |
| Intervals | None on one stratified run; the guaranteed importance bound has positive width with no hits; replicate interval equals E3's; binomial intervals never used |
| Reproducibility, labels, integrity | As in E8 and E9 |

**Planned edits to existing tests:** the E7 integrity test gains the new files in its file list, their allowed intervals import and its randomness exclusion. Nothing else.

**Not asserted:** that either method has lower error than Monte Carlo on any model, except the exact variance inequality above.

## 4. Planted-bug check (one-off, scratch copy)

Each must fail at least two separate test functions: stratum weights ignored (equal weighting); open stratum weight uses a single point probability; open stratum capped at `top`; minimum per stratum ignored; allocation loses a draw; pilot not counted; pilot reused in the estimate; stratified variance divides by `n` instead of `n_h`; weight inverted; mixture ignored in the weight; payout likelihood left out of the shock weight; count likelihood missing the rate term; support check removed; weights not applied to the estimate; bounded interval uses `B = s_f`; mixture component never drawn from `p`; ESS formula wrong; replicate ignored; configuration hash includes the seed; synthetic ignores the proposal.

## 5. Results (1 December 2026)

| Suite | Result |
|---|---|
| Engine | **2,227 passed**: 2,049 earlier tests and 178 new E10 tests (about 7 minutes) |
| Backend | 26 passed |
| Frontend | Type check and 29 tests passed; production build succeeded |
| E8 fingerprint | Identical |

| E10 test file | Tests |
|---|---|
| `unit/stratified_importance/` | 103 |
| `numerical/test_stratified_importance_numerical.py` | 44 |
| `statistical/test_stratified_importance_statistical.py` | 14 |
| `boundary/test_stratified_importance_boundaries.py` | 10 |
| `integrity/test_stratified_importance_independence.py` | 4 |
| `reproducibility/test_stratified_importance_reproducibility.py` | 3 |

**Statistical results, first run, seeds and limits unchanged** (limits **not approved**):

| Test | Result |
|---|---|
| Unbiasedness, 35 statistics | All within `abs(t) <= 4`; largest 2.44. Not independent |
| Variance formulas (new range 0.70 to 1.40) | Ratios from 0.80 to 1.12 |
| Guaranteed interval (minimum 1,862 of 2,000) | 2,000 for all five targets, which shows it is very conservative |
| Replicate, stratified (minimum 910 of 1,000) | R1 941; R2 949 |
| Replicate, importance (minimum 910 of 1,000) | R1 947; R2 948; R5 929 |

**These pass with proposals chosen to be reasonable. They say nothing about poor ones.**

**Two mistakes in tests:**
1. An expected allocation was wrong: the correct largest-remainder result is (595, 395, 10).
2. A new test used a proposal that turned out to be very poor, with a pass limit that had been guessed. The engine's weights matched an independent calculation, and an exact calculation showed the method unbiased. The test now uses a reasonable proposal with limits from the exact standard error, and a second test **keeps the poor one to document the limitation**.

**Limitation (important).** Model: only shared events (mean 0.8); each pays 1 (chance 0.9) or 3 (chance 0.1) to each bond. Poor proposal: the chances reversed.

| Observation | Value |
|---|---|
| Reported standard error, 5 seeds, 200,000 draws, no defensive share | 0.063 to 0.098 |
| True standard error, by enumeration | 0.538 |
| Effective sample size / mean weight | 4,300 to 6,800 / 0.99 to 1.01: both look healthy |

*Exploratory, not a pass/fail test* (500 sets of 10 runs of 20,000 draws; seed 778; target R1):

| Defensive share | Replicate 95% interval holds the true value |
|---|---|
| 0 | 444 of 500 |
| 0.25 | 478 of 500. The single-run guaranteed interval held it 500 of 500, but the example printed was [0, 200], the whole range |

**Planted bugs** (scratch copies; the slow replicate-coverage tests excluded; distinct failing test functions): weights ignored 4; open weight single point 2; open stratum capped 2; minimum ignored 2; allocation loses a draw 6; pilot not counted 3; pilot reused 2; variance divides by `n` 3; weight inverted 9; mixture ignored 6; payout likelihood omitted 2; rate term missing 3; support check removed 2; weights not applied 3; bound uses `s_f` 2; never drawn from `p` 5; ESS wrong 2; replicate ignored 5; hash includes seed 5; synthetic ignores proposal 2. Four (open weight, minimum, payout likelihood, synthetic) were first caught by one test each. In the open-weight run, the engine's own sum check was also disabled, since it alone would stop that bug.

**README example:** its stratified interval misses the exact value with seed 1. With 200 other seeds it contained it 195 times (importance: 192), with no meaningful bias (`t` = +1.03 and -0.20). The seed was kept.

Nothing here compares the accuracy of these methods with Monte Carlo.

# E5 Standard Hazard Tools: Test Plan

| | |
|---|---|
| Status | Written before the E5 code. Results in §5 |
| Design | [../research/e5-hazard-implementation-plan.md](../research/e5-hazard-implementation-plan.md) |

All rates, curves and severities are **synthetic**. Tolerances are internal engine tolerances, **not** ADB tolerances: absolute 1e-12, and relative 1e-10 where stated.

## 1. Independent references

| Item | Reference |
|---|---|
| Poisson PMF and tail | Exact decimal arithmetic written in the test (60 digits or more); second reference `scipy.stats.poisson` |
| Compound Poisson | **Event-level enumeration**: for each count `n`, every combination of `n` severities |
| Compound moments | Mean `m·E[Y]`, variance `m·E[Y²]` |
| Closed form | Severity always 1: `S = N`. Severity always `k`: `S = kN`. Severity 0 or 1: `S` is Poisson with the thinned mean (F-D3) |
| Capped convolution | Enumeration of all value pairs |

## 2. Tests

| Area | Expected |
|---|---|
| Poisson | PMF against both references for means 0 to 200; mean 0 puts all mass at 0; F-H2 accurate for tiny means |
| **Tail** | Matches the high-precision value to relative 1e-10, **including tails far below 1e-16**; never 0 when the mean is positive; decreases as `n_max` grows; truncated count distribution passes the 1e-12 normalisation up to the mean limit |
| Smallest `n_max` for a tolerance | Its tail is at or below the tolerance and the one before is above |
| Mean count | `λτ` with the rate's own time basis: per 1 year and per 5 years |
| Exceedance bins | Hand case; a rising curve is rejected naming the offending bins; equal neighbours give a zero bin; unordered thresholds, negative rates, zero total rate and wrong lengths rejected; probabilities add to 1; bin rates add to `Λ(m_1)` |
| Compound | Direct (large `n_max`), Panjer and enumeration agree to 1e-12 on several severities, including mass at 0 and gaps; moments; closed forms |
| Truncation | For the direct method, the declared omitted mass equals the count tail, and the true values lie within `[p, p + ω]`; results change by no more than `ω` as `n_max` grows |
| **E2 sees truncation** | A truncated result placed into E2 is *bounded*, never final, even when the tail is far below 1e-16 |
| Capped | Capped convolution matches enumeration; is associative; equals terminal capping; capped direct, capped Panjer and capped enumeration agree |
| Cap probability accuracy | A case where the true probability at the cap is far below 1e-16: the direct method stays accurate; the Panjer result carries the warning |
| Inputs | Invalid rates, means, severities (negative support, omitted mass, bad sum), sizes beyond limits, and missing labels rejected; no truncation argument has a default |
| Labels | Synthetic if any input is; sources, term, method, `candidate` status, version and an input hash that changes with every input |
| Reproducibility and integrity | Same result again and in a separate process; immutable results; `models` imports only the standard library, NumPy, `core` and itself; no random numbers; `payout` and `analytics` are not loaded |

## 3. Limits of these tests

The enumeration and decimal references check the code against the **standard formulas**. They cannot show that the formulas describe ADB's model, or that any input is realistic.

## 4. Planted-bug check (one-off, scratch copy)

Each must fail at least two separate test functions: mean count ignores the rate's period; PMF off by one; tail computed by subtraction; tail reported as 0 when tiny; bin differences reversed; monotonic check removed; Panjer without the factor `j`; Panjer `g_0` ignores `f_0`; direct method drops the `n = 0` term; capped convolution drops mass above the cap; omitted masses not combined; Panjer omitted mass forced to 0; synthetic uses "all"; hash ignores the severity.

## 5. Results (30 November 2026)

| Suite | Result |
|---|---|
| Engine | **1,462 passed**: 1,208 earlier tests, unchanged, and 254 new E5 tests |
| Backend | 26 passed |
| Frontend | Type check and 29 tests passed; production build succeeded |

| E5 test file | Tests |
|---|---|
| `numerical/test_hazard_numerical.py` | 158 |
| `unit/hazard/test_hazard_inputs.py` | 79 |
| `boundary/test_hazard_boundaries.py` | 9 |
| `reproducibility/test_hazard_reproducibility.py` | 3 |
| `integrity/test_models_independence.py` | 5 |

**First run: 18 failures, all from two mistakes in the tests.** (1) The enumeration reference stops at 9 events. The test claimed the rest was below 1e-14, but at a mean of 0.3 it is about 1.2e-12, which was exactly the mismatch; the recursion was right. The means were lowered to 0.2 at most, a test now checks that assumption, and the 1e-12 tolerance is unchanged. (2) One "too large" input was within the size limit.

**Planted bugs** (scratch copies, E5 tests; distinct failing test functions): mean ignores period 2; PMF off by one 16; tail by subtraction 2; tiny tail reported 0 5; bin differences reversed 3; monotonic check removed 2; Panjer without `j` 6; Panjer `g_0` ignores `f_0` 7; direct drops `n = 0` 10; cap drops mass 8; omitted not combined 2; Panjer omitted forced to 0 2; synthetic uses "all" 2; hash ignores severity 2.

Five (monotonic check, omitted not combined, Panjer omitted, synthetic, hash) were first caught by only one test, and tests were added.

**The count for "tail by subtraction" is from a subset of tests** (those about tails and truncation). With this bug, searching for the smallest truncation limit never reaches small tolerances and runs through all 10,000 limits, so the whole set did not finish within 600 seconds.

The references check the code against the standard formulas as written in the formula reference. The cited textbooks and paper were **not re-read**. Nothing here shows that the formulas describe ADB's model.

# E6 Standard Common-Shock Tools: Test Plan

| | |
|---|---|
| Status | Written before the E6 code. Results in §4 |
| Design | [../research/e6-dependence-implementation-plan.md](../research/e6-dependence-implementation-plan.md) |

All rates are **synthetic**. Tolerances are internal, not ADB tolerances.

## 1. Independent references

| Item | Reference |
|---|---|
| Joint probabilities | **Enumeration of the three independent counts** `(M0, M1, M2)` in 80-digit decimal arithmetic written in the test |
| Omitted mass | The same enumeration of the excluded region, including values far below 1e-16 |
| Marginals | `scipy.stats.poisson` |
| Closed forms | `Cov = μ0`; `P(N1 = 0, N2 = 0) = exp(−(μ0+μ1+μ2))`; `P(N1>0, N2>0) = 1 − e^(−m1) − e^(−m2) + e^(−(μ0+μ1+μ2))`; `μ0 = 0` gives the product; both own means 0 gives `N1 = N2` |

## 2. Tests

| Area | Expected |
|---|---|
| Joint | Matches enumeration to relative 1e-10 on several means, including zero components and unequal limits |
| Marginals and covariance | Summing out one country gives its Poisson marginal to 1e-12; covariance equals `μ0` |
| Omitted mass | Matches enumeration to relative 1e-10, including tiny values; positive whenever either mean is positive; zero when both are zero; normalisation holds at the mean limit; E2 sees a truncated result as bounded |
| Feasibility | Negative rates, shared above either country total: rejected, naming the country; shared equal to a total accepted; one float step above rejected |
| Constructors | Both give the same model for matching inputs; rates over different periods are converted correctly |
| Thinning | Split parts add back; the joint distribution of split parts equals the independent product; superposition equals enumeration of the sum; probabilities outside [0, 1] and mismatched periods rejected |
| Product | Equals the outer product; omitted masses combine |
| Dependence changes joint, not marginal | With marginals preserved: each marginal and the expected value of any sum `f(N1) + g(N2)` are unchanged, while `P(N1>0, N2>0)` rises as `μ0` rises. Checked through E2 using counts as synthetic stand-in losses |
| Declarations | A true declaration accepted; a false one rejected either way; no default |
| Inputs, labels, reproducibility, integrity | As in earlier steps: invalid inputs and missing labels rejected; no limit has a default; synthetic and `candidate` carried; hash changes with every input; immutable; same result in a separate process; `models` still imports only `core` |

**One planned edit to an existing test:** the E5 test that lists the files under `models/` gains the new E6 files. Nothing else in existing tests changes.

## 3. Planted-bug check (one-off, scratch copy)

Each must fail at least two separate test functions: shared term left out of the sum; `n − k` offset wrong; shared mean not subtracted in `from_marginals`; feasibility check removed; omitted mass found by subtraction; omitted mass missing the second country; covariance returns a marginal; "without shared events" drops the shared mean instead of moving it to own; declaration not checked; thinning returns the same part twice; product omitted not combined; limits swapped; synthetic flag hard-coded; hash ignores the shared rate.

## 4. Results (30 November 2026)

| Suite | Result |
|---|---|
| Engine | **1,636 passed**: 1,462 earlier tests and 174 new E6 tests |
| Backend | 26 passed |
| Frontend | Type check and 29 tests passed; production build succeeded |

| E6 test file | Tests |
|---|---|
| `numerical/test_dependence_numerical.py` | 114 |
| `unit/dependence/test_dependence_inputs.py` | 57 |
| `reproducibility/test_dependence_reproducibility.py` | 3 |

The only edit to an existing test is the planned file list in the E5 integrity test. The first 173 tests of the E6 run (including that file's 5) passed first time, so the planted bugs are the check that they can fail.

**Planted bugs** (scratch copies; distinct failing test functions): shared term left out 15; offset wrong 6; shared not subtracted 8; feasibility removed 3; omitted by subtraction 3; omitted ignores second country 11; covariance wrong 2; removal drops shared mean 3; declaration unchecked 2; thinning returns one part twice 2; product omitted not combined 2; limits swapped 5; synthetic hard-coded 2; hash ignores shared rate 2.

Thinning was first caught by only one test, and one of the two tests catching "removal drops shared mean" did so only through an unrelated error type. A direct test was added for each.

The references check the code against the formulas in the formula reference. The cited paper and textbook were **not re-read**. Nothing here shows that ADB uses this form.

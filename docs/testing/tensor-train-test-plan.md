# Tensor-Train Method: Test Plan

| | |
|---|---|
| Status | Written, with seeds and limits, **before** the code and before any test was run. Results in §4 |
| Design | [../research/tensor-train-implementation-plan.md](../research/tensor-train-implementation-plan.md) |

## 1. Independent references (synthetic)

Exact values by **listing every state** in the test: probabilities from the model formula written again in the test, losses added unit by unit.

## 2. Statistical limits: **proposed, not approved** (MI-48)

| Test | Rule | Root seed |
|---|---|---|
| Unbiasedness of the reweighted estimator, `α = 0.25`, for **a good proposal, a deliberately poor one (rank 1), and a tilted one** | 200 runs of 4,000 draws; `abs(t) <= 4`; if all runs are identical, the mean must equal the exact value within 1e-12 | 20261241 |
| Coverage of the guaranteed bounded interval, poor proposal | `M = 1000`, 2,000 draws; not below the 10⁻⁴ quantile of `Binomial(M, 0.95)` | 20261242 |
| Draws from `q` match `q` | 1,000,000 draws; every state's count within binomial limits with 2.9e-7 in each tail | 20261243 |

No seed or limit is changed to make a test pass.

## 3. Other tests

| Area | Expected |
|---|---|
| Models | Probabilities match the formula and add to 1; samples follow them; invalid inputs rejected |
| Tensor train | Amplitudes, `Z` and `q` equal the dense computation; `q ≥ 0` and adds to 1; parameter count by formula |
| Construction | Exact recovery of an independent model at rank 1 and of any small table at full rank; lower rank on a high-rank table is visibly wrong |
| **Query counting** | Calls observed on the model itself equal the counter's training count; the limit stops construction; no other route to `p` |
| Direct mode | Equals listing every state under `q`; refused with a tilt; carries no interval and no E2 result type |
| Reweighted mode | Weights equal `p / (αp + (1−α)q)` computed in the test; arithmetic by plain Python; `w ≤ 1/α`; inference queries equal draws; `α = 0` refused; replicate interval equals E3's |
| Diagnostic | Hand values; flags construction cost above the number of states |
| Isolation | Construction and estimator never import the exact engine, accuracy, the harness or the diagnostic; the diagnostic is imported by no engine module |
| Reproducibility | Same seeds give identical tensor trains and estimates, also in another process |

**Planned edit to an existing test:** the E5 file list of `models/` gains `state_models.py`, and the E7 engine tests gain the `quantum_inspired` files (file list, and the allowed imports for that folder only).

**Planted bugs** (each must fail at least two test functions): a construction query bypasses the counter; query limit ignored; `ψ = p` instead of `√p`; `Z` not applied; right environments ignored when sampling; weight uses `p/q`; `α` ignored when drawing; inference queries not counted; direct mode drops the cap; direct mode allowed with tilt; tilt ignored; payout assigned to the wrong bond; replicate ignored; bounded interval uses `s_f`; diagnostic cost flag inverted.

## 4. Results

2 December 2026.

| Suite | Result |
|---|---|
| Engine, full | **2,682 passed** (about 15 minutes) |
| Backend | 26 passed |
| Frontend | Type check and 29 tests passed; production build succeeded |
| E8 fingerprint | Identical |

100 new tests: 85 unit, 6 integrity, 5 statistical, 3 reproducibility, and 1 added to the E5 integrity file.

**Statistical tests:** all three passed with the pre-set seeds and limits the first time they ran to the end. The coverage test's first attempt stopped on a wrong field name in the test, before any result. The limits remain **not approved**.

**Test mistakes and changes found while running:**
- Wrong interval field names in four tests.
- The planned runtime isolation check ("loads no exact engine") **failed**, correctly: see design §7. The runtime check was narrowed to accuracy, harness, tracking and diagnostic code; the exact engine is covered by the source check only.
- Two tests were too weak (an assertion inside an `if`; only comparing two limits) and were replaced by exact ones before the planted-bug check. One test was added for reweighting when construction misses a region.
- The diagnostic returned a KL divergence of -1e-17 on an exact fit; it is now clipped at 0.

**Further edits to existing tests, beyond the one planned:** the E7 test of allowed imports (the estimator may use E3 intervals) and its no-randomness exclusions; the E5 no-randomness test now excludes `state_models.py`, which has its own check.

**Planted bugs** (copies of the engine, tensor-train tests only): all 15 caught. Distinct failing test functions: bypass counter 7; limit ignored 2; psi = p 4; Z not applied 4; right environments 3; weight p/q 5; alpha ignored 5; inference not counted 2 (one behaviour test, one source check); direct drops cap 2; direct allowed with tilt 2; tilt ignored 3; wrong bond 6; replicate ignored 3; bound uses s_f 4; cost flag inverted 2. The "direct drops cap" bug was planted as wrapping past the cap, since deleting the cap only crashes.

**Limits.** All models are small and synthetic, so every check could list all states. Nothing is tested at a size where that is impossible, and nothing compares this method with another.


## 5. Comparison support (2 December 2026)

Tests for the multi-unit model in the four classical methods, the exact reference, the tensor-train pipeline, run records, the comparison and the criterion are in `tests/unit/tt_comparison/`. They use the small test model, never the pre-registered study, and the unbiasedness tests use new seeds (root 20261251, 200 replicates, |t| <= 4; **proposed, not approved**).

**Planted bugs (18, in git copies with an unmodified control that passed):** wrong bond; Sobol reusing the regime input; strata weighted equally; importance ratio inverted; proposal not checked; training not charged; one construction for all replicates; construction limit allowing no draws; reference ignoring regime weights; criterion using the wrong end of a range; worst classical method chosen; half rule dropped; one pass enough; time failure ignored; unmatched time compared; charging unchecked; reference width unchecked; training evaluations not recorded. **Each fails at least two test functions.**

**A mistake in the check itself:** the first run used copies that were not git repositories, so run-record tests failed for every bug and the counts looked high. With git copies, six bugs were caught by one test each, and two more were unfinished after a time-out. A second, distinct test was added for each of them, and all eight were rerun.

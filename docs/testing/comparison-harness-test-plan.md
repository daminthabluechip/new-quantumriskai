# Comparison Tool: Test Plan

| | |
|---|---|
| Status | Written before the code. Results in §3 |
| Design | [../research/comparison-harness-implementation-plan.md](../research/comparison-harness-implementation-plan.md) |

## 1. Tests

| Area | Expected |
|---|---|
| **Access counts** | For every method, the reported counts equal counts **observed independently** by intercepting the model-access functions in the test |
| E8 unchanged | The E8 output fingerprint recorded before the change is identical |
| Old records | A manifest recorded before this change still loads and replays identically |
| Protocol | Every missing or extra key rejected; wrong values rejected; approved needs a date and note, a committed unchanged file and a clean tree; draft labelled exploratory |
| Accuracy ranges | Bias and RMSE ranges equal a brute-force search over `θ` in `[L, U]`; the width rule at, just below and just above its limit; interval-versus-reference cases |
| Equal simulations | Every method uses exactly the budget, with pilot inside it and declared tuning charged; impossible budgets listed as not run |
| Equal time | A calibration run is recorded; the chosen number follows from it; achieved time reported; Sobol gets a power of two |
| Records | Every run in a report has a verifiable manifest; the reference is recorded last; estimates match the manifests |
| Report | Fingerprinted, read-only, never overwritten; tampering detected; no ranking or winner; no path, user or machine name |
| Isolation | No engine or tracking module imports the harness; reference data never enter a run specification of a method |

## 2. Planted-bug check (one-off, scratch copy)

Each must fail at least two separate test functions: importance reports no likelihood computations; pilot counted as inference; table cells not counted; tuning not charged; Sobol budget silently rounded; infeasible method dropped from the report; RMSE minimum taken at an end of the range; RMSE maximum taken at the mean; width rule ignored; draft labelled as approved; commit check skipped for approved rules; reference run recorded first or its bounds replaced by their middle; calibration seed equal to the main seed; report hash check skipped.

## 3. Results (1 December 2026)

| Suite | Result |
|---|---|
| Engine | **2,568 passed**: 2,422 earlier, 144 new tests, and 2 more cases of an existing test (two new required manifest fields) |
| Backend | 26 passed |
| Frontend | Type check and 29 tests passed; production build succeeded |
| E8 fingerprint; version 1 record replay | Identical; identical |
| Draft example comparison | Ran and verified |

| New test file | Tests |
|---|---|
| `unit/harness/test_protocol_rules.py` | 69 |
| `numerical/test_comparison_accuracy_range.py` | 33 |
| `unit/harness/test_comparison_runs.py` | 16 |
| `unit/harness/test_access_counts.py` | 15 |
| `boundary/test_harness_boundaries.py` | 7 |
| `integrity/test_harness_independence.py` | 4 |

**Added 2 December 2026:** tests for `wall_time_match_range` (rejected values, matched and not matched, inclusive ends, the version 1 file). The harness tests then numbered 125, all passing. The planted-bug check below was **not** repeated for this addition.

**First run:** one failure, the existing tracking integrity test, which did not allow the harness (see design §6).

**Planted bugs** (scratch copies that were git repositories; the unmodified copy passed; distinct failing test functions in the harness tests): no likelihoods counted 4; pilot counted as inference 2; table cells not counted 3; tuning not charged 5; Sobol silently rounded 2; not-run entry dropped 2; RMSE minimum at an end 2; RMSE maximum near the mean 2; width rule ignored 3; draft labelled approved 2; commit check skipped 4; reference midpoint used 3; calibration uses the main seed 2; report hash skipped 2. The listed "reference recorded first" form of one bug was **not planted**; only its midpoint form was. A test checks the recording order.

**One bug was caught by no test at first, and it was a serious one:** replacing the reference range with its **midpoint**, which treats a bounded reference as exact. Every test reference was so narrow that the midpoint looked identical to the range. Tests with a deliberately wide reference were added. Two other bugs (width rule, calibration seed) were first caught by one test each.

**Limits.** Access counts are instrumentation, checked against intercepted calls in these tests only. Running time and equal-time matching are not meaningfully tested: only the arithmetic from a calibrated rate is. Nothing here shows that any method is better than another.

# E7 Joint Term State and Exact Engine: Test Plan

| | |
|---|---|
| Status | Written before the E7 code. Results in §4 |
| Design | [../research/e7-exact-engine-implementation-plan.md](../research/e7-exact-engine-implementation-plan.md) |

All models are **synthetic**. Tolerances are internal: absolute 1e-12 unless stated.

## 1. Independent references

| Reference | How |
|---|---|
| **Brute-force enumeration** | Plain Python: every count of the three event types up to the same limits, and every combination of event payouts, with payments added and capped event by event |
| **Through E4** | The same enumeration, with payouts computed by E4's `portfolio_losses` from raw trigger values, so E4, E5 bins and E7 must agree |
| **One bond alone** | By superposition and thinning (F-D3), each bond's total is a compound Poisson with mean `own + shared` and a mixed payout distribution: computed with E5 |
| **Hand formulas** | The two models in the [worked example](../research/e7-worked-example.md); SYN-1 from the engine test plan |

## 2. Tests

| Area | Expected |
|---|---|
| Enumeration | Joint loss table and omitted mass match for several models, caps and limits, including zero rates, different caps and uneven limits |
| E4 chain | Severity bins → cover → term state matches the enumeration through E4 |
| Marginals | Each bond's total matches the single-bond compound Poisson |
| Hand cases | Worked example values for R1, R2, R3, R4, R5; SYN-1 gives 30, 0.02, 0.02, 2, 0.02 |
| Identities | F-M7a to F-M7g on every fixture, for several `T` |
| Truncation | A positive tail is never final; each longer computation lies inside the shorter one's bounds; bounds narrow; tiny tails stay positive |
| Dependence | With each bond's own distribution unchanged, R1 is unchanged while R2 and R5 rise with the shared rate |
| Shared payouts | Independent, same-amount and linked tables give different joint results and the same single-bond ones where their marginals agree |
| Second block | Adding blocks matches enumeration of pairs; order of capping; omitted masses combine; names, units and terms must match |
| Event payouts | A threshold inside a bin, or a payment below the first threshold, is rejected; non-additive covers rejected; zero-probability bins ignored |
| E3 | A truncated exact reference gives *not available*; a complete one (no random events) can be used |
| Inputs, labels, reproducibility, integrity | As in earlier steps; engines never import `accuracy` or `intervals`; `models` still imports only `core` |

**One planned edit to an existing test:** the file list in the E5 integrity test gains `term_state/joint_losses.py`.

## 3. Planted-bug check (one-off, scratch copy)

Each must fail at least two separate test functions: shared payouts swapped between bonds; shared events ignored; shared events paid to one bond only; overflow above the cap dropped; cap applied to the wrong bond; own limit used for the shared limit; omitted mass from one component only; omitted forced to 0; combined blocks ignore the first omitted mass; exceedance curve uses `>=`; exceedance upper bound ignores truncation; distribution of `L` wrong by one; non-additive cover accepted; bin straddling check removed; below-first-threshold check removed; synthetic uses "all"; hash ignores the shared payouts.

## 4. Results (30 November 2026)

| Suite | Result |
|---|---|
| Engine | **1,835 passed**: 1,636 earlier tests and 199 new E7 tests |
| Backend | 26 passed |
| Frontend | Type check and 29 tests passed; production build succeeded |

| E7 test file | Tests |
|---|---|
| `numerical/test_exact_numerical.py` | 89 |
| `unit/exact/test_exact_inputs.py` | 70 |
| `boundary/test_exact_boundaries.py` | 32 |
| `reproducibility/test_exact_reproducibility.py` | 3 |
| `integrity/test_engines_independence.py` | 5 |

The only edit to an existing test is the planned file list in the E5 integrity test. The first 169 tests of the E7 run (including that file's 5) passed first time. Three large-mean tests and 32 boundary tests were added afterwards. Because so much passed first time, the planted bugs are the evidence that the tests can fail.

**Planted bugs** (scratch copies; distinct failing test functions): shared payouts swapped 4; shared events ignored 9; shared pays one bond 9; overflow dropped 26; caps swapped 4; wrong limit for shared 3; omitted from one part 18; omitted forced to 0 21; first block's omitted ignored 3; curve uses `>=` 4; curve upper ignores truncation 3; distribution of `L` off by one 2; non-additive accepted 2; straddling bin accepted 2; payment below first bin accepted 2; synthetic uses "all" 2; hash ignores shared payouts 2. Counts exclude the large-mean tests.

The three bin-to-payout safeguards were first caught by only one test each. The added boundary tests check that whatever is accepted agrees with E4's own payout rules.

**What agreement shows, and what it does not.** Brute force, the E4 chain, the single-bond comparison and the hand formulas were all written by the same author from the same design. They show that the code does what the design says, in several independent ways. **They cannot show that the design matches the real contract or the ADB model.** The worked example is there for a person to check that.

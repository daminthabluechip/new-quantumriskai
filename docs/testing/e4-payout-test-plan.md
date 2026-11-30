# E4 Generic Payout and Portfolio Aggregation: Test Plan

| | |
|---|---|
| Status | Written before the E4 code. Results in §7 |
| Design | [../research/e4-payout-implementation-plan.md](../research/e4-payout-implementation-plan.md) |

All contracts, amounts and events are **synthetic**, in the testing currency `XTS`. None resembles an ADB value. All comparisons are **exact integers**: E4 has no tolerances.

## 1. Synthetic contract SYN-6

| Step | Threshold | Inclusivity | Amount |
|---|---|---|---|
| 1 | 5.0 | `>=` | 10 |
| 2 | 6.5 | `>` | 25 |
| 3 | 8.0 | `>=` | 40 |

Sub-limit 40 unless stated.

## 2. Boundaries

| Test | Expected |
|---|---|
| Each threshold `t`: the float just below, `t`, the float just above, under **both** inclusivity settings | Below pays the lower amount; above pays the new amount; at `t`, `>=` pays the new amount and `>` the lower |
| Integer triggers: `t − 1`, `t`, `t + 1` | The same |
| Very low and very high values | 0, and the top amount |
| No events | 0 |
| One event exactly at the sub-limit | The sub-limit |
| Several events whose sum is one below, equal to and one above the sub-limit | Sum, sub-limit, sub-limit |
| Single payout per term (E4-10): a second and third trigger | Pay nothing more |

## 3. Accumulation

Hand case, events in this order paying `0, 10, 40, 25, 10`, sub-limit 1000:

| Rule | Term payout |
|---|---|
| Sum | 85 |
| First 1 / 2 / 3 | 10 / 50 / 75 |
| Largest 1 / 2 / 3 | 40 / 65 / 75 |
| First or largest, `k` at least the number of paying events | 85 |

| Test | Expected |
|---|---|
| **Independent oracle** | A plain-Python implementation written in the test agrees on every event sequence of length 0 to 4 over all values around SYN-6's thresholds, for every rule, and on seeded random cases with many outcomes interleaved |
| Interleaved outcomes | Shuffling rows while keeping each outcome's own order changes nothing |
| Order | Reversing an outcome's events changes `FirstPayouts`, never the other rules |
| Very large amounts | Many events whose true sum exceeds the 64-bit range give the exact capped result |

## 4. Properties (exhaustive on small cases)

| Property | Expected |
|---|---|
| `0 <= payout <= sub-limit`, integer | All rules |
| Appending an event, or raising one value, never lowers the payout | Sum and Largest; First only with equal step amounts |
| **Counterexample** (design §4) | `FirstPayouts(1)` with unequal amounts: raising an earlier value lowers the payout. The test records this |

## 5. Contracts, events and portfolio

| Test | Expected |
|---|---|
| Rejected contracts | No steps; unordered or equal thresholds; decreasing or negative amounts; step above sub-limit; missing inclusivity or accumulation or combination rule; `k < 1`; non-finite thresholds; mixed money units; sub-limit or principal not positive; duplicate cover names |
| No defaults | The inclusivity, accumulation and combination arguments have no default |
| Rejected events | NaN, infinity, boolean, two-dimensional, mismatched lengths, outcome index outside `0 … n−1`, integers beyond 2^53 |
| Missing or extra event table; two bonds with the same name; different terms or units | Rejected |
| Combination rules | Sub-limits above the principal: rejected under the first rule, capped under the second |
| `L_i = P_i`, no transfer | Only when both covers are at their sub-limits |
| `L_i = P_i`, capped total | Can be reached with one cover below its sub-limit |
| `L = L1 + L2`; `0 <= L_i <= P_i` | Every outcome, including generated cases |
| Hand portfolio | Two bonds, two covers each, four outcomes, all values worked by hand, then passed through E2 per-outcome values |
| Labels | Synthetic if any input is synthetic, tested with all combinations; term, sources, version and input hash recorded; the hash changes with every kind of input |
| Reproducibility | Same result again and in a separate process; inputs and results immutable; changing the caller's arrays changes nothing |
| Integrity | `payout` imports only the standard library, NumPy, `core` and itself; no random numbers; no averaging; no probability type is used |

## 6. Planted-bug check (one-off, scratch copy)

Each must fail at least two separate test functions: `>=` and `>` swapped; amounts shifted by one step; sub-limit applied per event instead of to the total; sub-limit not applied; first-k counts non-paying events; largest-k takes the smallest; outcomes mixed together; outcomes without events dropped; principal cap not applied; the sub-limit sum check removed; synthetic flag uses "all" instead of "any"; input hash ignores events.

## 7. Results (30 November 2026)

| Suite | Result |
|---|---|
| Engine | **1,208 passed**: 1,007 earlier tests, unchanged, and 201 new E4 tests |
| Backend | 26 passed |
| Frontend | Type check and 29 tests passed; production build succeeded |

| E4 test file | Tests |
|---|---|
| `boundary/test_payout_boundaries.py` | 20 |
| `numerical/test_payout_oracle.py` | 76 |
| `unit/payout/test_payout_contracts_portfolio.py` | 95 |
| `reproducibility/test_payout_reproducibility.py` | 5 |
| `integrity/test_payout_independence.py` | 5 |

The first 195 tests passed on their first run, so the planted bugs below were the check that they can fail.

**Planted bugs** (scratch copies, E4 tests; number of distinct failing test functions): `>=`/`>` swapped 14; amounts shifted 15; sub-limit per event 7; sub-limit missing 7; first-k counts non-paying 5; largest takes smallest 4; outcomes mixed 6; empty outcomes dropped 20; principal cap missing 3; sub-limit sum check removed 2; synthetic uses "all" 2; hash ignores events 2; 64-bit guard removed 2.

At first the last four were each caught by only one test, and tests were added. One added overflow test used 5,000 large events: without the guard the wrapped total still exceeded the sub-limit, so it passed by chance. It now uses 4,096 events, whose wrapped total is exactly 0.

The oracle is a plain-Python version written by the same author from the same design. It checks the code against the design, **not** the design against any real contract. Property-based testing with Hypothesis was not used: it is not installed. The property tests enumerate small cases instead.

# E4 Generic Payout and Portfolio Aggregation: Implementation Plan

| | |
|---|---|
| Status | Written 30 November 2026. E4 was planned and built in one request. **The developer approved it, including the choices in §3, on 30 November 2026** |
| Depends on | E1, E2, E3 (committed in `ac6b74f`) |
| Test plan | [../testing/e4-payout-test-plan.md](../testing/e4-payout-test-plan.md) |

## 1. Scope

Components C3 (payout primitives) and C4 (portfolio aggregation) of the [engine plan](engine-implementation-plan.md), **generic only**.

**No ADB payout table, threshold, boundary rule, accumulation rule or amount is used or implied.** They are unknown (G02, G03, G06; MI-14 to MI-21). Nothing in E4 is an ADB reproduction.

E4 draws no random numbers, holds no probabilities and averages nothing. The backend is not connected.

## 2. Modules

Following the approved [project structure](../architecture/project-structure.md): portfolio aggregation is `payout/portfolio.py` (not the separate `portfolio/` folder the engine plan proposed), and `payout` imports only `core`.

| Module in `engine/src/quantumrisk/payout/` | Content |
|---|---|
| `steps.py` | `Inclusivity`, `Step`, `StepSchedule`: payout of **one event** (F-C1) |
| `accumulation.py` | Term payout of one cover from its events, then the sub-limit (F-C2) |
| `contracts.py` | `PerilCover`, `CombinationRule`, `BondTerms` |
| `events.py` | `PerilEvents`, `EventSet`: caller-supplied trigger values per outcome |
| `portfolio.py` | `portfolio_losses`: `L1`, `L2`, `L` per outcome (F-C4, F-C5) |

## 3. Choices made (approved with E4)

**Every rule that is unknown for ADB is a required argument with no default.**

| ID | Choice | Reason |
|---|---|---|
| E4-1 | A trigger value pays the amount of the **highest threshold it passes**, or 0. Thresholds strictly increase; amounts never decrease | F-C1 |
| E4-2 | Boundary inclusivity is set **on every step**: `AT_OR_ABOVE` (`>=`) or `ABOVE` (`>`) | Unknown (MI-15), and it may differ between thresholds |
| E4-3 | Three accumulation rules: `SumOfPayouts`; `FirstPayouts(k)` (the first `k` paying events in the supplied order); `LargestPayouts(k)` (the `k` largest) | The real rule is unknown (G03). These are candidates, not a claim that ADB uses one of them |
| E4-4 | A **paying event** is one with payout above 0. An event that pays nothing uses none of the `k` places | Needed to define `FirstPayouts` |
| E4-5 | An "incremental step-up" that pays each rise above the highest earlier payout has the same total as `LargestPayouts(1)`, so it has no separate rule | The rises add up to the largest payout. **Other meanings of "step-up" are not covered** |
| E4-6 | The sub-limit is applied **after** accumulation: `min(total, sub-limit)`. A step above its sub-limit is rejected | F-C2; engine test plan C3 |
| E4-7 | Two combination rules: `SUBLIMITS_WITHIN_PRINCIPAL` (sub-limits must add up to at most the principal) and `TOTAL_CAPPED_AT_PRINCIPAL` (bond loss is `min(sum, principal)`) | Covers both readings in engine test plan C4 (MI-20). The caller must choose |
| E4-8 | "Attachment" is the first step's threshold. **No excess-of-loss deductible (`loss − attachment`) is implemented** | No document defines one, and MI-16 is open |
| E4-9 | The contract term is recorded and must be identical on both bonds and the events. **E4 cannot check that events fall inside it**, or that their order is the order in time | Events carry no dates |
| E4-10 | A single payout per term is written as one step with `FirstPayouts(1)` | F-C3 needs no special code. It is a [DERIVED] reading to confirm (MI-08) |
| E4-11 | A result is labelled synthetic if **any** input is synthetic | A mixed result must not look real |
| E4-12 | Every cover of every bond needs an event table, even an empty one. A missing table is an error | A forgotten table must not silently mean "no events" |

## 4. A finding about the payout invariant

The [mathematical requirements](mathematical-requirements.md) §5.2 list, as [DERIVED; confirm]: *payout does not decrease when events are added or severity rises.* This is **not true for every candidate rule**:

| Rule | Never decreases? |
|---|---|
| `SumOfPayouts`, `LargestPayouts(k)` | Yes |
| `FirstPayouts(k)`, all steps paying the same amount | Yes |
| `FirstPayouts(k)`, different amounts | **No.** If an earlier event rises from paying nothing to paying a small amount, it takes a place from a later, larger one. The same happens if a small event is inserted earlier |

Whether ADB's rule satisfies the invariant must be confirmed with MI-17. The engine does not impose it.

## 5. Not built

Reset rules, aggregate deductibles, reinstatements, interpolated or pro-rata payouts, exposure weighting, currency conversion, correlated events, event generation, probability distributions of term states (E7), and any contract file format.

## 6. Connecting to E2

`payout` may not import `analytics`. The caller passes `result.names`, `losses_first`, `losses_second` and `unit` to E2's `LossOutcomes`. These are per-outcome values only. **They are not probabilities or risk estimates**, and E2's `LossOutcomes` does not carry the synthetic flag: keep the `PortfolioResult` with them.

## 7. Implementation record (30 November 2026)

**E4 is implemented and was approved on 30 November 2026.**

- The five modules in §2 were added. Nothing was installed. No existing engine behaviour changed; only the package description in `quantumrisk/__init__.py` was edited.
- `payout` imports only the standard library, NumPy and `core`; a test enforces this.
- Principals are limited to 2^52 counts, so that two of them meet E2's limit of 2^53.
- Large totals are added with exact Python integers whenever a 64-bit sum could wrap around. That path is a plain loop and is slower.
- **Runtime and memory were not measured.**

Results: [test plan §7](../testing/e4-payout-test-plan.md).

# E7 Joint Term State and Exact Engine: Implementation Plan

| | |
|---|---|
| Status | Written 30 November 2026. E7 was planned and built in one request. **The developer approved it, including the choices in §4, on 1 December 2026.** Approval does not confirm any of it as the ADB model |
| Depends on | E1 to E6 (E6 committed in `d7af0d6`) |
| Formulas | [formula reference](mathematical-formula-reference.md): F-D5, F-E1, F-H7, F-M7a to F-M7g |
| Test plan | [../testing/e7-exact-engine-test-plan.md](../testing/e7-exact-engine-test-plan.md) |
| **Review this first** | [Worked example](e7-worked-example.md): checkable by hand |

## 1. What E7 is, and what it is not

E7 is the first step that turns an **event model** into the five risk targets. It works for **synthetic, candidate models only**.

**It is not an ADB reproduction.** The ADB "capped term-state convolution" is undefined (MI-22, MI-23), as are the accumulation rule (MI-17), the shared structure (MI-09 to MI-13), the payout terms and every parameter. A believable number from this engine says nothing about ADB.

## 2. How one scenario works

1. Events follow the E6 common-shock model: own events for bond A, own events for bond B, and shared events.
2. An own event pays its bond an amount drawn from that bond's **per-event payout distribution**.
3. A shared event pays **both** bonds, using a **joint** distribution of the two payouts. The caller must supply it (independent payouts, the same payout, or any other table).
4. Each bond's payments from these events are **added** over the term, then capped. This is F-D5.
5. A second, **independent** block of losses (for example a precipitation payout) may be added, again capped. It is supplied as a joint table of the two bonds' losses.
6. E2 evaluates R1 to R5 on the resulting joint loss table (F-E1).

All event amounts, shared and own, are independent of each other and of the counts.

## 3. Modules

| Module | Content | May import |
|---|---|---|
| `models/term_state/joint_losses.py` | Shared-event payouts; additive common-shock term state (F-D5); wrapping a supplied block; adding two independent blocks | `core`, `models` |
| `engines/classical/event_payouts.py` | Per-event payout distribution from E5 severity bins and an E4 cover | `core`, `models`, `payout` |
| `engines/classical/exact.py` | E2 targets, distribution of `L`, exceedance curve, truncation bound | the above and E2 |

`joint_losses` is imported by its full name, because exporting it from `term_state/__init__.py` would create an import cycle with E5.

**Difference from the project structure:** its dependency table lets engines import `analytics.targets`. E2 was built as several modules, so `exact.py` also imports `analytics.inputs`, `.expectation` and `.results`. It never imports `.accuracy` or `.intervals`.

## 4. Choices made (approved with E7)

| ID | Choice | Reason |
|---|---|---|
| E7-1 | **Additive accumulation only.** A cover using `FirstPayouts` or `LargestPayouts` is rejected | F-D5 is valid only for addition. No formula for the others is in the reference |
| E7-2 | Shared-event payouts have **no default** form | Unknown (MI-11) |
| E7-3 | Three event-count limits, all required. The omitted mass is `1 − Π(1 − tail)`, built without subtracting from 1 | MI-23 is unknown. A positive tail stays positive |
| E7-4 | Order of capping: each block at its own cap (for example a sub-limit), then the sum of blocks at the final cap (for example the principal) | Matches E4. Whether ADB caps in this order is unknown (MI-20, MI-22) |
| E7-5 | Adding a second block **assumes** it is independent of the first. This is recorded on the result and cannot be checked | Precipitation dependence is unknown (MI-13) |
| E7-6 | Every payout must be labelled `money counts of <unit>`, matching the caps | Stops severity values or other quantities being added as money |
| E7-7 | A severity bin must pay **one** amount throughout, and nothing below the curve's first threshold may pay | Otherwise the bins cannot say what is paid |
| E7-8 | Bond caps may be below the principal. Exhaustion (R5) is then 0 | A cover can have a sub-limit below the principal |
| E7-9 | Size limits: 250,000 grid cells and 2 × 10⁹ cell updates per step | Bounds memory and run time |
| E7-10 | The shared `Estimator` interface is **not** defined yet. The exact engine takes no budget or seed. The interface belongs with the first sampler (E8) | `PROJECT_RULES.md` requires it for estimators; this engine is the reference |

## 5. Two consequences to decide before E8

1. **Exact references are usually "bounded", so E3's accuracy measures do not run on them.** Poisson counts are cut off, so some probability is always missing, E2 reports bounds, and E3 accepts only final results (the R1 fix). E3 was **not** changed. Before samplers can be scored, a decision is needed: for example, accuracy against a bounded reference reported as a range, which E3 deliberately removed.
2. **No evaluation counting.** The engine builds the distribution by convolution and never calls a `ProbabilityModel`, so `QueryCounter` records nothing. What counts as a query is undecided (MI-42). It must be settled before any comparison of effort.

## 6. Implementation record (30 November 2026)

**E7 is implemented and was approved on 1 December 2026.**

- The modules in §3 were added. Nothing was installed. No existing engine behaviour changed; only the package description in `quantumrisk/__init__.py` was edited.
- The exceedance curve is provided by the exact engine (`exact.py`), not by a separate `analytics/curves.py`.
- Cases with event means up to 200 and a 151 × 151 grid with independent shared payouts each ran in under one second on the development machine. **The largest allowed grids and memory use were not measured.**

Results: [test plan §4](../testing/e7-exact-engine-test-plan.md).

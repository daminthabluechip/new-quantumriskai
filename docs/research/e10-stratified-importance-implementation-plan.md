# E10 Stratified and Importance Sampling: Implementation Plan

| | |
|---|---|
| Status | Written 1 December 2026. E10 was planned and built in one request. **The developer approved it, including the choices in §5, on 1 December 2026** |
| Depends on | E1 to E9 (E9 committed in `11a9ce4`) |
| Formulas | [formula reference](mathematical-formula-reference.md): F-S4 to F-S7, F-S9, F-S10, F-U4, F-U5 |
| Test plan | [../testing/e10-stratified-importance-test-plan.md](../testing/e10-stratified-importance-test-plan.md) |

## 1. Scope

Two variance-reduction estimators for R1 to R5 on **candidate, synthetic** models. **No claim that either is better than Monte Carlo**: either can be much **worse** with a poor choice of strata or proposal, and comparisons need rules that are undecided. Nothing reproduces ADB.

**Not built:** self-normalised importance sampling (F-S8), automatic choice of proposal or strata.

## 2. Stratified sampling

`estimate = Σ_h W_h · (mean of the draws in stratum h)` (F-S4), with **exact** weights `W_h`.

| Stratification | Strata | Weights |
|---|---|---|
| `CountStrata(kind, top)`, for a shock model | one event count (shared, first or second) equal to 0, 1, …, `top − 1`, and `top or more` | Poisson probabilities and the exact tail. Draws in the last stratum are **not** capped |
| `CellStrata(labels)`, for a complete table | cells grouped by a label the caller gives each cell | sums of the table's probabilities |

**Allocation.** `PROPORTIONAL` (to `W_h`) or `NEYMAN` (to `W_h σ_h`, F-S5, for **one named target**). Every stratum with `W_h > 0` gets at least the stated minimum (at least 2). Neyman uses a pilot; **pilot draws count against the budget and are then thrown away**, so the final estimate does not reuse data that chose the allocation. If the pilot sees no variation in any stratum, the allocation **falls back to proportional and the result says so**. This is decided in advance here, and never silent.

## 3. Importance sampling

`estimate = (1/n) Σ f(X_k) w_k`, with `X_k` drawn from a **defensive mixture** `q_α = α p + (1 − α) q` (F-S6, F-S9) and `w = p / q_α`. Only this **unbiased** form is built; the result records it.

The proposal `q` is **a second sampler of the same kind** as the model `p`:

| Model | Proposal may change | Must keep |
|---|---|---|
| Complete table | cell probabilities | the same grid |
| Shock model | event rates and payout probabilities | names, caps, unit, term, the same payout values; a rate or payout is zero in `q` exactly when it is zero in `p` |

For the shock model the weight uses the likelihood of the **whole history** (every count and every payout), computed in logarithms.

If `α > 0` then `w ≤ 1/α`. With `α = 0` (tables only allowed to omit cells that no target needs) weights have no stated bound. For a table with `α = 0`, a proposal that is zero where `f·p ≠ 0` is **rejected**, naming the target.

**Diagnostics:** effective sample size (F-S10), largest and mean weight. **A good effective sample size does not show that a rare target is accurate.**

## 4. Uncertainty

| Result | Standard error | Interval |
|---|---|---|
| One stratified run | F-S4 with sample variances | **none** (a stratified single-run interval formula was not verified in E3) |
| One importance run, `α > 0` | F-S7 | E3 bounded-support interval with `B = s_f / α`: a **guaranteed** bound, also with no hits |
| One importance run, `α = 0` | F-S7 | none (weights have no bound) |
| Two or more independent runs | from the runs | E3 replicate Student-t interval (F-U4) |

**With no hits, a stratified run, or replicates that all give 0, have no interval.** The guaranteed importance bound with a small `α` can be very wide. Binomial intervals are **never** used for weighted or stratified estimates.

## 5. Choices made (approved with E10)

| ID | Choice |
|---|---|
| E10-1 | Strata, allocation, minimum, Neyman target, pilot size, proposal and `α` are all required, with no default |
| E10-2 | Allocation: strata whose share would fall below the minimum get the minimum; the rest is shared in proportion, rounded by largest remainder. With minimums binding, allocation is no longer exactly proportional, so F-S4's "never worse than Monte Carlo" does not strictly apply |
| E10-3 | `proposal_tuning_samples` is required: **the caller declares** how many draws were spent choosing the proposal. It is recorded, not checked |
| E10-4 | Streams are keyed `("stratified", replicate)` and `("importance", replicate)` |
| E10-5 | One run uses one allocation or proposal for all five targets. A proposal or allocation that suits one target may be poor for another |
| E10-6 | **E8's shock sampler is restructured** so that E10 can fix a count and see each history. E8's output must stay identical bit for bit |
| E10-7 | New modules are in `engines/classical/`. The proposed `engines/common/` layout was never approved, and is not used |

## 6. Still undecided

What counts as a query (MI-42); accuracy against bounded references; statistical limits (MI-48: proposed, not explicitly approved); run manifests (**not built**: results are not manifested runs).

## 7. Implementation record (1 December 2026)

**E10 is implemented and was approved on 1 December 2026.** The approval did not mention the statistical limits, so they remain **not explicitly approved**.

- `stratified.py`, `importance.py` and `replicates.py` were added. Nothing was installed.
- **E8 restructure (E10-6):** `ShockLossSampler.sample` now calls a new `draw` method. A SHA-256 fingerprint of E8 samples and one E8 result, taken before the change, is identical after it, both right after the change and after all E10 work.
- Existing tests: only the planned edit to the E7 integrity test.
- **Important limitation found:** see test plan §5. A poor proposal can report an error far too small while the diagnostics look healthy. The engine does **not** detect this.
- Runtime and memory were not measured.

Results: [test plan §5](../testing/e10-stratified-importance-test-plan.md).

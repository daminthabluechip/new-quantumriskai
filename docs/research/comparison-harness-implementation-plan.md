# Comparison Rules and Comparison Tool: Implementation Plan

| | |
|---|---|
| Status | Written 1 December 2026. The developer asked for this to be planned **and** built in one request, **without adopting the recommended rules**. The tool's design choices (§5) are open for review. **No comparison rule is approved** |
| Roadmap | Increments 0a.10 (harness skeleton) and, in part, 1.1 and 1.7 |
| Gaps | G13 (what a query is) and G14 (budgets, replicates, level): **still open** |
| Test plan | [../testing/comparison-harness-test-plan.md](../testing/comparison-harness-test-plan.md) |

## 1. Principle: the tool decides nothing

Every comparison rule is read from a **rules file** (the protocol). Nothing has a default. The only rules file provided is a **DRAFT** holding recommendations. A report made under a draft is labelled **EXPLORATORY**, and is not evidence for any claim.

A protocol can be marked `approved` only with a date and note, and the tool then also requires the file to be **committed and unchanged**, with **no uncommitted changes** anywhere: the rules must be fixed before the results. **Only the developer may mark a protocol approved.**

## 2. A defect fixed first: model access was not counted

`CLAUDE.md` requires all access to the probability model to be counted. **No sampler did this.** Every sampling run reported 0 evaluations, including importance sampling, which computes two likelihoods for every history it draws. The zero meant only that the counted interface was never called.

Each run now reports a `ModelAccess` record, split into training and inference:

| Count | Meaning |
|---|---|
| `histories_drawn` | simulated histories (or table draws) |
| `model_probabilities_computed` | complete histories whose probability under the model was computed, repeats included |
| `proposal_probabilities_computed` | the same under the proposal |
| `full_table_cells_read` | cells of complete joint tables read as a whole |
| `stratum_weights_computed` | exact stratum probabilities computed |

**Limit: this is instrumentation inside the estimators, not a barrier.** Unlike E1's `CountingProbabilityModel`, nothing prevents new code from reading a model without counting. Tests compare the reported counts with independently observed calls. A shock history has a variable number of events, so it does not fit E1's fixed state space.

**Not counted:** reading the small per-event payout and rate tables of an event model, and whatever the caller did to choose a proposal (only the caller's **declared** number is recorded).

## 3. Draft recommendations (NOT approved)

| Rule | Draft value | Why |
|---|---|---|
| Query | one complete history whose probability is computed, each model counted separately | Matches what is calculated |
| Budgets | equal numbers of simulations **and** equal running time | Specification §5.4 asks for equal-query and equal-time comparisons |
| Tuning | the declared tuning draws are charged to **every** replicate | Each replicate is a complete use of the method. This is harsh on tuned methods |
| Replicates, budget sizes, level | in the draft file | **Placeholders chosen to run quickly**, not a study design |
| Accuracy | errors as a lowest-to-highest **range**; usable only if the reference width is at most 1% of the smallest RMSE | 1% is a suggestion |

**Equal-query matching is not implemented.** Monte Carlo, Sobol and stratified sampling compute no history probabilities under this draft definition, so they cannot be matched on queries. Simulations are matched, and queries are **reported** beside them. This does **not** fully meet specification §5.4.

## 4. Accuracy against a bounded reference

For a true value `θ` known only to lie in `[L, U]`, with replicate estimates `e_r`:

* bias lies in `[mean − U, mean − L]`;
* `RMSE(θ) = √(mean (e_r − θ)²)` is smallest at `θ = mean` moved into `[L, U]`, and largest at the end farther from the mean. **One `θ` applies to all replicates.**

**This differs from E3**, which refuses any bounded reference (the R1 fix). E3 is **unchanged**. Only the comparison tool computes ranges, never a single error from a bounded reference, and it marks them `reference_too_wide` when they fail the width rule.

## 5. Design choices (open for review)

| ID | Choice |
|---|---|
| H-1 | `harness/` only: no engine module imports it. It runs every method through **run records**, each in its own process |
| H-2 | The reference is the exact engine, recorded **after** all method runs. Estimators never receive it |
| H-3 | Uncertainty is treated the same way for every method: the replicate interval across runs |
| H-4 | A method that cannot meet a budget (for example Sobol without a power of two, or tuning above the budget) is listed as **not run**, with the reason. Budgets are never silently changed |
| H-5 | Equal time: a **recorded calibration run** with a separate seed sets the number of draws; the achieved time is reported. **No tolerance is defined.** Sobol gets the largest power of two |
| H-6 | **No ranking and no winner** is produced |
| H-7 | Only synthetic inputs, as for run records |

## 6. Implementation record (1 December 2026)

**Implemented; awaits review. No comparison rule is approved. Not committed.**

- Added: `ModelAccess` in `core`; access counts in the five estimators' results and the run records (manifest **version 2**; version 1 records still load and replay); the `harness/` package; a **draft** protocol and an example study. Nothing was installed.
- E8 output is bit for bit identical. A run record made before the change replays identically.
- **Run-record timing changed:** engine libraries are now loaded before timing starts. Times in older records include library loading and are not comparable.
- **One existing test was edited, which the test plan did not list:** the tracking integrity test now allows `harness` (as well as `tracking`) to import `tracking`.

**Three defects found by running the example, before the tests were written:**
1. A bounded reference was labelled **exact** because its bounds were equal in floating point. Exactness now comes only from E2's status.
2. Draws were shown per run but queries as totals over all runs. Both are now per run.
3. Timing included loading Python libraries, so 4,096 and 65,536 draws seemed to take the same time, and the time calibration was badly wrong.

**Equal time remains unreliable.** One calibration run gave 15% to 137% of the budget, so a second calibration at the predicted size was added. Three later comparisons on the development computer still used **37% to 167%** of a 0.25 s budget, varying between identical runs. The cause was not isolated (other programs were running). No tolerance is defined. **Do not draw conclusions from equal-time results as they are.**

Results: [test plan §3](../testing/comparison-harness-test-plan.md).

## 7. Addition: time-matching range and rules version 1 (2 December 2026)

- The protocol has a new **required** key, `wall_time_match_range` (`[low, high]` with `0 < low <= 1 <= high`; `null` when there are no time budgets). Each time-budget entry is marked **matched** only if the used share of the budget lies inside it, ends included. This replaces "no tolerance is defined" in H-5 and §6: the **tool** still defines none; the rules file must.
- [Rules, version 1](comparison-rules-v1.md) and `engine/examples/comparison_protocol_v1.json` propose 80% to 125% and the other values. They were chosen by Claude under delegation and **approved on 2 December 2026** on the developer's instruction.
- The version 1 rules have not been used for any comparison. A range does not make timing more reliable; it only marks results that missed.

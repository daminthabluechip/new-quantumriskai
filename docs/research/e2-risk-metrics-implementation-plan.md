# E2 Risk Metrics: Implementation Plan

| | |
|---|---|
| Status | **Approved with final decisions on 27 November 2026 (revision 2). H1 fix on 30 November 2026** changes §6.3, §7, §8 and §9.1; see §14.4 |
| Depends on | E1 engine core (approved as complete) |
| Test plan | [../testing/e2-risk-metrics-test-plan.md](../testing/e2-risk-metrics-test-plan.md) |
| Inputs reviewed | `engine/src/quantumrisk/core/`, [engine-implementation-plan.md](engine-implementation-plan.md), [mathematical-formula-reference.md](mathematical-formula-reference.md), [mathematical-engine-test-plan.md](../testing/mathematical-engine-test-plan.md), [missing-research-inputs.md](missing-research-inputs.md), the product specification (concept v1.0) |

## Approved final decisions

| ID | Decision (final) | Where |
|---|---|---|
| E2-1 | The module is **`analytics/`**, following the approved [project structure](../architecture/project-structure.md). This replaces the `metrics/` name used in revision 1 and in the engine implementation plan | §4 |
| E2-2 | Sample averaging stays in the later sampling stages. E2 gives per-outcome values only for samples | §6.2 |
| E2-3 | Incomplete distributions give lower and upper bounds. Missing probability is **never** rescaled or normalised | §8 |
| E2-4 | **Engine validation rule:** losses outside `0 … bond principal` are rejected, including grid outcomes with zero probability | §7.1 |
| E2-5 | **One shared optional threshold `T`** for both exceedance and stop-loss, as in the specification's definitions. Separate thresholds are not offered unless an authoritative specification later requires them. If `T` is missing, **both** are marked not computed | §3, §5.4, §7.3 |
| E2-6 | Identical money units are required; no automatic conversion | §7.4 |
| E2-7 | Every distribution requires `source`, a `synthetic` flag and the contract `term` | §5.2 |

**Changes from revision 1:**
- the `Thresholds` type with two fields is removed
- the single-target functions `exceedance` and `stop_loss` now return `NOT_COMPUTED` for a missing `T`. Revision 1 made this an error; E2-5 says a missing `T` means not computed
- `EVALUATED` is now defined by whether omitted mass *can* change the answer, not by `lower == upper` in floating point (§9.1)

## Labels

| Label | Meaning |
|---|---|
| **[SPEC]** | Explicitly in the specification |
| **[DERIVED]** | Follows from the specification; should be confirmed |
| **[GENERIC]** | Generic mathematical or software implementation. Not a claim about ADB's model |
| **[ADB]** | Needs official ADB material |

---

## 1. Scope

**In scope:**
- the five risk targets of specification §4
- the input and result types they need
- validation
- evaluation on a finite joint loss distribution, including incomplete (truncated) distributions
- per-outcome target values

**Out of scope:**

| Item | Belongs to |
|---|---|
| Confidence intervals, standard errors, replicate statistics | E3 |
| Averaging of samples, including weighted (importance) averaging | The sampler steps, E8 to E10 |
| Payout, portfolio aggregation from contracts | E4 |
| Hazard, dependence, term-state construction | E5 to E7 |
| Exceedance curve as an output (spec §3 "risk curves") | Later; R3 can be evaluated at any threshold |
| More than two bonds | Not defined (see §11) |
| Connecting the backend to the engine | A later, separately approved step |
| ADB configuration | E11 |

---

## 2. The five targets

### 2.1 Definitions [SPEC §4]

Reproduced exactly from the specification.

| ID | Key | Name | Definition |
|---|---|---|---|
| R1 | `expected_loss` | Expected principal loss | `E[L]` |
| R2 | `joint_attachment` | Joint attachment probability | `P(L1 > 0 and L2 > 0)` |
| R3 | `exceedance` | Portfolio exceedance probability | `P(L > T)` |
| R4 | `stop_loss` | Expected stop-loss | `E[max(L − T, 0)]` |
| R5 | `both_exhausted` | Both bonds exhausted | `P(L1 = P1 and L2 = P2)` |

- [SPEC §5.1] `L = Σ_i c_i(X)`, and the targets are expectations of functions of the payouts.
- [DERIVED] For two bonds, `L = L1 + L2`.

### 2.2 Per-outcome form [DERIVED from §2.1]

For one outcome with integer losses `l1`, `l2` (counts of one money unit) and `l = l1 + l2`:

| ID | `f(l1, l2)` | Type |
|---|---|---|
| R1 | `l` | integer amount |
| R2 | `1 if (l1 > 0 and l2 > 0) else 0` | indicator |
| R3 | `1 if l > T else 0` | indicator |
| R4 | `max(l − T, 0)` | integer amount |
| R5 | `1 if (l1 == P1 and l2 == P2) else 0` | indicator |

All comparisons are exact integer comparisons. The inequality in R3 is **strict**, and R5 is exact equality, both as written in the specification.

### 2.3 Evaluation on a finite distribution [GENERIC]

Given atoms `k` with losses `(l1_k, l2_k)` and probabilities `p_k`:

`θ_f = Σ_k p_k · f(l1_k, l2_k)`

This is the standard expectation over a finite distribution (formula reference F-E1). The specification does not prescribe an algorithm.

**What E2 does not claim:**
- An E2 result is correct **for the distribution supplied to it**. E2 cannot tell whether that distribution is a correct model of anything.
- How ADB builds its distribution (compound Poisson, shared shocks, capped term-state convolution) is [ADB] and outside E2.

---

## 3. Per-target specification

Common to all five:
- **Inputs:** a loss distribution (§5.2) and the two bonds with their principals (§5.1).
- **Validation:** the common rules in §7.1.

| | R1 Expected principal loss | R2 Joint attachment | R3 Exceedance | R4 Stop-loss | R5 Both exhausted |
|---|---|---|---|---|---|
| Extra input | — | — | Shared threshold `T` | Shared threshold `T` | — |
| Uses principals in the formula | No (validation only) | No (validation only) | No (validation only) | No (validation only) | **Yes** |
| Output quantity | Expected amount, in counts of the money unit | Probability | Probability | Expected amount | Probability |
| Range [DERIVED] | `[0, P1+P2]` | `[0, 1]` | `[0, 1]` | `[0, max(P1+P2−T, 0)]` | `[0, 1]` |
| If `T` missing | n/a | n/a | `NOT_COMPUTED` | `NOT_COMPUTED` | n/a |
| Business meaning [SPEC §4] | Expected contract loss over a specified term | Likelihood both countries have payouts | Likelihood total loss exceeds a chosen threshold | Expected amount above the threshold | Very rare maximum-loss joint event |

**One threshold (E2-5).** The specification writes the same `T` in R3 and R4, and E2 takes exactly one optional `T`. Its value for ADB is unknown (MI-26).

**Why the joint distribution is required [GENERIC]:** R2 and R5 depend on how `L1` and `L2` occur together. They cannot be computed from the two marginal distributions. E2 therefore accepts only a **joint** distribution of `(L1, L2)` and never builds one from marginals, because that would silently assume independence.

---

## 4. Module design [GENERIC]

Following the approved project structure (E2-1):

```text
engine/src/quantumrisk/analytics/
  __init__.py       public API
  inputs.py         Bond, BondPair, LossDistribution, LossOutcomes, threshold validation
  targets.py        TargetId, target definitions, per-outcome values (section 2.2)
  results.py        ResultStatus, MetricResult, MetricsReport
  expectation.py    evaluation on a finite distribution, with bounds (sections 2.3, 8)
```

`intervals.py` and `accuracy.py` (E3) and `curves.py` (later), which the project structure also lists, are **not** created.

| Rule | Detail |
|---|---|
| May import | Standard library, NumPy, `quantumrisk.core`, other `analytics` modules, and the package version |
| Must not import | FastAPI, Pydantic, SQLAlchemy, backend code, any later engine layer, reference fixtures |
| Randomness | None |
| State | None; all functions are pure |
| Errors | Reuses `EngineValidationError` and `UnitMismatchError`; no new exception classes |
| E1 changes | None to `core/`. Only the package docstring in `quantumrisk/__init__.py` |

---

## 5. Input types [GENERIC]

All are frozen dataclasses. Every one validates on construction.

### 5.1 `Bond` and `BondPair`

| Field | Type | Rule |
|---|---|---|
| `Bond.name` | `str` | Non-empty identifier |
| `Bond.principal` | `Money` | Strictly positive. Needed for R5, and for the identity `R5 ≤ R2`, which requires positive principals |
| `BondPair.first`, `BondPair.second` | `Bond` | Distinct names; identical `MoneyUnit`; `P1 + P2 ≤ 2⁵³` counts |

- Principals are **inputs**. No principal value is built into the engine. The specification's benchmark fixture values would enter only through an ADB configuration at E11.
- The `2⁵³` limit guarantees that every loss converts to float64 without rounding and that `l1 + l2` cannot overflow int64. 2⁵³ counts is about 9 × 10¹⁵.

### 5.2 `LossDistribution`

| Field | Type | Rule |
|---|---|---|
| `joint` | `core.JointPMF` | Exactly two axes. Axis supports are loss **counts**. Axis names must equal the two bond names |
| `unit` | `MoneyUnit` | Unit of the axis counts. Must be identical to the principals' unit |
| `term` | `core.Duration` | **Required** (E2-7). The term over which losses accumulate; R1 is "over a specified term" [SPEC §4] |
| `source` | `str` | **Required** (E2-7). Where the distribution came from (labelling [SPEC §13]) |
| `synthetic` | `bool` | **Required**, no default (E2-7; [SPEC §7, §13]) |

- **Bonds are matched to axes by name, never by position.** With unequal principals, a swapped axis would silently change R5.
- E1's `JointPMF` already enforces: probabilities finite and within [0, 1]; supports integer and strictly increasing; probabilities plus omitted mass equal to 1 within tolerance.
- `term` is provenance only. E2 cannot verify that the probabilities really describe that term.

### 5.3 `LossOutcomes` (for per-outcome values)

| Field | Type | Rule |
|---|---|---|
| `names` | two names | Must match the bond names |
| `losses_first`, `losses_second` | int64 arrays | One-dimensional, equal length, non-empty. Range `[0, P_i]` is checked against the bonds at evaluation |
| `unit` | `MoneyUnit` | Identical to the principals' unit |

`LossOutcomes` is a list of outcomes, not a distribution, so E2-7's provenance fields do not apply to it.

### 5.4 Threshold

`threshold: Money | None` (E2-5).

- `None` means **missing**. It is the only default; **no numeric default exists anywhere**.
- When given: a `Money` in the same unit as the principals, and `≥ 0`.

---

## 6. Interfaces and calculation specification [GENERIC]

```python
expected_loss(dist, bonds) -> MetricResult
joint_attachment(dist, bonds) -> MetricResult
exceedance(dist, bonds, threshold=None) -> MetricResult     # None -> NOT_COMPUTED
stop_loss(dist, bonds, threshold=None) -> MetricResult      # None -> NOT_COMPUTED
both_exhausted(dist, bonds) -> MetricResult

evaluate_distribution(dist, bonds, threshold=None) -> MetricsReport    # all five
evaluate_pointwise(outcomes, bonds, threshold=None) -> PointwiseValues # no averaging
```

### 6.1 Steps for a finite distribution

1. Validate the bonds, the distribution and the threshold (§7).
2. Match the two axes to the two bonds by name. Build integer grids `l1`, `l2` and `l = l1 + l2`.
3. For each target, compute `f` on the grid with integer arithmetic (§2.2).
4. Compute the represented value `v`:
   - probability targets: `v = math.fsum(p_k for atoms where f = 1)`
   - amount targets: `v = math.fsum(p_k · float(f_k))`
5. Apply the incomplete-distribution rules (§8) to get `lower` and `upper`.
6. Apply the rounding rule (§6.3) and build the `MetricResult`.

### 6.2 `evaluate_pointwise` (E2-2)

- It returns, for each outcome, `l` (R1), boolean arrays for R2, R3 and R5, and the integer excess for R4.
- With a missing `T`, R3 and R4 are returned as **absent**, with the reason. They are not returned as `False` or zeros.
- It uses the same formulas as the distribution evaluation.
- It does **no averaging**. The later sampling stages decide how to average and how to quantify uncertainty, because that differs between estimators and every sampled estimate must carry its uncertainty (E3).

### 6.3 Numerical rules

| Topic | Rule |
|---|---|
| Loss arithmetic | Exact int64 |
| Summation | `math.fsum`, so the result does not depend on summation order |
| Amount accuracy | All terms are non-negative and each loss is exact in float64, so the relative rounding error is a few units of 2⁻⁵³ |
| Rounding above a limit | A table may total very slightly above 1. A value above its limit (1, or `P1+P2`, or `max(P1+P2−T, 0)`) is set to the limit if the excess is within `(1e-12 + 4·machine epsilon)`, taken relative to the limit for amounts. A larger excess raises an error. This limit is **fixed in E2** and does not follow the `JointPMF`'s own tolerance (H1) |
| Bounds | Mathematically valid in exact arithmetic. They are **not** interval arithmetic and do not enclose floating-point rounding |

---

## 7. Validation rules

### 7.1 Engine validation rules: invalid input raises an error; nothing is repaired

| Case | Result |
|---|---|
| Not a two-axis `JointPMF` | `EngineValidationError` |
| Axis names differ from the bond names, or the bond names are equal | `EngineValidationError` |
| **Loss rule (E2-4):** any loss support value `< 0` or `> P_i`, **even where every probability for it is zero** | `EngineValidationError` |
| Principal zero or negative | `EngineValidationError` |
| `P1 + P2 > 2⁵³` counts | `EngineValidationError` |
| Probabilities plus omitted mass differ from 1 beyond the object's tolerance; NaN; outside [0, 1] | Already rejected by E1 `JointPMF`. **E2 does not rely on that tolerance**, which can be set as loose as 1e-3 |
| Listed probabilities **alone** sum to more than 1 by more than 1e-12, even if the object's tolerance allows it or some mass is declared omitted (H1) | `EngineValidationError` |
| `synthetic` not a `bool`; empty `source`; `term` not a `Duration` | `EngineValidationError` |
| Pointwise arrays: different lengths, empty, not integer, not one-dimensional, out of range | `EngineValidationError` |

The loss rule is an **engine validation rule** (E2-4). It is [DERIVED]: `L_i` is the loss of bond `i`'s principal `P_i`. How bond loss is formed in the ADB case is still MI-20.

### 7.2 Missing values

| Missing item | Handling |
|---|---|
| Principal, unit, distribution, `term`, `source`, `synthetic` | Required. Construction fails |
| `T` | R3 **and** R4 are `NOT_COMPUTED` with the reason "threshold T not supplied (MI-26)". R1, R2 and R5 are unaffected |
| NaN probability or loss | Rejected |
| A loss combination absent from the grid | A dense grid cell holds an explicit probability, which may be 0. Any probability the table does not list is treated as missing, **whether or not it is declared** in `omitted_mass` (§8) |
| Anything else | Never imputed, defaulted or zero-filled |

### 7.3 Threshold

| Case | Handling |
|---|---|
| `None` | Missing (§7.2) |
| Not a `Money` (int, float, string) | Error |
| Different currency or granularity from the principals | `UnitMismatchError` |
| Negative | Error [GENERIC]. Losses cannot be negative, so a negative threshold is treated as a mistake |
| Zero | Valid. R4 then equals R1 |
| Not a multiple of the unit | Cannot be constructed: `Money.of` already refuses it (E1) |
| Equal to or above `P1 + P2` | Valid. R3 = R4 = 0, **even with omitted mass**. The result carries a note |

### 7.4 Monetary units (E2-6)

| Case | Handling |
|---|---|
| Distribution or outcomes, principals and threshold all use an identical `MoneyUnit` | Required |
| Different currencies | `UnitMismatchError`. No exchange-rate conversion; that source is unknown (G23) |
| Same currency, different granularity (USD 1 and USD 0.01) | `UnitMismatchError`. The caller converts explicitly before calling |
| Output unit | Amount results carry the input unit |

---

## 8. Incomplete probability distributions (E2-3)

Probability is **missing** when the table does not list it, for example after truncating an event count. `omitted_mass = ω` is what the caller declares. The table itself is also checked, because `ω = 0` does not prove completeness (H1).

### 8.1 Rules

- **No rescaling or normalisation, ever.** Rescaling would change every probability and hide the truncation.
- **No single value is reported** when the omitted mass could change the answer. The result gives a lower and an upper bound.

For every target, `f ≥ 0`. Let `s_f` be the largest value `f` can take for **any** feasible outcome (`0 ≤ L_i ≤ P_i`):

| Target | `s_f` |
|---|---|
| R1 | `P1 + P2` |
| R2 | `1` |
| R3 | `1` if `T < P1 + P2`, otherwise `0` |
| R4 | `max(P1 + P2 − T, 0)` |
| R5 | `1` |

Then `v ≤ θ_f ≤ v + ε · s_f`, where `v` is the represented sum.

Let `S` be the sum of the listed probabilities, and `gap = 1 − S`.
- `ε = 0` **only if** `ω = 0` **and** `gap ≤ 4·machine epsilon` (about 8.9 × 10⁻¹⁶).
- Otherwise `ε = min(1, max(ω, gap))`.
- The allowance covers float64 rounding only. It is **fixed**, and does not depend on the tolerance the `JointPMF` was built with.
- Any `ω > 0`, however small, is honoured.
- A result that is bounded because of an undeclared shortfall carries a note saying so.
- Upper limits are also capped at 1, at `P1 + P2`, or at `max(P1 + P2 − T, 0)`.

**Limit of this rule.** An undeclared shortfall of 4 machine epsilons or less cannot be told apart from rounding in float64, so it is treated as rounding. A caller who knows probability is missing must declare it. For a target of about 10⁻¹⁵ or smaller, "evaluated" is trustworthy only if the table really is complete.

**Why an allowance is needed.** Tables that are complete often sum to slightly less than 1. In a survey of about 9,000 generated complete tables, of up to a million cells, the largest shortfall or excess was 4.4 × 10⁻¹⁶. A longer chain of floating-point operations, such as a future convolution, could exceed the allowance. Its results would then be reported as bounded with a very narrow range, which errs on the safe side.

### 8.2 Conditions for the bounds to hold

E2 **cannot verify** these. They are stated in the result notes:

1. Each listed probability is no larger than the true probability of that outcome. Truncating a sum satisfies this; renormalising, or moving missing mass onto a listed outcome, does not.
2. Every unlisted outcome is feasible (`0 ≤ L_i ≤ P_i`).

The earlier third condition, that `ω` covers all unlisted probability, is no longer required beyond rounding: E2 measures the shortfall from the table. The shortfall itself is known only to about 10⁻¹⁶, so a bound on a target of that size is no more accurate than that.

### 8.3 Rare targets

With a rare target such as R5, a truncation mass that looks small can be as large as the target itself. The bounds make this visible. E2 sets **no** threshold for "small enough"; acceptable precision is an official or project decision (MI-31, W3).

---

## 9. Result types [GENERIC]

### 9.1 `ResultStatus`

| Status | Meaning | `value` |
|---|---|---|
| `EVALUATED` | Determined by the supplied distribution: `ε = 0` (nothing missing beyond rounding, §8.1), or `s_f = 0` (missing mass cannot change it). `lower == upper` | Available |
| `BOUNDED` | `ε > 0` and `s_f > 0`: the missing mass could change the answer | **Not available** (reading it raises); use `lower` and `upper` |
| `NOT_COMPUTED` | A required input is missing | Not available; `reason` set |

The status comes from whether the omitted mass *can* change the answer, **not** from comparing floating-point bounds. With a very small `ε`, `lower` and `upper` can be the same float while the status correctly stays `BOUNDED`.

The word "exact" is deliberately avoided. `EVALUATED` means exact **relative to the supplied distribution**, up to floating-point rounding.

### 9.2 `MetricResult`

| Field | Content |
|---|---|
| `target` | `TargetId` (R1 to R5) |
| `status` | `ResultStatus` |
| `quantity` | `PROBABILITY` or `MONEY_COUNTS` |
| `lower`, `upper` | float, or `None` when not computed |
| `unit` | `MoneyUnit` for amounts, otherwise `None` |
| `threshold` | The `Money` used (R3, R4), otherwise `None` |
| `omitted_mass_used` | `ε` of §8, or `None` when not computed |
| `reason` | For `NOT_COMPUTED` |
| `notes` | For example "threshold at or above maximum loss", or the bound conditions |

- **Expected amounts are not `Money`.** An expectation is generally not a whole number of units. R1 and R4 are floats expressed in counts of `unit`.
- Probabilities are floats validated to lie in [0, 1].
- **No confidence interval.** `lower` and `upper` are **truncation bounds**, not statistical intervals. E3 must keep the two apart.

### 9.3 `MetricsReport`

| Field | Content |
|---|---|
| `results` | **Always all five**, in order R1 to R5, including any not computed |
| `source`, `synthetic`, `term` | Copied from the distribution |
| `engine_version` | `quantumrisk.__version__` |
| `input_hash` | `config_hash` of the distribution (including provenance), bonds and threshold |

The specification requires outputs to be labelled with model version, assumptions, data source and uncertainty [SPEC §13]. E2 supplies the engine version, data source and truncation bounds **on the report**. A single `MetricResult` does not carry the source labels, so anything shown to a user should come from a report. **Model assumptions** and statistical uncertainty come from later layers.

---

## 10. Independence from FastAPI and PostgreSQL

- `analytics/` imports only the standard library, NumPy, `quantumrisk.core`, itself and the package version.
- The existing integrity tests scan every file in the package, so new files are covered automatically for forbidden imports, global randomness and hard-coded benchmark amounts.
- A new test imports `quantumrisk.analytics` in a clean interpreter.
- No backend or frontend file changes. The backend is **not** connected to the engine, so the catalog endpoint keeps reporting the targets as `not_started`.
- No new dependencies.

---

## 11. Dependencies on open items

| Item | What it is | Effect on E2 | Blocks E2? |
|---|---|---|---|
| D2 | Engine layout changes | Folder name settled (E2-1). The rest does not affect E2 | No |
| **W2** | Source precedence for benchmark definitions | E2 implements the **spec's** definitions. If official material defines a target differently (for example `≥` instead of `>`), the conflict must be recorded and raised, not silently applied | No. Before E11 |
| **W3** | Tolerances only from official material | E2 uses internal numerical tolerances only. None is an ADB acceptance tolerance | No. Before E11 |
| **MI-21** | ADB smallest money unit | None: E2 works with any `MoneyUnit` | No |
| **MI-26** | Threshold `T` value(s) | `T` is a parameter. **ADB values of R3 and R4 cannot be computed** until it is known. If ADB turns out to use different thresholds for R3 and R4, E2-5 must be revisited | No. Before ADB R3/R4 |
| **MI-42** | Definition of a query | None: E2 never evaluates a probability model | No |
| D6 / MI-41 | Confidence level | None: E2 has no intervals | No (E3) |
| MI-20 | How bond loss is formed and capped | E2 enforces `0 ≤ L_i ≤ P_i`. If official material contradicts this, the rule changes | No. Before E11 |
| MI-27 | Confirmation of R2 and R5 inputs and principals | Same as W2 | No. Before E11 |
| MI-29 | Units of reference values | Affects comparing results with references only | No. Before E11 |
| G17 | Larger portfolios for the scaling study | R2 and R5 are defined for **two** bonds only. E2 invents no n-bond meaning | No. Before the scalability experiment |

**What can be computed for ADB after E2:** nothing yet. There is no ADB loss distribution (it depends on E4 to E7 and on official material).

---

## 12. Observation on E1 (no change made)

`config_hash(0.0)` and `config_hash(-0.0)` differ, although the two values are equal, and `JointPMF` accepts `-0.0`.

| | |
|---|---|
| Severity | Low. It contradicts the intent that equal configurations hash equally |
| Effect on E2 | Two numerically equal distributions could get different `input_hash` values. This errs on the safe side: runs would look different, never falsely identical |
| Possible fix | Normalise `-0.0` to `0.0` inside `canonical_json`, with a test |
| Action | **Not changed.** It was not part of the E2 approval |

---

## 13. Implementation steps

1. `inputs.py` and its validation tests.
2. `targets.py` and the hand-calculated per-outcome tests.
3. `results.py`, then `expectation.py`, with hand-calculated and brute-force tests.
4. Incomplete-distribution bound tests.
5. Integrity and reproducibility tests; documentation updates; **stop for review**. E3 is not started.

## 14. Implementation record (27 November 2026)

**E2 is implemented and awaits review. E3 has not been started.**

| Planned | Implemented |
|---|---|
| `analytics/` modules (§4) | `__init__.py`, `inputs.py`, `targets.py`, `results.py`, `expectation.py` in `engine/src/quantumrisk/analytics/` |
| Interfaces (§6) | As listed |
| E1 changes | None in `core/`. Package docstring in `quantumrisk/__init__.py` updated |
| Dependencies | None added |
| Backend connection | Not made; the catalog still reports the targets as `not_started` |

### 14.1 Details settled during implementation

| Topic | Detail |
|---|---|
| Shared formulas | `evaluate_pointwise` and the distribution evaluation both use `targets.target_values`, so the two cannot drift apart. Their independent check is the brute-force oracle in the tests |
| `target_values` | A low-level building block that assumes validated inputs. It is not part of the public API (`analytics.__all__`) |
| Result invariants | `MetricResult` rejects inconsistent states, for example `EVALUATED` with unequal bounds, a probability above 1, or `NOT_COMPUTED` with bounds. `MetricsReport` requires all five targets in order |
| Upper bound | Computed as `max(lower, min(lower + ε·s_f, limit))` |
| Notes | A threshold note appears when `T ≥ P1 + P2`; a bound-conditions note appears on every `BOUNDED` result |
| `synthetic` | Only a Python `bool` is accepted (not `0`, `1` or NumPy booleans) |
| Currency display helper | Revision 1 said a helper *may* convert expected amounts to currency. **It was not implemented**; nothing needs it yet |

### 14.2 Differences from the approved design

At first implementation, the code matched the design text, with one omission (the optional display helper above). The **design itself was wrong** about missing probability, as H1 later showed (§14.4).

### 14.3 Test results

See [test plan §13](../testing/e2-risk-metrics-test-plan.md).

### 14.4 H1: missing probability reported as final (found in review; fixed 30 November 2026)

| | |
|---|---|
| Defect | A result could be `EVALUATED` although the table did not list all the probability |
| Cause | When `omitted_mass` was 0, E2 set `ε = 0` without comparing the table's total with 1. It relied on E1's sum check, whose tolerance is set per object (up to 1e-3). Even at the default 1e-12, a shortfall of 9e-13 was ignored |
| Related effect | The same loose tolerance let a table summing to 1.0009 through, and E2 capped the affected probability to 1 without reporting it |
| Rejected earlier idea | The review proposed only rejecting loose tolerances. That would **not** have fixed the default-tolerance case |
| Fix | `analytics/expectation.py`: measure the shortfall from the table (§8.1); reject listed totals above `1 + 1e-12` (§7.1); use a fixed rounding limit when capping (§6.3). No probability is rescaled. E1 is unchanged |
| Behaviour change | Distributions with an undeclared shortfall between the rounding allowance and their tolerance, previously `EVALUATED`, are now `BOUNDED` |
| `input_hash` | Unchanged. A report made before the fix and one made after it can share a hash and engine version but differ in status. E2 had not been committed or released |

### 14.5 Open finding R1: result types accept false "final" states

| | |
|---|---|
| Finding | `MetricResult` and `MetricsReport` accept hand-altered states: a bounded result relabelled `EVALUATED` while still recording missing mass, a report mixing two thresholds, or a report with `synthetic="no"` and an empty source |
| Does E2 produce them? | No. Its own calculations do not create these states |
| Severity | Medium for any consumer that trusts a supplied result |
| E3 | Protected: it accepts only a distribution, bonds and `T`, and runs E2 itself |
| **Status** | **Open for all other consumers of E2 results. To be resolved before backend integration** |

M1 (report labels unprotected by tests) was closed on 30 November 2026 by tests that vary `synthetic`, `source` and `term`.

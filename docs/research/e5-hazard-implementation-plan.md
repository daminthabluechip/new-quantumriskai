# E5 Standard Hazard Tools: Implementation Plan

| | |
|---|---|
| Status | Written 30 November 2026. E5 was planned and built in one request. **The developer approved it, including the choices in §4, on 30 November 2026.** Approval does not confirm any of it as the ADB model |
| Depends on | E1. Committed before E5: E4 (`9e950d4`) |
| Formulas | [formula reference](mathematical-formula-reference.md) §2, F-H1 to F-H8, all labelled **[STD]** |
| Test plan | [../testing/e5-hazard-test-plan.md](../testing/e5-hazard-test-plan.md) |

## 1. Status of everything in E5: candidate, not ADB

The specification says only that the ADB earthquake model is "compound Poisson" (§5.1). E5 builds **standard textbook tools**. They may be used for the ADB benchmark **only after official material confirms that ADB's model uses them.** No ADB rate, severity bin, term or truncation rule is used (MI-01 to MI-05, MI-22, MI-23).

F-H4, F-H7 and F-H8 apply **only to additive accumulation** (add the per-event amounts, then cap). The real accumulation rule is unknown (MI-17). They do **not** describe E4's `FirstPayouts` or `LargestPayouts`.

Not in E5: precipitation triggers (not specified at all), common shocks (E6), joint term states and exact targets (E7), sampling (E8 onwards).

## 2. Modules

Following the approved [project structure](../architecture/project-structure.md). They import only `core` and each other.

| Module in `engine/src/quantumrisk/models/` | Content |
|---|---|
| `hazard/poisson.py` | Mean count `λτ`; Poisson PMF (F-H1); P(at least one) (F-H2); tail `P(N > n_max)` (F-H6); truncated count distribution |
| `hazard/exceedance.py` | Exceedance-rate curve to severity bins (F-H5) |
| `hazard/compound.py` | Compound Poisson (F-H3) by direct convolution and by the Panjer recursion (F-H4); the capped result of F-H8 |
| `term_state/convolution.py` | Capped convolution (F-H7) and terminal capping |

SciPy is not used by the engine here. It appears only in tests, as a reference.

## 3. Numerical rules

1. **A positive tail is never reported as zero.** Wherever probability has really been cut off, `omitted_mass` is above 0, so E2 gives bounds instead of a final value.
2. **Count tail.** For `n_max + 1 > mean`, the tail is **added up from `n_max + 1` upwards**, plus a bound on the remaining terms, not computed as `1 − Σ`. Subtraction would lose a small tail to rounding. If the true tail is too small to store, the smallest positive float is reported.
3. **Panjer, uncapped.** The recursion gives no direct tail, so the omitted mass is `1 − Σ g_s`, and at least 4 machine epsilons whenever the true tail is positive. **Near floating-point precision this is not a rigorous upper bound.** The direct method's bound `P(N > n_max)` does not rely on this subtraction.
4. **Panjer with a cap (F-H8).** Nothing is truncated, but the probability **at the cap** is `1 − Σ`. It is accurate only in absolute terms, to roughly 1e-15 or worse. A very small probability of reaching the cap can then have **few or no correct digits**. A warning is attached below 1e-10. For small probabilities at the cap, use the direct method, which adds positive terms only.
5. All other sums add positive numbers. Results are "exact" only up to floating-point rounding.

## 4. Choices made (approved with E5)

| ID | Choice | Reason |
|---|---|---|
| E5-1 | The curve must be given as **rates**, not probabilities | Turning an exceedance probability into a rate assumes a Poisson process, which is unconfirmed (MI-03, MI-04). The specification §7 mentions exceedance *probability*: this must be settled when official inputs arrive |
| E5-2 | The highest bin is open-ended, with rate `Λ(m_K)` | Follows from the definition: `Λ(m_K)` counts every event at or above `m_K` |
| E5-3 | Bin probabilities are **conditional on severity ≥ `m_1`**, and the matching event rate is `Λ(m_1)` | F-H5. Events below `m_1` are not represented. Using these probabilities with any other event rate is wrong |
| E5-4 | The severity distribution must be complete: no omitted mass, sum 1 within 1e-12 | How truncated severity affects the bound is not covered by the reference |
| E5-5 | Mean count is limited to 200; arrays to 100,001 points; `n_max` to 10,000 | Keeps the 1e-12 normalisation check reliable and run time bounded. Large amounts need a coarser money unit |
| E5-6 | `n_max`, `s_max`, the cap and any truncation tolerance are required, with **no default** | The ADB truncation rule is unknown (MI-23) |
| E5-7 | Rate and severity inputs carry `source` and `synthetic`. Results are synthetic if any input is, and are marked `candidate` | Project labelling rule |
| E5-8 | The low-level capped convolution works on plain PMFs and returns **no labels** | It is a building block. The caller keeps the labels |

## 5. Implementation record (30 November 2026)

**E5 is implemented and was approved on 30 November 2026.**

- The modules in §2 were added. Nothing was installed. No existing engine behaviour changed; only the package description in `quantumrisk/__init__.py` was edited.
- `models` imports only the standard library, NumPy and `core`; a test enforces this.
- All three compound methods were checked at the mean limit of 200.
- `smallest_count_limit` tries every limit in turn. It is quick here but is not designed for speed.
- **Runtime and memory were not measured.**

Results: [test plan §5](../testing/e5-hazard-test-plan.md).

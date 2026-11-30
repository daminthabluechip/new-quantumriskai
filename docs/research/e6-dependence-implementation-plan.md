# E6 Standard Common-Shock Tools: Implementation Plan

| | |
|---|---|
| Status | Written 30 November 2026. E6 was planned and built in one request. **The developer approved it, including the choices in §4, on 30 November 2026.** Approval does not confirm any of it as the ADB model |
| Depends on | E1, E5 (committed in `48c9522`) |
| Formulas | [formula reference](mathematical-formula-reference.md) §3, F-D1 to F-D4 and F-D6, all labelled **[STD]** |
| Test plan | [../testing/e6-dependence-test-plan.md](../testing/e6-dependence-test-plan.md) |

## 1. Status: candidate, not ADB

The specification says only "shared-shock structure" and "common shocks, correlated triggers". **Whether ADB uses the common-shock Poisson form is unknown** (MI-09), as are the shared rate (MI-10), how severities are drawn in a shared event (MI-11), conditional triggers (MI-12), anything involving precipitation (MI-13), and what any scenario changes (MI-32 to MI-37). No copula family is chosen.

**Removing the shared events here is not the ADB "independent" scenario**, whose definition is unknown (MI-33).

## 2. Scope: event counts only

| In E6 | Not in E6 |
|---|---|
| Common-shock Poisson counts for two countries (F-D1), feasibility (F-D2) | Joint totals of amounts (F-D5): this is a joint term state, planned for **E7** |
| Combining and splitting Poisson streams (F-D3) | Severity inside a shared event (MI-11): needed by F-D5, so **E7** |
| Independent product of two distributions (F-D4) | Conditional triggers, copulas, graphs, precipitation |
| Declared and checked preservation of each country's count distribution | Scenario manager, exact targets, sampling |

So E6 can show that dependence changes the **joint** behaviour of event counts. It gives **no loss figure**: a count is not a loss.

## 3. Modules

In `engine/src/quantumrisk/models/dependence/`, following the approved project structure. `models` imports only `core` and itself.

| Module | Content |
|---|---|
| `common_shock.py` | `CommonShockModel`, its two constructors, covariance, the two marginal-changing helpers, `DependenceChange` |
| `joint.py` | Joint count distribution with omitted mass; independent product |
| `thinning.py` | Superposition and thinning of Poisson rates |

## 4. Choices made (approved with E6)

| ID | Choice | Reason |
|---|---|---|
| E6-1 | Two named constructors: `from_components` (own, own, shared) and `from_marginals` (each total, which **includes** the shared rate, and shared). No plain "rate" argument | Whether published country rates include shared events is unknown (MI-10). The name makes the caller say which |
| E6-2 | An infeasible shared rate is **rejected**, never reduced. No rounding allowance | Specification §7 "feasibility of rates". With rates quoted over different periods, an exactly equal pair could be rejected through rounding |
| E6-3 | The joint distribution is cut off at limits the caller chooses, with no default. Omitted mass is `P(N1 > a or N2 > b)`, built by **adding positive terms**, never as `1 − sum` | Same rule as E5: a positive tail is never reported as zero |
| E6-4 | Each country's mean is limited to 200 and each count limit to 600 | Keeps the 1e-12 normalisation check reliable and memory bounded |
| E6-5 | A change to a model is a `DependenceChange` carrying a **declared** `preserves_marginals`. The declaration is checked and a wrong one is rejected | Engine plan C2: every dependence model declares whether it preserves marginals |
| E6-6 | "Preserved" means both country means agree within relative 1e-12 and the term is the same. Poisson marginals are fixed by their means | Allows for rounding in `(m − μ0) + μ0` |
| E6-7 | Model results carry source, `synthetic` and `candidate`. The independent product of two plain distributions returns **no labels** | Building block, like E5's capped convolution |

## 5. Implementation record (30 November 2026)

**E6 is implemented and was approved on 30 November 2026.**

- The three modules in §3 were added. Nothing was installed. No existing engine behaviour changed; only the package description in `quantumrisk/__init__.py` was edited.
- `models` still imports only the standard library, NumPy and `core`.
- The joint table is built by a loop over the shared count. **Runtime and memory at the 600-count limit were not measured.**

Results: [test plan §4](../testing/e6-dependence-test-plan.md).

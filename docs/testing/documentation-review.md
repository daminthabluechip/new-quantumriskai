# QuantumRisk AI: Documentation Quality Review

| | |
|---|---|
| Date | 27 November 2026 |
| Reviewed against | *QuantumRisk AI: Product Details and Technical Specification*, concept v1.0, 9 November 2026 (5 pages), as supplied in the conversation |
| Reviewer | The project author. The reviewer also wrote the documents, so the review is not independent. A human reviewer should confirm the findings |
| Documents reviewed | `PROJECT_RULES.md`, `docs/requirements.md`, `docs/architecture/system-architecture.md`, `docs/architecture/project-structure.md`, `docs/research/mathematical-requirements.md`, `docs/research/adb-benchmark-gaps.md`, `docs/development/implementation-roadmap.md`, `docs/testing/testing-strategy.md` |
| Documents changed by this review | **None.** Fixes are proposed in section 5 and need approval |

## Classification

| Class | Meaning |
|---|---|
| **PASS** | Matches the specification; no action needed |
| **WARNING** | A defect, an inconsistency or an untagged assumption. It does not stop the next increment, but must be fixed before the stated step |
| **BLOCKER** | Prevents part of the plan from proceeding without inventing information |

## 1. Summary

| # | Check | Result |
|---|---|---|
| 1 | All eight product modules correctly represented | **PASS** (one WARNING: W5) |
| 2 | Five scenarios represented without invented definitions | **PASS** |
| 3 | Five risk targets correctly defined | **PASS** |
| 4 | Two-country ADB configuration accurately documented | **PASS** (one WARNING: W7) |
| 5 | Classical and quantum-inspired engines separate | **PASS with WARNING** (W6) |
| 6 | Frontend contains no risk calculations | **PASS** (one WARNING: W10) |
| 7 | Modelling modules independent and testable | **WARNING** (W4, W6) |
| 8 | Missing ADB values, formulas and tolerances clearly identified | **PASS** (one WARNING: W3) |
| 9 | Roadmap follows benchmark-first development | **PASS**, but **BLOCKER B1** stops Phase 0b |
| 10 | Acceptance criteria match the specification | **PASS** (one WARNING: W8) |

**Totals:** 1 BLOCKER, 10 WARNINGS. Checks 1, 2, 3, 4, 6, 8, 9 and 10 pass on their core criterion. Check 5 passes with a warning. Check 7 has warnings only.

**Advantage claims:** no document claims that the quantum-inspired method has an advantage. A search for "advantage", "outperform", "improv", "superior", "faster", "better" and "speed-up" found only:
- the PDF's own prohibitions on unproven claims
- the PDF's wording that the method "may legitimately fail to outperform baselines"
- the PDF's fallback wording "if … does not improve results"
- an "Advantage" column header in a table of representation options

## 2. BLOCKER

### B1. Official ADB benchmark material is missing

| | |
|---|---|
| Affects | Roadmap Phase 0b (0b.1–0b.6), and therefore Phase 0c.2, Gate A and all of Phase 1. Acceptance AC-1 directly. AC-2, AC-3 and AC-6 also need the ADB scenarios |
| Evidence | The PDF names the model components to reproduce [PDF §5.1] and says exact reference answers exist [PDF §4]. It gives no parameters, scenario definitions, threshold `T`, reference values or tolerances [PDF §9]. Recorded as G01–G12 in `adb-benchmark-gaps.md` §2 |
| Why it is a blocker | Phase 0b cannot be done without inventing event rates, payout steps, accumulation rules, dependence parameters, scenario definitions, `T`, references or tolerances. Inventing them is prohibited |
| Is it a documentation defect? | **No.** The documents identify it correctly and completely (check 8 passes). It is a project blocker the documents expose |
| Scope | It does **not** block roadmap Phase 0a (0a.1–0a.10). That phase uses no ADB information and only labelled synthetic test distributions |
| Resolution | Obtain the official challenge brief, benchmark definition, datasets and Fair Data Use Agreement (roadmap S0.1–S0.2). Read the agreement before using any data |

**Consequence:** stop before ADB benchmark implementation (Phase 0b onward) until B1 is resolved. Whether to start Phase 0a in the meantime is your decision (section 6).

## 3. Check-by-check results

### Check 1: The eight product modules — PASS

- [PDF §3] lists ten modules: eight marked "MVP" or "MVP research", plus Web dashboard (Phase 2) and Enterprise integration (Commercial).
- `requirements.md` §2.1 lists the eight MVP modules (M1–M8) with the functionality text and priority as in the PDF. §2.2 lists M9 and M10 separately with their PDF priorities.
- The "eight modules" interpretation is tagged [DERIVED] and is still awaiting your confirmation.
- Each of the eight has a location in `project-structure.md` §2.
- See **W5:** the hazard model and term-state convolution are assigned to M2 without a tag.

### Check 2: Five scenarios — PASS

- `requirements.md` §3 lists base, independent, common-shock, rain-stress and rain-cover. Each has "Definition in the PDF: None, name only".
- The scenario keys are tagged [REC].
- `adb-benchmark-gaps.md` G07 records that the definitions are missing.
- No document assigns parameter changes to any scenario. `mathematical-requirements.md` §4.2 only requires each scenario to *declare* whether it preserves marginals, once defined.

### Check 3: Five risk targets — PASS

Compared against the [PDF §4] table:

| Target | PDF definition | `requirements.md` §4 | Match |
|---|---|---|---|
| R1 Expected principal loss | `E[L]` | `E[L]` | ✓ |
| R2 Joint attachment probability | `P(L1 > 0 and L2 > 0)` | same | ✓ |
| R3 Portfolio exceedance probability | `P(L > T)` | same | ✓ |
| R4 Expected stop-loss | `E[max(L − T, 0)]` | same | ✓ |
| R5 Both bonds exhausted | `P(L1 = P1 and L2 = P2)` | same | ✓ |

- The business interpretations match the PDF.
- "Uncertainty and efficiency" is correctly treated as a quality measure, not a sixth target, consistent with "all five risk targets" [PDF §5.2].
- The indicator forms in `mathematical-requirements.md` §1 are faithful rewrites of the PDF definitions.
- The consistency identities in §9.3 were rechecked:
  - `R5 ≤ R2` (requires positive principals)
  - `R4 ≤ (L_max − T)·R3`
  - `R4 = Σ_{t ≥ T} P(L > t)`, with a unit step for integer money
  - `R4 = R1` at `T = 0`
  - linearity of `R1`

  All are correct as stated.
- `T` is correctly marked missing (G08).

### Check 4: ADB configuration — PASS

`requirements.md` §5 matches [PDF §4]:
- two countries (Kyrgyz Republic, Tajikistan)
- USD 80M principal each, USD 70M earthquake + USD 10M precipitation
- three-year term
- stepwise earthquake payouts
- one precipitation payout per term
- five scenarios
- exact references (not in the PDF)
- "test fixtures, not product forecasts"

The model components match [PDF §5.1]. Bounds derived from these figures (`0 ≤ L_i ≤ 80M`, etc.) are tagged [DERIVED]. See **W7:** a statement that the payouts are "parametric" is not from the PDF.

### Check 5: Classical vs quantum-inspired separation — PASS with WARNING

- Separate packages: `engines/classical/` and `engines/quantum_inspired/` (`project-structure.md` §1).
- Separate roadmap increments.
- A shared `Estimator` interface, so both are compared by the same harness.
- The quantum-inspired engine may not import classical exact results or reference values (§3).
- See **W6:** the rules still allow the quantum-inspired engine to import classical importance-sampling code.

### Check 6: No risk calculations in the frontend — PASS

The rule is stated in three places:
- `system-architecture.md` §2 principle 5
- `project-structure.md` §1 (`lib/` "formatting only, no risk computation")
- `PROJECT_RULES.md` architecture conventions

The exceedance curve, intervals, errors and ESS are all produced by the engine (`analytics/curves.py`, `intervals.py`, `accuracy.py`) and served by the API. See **W10** for one ambiguity.

### Check 7: Modelling modules independent and testable — WARNING

**Positive:**
- The engine is a standalone package with no web or database imports.
- Payouts are pure functions.
- All probability access goes through `QueryCounter`.
- Import rules are to be enforced by import-linter.
- Each module has unit, boundary, property and statistical test layers (`testing-strategy.md` §1).

**Defects:**
- **W4:** an import rule contradicts the mathematics.
- **W6:** the dependency table is incomplete.

### Check 8: Missing ADB information identified — PASS

`adb-benchmark-gaps.md` lists every missing item needed for reproduction:

| Category | Gaps |
|---|---|
| Formulas | G01–G06, G10 |
| Scenarios | G07 |
| Threshold | G08 |
| Reference values | G09 |
| Tolerances | G11 |
| Material | G12 |

- It states the rule that G01–G12 are closed only from official sources.
- `testing-strategy.md` §2 requires ADB reference tests to stay skipped until official values arrive.
- See **W3:** the testing document contradicts the gap register on who may set tolerances.

### Check 9: Benchmark-first development — PASS (blocked by B1)

[PDF Executive Summary] recommends a "benchmark-first research MVP before investing in a production platform". [PDF §10] Phase 0 is "Reproduce ADB benchmark, implement first quantum-inspired variant and evaluate feasibility".

The roadmap's order follows this:

| Order | Roadmap stage | Tag |
|---|---|---|
| 1 | 0a: foundations | — |
| 2 | 0b: ADB reproduction (AC-1) | — |
| 3 | 0c: first tensor-network variant | — |
| 4 | Gate A | [REC] |
| 5 | Phase 1: estimators, harness, ablations, scaling | — |
| 6 | Gate B (PDF go/no-go) | [PDF] |
| 7 | Platform | — |

- No platform work comes before Gate B.
- Phase 0a contains only work that every later step depends on, and it uses no ADB values.

### Check 10: Acceptance criteria — PASS

- The six acceptance tests in `requirements.md` §10 and `testing-strategy.md` §5 are verbatim copies of [PDF §9].
- The go/no-go gate is quoted verbatim.
- The proposed pass conditions are tagged [REC] and kept in a separate column.
- See **W8:** some proposed conditions are stricter than the PDF and need your approval.

## 4. WARNINGS

| ID | Finding | Where | Risk if unfixed | Fix before |
|---|---|---|---|---|
| W1 | The proposal PDF is not in the repository (`PROJECT_SPECIFICATION.pdf` was referenced but absent). This review used the copy supplied in the conversation | All documents; gap G31 | Review cannot be repeated against a versioned source | Next review |
| W2 | **Source-precedence rule is wrong for benchmark details.** `PROJECT_RULES.md` line 17 puts the PDF above official ADB material ("the higher one wins"). But [PDF §5.1] says ADB's model is "the authoritative small example". Secondary sources hint that the official benchmark may differ from the PDF summary (event loss tables; 7 + 6 scenarios vs 5). Under the current rule, a conflict would be settled in the PDF's favour automatically | `PROJECT_RULES.md` "Source of truth" | Benchmark implemented against the PDF summary instead of the official definition, or the proposal silently overridden | Phase 0b (0b.1) |
| W3 | **Contradictory tolerance rule.** `testing-strategy.md` AC-1 (line 63) lets tolerances be "justified from reference precision and truncation bounds" by the project, and adds "R5 uses a relative as well as an absolute tolerance". `adb-benchmark-gaps.md` says G01–G12 (including G11, tolerances) may be closed *only* from official material. `PROJECT_RULES.md` line 21 forbids inventing tolerances | `testing-strategy.md` §5; `adb-benchmark-gaps.md` rule; `PROJECT_RULES.md` | Self-chosen tolerances would decide whether AC-1 passes | Phase 0b (0b.6) |
| W4 | **Import rule contradicts the mathematics.** `project-structure.md` §3 says `models` must not import `payout`. But `models/term_state/` performs the capped term-state convolution, which needs payout increments and caps. `mathematical-requirements.md` §2 shows Payout → Term state, and §5.3 convolves payout increments with cap `K`. The `system-architecture.md` §4.1 diagram omits this edge | `project-structure.md` §1, §3; `system-architecture.md` §4.1; `mathematical-requirements.md` §2, §5.3 | Either the import rule is broken, or the convolution is put in the wrong place | Phase 0b (0b.4) |
| W5 | **Untagged module assignment.** Hazard models (compound Poisson earthquake, precipitation trigger) and the term-state convolution are placed under M2 ("`models/` … (M2)"; "Hazard models (part of M2)"). The PDF does not assign them to any module: M1 imports hazard rates, M2 is "dependence modelling", and the convolution is in §5.1 only. This is a reasonable [REC] but is not tagged | `project-structure.md` §1; `mathematical-requirements.md` §2 | Reader may think the PDF assigns them to M2 | Next documentation edit |
| W6 | **Incomplete separation and dependency table.** (a) `engines.quantum_inspired` may import `engines.classical` apart from `exact`. Its proposal reweighting would naturally reuse `classical/importance.py`, coupling the research engine to a baseline. (b) `scenarios` and `tracking` have no row in the dependency table | `project-structure.md` §3 | Changing a baseline silently changes the quantum-inspired method; unchecked imports | Phase 0a (0a.3, when import rules are first enforced) |
| W7 | **Assumption tagged as derived.** `requirements.md` line 149 says ADB payouts "are parametric (triggered by hazard measures, not by measured losses)" and tags it [DERIVED]. The PDF uses "triggers" and "attachment" and mentions parametric insurance generally [PDF §2], but never states that the ADB benchmark payouts are parametric. The claim comes from external news coverage | `requirements.md` §6 | Unsupported premise could shape the payout engine | Phase 0b (0b.2) |
| W8 | **Proposed pass conditions are stricter than the PDF** and need approval. AC-2 adds RMSE and interval coverage for all scenarios. AC-4 specifies Windows and replay of stored results. AC-6 requires a stated reference-truth method. They are correctly tagged [REC], but they are not PDF requirements and must not be reported as such | `testing-strategy.md` §5 | Scope creep, or confusion over what the PDF requires | Before Phase 1 |
| W9 | **Possible divergence between PDF and official benchmark.** Secondary sources mention event loss tables and 7 public + 6 holdout scenarios; the PDF says 5 scenarios and a compound Poisson model. Unverified, and correctly kept out of the design | `adb-benchmark-gaps.md` §7 | Requirements may need revising once official material arrives | When official material arrives: repeat this review |
| W10 | **Ambiguity in zero-hit chart rule.** `system-architecture.md` §6 says zero-hit estimates are shown with an "upper bound shown", but does not say where the bound comes from. A frontend developer could compute it in the browser, which would break check 6 | `system-architecture.md` §6 | Risk calculation leaks into the frontend | Phase 2 (2.6) |

## 5. Proposed documentation fixes (not applied)

No document has been changed. With your approval, these fixes would be applied as one small documentation increment.

| Warning | Proposed fix |
|---|---|
| W1 | Add the PDF to the repository if confidentiality allows, or record its file name and SHA-256 hash in `requirements.md` |
| W2 | Rewrite the precedence rule. The PDF governs product scope and requirements. Official ADB material governs benchmark definitions and values, as [PDF §5.1] states. **Any conflict between them is recorded and raised to the user; it is never resolved silently in either direction** |
| W3 | Change AC-1's pass condition: tolerances come only from official material. If none are published, the project stops and asks you for a recorded decision. Remove the added R5 relative-tolerance requirement, or present it as a separate [REC] for your approval |
| W4 | Make term-state construction its own layer (`quantumrisk/term_state/`) that may import both `models` and `payout`. Alternatively, keep it in `models` and pass payout increments and caps in as plain data. Update the diagram in `system-architecture.md` §4.1 to show the Payout → Term state edge |
| W5 | Tag the hazard and term-state assignment to M2 as [REC] in both documents |
| W6 | Put shared importance-weighting utilities (weights, ESS, defensive mixtures) in a neutral module, e.g. `engines/common/`. Forbid `engines.quantum_inspired` from importing anything in `engines.classical`. Add rows for `scenarios` and `tracking` |
| W7 | Retag as an unverified assumption from external sources, pending G22 and G06 |
| W8 | Add a note to `testing-strategy.md` §5 saying the [REC] conditions are proposals awaiting approval, not PDF requirements |
| W9 | None now. Repeat this review when official material arrives |
| W10 | State that every interval and bound shown in the UI, including zero-hit upper bounds, is supplied by the API |

## 6. Recommended next steps (awaiting approval)

Under B1, implementation of the ADB benchmark (Phase 0b onward) stops until official material is available. Recommended order:

1. **Now, in parallel (you):** obtain the official ADB material and agreement (S0.1–S0.2). Confirm the specification file (W1). Decide which documentation fixes to approve.
2. **Documentation fix increment:** apply the approved fixes from section 5. W2, W3, W4 and W6 matter most, because they affect code structure or acceptance.
3. **Roadmap 0a.1 (Environment):** the `engine/` package skeleton, lock file, `scripts/setup.ps1` and `test.ps1`, `.gitignore`, `README.md`, linters, and a quimb smoke test. This needs no ADB information.
4. **Roadmap 0a.2 (Technical validation):** the decision record on quimb versus TensorNetwork and on Python 3.13 versus 3.12.

Nothing will be implemented until you approve.

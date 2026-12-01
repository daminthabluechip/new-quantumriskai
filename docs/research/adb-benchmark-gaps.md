# QuantumRisk AI: ADB Benchmark Gap Register

**Status:** All gaps open as of 27 November 2026, except the project decisions recorded under §3.

**Rule:** No gap is filled with an invented value. A gap is closed only by citing a source document (title, version, section) or by an explicit, recorded project decision. Project decisions are allowed only for G13 to G30, never for the ADB model itself (G01 to G12).

## 1. What the PDF does provide [PDF §4, §5.1]

- Two countries: Kyrgyz Republic and Tajikistan.
- USD 80M principal each, split into USD 70M earthquake and USD 10M precipitation.
- Three-year term.
- Stepwise earthquake payouts.
- One precipitation payout per term.
- Five named scenarios: base, independent, common-shock, rain-stress, rain-cover.
- Five target definitions.
- Model components to reproduce:
  - compound Poisson earthquake model
  - shared-shock structure
  - precipitation triggers
  - capped term-state convolution
- The statement that exact reference answers exist.
- The requirement for "documented numerical tolerances" [PDF §9].

## 2. Gaps that block ADB reproduction

These can be closed **only** from official ADB / challenge material.

| ID | Missing information | Needed for | PDF ref |
|---|---|---|---|
| G01 | Earthquake occurrence rates per country, severity (magnitude/intensity) bins and their probabilities or exceedance curves; trigger variable and geographic zones | Hazard model | §5.1, §7 |
| G02 | Earthquake payout step table: thresholds, payout amounts, whether boundaries are inclusive | Payout engine | §4 |
| G03 | Accumulation rule for several earthquakes within the term: additive, maximum, step-up; resets; ordering; behaviour at the 70M cap | Payout, term state | §5.1 |
| G04 | Full compound Poisson definition: time basis (annual or term), severity distribution, discretisation | Hazard model | §5.1 |
| G05 | Shared-shock structure: shared-event rate, joint severity rule, effect on marginal rates, conditional trigger probabilities | Dependence | §5.1, §7 |
| G06 | Precipitation trigger: index, threshold, probability or rate per country, payout (full 10M or partial), annual or term process, dependence across countries and with earthquakes; meaning of "one payout per term" | Hazard, payout | §4, §5.1 |
| G07 | Definitions of the five scenarios: parameters changed, values, whether marginals are preserved | Scenario manager | §3, §4 |
| G08 | Threshold `T` for R3 and R4: value(s), and whether it differs by scenario | Targets | §4 |
| G09 | Exact reference values: which targets for which scenarios (a full 5 × 5 table is not guaranteed), units, precision | Acceptance AC-1 | §4, §9 |
| G10 | Definition of "capped term-state convolution": state variable, discretisation, cap application order, truncation | Exact engine | §5.1 |
| G11 | Numerical tolerances (absolute and/or relative, per target) | Acceptance AC-1 | §9 |
| G12 | Official dataset files, formats, licence, Fair Data Use Agreement, any official evaluation harness, current rules and deadlines | Everything | §7 |

## 3. Gaps that block a fair comparison

These may be closed by a recorded project decision, made **before** results are seen.

| ID | Missing information | Needed for | PDF ref |
|---|---|---|---|
| G13 | Definition of one "probability-model evaluation" (query), including batches, conditionals, contractions, caching | Equal-query comparison | §5.4 |
| G14 | Query and wall-time budgets; number of replicates; confidence level | Comparison, intervals | §5.2, §5.4 |
| G15 | Held-out configurations: how they are generated, who holds them, when they are opened | Final claims | §5.4 |
| G16 | Required ablations | M5 acceptance | §9 |
| G17 | The three or more scaling regimes: how portfolios grow (countries, perils, states, assets) and how dependence extends | Scalability experiment | §9 |
| G18 | Reference truth where enumeration is infeasible (a tractable structured family, or a very large independent run with stated uncertainty) | Scalability experiment | §9 |
| G19 | Measurable go/no-go criterion for "credible value" | Gate | §9 |
| G20 | Reference hardware, thread policy, GPU availability | Resource report | §9 |

**Project decisions, 2 December 2026** ([comparison rules, version 1](comparison-rules-v1.md), approved on the developer's instruction; values chosen by Claude under delegation; made before any comparison of the tensor-train method):

| Gap | State |
|---|---|
| G13 | **Closed** for this project by decision: rules §1 |
| G14 | **Closed** for this project by decision: rules §2 |
| G19 | **Partly closed**: a criterion for the tensor-train method on one study (rules §5). The product-level gate stays open |

These are not ADB rules. If ADB's official material defines any of them differently, it takes precedence.

## 4. Product and platform gaps (needed later)

| ID | Missing information | PDF ref |
|---|---|---|
| G21 | Input file formats; "scenario bundle" schema | §7, §8 |
| G22 | Exposure dataset, and whether ADB parametric payouts use exposure at all | §3, §7 |
| G23 | Currency conversion source and date rules | §7 |
| G24 | Copula/graph families and parameters; symmetry assumptions; stress ranges | §7 |
| G25 | Roles, permissions, approval states, whether self-approval is allowed | §8, §13 |
| G26 | Report template and audit-reference format | §8 |
| G27 | Retention periods, access policy, encryption requirements | §7, §13 |
| G28 | Definitions and thresholds for drift, plausibility, stability, tail sensitivity | §13 |
| G29 | ClimateGuard interface contract | §1 |
| G30 | Scientific reviewer or research collaborator available to a solo developer | §11 |

## 5. Document gap

| ID | Missing information |
|---|---|
| G31 | `PROJECT_SPECIFICATION.pdf` is referenced as being in the repository root but was not present on 27 November 2026. The analysis used `QuantumRisk_AI_Product_Specification.pdf` (concept v1.0, 9 November 2026). Confirm they are the same document, and decide whether the confidential PDF may be stored in the repository |

## 6. How to resolve

1. Request the official challenge brief, benchmark package, datasets and Fair Data Use Agreement from the organiser (G12 first).
2. Read the agreement before downloading or using any data.
3. For each gap, record: source document, section, value, date closed, and who confirmed it.
4. Encode official parameters only in configuration files under `benchmarks/adb/`, never as constants in code.
5. When reference values arrive, store them as version-controlled fixtures with their source and tolerance.

## 7. Unverified external information (not used in the design)

A web search on 27 November 2026 found no official ADB problem statement. Secondary sources:

- Public posts give conflicting Phase 1 dates, 22 and 29 November 2026. They also mention a development phase from 30 November 2026 to 22 January 2027 and final pitches on 25 January 2027. **Confirm with the organiser.**
- A participant's public repository refers to:
  - an official benchmark package (`qjlb`) with an evaluation harness
  - World Bank SFRARR event loss tables
  - a Fair Data Use Agreement
  - 7 public scenarios and 6 holdout cases, versus the PDF's 5 scenarios
- The official benchmark may therefore differ from the PDF's summary.

None of that repository's numbers or code are used. They are one participant's work, and using them could raise competition-integrity and licensing problems.

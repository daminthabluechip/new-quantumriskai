# QuantumRisk AI: Missing Research Inputs

| | |
|---|---|
| Status | All items open as of 27 November 2026 |
| Purpose | One list of everything the mathematical engine needs that is not available, grouped by **who can provide it** |
| Relation to the gap register | Breaks the gaps G01–G31 in [adb-benchmark-gaps.md](adb-benchmark-gaps.md) into individual, checkable items (MI-nn). The gap register remains the master record |

## Rules

1. **Section A items come only from official ADB materials.** They are never filled by estimation, by analogy, from news articles, or from other participants' public work.
2. **Section B items are project decisions.** You may decide them, but each decision must be recorded before any result it affects is produced.
3. When an item is closed, record: source document and section (or decision record), the value, the date, and who confirmed it.

---

## A. Must come from official ADB materials

### A1. Hazard and probability (component C1)

| ID | Missing input | Why it is needed | Expected form | Gap |
|---|---|---|---|---|
| MI-01 | Earthquake occurrence rate for each country, and for shared events | Event-count distribution | Rate per stated time unit | G01 |
| MI-02 | Earthquake severity variable (magnitude, intensity, or other index) and how it is measured for the trigger | Payout depends on it | Definition plus units | G01 |
| MI-03 | Severity bins and their probabilities or exceedance rates | Severity distribution | Table | G01, G04 |
| MI-04 | Process definition: is the count Poisson? Annual or over the whole term? Are years independent? | Choosing F-H1 or another form | Text or formula | G04 |
| MI-05 | Whether the per-event random quantity is severity or payout, and its discretisation | Compound sum (F-H3) | Definition | G04, G10 |
| MI-06 | Precipitation trigger index and threshold, per country | Trigger probability | Definition plus value | G06 |
| MI-07 | Precipitation trigger probability or rate per country, and its time basis | Precipitation distribution | Value(s) | G06 |
| MI-08 | Meaning of "one precipitation payout per term": at most one trigger counted? One evaluation per term? | Payout rule F-C3 | Text | G06 |

### A2. Dependence (component C2)

| ID | Missing input | Why it is needed | Expected form | Gap |
|---|---|---|---|---|
| MI-09 | Shared-shock structure: which events affect both countries | Joint model | Definition | G05 |
| MI-10 | Shared-event rate, and whether the own-country rates include it | Feasibility check (F-D2) | Values | G05 |
| MI-11 | Severity rule within a shared event: identical, independent, or linked | Joint severity | Definition | G05 |
| MI-12 | Conditional trigger probabilities | Correlated triggers [SPEC §3, §7] | Values | G05 |
| MI-13 | Dependence between precipitation triggers across countries, and between precipitation and earthquakes | Joint distribution | Definition | G06 |

### A3. Contract and payout (components C3, C4)

| ID | Missing input | Why it is needed | Expected form | Gap |
|---|---|---|---|---|
| MI-14 | Earthquake payout step table: thresholds and amounts per country | Payout function F-C1 | Table | G02 |
| MI-15 | Boundary inclusivity at each threshold (`≥` or `>`) | Boundary tests; exact results | Statement | G02 |
| MI-16 | Attachment point(s), if different from the first step | Attachment [SPEC §3] | Values | G02 |
| MI-17 | Accumulation across several earthquakes in the term: additive with cap, largest event only, step-up, resets | Determines whether F-H4, F-H7, F-H8 apply | Definition | G03 |
| MI-18 | Precipitation payout amount: full USD 10M or partial | Payout F-C3 | Value(s) | G06 |
| MI-19 | Confirmation that USD 70M and USD 10M are hard caps per peril | Caps F-C2 | Statement | G02, G03 |
| MI-20 | Confirmation that bond loss is the sum of the peril payouts, capped at USD 80M, with no transfer of unused cover between perils | `L_i` (F-C4); exhaustion condition for R5 | Statement | G03 |
| MI-21 | Smallest monetary unit of all payout amounts | Exact integer money; exact R5 equality | Implied by MI-14 and MI-18 | G02 |

### A4. Exact computation (component C5)

| ID | Missing input | Why it is needed | Expected form | Gap |
|---|---|---|---|---|
| MI-22 | Definition of "capped term-state convolution": what the state is, what is convolved, the order of capping | Exact reference engine | Formula or algorithm | G10 |
| MI-23 | State discretisation and truncation rule (e.g. maximum event count) used by ADB | Matching reference precision | Values | G10 |
| MI-24 | Whether the exact references are computed over the full 3-year term or per year | Units of every target | Statement | G04, G09 |
| MI-25 | Order of variables or conventions in any official file format | Loading official data correctly | Schema | G12 |

### A5. Targets and references (components C9, C10; acceptance AC-1)

| ID | Missing input | Why it is needed | Expected form | Gap |
|---|---|---|---|---|
| MI-26 | Threshold `T` for R3 and R4: value(s); same for both targets? Same for all scenarios? | R3, R4 | Value(s) | G08 |
| MI-27 | Confirmation that R2 and R5 use `L1, L2` as bond losses and `P1 = P2 = USD 80M` | Target definitions | Statement | G09 |
| MI-28 | Exact reference values: which targets for which scenarios (up to 5 × 5 = 25 numbers) | Acceptance AC-1 | Table | G09 |
| MI-29 | Units of reference values (USD, millions of USD, or fraction of principal) | Comparing results | Statement | G09 |
| MI-30 | Precision of reference values (digits, rounding) | Setting comparison limits | Statement | G09, G11 |
| MI-31 | Numerical tolerance per target (absolute and/or relative) | Acceptance AC-1 [SPEC §9 "documented numerical tolerances"] | Values | G11 |

### A6. Scenarios (scenario manager, C1 and C2)

| ID | Missing input | Expected form | Gap |
|---|---|---|---|
| MI-32 | **Base** scenario: complete parameter set | Configuration | G07 |
| MI-33 | **Independent** scenario: which dependencies are removed; are marginals preserved? | Override list | G07 |
| MI-34 | **Common-shock** scenario: changes to the shared structure or rate | Override list | G07 |
| MI-35 | **Rain-stress** scenario: which precipitation parameters change and by how much | Override list | G07 |
| MI-36 | **Rain-cover** scenario: whether it changes cover amount, trigger or payout | Override list | G07 |
| MI-37 | Copula/graph family and parameters, if any scenario uses them | Definition | G24 |

### A7. Official materials and rules

| ID | Missing input | Gap |
|---|---|---|
| MI-38 | Official challenge brief, benchmark package and evaluation harness, if any | G12 |
| MI-39 | Fair Data Use Agreement: what may be stored, committed, shared, or processed with AI tools | G12 |
| MI-40 | Current rules, deadlines and eligibility. Secondary sources mention 7 public plus 6 holdout scenarios, versus the spec's 5; this must be clarified | G12, review W9 |

---

## B. Project decisions (you decide; record before use)

| ID | Decision | Recommendation | Needed before | Gap |
|---|---|---|---|---|
| MI-41 | Confidence level; number of replicates | **Level decided 27 November 2026:** 95% two-sided by default, configurable, recorded with every result. **Replicate count still open** (fix per experiment) | E3 (level: done), E8 (replicates) | G14 |
| MI-42 | Definition of one probability-model evaluation (query): batches, conditionals, contractions, caching | Fix before any comparison is run. *E1 status: the counter records both `calls` and `evaluations` per phase, so either definition can be applied later; nothing is decided* | E8 (counting), comparisons | G13 |
| MI-43 | Query and wall-time budgets | Decide with the comparison protocol | Comparisons | G14 |
| MI-44 | Held-out configurations: how they are generated, who holds them | Decide before Phase 1 results | Final evaluation | G15 |
| MI-45 | Scaling regimes (at least three) and the source of reference truth for each | Decide before the scalability experiment | AC-6 | G17, G18 |
| MI-46 | Measurable go/no-go criterion | Agree before results are seen | Gate B | G19 |
| MI-47 | Reference hardware and thread policy | This machine; fixed BLAS threads | Resource report | G20 |
| MI-48 | Statistical test limits (e.g. z-limit for unbiasedness tests). **Decided 30 November 2026 for the one E3 coverage test only:** at least 1,862 of 2,000 intervals, fixed seed. **Limits for later stages are still open** | See the test plan §2 | E8 | — |
| MI-49 | Money unit for synthetic tests | USD 1. *E1 status: used in tests only. The engine has no global unit; every amount carries its own unit, so the ADB unit (MI-21) remains open* | E1 | — |
| MI-50 | Approve Hypothesis and psutil as development dependencies | Approve | E4 / resource report | — |
| MI-51 | Engine location and layout changes (engine plan §2; review warnings W4, W5, W6) | Standalone `engine/` package | E1 | — |
| MI-52 | Source precedence (W2) and tolerance rule (W3) | Official ADB governs benchmark definitions; tolerances only from official material | E11 | — |

## C. Document and environment issues

| ID | Issue | Status |
|---|---|---|
| MI-53 | `PROJECT_SPECIFICATION.pdf` is not in the repository. All work uses the copy supplied in the conversation (G31) | Open |
| MI-54 | Erratum: the zero-hit "3/n" bound in `mathematical-requirements.md` §6.2 is one-sided (formula reference §10) | **Closed 27 November 2026.** Corrected in `mathematical-requirements.md` §6.2: one-sided ≈ 3.00/n, two-sided ≈ 3.69/n |
| MI-55 | quimb compatibility with Python 3.13 on Windows (quantum-inspired engine only) | Unchecked; not installed |

---

## D. Request checklist for the organiser

Send these requests once MI-39 (the data agreement) is understood. Each line maps to the items above.

- [ ] Challenge brief, benchmark specification, and any evaluation package or harness (MI-38)
- [ ] Fair Data Use Agreement text (MI-39)
- [ ] Current rules and deadlines; number of public and holdout scenarios (MI-40)
- [ ] Earthquake model: process, rates, severity variable, bins, time basis (MI-01 to MI-05)
- [ ] Precipitation model: index, threshold, probability, payout, "one payout per term" meaning (MI-06 to MI-08, MI-18)
- [ ] Shared-shock structure and parameters (MI-09 to MI-13)
- [ ] Payout tables, boundary inclusivity, accumulation rule, caps (MI-14 to MI-21)
- [ ] Definition of the capped term-state convolution and its truncation (MI-22 to MI-25)
- [ ] Threshold `T`; reference values with units, precision and tolerances (MI-26 to MI-31)
- [ ] Definitions of all scenarios (MI-32 to MI-37)

## E. What is not missing

These are already given by the spec and need no external input:
- the five target definitions [§4]
- the two-country structure, principals, peril split and term [§4]
- the scenario names [§3]
- the list of required estimators [§3, §9]
- the integrity rules for comparison [§5.4]
- the MVP acceptance tests [§9]

Standard estimator and interval mathematics (formula reference §5 to §7) also needs no ADB input.

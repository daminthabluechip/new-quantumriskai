# QuantumRisk AI: Requirements Analysis

| | |
|---|---|
| Status | Draft for approval |
| Date | 27 November 2026 |
| Source of truth | *QuantumRisk AI: Product Details and Technical Specification*, concept v1.0, 9 November 2026, 5 pages |
| Source note | The task refers to `PROJECT_SPECIFICATION.pdf` in the repository root. **That file was not in the repository on 27 November 2026.** This analysis uses the specification supplied in the conversation (`QuantumRisk_AI_Product_Specification.pdf`). Confirm they are the same document. |

## Tag convention

Used in all project documents.

| Tag | Meaning |
|---|---|
| **[PDF §n]** | Stated in the specification, section n. Quoted or closely paraphrased |
| **[DERIVED]** | Follows logically from the specification; needs confirmation |
| **[REC]** | Technical recommendation by the developer. Not a requirement |
| **[STD]** | Standard mathematics, used to explain or test. It is **not** a claim about how ADB's model works |
| **[GAP-nn]** | Missing information. See [research/adb-benchmark-gaps.md](research/adb-benchmark-gaps.md) |

---

## 1. Product summary [PDF §Executive Summary, §1]

- QuantumRisk AI is a proposed decision-support platform for modelling **correlated losses from natural catastrophes** across countries, hazards and insured assets.
- It combines catastrophe event probabilities, dependency models, contract payout logic and quantum-inspired computational methods. These are used to estimate expected losses and extremely rare joint outcomes.
- **Initial target:** the ADB Quantum Innovation Challenge benchmark.
- **Initial geographic scope:** Kyrgyz Republic and Tajikistan.
- **Initial hazards:** earthquake and extreme precipitation.
- **Delivery model:** a research toolkit first, then an enterprise web application and API.
- **Recommendation in the PDF:** develop a benchmark-first research MVP before investing in a production platform.
- **Constraint in the PDF:** "No quantum advantage should be claimed without measured evidence."
- **ClimateGuard:** a possible hazard-data interface, not a substitute for the risk engine.

---

## 2. Product modules [PDF §3]

The PDF lists **ten** modules. **Eight** have MVP priority ("MVP" or "MVP research"). [DERIVED] The "eight proposed product modules" are those eight. The other two are listed for completeness.

### 2.1 The eight MVP modules

| ID | Module | Key functionality [PDF §3] | Priority [PDF] |
|---|---|---|---|
| M1 | Data ingestion | Import hazard event rates, exceedance curves, country/peril exposure, contract terms, reference benchmarks; validate data schemas | MVP |
| M2 | Dependence modelling | Model common shocks, correlated triggers, scenario multipliers, independent and conditional event rates | MVP |
| M3 | Loss and payout engine | Apply attachment thresholds, sub-limits, payout steps, caps, contract duration and portfolio aggregation | MVP |
| M4 | Classical benchmark engine | Exact small-state enumeration, Monte Carlo, scrambled Sobol, stratification and importance sampling | MVP |
| M5 | Quantum-inspired engine | Tensor-network representations and sampling/proposal strategies with reproducible comparisons | MVP research |
| M6 | Scenario manager | Run base, independent, common-shock, rain-stress and rain-cover scenarios; support sensitivity analysis | MVP |
| M7 | Risk analytics | Expected principal loss, joint attachment, exceedance probability, stop-loss expectation, both-bond exhaustion and confidence intervals | MVP |
| M8 | Experiment tracking | Log seeds, algorithms, versions, resource budget, runtime, memory and accuracy | MVP |

### 2.2 Modules outside the MVP

| ID | Module | Key functionality [PDF §3] | Priority [PDF] |
|---|---|---|---|
| M9 | Web dashboard | Compare scenarios, risk curves, uncertainty and result provenance; export reports | Phase 2 |
| M10 | Enterprise integration | REST APIs, role-based permissions, audit trails, secure deployment, external data connectors | Commercial |

### 2.3 Module dependencies

[REC] Module dependencies are analysed in [research/mathematical-requirements.md §2](research/mathematical-requirements.md). In brief:

- M1 feeds everything.
- M2 (probabilities) and M3 (payouts) are independent of each other.
- M4 and M5 consume M2, M3 and the target definitions from M7.
- M8 wraps M4 and M5.
- M9 reads results only.

---

## 3. The five scenarios [PDF §3, §4]

| Key [REC] | Scenario name [PDF] | Definition in the PDF |
|---|---|---|
| `base` | Base | None, name only |
| `independent` | Independent | None, name only |
| `common_shock` | Common-shock | None, name only |
| `rain_stress` | Rain-stress | None, name only |
| `rain_cover` | Rain-cover | None, name only |

[PDF §4] "The benchmark also defines five scenarios and exact reference answers." The PDF itself contains **neither the scenario definitions nor the answers** → [GAP-07], [GAP-09].

---

## 4. The five risk targets [PDF §4]

Notation:
- `L_i` is the principal loss of country `i`'s bond, for `i` = 1, 2.
- `P_i` is the principal of bond `i`.
- `L = L_1 + L_2` is the portfolio loss.
- `T` is a chosen threshold.

| # | Target | Definition [PDF] | Business interpretation [PDF] |
|---|---|---|---|
| R1 | Expected principal loss | `E[L]` | Expected contract loss over a specified term |
| R2 | Joint attachment probability | `P(L1 > 0 and L2 > 0)` | Likelihood both countries have payouts |
| R3 | Portfolio exceedance probability | `P(L > T)` | Likelihood total loss exceeds a chosen threshold |
| R4 | Expected stop-loss | `E[max(L − T, 0)]` | Expected amount above the threshold |
| R5 | Both bonds exhausted | `P(L1 = P1 and L2 = P2)` | Very rare maximum-loss joint event |

**Uncertainty and efficiency** [PDF §4] is a sixth row in the same table: interval width, error, samples, time and memory. It describes the quality and cost of an estimate, not a sixth risk target. This matches "all five risk targets" [PDF §5.2].

Notes:
- [GAP-08] The value of `T` is not given. Whether there is one threshold or several is not stated.
- [DERIVED] R3 uses a strict inequality. When payouts are discrete steps, `L` can equal `T` exactly, so the inequality must be implemented exactly as written.
- [DERIVED] R5 compares money values for exact equality. Payouts must therefore be represented exactly (see [REC] integer money in the architecture).
- [PDF §5.1] All targets are "expectations of functions of these payouts". For example, R2 = `E[1{L1>0}·1{L2>0}]`.

---

## 5. ADB benchmark configuration [PDF §4, §5.1]

| Item | Value [PDF] |
|---|---|
| Countries | 2: Kyrgyz Republic and Tajikistan |
| Principal per country | USD 80 million |
| Earthquake component | USD 70 million per country |
| Precipitation component | USD 10 million per country |
| Term | 3 years |
| Earthquake payout form | Stepwise |
| Precipitation payout | One precipitation payout per term |
| Scenarios | Five (§3 above) |
| Reference answers | Exact; defined by the benchmark; **not in the PDF** |
| Model to reproduce [PDF §5.1] | "ADB's compound Poisson earthquake model, shared-shock structure, precipitation triggers and capped term-state convolution as the authoritative small example" |
| Status of the values [PDF §4] | "These values are test fixtures, not product forecasts." |

Everything else needed to compute the benchmark is missing. See [research/adb-benchmark-gaps.md](research/adb-benchmark-gaps.md).

---

## 6. Required input datasets and fields [PDF §7]

| Data group | Minimum fields [PDF] | Validation considerations [PDF] |
|---|---|---|
| Hazard rates | Peril, geography, occurrence rate, magnitude/severity bins, exceedance probability | Units, monotonic exceedance curves, temporal consistency |
| Dependence | Shared-event rates, conditional trigger probabilities, copula/graph parameters | Feasibility of rates, symmetry assumptions, stress ranges |
| Exposure | Country/zone, asset type, insured value, currency, coverage | Currency normalisation, geographic resolution, missing values |
| Contracts | Principal, triggers, payout steps, limits, caps, term, threshold | Boundary tests, caps, event accumulation |
| Reference results | Scenario, metric, exact value, tolerance | Version-controlled canonical fixtures |

Governance requirements [PDF §7]:
- "Use synthetic or openly licensed inputs for initial research unless specific datasets are approved."
- "ADB rules require a Fair Data Use Agreement for sensitive challenge data."
- "Implement provenance, access restrictions, retention policies and controls against exposing proprietary risk or customer data."

[DERIVED] Exposure data may not be needed for the ADB benchmark, because its payouts are parametric (triggered by hazard measures, not by measured losses) → [GAP-22].

---

## 7. Functional requirements

Phase uses the PDF's module priority where it gives one, otherwise [REC]. MVP-R = MVP research, P2 = Phase 2, COM = Commercial.

### 7.1 Data ingestion (M1)

| ID | Requirement | Source | Phase |
|---|---|---|---|
| FR-01 | Import hazard event rates and exceedance curves | §3, §7 | MVP |
| FR-02 | Import exposure | §3, §7 | MVP |
| FR-03 | Import contract terms | §3, §7 | MVP |
| FR-04 | Import reference benchmarks as version-controlled fixtures | §3, §7 | MVP |
| FR-05 | Validate schemas and all §7 validation considerations | §3, §7 | MVP |

### 7.2 Dependence modelling (M2)

| ID | Requirement | Source | Phase |
|---|---|---|---|
| FR-06 | Common shocks | §3 | MVP |
| FR-07 | Correlated triggers, including conditional trigger probabilities and copula/graph parameters | §3, §7 | MVP |
| FR-08 | Scenario multipliers | §3 | MVP |
| FR-09 | Independent and conditional event rates | §3 | MVP |

### 7.3 Loss and payout engine (M3)

| ID | Requirement | Source | Phase |
|---|---|---|---|
| FR-10 | Attachment thresholds, sub-limits, payout steps, caps | §3 | MVP |
| FR-11 | Contract duration | §3 | MVP |
| FR-12 | Portfolio aggregation `L = Σ_i c_i(X)` | §3, §5.1 | MVP |
| FR-13 | Reproduce ADB's compound Poisson earthquake model, shared shocks, precipitation triggers and capped term-state convolution | §5.1 | MVP |

### 7.4 Classical benchmark engine (M4)

| ID | Requirement | Source | Phase |
|---|---|---|---|
| FR-14 | Exact small-state enumeration | §3 | MVP |
| FR-15 | Monte Carlo, scrambled Sobol, stratified sampling, importance sampling | §3, §9 | MVP |
| FR-16 | Repeated-run statistics for each estimator | §9 | MVP |

### 7.5 Quantum-inspired engine (M5)

| ID | Requirement | Source | Phase |
|---|---|---|---|
| FR-17 | Tensor-network factorisation (matrix product state or tensor train) of the joint event probability model | §5.2 | MVP-R |
| FR-18 | Preserve dependence and tail-relevant structure; measure approximation error and parameter count | §5.2 | MVP-R |
| FR-19 | Tail-aware importance-sampling proposals; unbiased likelihood reweighting where applicable | §5.2 | MVP-R |
| FR-20 | Estimate all five targets with repeated independent trials and comparable budgets | §5.2 | MVP-R |
| FR-21 | Evaluate compression, effective sample size, error per query and scaling against well-tuned classical baselines | §5.2 | MVP-R |
| FR-22 | Documented ablations. The method may legitimately fail to outperform baselines | §9 | MVP-R |
| FR-23 | Fallback tracks if the method does not improve results: low-rank copulas, sequential Monte Carlo, rare-event splitting; gate-based amplitude estimation as an optional theoretical track | §5.3 | Conditional |

### 7.6 Scenario manager (M6)

| ID | Requirement | Source | Phase |
|---|---|---|---|
| FR-24 | Run the five scenarios | §3 | MVP |
| FR-25 | Sensitivity analysis | §3 | MVP |
| FR-26 | Each job has an immutable configuration | §6 | MVP |

### 7.7 Risk analytics (M7)

| ID | Requirement | Source | Phase |
|---|---|---|---|
| FR-27 | Compute R1 to R5 | §3, §4 | MVP |
| FR-28 | Confidence intervals, interval width, error, samples, time, memory | §3, §4 | MVP |

### 7.8 Experiment tracking and comparison integrity (M8)

| ID | Requirement | Source | Phase |
|---|---|---|---|
| FR-29 | Log seeds, algorithms, versions, resource budget, runtime, memory and accuracy | §3 | MVP |
| FR-30 | Reproducible result manifest per job | §6 | MVP |
| FR-31 | Report exact reference error, confidence intervals or repeated-run variability, runtime, peak memory and total probability-model evaluations | §5.4 | MVP |
| FR-32 | Keep training costs distinct from inference/query costs | §5.4 | MVP |
| FR-33 | Compare on both equal wall-time and equal-query budgets | §5.4 | MVP |
| FR-34 | Identical scenario definitions, seeds where appropriate, held-out configurations | §5.4 | MVP |
| FR-35 | Resource report: CPU/GPU model, elapsed time, memory, queries. Quantum resource estimates only if quantum circuits are actually proposed | §9 | MVP |
| FR-36 | Scalability experiment over at least three portfolio sizes or state-space regimes | §9 | MVP |
| FR-37 | One-command setup and run; locked dependencies; saved seeds, configuration and tests | §9 | MVP |

### 7.9 Workflows, dashboard and platform (M9, M10)

| ID | Requirement | Source | Phase |
|---|---|---|---|
| FR-38 | The five user workflows (§9 of this document) | §8 | P2 |
| FR-39 | Compare scenarios, risk curves, uncertainty and provenance; export PDF/CSV reports | §3, §8 | P2 |
| FR-40 | API for job submission, scenario validation, results and exports | §6 | P2 |
| FR-41 | Queue-backed workers with per-job timeouts, retries and resource limits | §6 | P2 |
| FR-42 | Authenticated runs, result storage, role-based views | §6, §10 | P2 |
| FR-43 | Role-based permissions, audit trails, secure deployment, external data connectors | §3 | COM |

### 7.10 Controls [PDF §13]

| ID | Requirement | Phase [REC] |
|---|---|---|
| FR-44 | Label every output with model version, assumptions, data source and uncertainty. Never present stochastic estimates as guaranteed payouts | MVP |
| FR-45 | Require expert review before financial decisions. The platform does not price or issue insurance instruments | P2 |
| FR-46 | Encryption, least privilege, audit logging, workload segregation | Designed now; full in COM |
| FR-47 | Test model drift, scenario plausibility, numerical stability and tail-event sensitivity | MVP (stability, tail); later (drift) |
| FR-48 | Formal change control for contract definitions, threshold logic and approved production models | MVP (versioning); COM (formal process) |

---

## 8. Non-functional requirements and constraints

| Constraint | Source |
|---|---|
| No quantum advantage claimed without measured evidence | §Exec, §1 |
| An apparent advantage is invalid if strong classical baselines or state-preparation overheads are ignored | §5.4 |
| Quantum resource claims must include distribution loading, reversible payout logic, circuit depth, error mitigation and fault-tolerance assumptions | §5.3 |
| Each job has an immutable configuration and a reproducible result manifest | §6 |
| Synthetic or openly licensed data unless datasets are approved; Fair Data Use Agreement for sensitive challenge data | §7 |
| Benchmark values are test fixtures, not product forecasts | §4 |
| Pricing and sales projections are not validated | §12 |
| Tensor-network library choice "subject to technical validation" | §6 |
| **No deployment** in the current engagement | Project instruction |
| Solo developer on Windows | Project instruction |

---

## 9. User workflows [PDF §8]

1. A risk analyst selects a portfolio or uploads a validated scenario bundle.
2. The analyst selects hazards, dependency assumptions, contract parameters and computational budget.
3. The system executes exact or sampled engines and attaches run metadata.
4. The analyst compares expected loss, rare joint risks, uncertainty and resource efficiency across scenarios.
5. A reviewer approves results and exports a technical PDF/CSV report with model assumptions and audit references.

---

## 10. MVP acceptance criteria [PDF §9]

| MVP deliverable | Acceptance test [PDF, verbatim] |
|---|---|
| ADB reference implementation | Reproduces five scenarios and all five exact focus targets to documented numerical tolerances. |
| Classical estimators | Monte Carlo, Sobol, stratified and importance-sampling implementations with repeated-run statistics. |
| Quantum-inspired prototype | Working executable method and documented ablations; may legitimately fail to outperform baselines. |
| Reproducibility | One-command setup/run; locked dependencies, saved seeds, configuration and tests. |
| Resource report | CPU/GPU model, elapsed time, memory, queries; quantum estimates only if quantum circuits are actually proposed. |
| Scalability experiment | At least three portfolio sizes or state-space regimes with measured accuracy-cost behavior. |

**Go/no-go gate [PDF §9]:** "continue to productization only if validation demonstrates credible value over established methods, or if the approach reveals a defensible research contribution attractive to a target customer."

The measurable pass conditions proposed for each criterion are in [testing/testing-strategy.md](testing/testing-strategy.md).

---

## 11. Roadmap stated in the PDF [PDF §10]

| Stage | Indicative timeframe | Outcome |
|---|---|---|
| Phase 0 research sprint | 2 weeks | Reproduce ADB benchmark, implement first quantum-inspired variant and evaluate feasibility |
| Phase 1 research MVP | 6–8 weeks | Robust estimators, benchmark harness, ablation studies, reproducible technical report |
| Phase 2 platform alpha | 8–12 weeks | API, scenario UI, authenticated runs, result storage and reporting |
| Phase 3 pilot | 3–6 months | Selected partner dataset, risk-model validation, security review and analyst feedback |
| Phase 4 commercial release | Subject to pilot | SLA, deployment options, customer onboarding, support and model governance |

[DERIVED] The PDF timeframes assume the six-role team of §11. They are not a solo estimate.

---

## 12. Out of scope now

- Deployment, cloud hosting, VPC (project instruction).
- Phase 3 and Phase 4 work.
- Pricing, billing, sales features [PDF §12].
- Gate-based quantum circuits, unless the optional §5.3 track is explicitly approved.
- The enterprise integration module (M10), beyond keeping the design compatible with it.

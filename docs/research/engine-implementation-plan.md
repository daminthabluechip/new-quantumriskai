# QuantumRisk AI: Mathematical Engine Implementation Plan

| | |
|---|---|
| Status | **E1 (engine core) and E2 (risk metrics) implemented on 27 November 2026; see §10.** All other steps are not started and not approved |
| Date | 27 November 2026 |
| Sources | Product specification concept v1.0 (9 Nov 2026), plus every document in `docs/` |
| Companion documents | [mathematical-formula-reference.md](mathematical-formula-reference.md) (formulas), [missing-research-inputs.md](missing-research-inputs.md) (what is missing), [../testing/mathematical-engine-test-plan.md](../testing/mathematical-engine-test-plan.md) (tests) |

## How to read the labels

Every statement in this document carries one of three labels. They match the three categories you asked to keep separate.

| Label | Meaning |
|---|---|
| **[SPEC]** | Explicitly supported by the specification (section given) |
| **[PROPOSED]** | A proposed implementation decision. Needs your approval. It is never a claim about ADB's model |
| **[ADB]** | Information that can only come from official ADB materials. Listed with IDs in [missing-research-inputs.md](missing-research-inputs.md) |

Where standard textbook mathematics is used, it is a [PROPOSED] implementation technique, and the formula reference marks it [STD].

---

## 1. Readiness summary

| Component | Generic implementation (synthetic tests only) | ADB benchmark use |
|---|---|---|
| C0 Engine core (types, money, RNG, query counter) | **Ready** | Ready |
| C1 Probability and hazard modelling | **Ready for standard forms** | **Blocked**: rates, severity bins, process definition (MI-01 to MI-08) |
| C2 Dependence and common-shock modelling | **Ready for standard forms** | **Blocked**: shared-shock structure (MI-09 to MI-13) |
| C3 Contract and payout modelling | **Ready for generic primitives** | **Blocked**: payout tables, accumulation rule (MI-14 to MI-21) |
| C4 Portfolio loss calculation | **Ready** | Ready once C3 is defined |
| C5 Classical benchmark algorithms (exact) | **Ready** for finite distributions | **Blocked**: term-state convolution definition (MI-22, MI-23) |
| C6 Monte Carlo simulation | **Ready** | Needs C1 to C3 |
| C7 Scrambled Sobol sampling | **Ready** | Needs C1 to C3, and a fixed-dimension sampler |
| C8 Stratification and importance sampling | **Ready** | Needs C1 to C3 |
| C9 Risk metric calculations | **Ready**: definitions are in the spec | **Blocked** for R3 and R4 values: threshold T (MI-26) |
| C10 Confidence intervals and uncertainty | **Ready** | Confidence level is a project decision (MI-41) |
| Reference validation (acceptance AC-1) | — | **Blocked**: reference values and tolerances (MI-28 to MI-31) |

**Bottom line:**
- Every component can be **built and verified on synthetic test models** using standard mathematics with independent checks. No ADB values are needed for that.
- **No component can be configured for the ADB benchmark**, and acceptance AC-1 cannot be attempted, until the official materials arrive.
- Four documentation warnings from the earlier review (W2, W3, W4, W6) are still unapproved. W4 and W6 affect the engine's internal structure and should be settled before coding (section 9).

---

## 2. Where the engine goes in the existing system

### 2.1 Current backend (reviewed)

```text
backend/app/
  api/        HTTP routers (system, catalog), dependency helpers
  core/       settings, error handling, request-ID middleware
  models/     catalog.py: specification reference data (names, definitions, status); no maths
  schemas/    Pydantic response models
  services/   system_service.py, catalog_service.py
  main.py     app factory, CORS
```

The backend contains no mathematics, no job execution and no persistence. Its `models/` folder holds **domain descriptions**, not probability models.

### 2.2 Recommendation [PROPOSED]

Implement the engine as the **standalone Python package `quantumrisk` in a top-level `engine/` folder**, exactly as the approved architecture says (`docs/architecture/system-architecture.md` §2, §4; `project-structure.md` §1). The FastAPI backend then uses it through one thin adapter.

```text
engine/                              NEW: standalone package, no FastAPI or database imports
  pyproject.toml
  src/quantumrisk/
    core/          C0: money, probability/rate types, state spaces, PMFs, RNG, QueryCounter, errors
    hazard/        C1: event-count and severity models
    dependence/    C2: common-shock and conditional-trigger models
    payout/        C3: contract primitives (attachment, steps, sub-limits, caps, term)
    portfolio/     C4: aggregation of contract payouts into L1, L2, L
    term_state/    joint term-state distribution (layer that may import hazard, dependence, payout)
    engines/
      common/      shared sampling and weighting utilities (weights, ESS, mixtures)
      exact/       C5: exact enumeration and capped convolution
      monte_carlo/ C6
      sobol/       C7
      stratified/  C8a
      importance/  C8b
    metrics/       C9: R1-R5 definitions and evaluation
    uncertainty/   C10: intervals, replicate statistics, accuracy measures
    tracking/      manifests, seeds, timings (minimal at first)
  tests/

backend/app/
  services/engine_service.py         LATER: adapter; translates API schemas to engine calls
  schemas/engine.py                  LATER: request and response models for runs
  api/v1/endpoints/runs.py           LATER: job submission and results (Phase 2)
```

This layout differs from `project-structure.md` §1 in four ways. Each needs approval.

| Change | Reason |
|---|---|
| `term_state/` is a separate layer | Resolves review warning **W4**: the term-state convolution needs both probability models and payout increments |
| `engines/common/` holds shared importance-weighting code | Resolves **W6**: the quantum-inspired engine can reuse weighting code without importing classical engines |
| `hazard/` and `dependence/` replace `models/hazard`, `models/dependence` | Avoids two different meanings of "models" across the backend and the engine; resolves **W5** |
| `portfolio/` is separate from `payout/` | Matches the component split requested in this review |

### 2.3 Why not inside `backend/app/` [PROPOSED]

| Reason | Detail |
|---|---|
| The spec puts a research toolkit before the web app [SPEC §1, §10] | Phase 0 and Phase 1 run from the command line and in tests, without a web server |
| Integrity rules need enforced import boundaries [SPEC §5.4] | Easier to enforce in a package with no web or database code |
| Reproducibility [SPEC §6, §9] | Engine results must not depend on server state, request handling or configuration |
| Long computations | The approved design runs jobs in a separate worker subprocess, never inside an HTTP request (`system-architecture.md` §5) |

### 2.4 How the backend will call it (later, Phase 2) [PROPOSED]

1. The router validates the request with Pydantic (`schemas/engine.py`).
2. `services/engine_service.py` converts the request into an immutable engine configuration and computes its hash.
3. For small exact computations on fixtures, the service may call the engine directly. Everything else becomes a job run by a worker subprocess (approved design).
4. Results are returned with their manifest. The frontend only displays them.

**Installing the engine into the backend environment** (`pip install -e ../engine`) is a later step that needs approval. **No installation is done now.**

---

## 3. Notation and shared data types

### 3.1 Notation [SPEC §4, §5.1]

| Symbol | Meaning | Source |
|---|---|---|
| `X` | Random outcome of the peril-country units, joint distribution `p(x)` | [SPEC §5.1] |
| `c_i(x)` | Payout of contract `i` for outcome `x` | [SPEC §5.1] |
| `L = Σ_i c_i(X)` | Portfolio loss | [SPEC §5.1] |
| `L1`, `L2` | Loss of the bond for country 1 and country 2 | [SPEC §4] |
| `P1`, `P2` | Principals (USD 80M each in the benchmark) | [SPEC §4] |
| `T` | Threshold for R3 and R4 | [SPEC §4]; value [ADB] MI-26 |

### 3.2 Shared engine types [PROPOSED]

| Type | Content | Rule |
|---|---|---|
| `Money` | `int64` count of a documented minimum unit | R5 tests `L_i = P_i` exactly. The unit must divide every contract amount (MI-21) |
| `Rate` | Non-negative float with a time basis (per year or per term) | Never silently converted to a probability |
| `Probability` | float64 in [0, 1] | Validated at construction |
| `DiscretePMF` | Integer support values, probabilities, and `omitted_mass` (truncation) | Sum of probabilities + omitted mass = 1 within tolerance |
| `JointPMF` | Probabilities over a grid of term states | Same normalisation rule; dimension order recorded |
| `OutcomeSamples` | `n × d` array of state indices, optional weights, sampler metadata | Weights present only for importance sampling |
| `PayoutTable` | Per-sample (or per-state) integer payouts for each contract | Pure function of outcomes |
| `TargetSpec` | Principals `P_i`, threshold(s) `T`, which targets to compute | `T` is a parameter, never a constant in code |
| `EstimateResult` | Per target: estimate, interval, interval method, replicate values, queries, timing | Every estimate carries its uncertainty or an "exact" label [SPEC §13] |

---

## 4. Components: responsibilities, inputs and outputs

Each component lists what the spec supports, what is proposed, and what must come from ADB.

### C0. Engine core

| | |
|---|---|
| Responsibility | Shared types, validation, randomness, and counting of probability-model evaluations |
| Inputs | — |
| Outputs | Types in §3.2; `make_rng_streams(root_seed, k)`; `QueryCounter` |
| [SPEC] | Log seeds and resource budget [§3]; report total probability-model evaluations, separating training from inference [§5.4] |
| [PROPOSED] | NumPy `SeedSequence.spawn` for independent streams; a counter wrapper as the only route to `p(x)`; integer money |
| [ADB] | None |
| Depends on | Nothing |

### C1. Probability and hazard modelling

| | |
|---|---|
| Responsibility | Distribution of each peril-country unit over the contract term: event counts, per-event severity, and precipitation trigger outcomes |
| Inputs | Occurrence rates with time basis; severity bins with exceedance probabilities or rates; term length; precipitation trigger parameters |
| Outputs | Per-unit event-count PMF; per-event severity PMF; per-unit term-state PMF (via `term_state/`) |
| [SPEC] | Hazard inputs: peril, geography, occurrence rate, magnitude/severity bins, exceedance probability [§7]. Validation: units, monotonic exceedance curves, temporal consistency [§7]. ADB model: "compound Poisson earthquake model" and "precipitation triggers" [§5.1]. Term: 3 years [§4] |
| [PROPOSED] | Standard Poisson and compound Poisson tools (formula reference F-H1 to F-H7). Bin probabilities from exceedance curves (F-H5). Truncation with a reported bound (F-H6) |
| [ADB] | Rates, bins, time basis, severity definition, precipitation trigger definition and probability: MI-01 to MI-08 |
| Depends on | C0 |

**Important:** the earthquake model is called compound Poisson in the spec, so standard compound Poisson tools are a reasonable [PROPOSED] candidate. The precipitation model is **not specified at all** beyond "triggers" and "one precipitation payout per term". No precipitation formula is proposed for the ADB case.

### C2. Dependence and common-shock modelling

| | |
|---|---|
| Responsibility | Joint behaviour across countries and perils: shared events, correlated triggers, independent and conditional rates, scenario multipliers |
| Inputs | Marginal hazard models (C1); shared-event rates; conditional trigger probabilities; copula/graph parameters; scenario multipliers |
| Outputs | Joint event model: either independent components to convolve, or a joint PMF |
| [SPEC] | Common shocks, correlated triggers, scenario multipliers, independent and conditional event rates [§3]. Inputs: shared-event rates, conditional trigger probabilities, copula/graph parameters [§7]. Validation: feasibility of rates, symmetry assumptions, stress ranges [§7]. ADB: "shared-shock structure" [§5.1] |
| [PROPOSED] | Standard common-shock Poisson as a candidate form (F-D1 to F-D3), with a feasibility check. Every dependence model declares whether it preserves marginals. No copula family is chosen |
| [ADB] | Whether the common-shock Poisson form applies; shared rate; joint severity rule in a shared event; precipitation dependence; scenario parameter changes: MI-09 to MI-13, MI-32 to MI-36 |
| Depends on | C0, C1 |

### C3. Contract and payout modelling

| | |
|---|---|
| Responsibility | Deterministic mapping from outcomes to the payout of each contract |
| Inputs | Contract terms: principal, triggers, attachment thresholds, payout steps, sub-limits, caps, term |
| Outputs | Integer payout per contract, per sample or per state |
| [SPEC] | Attachment thresholds, sub-limits, payout steps, caps, contract duration [§3]. Contract fields [§7]. ADB: USD 70M earthquake + USD 10M precipitation per country; stepwise earthquake payouts; one precipitation payout per term; 3-year term [§4] |
| [PROPOSED] | Generic primitives: step function with explicit boundary inclusivity, attachment, cap, sub-limit, at-most-k-payouts-per-term rule. Pure functions with no probabilities or randomness |
| [ADB] | Step table; boundary inclusivity; trigger variable; accumulation across events; whether unused cover moves between perils; precipitation payout amount: MI-14 to MI-21 |
| Depends on | C0 |

### C4. Portfolio loss calculation

| | |
|---|---|
| Responsibility | Aggregate contract payouts into `L1`, `L2` and `L` |
| Inputs | Payout table from C3; mapping from contracts to bonds (countries) |
| Outputs | Integer arrays `L1`, `L2`, `L` |
| [SPEC] | `L = Σ_i c_i(X)` [§5.1]; portfolio aggregation [§3]; per-country losses `L1`, `L2` [§4] |
| [PROPOSED] | Exact integer addition; checks that `0 ≤ L_i ≤ P_i` |
| [ADB] | Confirmation that each bond's loss is the sum of its earthquake and precipitation payouts and is capped at its principal (MI-20) |
| Depends on | C3 |

### C5. Classical benchmark algorithms (exact)

In the spec, the classical benchmark engine is one module [§3] covering exact enumeration and four samplers. In this plan, C5 is the **exact path** and its shared harness; the samplers are C6 to C8.

| | |
|---|---|
| Responsibility | Exact target values on small state spaces, with truncation bounds. Used as the reference for every sampler and for the quantum-inspired engine |
| Inputs | Joint term-state PMF (or independent components), payout and portfolio functions, `TargetSpec` |
| Outputs | Exact R1 to R5 values, the exact loss distribution, the exceedance curve, the truncation bound |
| [SPEC] | "Exact small-state enumeration" [§3]; "capped term-state convolution" as part of the authoritative ADB example [§5.1] |
| [PROPOSED] | Enumeration over a finite joint PMF (F-E1). Capped convolution (F-H7) or Panjer recursion followed by capping (F-H4, F-H8), **only** if the official definition confirms additive accumulation. Truncation bound reported with every result |
| [ADB] | Exact definition of the capped term-state convolution, state discretisation, truncation rule: MI-22, MI-23 |
| Depends on | C1, C2, C3, C4, C9 |

### C6. Monte Carlo simulation

| | |
|---|---|
| Responsibility | Unbiased estimates of R1 to R5 from independent samples of `X` |
| Inputs | A sampler for `X` (from C1 and C2), payout and portfolio functions, `TargetSpec`, budget, seed |
| Outputs | `EstimateResult` with per-replicate values and query count |
| [SPEC] | Monte Carlo [§3, §9]; repeated-run statistics [§9]; equal-query and equal-wall-time budgets [§5.4] |
| [PROPOSED] | Plain Monte Carlo (F-S1); binomial-specific intervals for probability targets (C10) |
| [ADB] | Model parameters only (via C1 to C3) |
| Depends on | C0 to C4, C9, C10 |

### C7. Scrambled Sobol sampling

| | |
|---|---|
| Responsibility | Randomised quasi-Monte Carlo estimates of R1 to R5 |
| Inputs | A **fixed-dimension** map from `[0,1)^d` to outcomes; `TargetSpec`; number of points `n = 2^m`; number of independent scramblings `R`; seed |
| Outputs | `EstimateResult` with the spread across scramblings |
| [SPEC] | "Scrambled Sobol" [§3]; "Sobol" in the acceptance tests [§9] |
| [PROPOSED] | `scipy.stats.qmc.Sobol(scramble=True)` (already installed). Uncertainty from `R` independent scramblings (F-S3), never from points within one sequence. Discrete inverse-CDF mapping (F-S2). A fixed maximum event count, with a reported truncation bound, if counts are sampled event by event |
| [ADB] | Model parameters only |
| Depends on | C0 to C4, C9, C10 |

### C8. Stratification and importance sampling

| | |
|---|---|
| Responsibility | Variance reduction for rare joint-tail targets (R3 to R5) |
| Inputs | Sampler for `X`, exact stratum probabilities (for stratification), proposal distribution `q` (for importance sampling), `TargetSpec`, budget, seed |
| Outputs | `EstimateResult` including weights summary and effective sample size for importance sampling |
| [SPEC] | "Stratification and importance sampling" [§3]; importance sampling in the acceptance tests [§9]; "unbiased likelihood reweighting where applicable" [§5.2] |
| [PROPOSED] | Stratified estimator with proportional or Neyman allocation (F-S4, F-S5). Importance sampling with defensive mixtures (F-S6 to F-S9). Per-target proposals with tuning cost recorded. Shared weighting code in `engines/common/` |
| [ADB] | Model parameters only. The choice of strata and proposals is a project decision |
| Depends on | C0 to C4, C9, C10 |

### C9. Risk metric calculations

| | |
|---|---|
| Responsibility | One shared definition of R1 to R5, applied to exact distributions, plain samples and weighted samples |
| Inputs | `L1`, `L2`, `L` (values with probabilities, or samples with optional weights); `P1`, `P2`; `T` |
| Outputs | Values of R1 to R5; the exceedance curve `P(L > t)` |
| [SPEC] | All five definitions [§4] (reproduced exactly in the formula reference, F-M1 to F-M5) |
| [PROPOSED] | Pure functions in `metrics/`. Strict `>` in R3 and exact integer equality in R5, as written in the spec. Consistency checks used as tests (F-M7) |
| [ADB] | Value(s) of `T` (MI-26); units in which reference values are expressed (MI-29) |
| Depends on | C0, C4 |

### C10. Confidence intervals and uncertainty estimation

| | |
|---|---|
| Responsibility | Intervals, standard errors, replicate statistics and accuracy measures appropriate to each estimator |
| Inputs | Estimator output (hit counts, sample values, weights, or replicate estimates); confidence level; exact reference when available |
| Outputs | Interval, interval method, width; bias, RMSE, relative error, empirical coverage |
| [SPEC] | Confidence intervals [§3, §4]; interval width, error, samples, time, memory [§4]; "exact reference error, confidence intervals or repeated-run variability" [§5.4] |
| [PROPOSED] | Wilson and Clopper–Pearson for Monte Carlo probabilities (F-U2, F-U3); CLT intervals for means (F-U1); Student-t across replicates (F-U4); weighted variance for importance sampling (F-S7). Binomial intervals are never used for weighted estimators |
| [ADB] | Nothing; the confidence level and replicate counts are project decisions (MI-41) |
| Depends on | C0 |

### Outside this list

| Item | Plan |
|---|---|
| Quantum-inspired engine (M5) | Not in the requested component list. It reuses C0, C9, C10 and `engines/common/`, and is planned after the classical engines (see `mathematical-requirements.md` §7) |
| Scenario manager (M6) | Applies typed overrides to configurations for C1 to C3. Scenario contents are [ADB] (MI-32 to MI-36) |
| Experiment tracking (M8) | A minimal manifest is part of C0 and `tracking/`. The full version comes later |

---

## 5. Dependencies

```mermaid
flowchart TB
  C0[C0 Core: types, money, RNG, QueryCounter]
  C1[C1 Hazard]
  C2[C2 Dependence]
  C3[C3 Contract and payout]
  C4[C4 Portfolio loss]
  TS[term_state: joint term-state distribution]
  C9[C9 Risk metrics]
  C10[C10 Uncertainty]
  C5[C5 Exact]
  C6[C6 Monte Carlo]
  C7[C7 Scrambled Sobol]
  C8[C8 Stratified and importance]
  COM[engines/common: weights, ESS, mixtures]

  C0 --> C1 & C3 & C9 & C10
  C1 --> C2
  C3 --> C4
  C1 --> TS
  C2 --> TS
  C3 --> TS
  C4 --> C9
  TS --> C5
  C9 --> C5 & C6 & C7 & C8
  C10 --> C6 & C7 & C8
  C1 & C2 --> C6 & C7 & C8
  C4 --> C6 & C7 & C8
  COM --> C8
  C5 -. validates .-> C6 & C7 & C8
```

Key relationships:
- **C3 and C4 do not depend on probabilities.** They can be built and tested independently of C1 and C2.
- **C9 depends only on loss values.** It is the same code for exact, sampled and weighted results.
- **C5 is the reference for everything else.** Every sampler is validated against C5 on models small enough to enumerate.
- **The term-state layer is where probability meets payout.** This is the review's W4 issue, resolved by giving it its own layer.

## 6. Recommended implementation order [PROPOSED]

Each step is one reviewable increment. "Synthetic" means invented **test** models, labelled as such, used only to check the code.

| Step | Component | Can start now? | Done when |
|---|---|---|---|
| E1 | C0 core: package scaffold, `Money`, `Probability`, `Rate`, `DiscretePMF`, RNG streams, `QueryCounter` | **Yes** | Unit tests pass; engine importable without FastAPI |
| E2 | C9 risk metrics on value–probability pairs and on samples | **Yes** | Hand-computed synthetic cases pass; all consistency identities hold |
| E3 | C10 uncertainty: Wilson, Clopper–Pearson, CLT, Student-t, accuracy measures | **Yes** | Match SciPy reference implementations to 1e-12 |
| E4 | C3 generic payout primitives and C4 portfolio aggregation | **Yes**, generic only | Boundary tests at, below and above every synthetic threshold |
| E5 | C1 standard hazard tools: Poisson PMF, truncation bounds, exceedance-to-bin conversion, compound Poisson by direct convolution and by Panjer recursion, capped convolution | **Yes**, as candidates | Direct and Panjer results agree; brute-force agreement on tiny cases |
| E6 | C2 standard common-shock tools, feasibility checks, marginal-preservation checks | **Yes**, as candidates | Marginals and covariance match closed forms |
| E7 | `term_state` + C5 exact engine on synthetic joint models | **Yes** | Exact results match brute-force enumeration |
| E8 | C6 Monte Carlo | **Yes** | Unbiasedness and interval coverage within pre-set limits |
| E9 | C7 scrambled Sobol | **Yes** | Same, across independent scramblings |
| E10 | C8 stratified and importance sampling | **Yes** | Unbiasedness, weight bounds, coverage |
| E11 | ADB configuration and reproduction (acceptance AC-1) | **No**: blocked on MI-01 to MI-31 | All published reference values match within official tolerances |

E1 to E10 correspond to roadmap Phase 0a plus the sampler steps 1.2 to 1.4. E11 is roadmap Phase 0b.

**Why this order:**
- Metrics and intervals (E2, E3) come first because every later test uses them.
- Payout (E4) needs no probabilities.
- The exact engine (E7) must exist before any sampler (E8 to E10), so samplers can be validated against it.

**One risk:** E5 and E6 build standard tools before ADB confirms its model uses them. They stay labelled "candidate" and are not wired to any ADB configuration until confirmed. If ADB's definitions differ, these components change; C0, C3 (primitives), C4, C9 and C10 do not.

## 7. Design rules for every component [PROPOSED]

1. **No ADB values in code.** Official parameters live only in configuration files that cite their source (PROJECT_RULES.md).
2. **Pure functions where possible.** C3, C4 and C9 have no randomness and no hidden state.
3. **Randomness only through passed-in generators.** No global random state.
4. **Every evaluation of `p(x)` goes through `QueryCounter`.**
5. **Every exact result reports its truncation bound.** Every sampled result reports its interval and how the interval was computed.
6. **Estimators never import reference values.** Only reference tests and the comparison harness may load them.
7. **Strict typing and validation at boundaries.** Invalid rates, probabilities or contract terms raise clear errors, never silent corrections.
8. **No new dependencies without approval.** E1 to E10 need only NumPy and SciPy, which are already installed.

## 8. Dependencies and environment

| Need | Status |
|---|---|
| NumPy 2.5.5, SciPy 1.18.1, pandas 3.1.1 | Installed in `backend\.venv` |
| `scipy.stats.qmc.Sobol` (C7), `scipy.stats.binomtest` (C10 test oracle), `scipy.stats.beta` (Clopper–Pearson) | Available (checked) |
| Hypothesis (property-based tests) | **Not installed**. Approval needed; plain parametrised pytest works meanwhile |
| psutil (peak memory, required by the resource report [SPEC §9]) | **Not installed**. Approval needed before the resource-report step |
| quimb (tensor networks) | **Not installed**. Needed only for the quantum-inspired engine; approval and Python 3.13 compatibility check needed |
| Engine package installed into the backend environment | Later, with approval |

## 9. Decisions needed before E1

| # | Decision | Recommendation |
|---|---|---|
| D1 | Engine location: standalone `engine/` package (approved architecture) or inside `backend/` | Standalone `engine/` (§2) |
| D2 | Approve the layout changes in §2.2, which resolve review warnings W4, W5, W6 | Approve |
| D3 | Resolve W2 (official ADB material governs benchmark definitions) and W3 (tolerances only from official material) | Approve both before E11; not needed for E1 to E10 |
| D4 | Approve Hypothesis and psutil as development dependencies | Hypothesis before E4; psutil before the resource report |
| D5 | Money unit for synthetic tests | USD 1 (any unit dividing all amounts is exact; MI-21 fixes it for ADB) |
| D6 | Confidence level for intervals (MI-41) | 95%, recorded in every result, changeable per run |

---

## 10. Implementation status

### 10.1 E1: engine core (implemented)

Design decisions: [ADR 0001](../architecture/adr/0001-engine-core.md).

| Planned item (§3.2, §4 C0) | Implemented as | Notes |
|---|---|---|
| `Money` | `core/money.py`: `Money`, `MoneyUnit`, `money_counts`, `exact_sum` | Explicit unit per amount; no global unit chosen (D5 handled without deciding MI-21) |
| `Rate`, `Probability` | `core/quantities.py`: `Rate`, `Duration`, `Probability` | No rate-to-probability conversion exists (MI-04) |
| `DiscretePMF`, `JointPMF` | `core/pmf.py` | Omitted mass explicit; `JointPMF.marginal` provided |
| State spaces | `core/state_space.py`: `Dimension`, `StateSpace` | Exact total size even when it exceeds int64 |
| RNG streams | `core/rng.py`: `SeedManager` | Keyed, order-independent streams; reuse refused; `describe()` for manifests |
| `QueryCounter` | `core/counters.py`: `CountingProbabilityModel`, `Phase`, `EvaluationLimit`, `CounterSnapshot` | Records **calls and evaluations** per phase, because the query definition (MI-42) is open |
| Shared configuration and validation | `core/config.py` (`NumericalTolerances`, `canonical_json`, `config_hash`); `core/validation.py`; `core/errors.py` | Tolerance 1e-12 is an internal check, not an ADB tolerance |
| Interfaces | `core/interfaces.py`: `ProbabilityModel` | Estimator and result interfaces deferred to the steps that need them |

### 10.2 Differences from this plan

| Plan said | What was done | Why |
|---|---|---|
| Layout of §2.2 (all component folders) | Only `core/` created | D2 not yet approved; no empty folders |
| `EstimateResult`, `TargetSpec` types (§3.2) | Not created | They belong to E2 and E3 and should be designed against real use |
| Minimal `tracking/` manifests (§4 C0) | Not created; `SeedManager.describe()` and `config_hash` provide the parts a manifest will need | Kept E1 to the requested scope |
| Separate engine environment and lock file | Engine tests run with `backend\.venv` | No new installation without approval (D4) |

### 10.3 Tests

233 engine tests, all passing. See [mathematical-engine-test-plan.md §11](../testing/mathematical-engine-test-plan.md).

### 10.4 E2: risk metrics (implemented; awaiting review)

Design and record: [e2-risk-metrics-implementation-plan.md](e2-risk-metrics-implementation-plan.md). Tests: [e2-risk-metrics-test-plan.md](../testing/e2-risk-metrics-test-plan.md).

The approved E2 decisions **override this plan** in these places:

| Earlier in this plan | Now |
|---|---|
| Component C9 in `metrics/` (§2.2, §4, §7) | **`analytics/`**, as in the approved project structure |
| `uncertainty/` for C10 (§2.2) | The project structure places intervals and accuracy in `analytics/`. To be confirmed when E3 is planned |
| C9 applies to exact, plain-sample and weighted-sample inputs (§4 C9) | E2 gives finite-distribution evaluation and per-outcome values only. Sample averaging belongs to the sampler stages |
| `TargetSpec` type (§3.2) | Replaced by `BondPair` plus one optional threshold `T` |

**E3 update (30 November 2026):** E3 is implemented in `analytics/` and approved. Student-t replaced the normal (`z`) interval for means. Where this document differs, the [E3 plan](e3-uncertainty-implementation-plan.md) applies.

**E4 update (30 November 2026):** E4 is implemented in `payout/` (including `portfolio.py`, as in the approved project structure; there is no separate `portfolio/` folder) and approved. See the [E4 plan](e4-payout-implementation-plan.md).

**E5 update (30 November 2026):** E5 is implemented in `models/hazard/` and `models/term_state/`, following the approved project structure (not the separate `hazard/` folder proposed in §2.2). It is approved and remains **candidate** mathematics. See the [E5 plan](e5-hazard-implementation-plan.md).

**E6 update (30 November 2026):** E6 is implemented in `models/dependence/`, for event **counts** only, and approved. F-D5 (joint capped totals) and severity within a shared event move to E7, with the joint term state. See the [E6 plan](e6-dependence-implementation-plan.md).

**E7 update (30 November 2026):** E7 is implemented in `models/term_state/joint_losses.py` and `engines/classical/`, for additive, candidate, synthetic models, and approved. It is not an ADB reproduction. Two points must be decided before E8: see the [E7 plan](e7-exact-engine-implementation-plan.md) §5.

**E8 update (1 December 2026):** E8 (plain Monte Carlo) is implemented in `engines/classical/` and approved. It was built **without** deciding either point: it reports no accuracy figures and does not define a query. Both must be settled before methods are compared. Its statistical limits (MI-48) are the proposed ones and are not approved. See the [E8 plan](e8-monte-carlo-implementation-plan.md).

**E9 update (1 December 2026):** E9 (scrambled Sobol) is implemented in `engines/classical/sobol.py` and approved. It adds a second file that uses SciPy, changing decision E3-9. See the [E9 plan](e9-sobol-implementation-plan.md).

**E10 update (1 December 2026):** E10 (stratified and importance sampling) is implemented in `engines/classical/` and approved. The proposed `engines/common/` folder is not used. With it, the sampler steps E8 to E10 are built; the shared decisions they depend on (queries, bounded references, statistical limits, run records) are still open. See the [E10 plan](e10-stratified-importance-implementation-plan.md).

**Run records update (1 December 2026):** minimal tracking and replay are implemented in `tracking/` and approved. Queries, bounded references and statistical limits remain open. See the [run records plan](run-records-implementation-plan.md).

**Comparison tool update (1 December 2026):** a comparison harness and model access counts are implemented, awaiting review. **G13 and G14 remain open**: the rules come from a protocol file, and only a draft exists. See the [comparison plan](comparison-harness-implementation-plan.md).

**Update (2 December 2026):** [comparison rules, version 1](comparison-rules-v1.md) were approved on the developer's instruction. G13 and G14 are closed for this project by that decision.

D2 is settled only for this folder name; its other layout changes remain open.

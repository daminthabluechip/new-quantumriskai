# QuantumRisk AI: Implementation Roadmap

**Status:** Draft for approval. **Date:** 27 November 2026.

## Working rules

- **Solo developer on Windows.** The PDF timeframes [PDF §10] assume the six-role team of [PDF §11]. They are shown for reference only and are **not** an estimate for this project.
- **Small increments.** Each increment is a separate, reviewable change. The next increment starts only after the previous one is approved.
- **Completion** means: tests pass, documentation updated, any formula's source cited, and the developer has approved it.
- **"Needs ADB?"** marks increments that cannot be completed without official material ([../research/adb-benchmark-gaps.md](../research/adb-benchmark-gaps.md)).

## Overview

```mermaid
flowchart LR
  S0[Stage 0: unblock] --> P0A[Phase 0a: foundations, no ADB data]
  P0A --> P0B[Phase 0b: ADB reproduction]
  S0 -. official material .-> P0B
  P0B --> P0C[Phase 0c: first tensor-network variant]
  P0C --> GA{Gate A}
  GA --> P1[Phase 1: research MVP]
  P1 --> GB{Gate B: PDF go/no-go}
  GB --> P2[Phase 2: platform alpha, local]
```

## Stage 0: Unblock (in parallel with Phase 0a)

| ID | Work | Deliverable | Completion criterion |
|---|---|---|---|
| S0.1 | Confirm challenge participation, eligibility and deadlines with the organiser | Written answer | Recorded in the gap register |
| S0.2 | Obtain official materials under the correct agreement | Files in `benchmarks/adb/` (Git-ignored) | G01–G12 each marked closed or still open |
| S0.3 | Confirm the specification file (G31) | Decision | Recorded |
| S0.4 | Identify a scientific reviewer or collaborator | Name | Recorded (G30) |

## Phase 0a: Foundations (no ADB data required)

Uses only small invented **test distributions**, clearly labelled synthetic. They test the software; they are not a substitute for the ADB model.

| ID | Depends on | Deliverable | Tests | Completion criterion |
|---|---|---|---|---|
| 0a.1 Environment | — | `engine/` package skeleton, lock file, `scripts/setup.ps1` and `test.ps1`, `.gitignore`, `README.md`, linters (ruff, mypy) | Smoke test; quimb import and tiny contraction | Clean checkout → one command sets up and tests on Windows |
| 0a.2 Technical validation | 0a.1 | ADR on tensor-network library and Python version | quimb vs NumPy tensor-train contraction on a small tensor | ADR approved |
| 0a.3 Core types | 0a.1 | Money (integer), rate vs probability types, `StateSpace`, interfaces, errors | Unit tests | Reviewed |
| 0a.4 Query counter | 0a.3 | `QueryCounter` with training and inference counts | Integrity tests: every evaluation counted; no bypass | Reviewed |
| 0a.5 Tracking (minimal) | 0a.3 | Manifest writer, seed derivation, hardware and memory capture | Unit tests; manifest schema test | A dummy run produces a complete manifest |
| 0a.6 Ingestion | 0a.3 | Schemas and validators for the five [PDF §7] data groups; synthetic fixture format | Valid and invalid fixtures; every §7 validation check | Each check has a passing and a failing test |
| 0a.7 Targets | 0a.3 | R1–R5 functionals; exceedance curve | Hand-calculated cases; consistency identities | All identities in mathematical-requirements §9.3 tested |
| 0a.8 Intervals | 0a.7 | Wilson, Clopper–Pearson, CLT, replicate intervals | Known-value tests; zero-hit tests | Reviewed |
| 0a.9 Generic exact + Monte Carlo | 0a.4–0a.8 | Exact enumeration and plain Monte Carlo on a generic finite discrete model | Statistical tests: MC agrees with exact; interval coverage | Coverage within the pre-set range |
| 0a.10 Harness skeleton | 0a.9 | Runs any `Estimator` over replicates at a fixed budget | Integration test | Produces a comparison table for exact vs MC |

## Phase 0b: ADB reproduction (requires official material)

| ID | Depends on | Deliverable | Tests | Completion criterion |
|---|---|---|---|---|
| 0b.1 ADB configuration | S0.2, 0a.6 | ADB parameters in config files, each citing source section | Ingestion validation passes | Every parameter traceable to a document |
| 0b.2 Payout engine | 0b.1, 0a.3 | Earthquake steps, precipitation payout, caps, accumulation | Boundary tests at, just below and just above every threshold; cap and second-trigger tests; property tests | All boundary tests pass |
| 0b.3 Hazard + dependence | 0b.1 | Compound Poisson earthquake model; precipitation triggers; shared shocks | Marginal checks against official inputs; feasibility tests | Reviewed |
| 0b.4 Term-state convolution | 0b.2, 0b.3 | Capped term-state convolution, with truncation bound | Brute-force cross-check on reduced cases; truncation convergence | Truncation bound below smallest target by documented margin |
| 0b.5 Scenarios | 0b.4 | The five scenarios as base + overrides | Override and hashing tests; marginal invariance where declared | All five resolve and validate |
| 0b.6 Reference match | 0b.5, 0a.9 | Exact engine on all five scenarios | Reference tests against official values | **AC-1 passes** |

## Phase 0c: First quantum-inspired variant

| ID | Depends on | Deliverable | Tests | Completion criterion |
|---|---|---|---|---|
| 0c.1 Representation | 0a.2, 0a.9 | Tensor train of a synthetic model; representation comparison | Contraction vs dense; non-negativity | ADR on representation |
| 0c.2 On ADB model | 0b.6, 0c.1 | Tensor train of the ADB term-state distribution | Fidelity measures incl. per-target error and tail error | Fidelity and cost measured |
| 0c.3 Feasibility memo | 0c.2 | `docs/reports/feasibility-memo.md` | — | **Gate A** |

**Gate A [REC]:** reproduction passes, and the memo recommends continue, change method ([PDF §5.3] fallbacks), or stop.

## Phase 1: Research MVP

| ID | Depends on | Deliverable | Tests | Completion criterion |
|---|---|---|---|---|
| 1.1 Comparison protocol | Gate A | Decisions for G13–G20, committed **before** results | Review | Approved and committed |
| 1.2 Scrambled Sobol | 1.1 | Estimator | Statistical: unbiasedness, coverage across scramblings | Tests pass |
| 1.3 Stratified | 1.1 | Estimator, Neyman allocation | Statistical tests; weights sum to 1 | Tests pass |
| 1.4 Importance sampling | 1.1 | Estimator with defensive mixture; per-target tuning | Unbiasedness; weight bounds; ESS | Tests pass; tuning cost recorded |
| 1.5 Scenario sensitivity | 0b.5 | Parameter sweeps | Reproducible sweep | Reviewed |
| 1.6 Full tracking + resource report | 0a.5 | Complete manifest, replay command, resource report | Replay reproduces results | **AC-4, AC-5** |
| 1.7 Comparison harness | 1.2–1.4 | Equal-query and equal-wall-time comparisons | Integration tests | One command produces comparison tables |
| 1.8 Tensor-train proposal | 0c.2, 1.4 | Both estimation modes; scalable construction with counted cost | Unbiasedness; integrity (no reference access, all queries counted) | All five targets, all scenarios |
| 1.9 Ablations | 1.8 | Rank, ordering, representation, construction, tail weighting, α | — | Documented, including negative results; **AC-3** |
| 1.10 Scalability | 1.7, 1.8 | ≥ 3 regimes with stated reference-truth method | — | **AC-6** |
| 1.11 Held-out evaluation | 1.9, 1.10 | One run with methods frozen | — | Results recorded |
| 1.12 Technical report | 1.11 | `docs/reports/technical-report.md` | — | **AC-2** confirmed; **Gate B** |

**Gate B [PDF §9]:** "continue to productization only if validation demonstrates credible value over established methods, or if the approach reveals a defensible research contribution attractive to a target customer."

## Phase 2: Platform alpha (after Gate B; local only, no deployment)

| ID | Depends on | Deliverable | Tests | Completion criterion |
|---|---|---|---|---|
| 2.1 Database | Gate B | Project database and role; SQLAlchemy models; Alembic migrations | Migration up/down; immutability rules | Migrations apply on local PostgreSQL 18 |
| 2.2 Read-only API | 2.1 | Results, manifests, comparisons from stored runs | API tests | PA-2 |
| 2.3 Jobs + worker | 2.1 | Queue, worker, subprocess, timeout, retry, cancel | Concurrency, timeout, retry tests | PA-4 |
| 2.4 Auth + audit | 2.2 | Login, roles, audit log | Role enforcement tests | PA-7 |
| 2.5 Frontend shell | 2.2 | Vite + React + Tailwind; routing; API client; provenance labels | Component tests | Builds and loads results |
| 2.6 Results page | 2.5 | Target cards, intervals, exceedance curve (Recharts) | Label and zero-hit chart tests | All §13 labels present |
| 2.7 Upload + scenario builder | 2.3, 2.5 | Dataset upload, validation report, scenario editor | Upload validation tests | Reviewed |
| 2.8 Run setup + monitoring | 2.7 | Submission and status | E2E | Reviewed |
| 2.9 Comparisons | 2.6 | Scenario and method comparison pages | Component tests | Reviewed |
| 2.10 Review + export | 2.4, 2.6 | Approval; PDF/CSV export | Export label tests | PA-5, PA-6 |
| 2.11 End-to-end | All | Playwright for the five [PDF §8] workflows; local run guide | E2E | **PA-1** |

## Out of scope

Phase 3 pilot, Phase 4 commercial release, any deployment.

## If official material is not available

Phase 0a can be completed. Phase 0b cannot. The tensor-network work can continue on synthetic models, but nothing may be reported as ADB reproduction, and AC-1 remains unmet.

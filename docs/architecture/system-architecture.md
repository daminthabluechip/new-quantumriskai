# QuantumRisk AI: System Architecture

**Status:** Draft for approval. **Date:** 27 November 2026.

Tags follow [../requirements.md](../requirements.md#tag-convention). In this document, everything not tagged [PDF] is a **[REC]** (developer recommendation).

## 1. Architecture stated in the PDF [PDF §6]

> Input layer → validated hazard and exposure data → dependency and contract models → exact/classical/quantum-inspired compute services → risk metrics and experiment store → API and dashboard. Each job should have immutable configuration and a reproducible result manifest.

| Layer | PDF suggestion |
|---|---|
| Front end | React or Next.js; charts, scenario configuration, reports, role-based views |
| Application API | Python FastAPI; job submission, scenario validation, results and exports |
| Modelling runtime | Python, NumPy, SciPy, pandas; quimb or TensorNetwork subject to technical validation |
| Compute orchestration | Queue-backed CPU/GPU workers with per-job timeouts, retries and resource limits |
| Persistence | PostgreSQL for users/configurations/results; object storage for datasets and experiment artifacts |
| Tracking and testing | Containerised reproducible environments, unit tests, deterministic benchmark fixtures, MLflow-compatible experiment metadata |
| Deployment | Cloud or private/VPC. **Out of scope:** no deployment in this engagement |

Chosen stack (project instruction): React + Vite, Tailwind CSS, Recharts, Python + FastAPI, NumPy/SciPy/pandas, quimb or TensorNetwork, PostgreSQL.

## 2. Guiding principles [REC]

1. **The engine is a standalone library.** All mathematics is in the Python package `quantumrisk`. The package never imports FastAPI, SQLAlchemy or anything web- or database-related. The research MVP runs from a command line. Later the backend calls the same code. This follows the PDF's "research toolkit followed by enterprise web application" [PDF §1], and lets Phase 0–1 proceed without the web stack.
2. **One estimator interface.** Every method (exact, the four classical samplers, the tensor-network methods) implements the same interface and runs through the same comparison harness. This is what makes the §5.4 comparison fair.
3. **Every probability evaluation is counted.** All access to `p(x)` goes through a counting wrapper. Uncounted evaluations would invalidate equal-query comparisons [PDF §5.4].
4. **Results are immutable and traceable.** Configurations are content-hashed. Every result carries a manifest. No result is shown without its uncertainty and provenance [PDF §13].
5. **Nothing is computed in the frontend.** The UI displays engine results; it formats them but never derives a risk value.
6. **No parameters are invented.** The ADB model is driven entirely by configuration files populated from official material.

## 3. Context

```mermaid
flowchart TB
  subgraph Research[Phase 0-1: research toolkit]
    CLI[quantumrisk CLI] --> ENG
    HAR[Comparison harness] --> ENG
  end
  subgraph Platform[Phase 2: platform alpha, local only]
    UI[React + Vite + Tailwind + Recharts] -->|REST / JSON| API[FastAPI]
    API --> SVC[Service layer]
    SVC --> DB[(PostgreSQL)]
    SVC --> AS[Artifact store: local folder]
    DB -->|claim job| WK[Worker process]
    WK -->|subprocess per job| ENG
    WK --> DB
    WK --> AS
  end
  ENG[quantumrisk engine package]
  ENG --> MAN[Run manifests and artifacts]
```

## 4. Engine (`quantumrisk`)

### 4.1 Internal layers, following the PDF §6 data flow

```mermaid
flowchart LR
  ING[ingestion: schemas, loaders, validators] --> MOD
  ING --> PAY
  SCN[scenarios: base + overrides] --> MOD
  SCN --> PAY
  subgraph MOD[models]
    HZ[hazard: earthquake, precipitation] --> DEP[dependence]
    DEP --> TS[term-state distribution]
  end
  PAY[payout: contracts, portfolio] --> TGT[analytics.targets R1-R5]
  TS --> EST
  TGT --> EST
  subgraph EST[engines]
    EX[exact]
    MC[Monte Carlo]
    SB[scrambled Sobol]
    ST[stratified]
    IS[importance sampling]
    TN[quantum-inspired: tensor network]
  end
  EST --> STAT[analytics.statistics]
  TRK[tracking: manifest, seeds, resources] -. wraps .-> EST
```

### 4.2 Core interfaces (conceptual; final signatures are designed in the first coding step)

| Interface | Responsibility |
|---|---|
| `StateSpace` | Discrete variables, their sizes and ordering |
| `ProbabilityModel` | Evaluate `p(x)`; map uniforms to samples (needed by Sobol and stratified sampling); exact marginals where available |
| `QueryCounter` | Wraps a `ProbabilityModel`. Counts evaluations, separately for **training** and **inference** [PDF §5.4] |
| `PayoutModel` | Outcome → per-contract payout. Deterministic, pure, money as integers |
| `TargetFunctional` | Payouts → value of one target, R1 to R5 |
| `Estimator` | `(model, payout, targets, budget, seed) → EstimateResult` |
| `EstimateResult` | Per-target estimate, interval and interval method, replicate values, query counts, timings |
| `RunTracker` | Opens, records and seals a manifest |

### 4.3 Numerical conventions

| Concern | Convention |
|---|---|
| Money | Integers in a documented minimum unit. R5 needs exact equality `L_i = P_i` and floating-point sums would break it |
| Probabilities | float64. Log space where tail probabilities underflow. Each exact method must report its truncation bound |
| Randomness | Only through `numpy.random.Generator`. Independent streams from `SeedSequence.spawn`. No global RNG state |
| Units | Rates and probabilities are distinct types. A rate always carries its time basis |
| Determinism | Fixed thread counts for BLAS during benchmarks; recorded in the manifest |

### 4.4 Quantum-inspired module [PDF §5.2, §5.3]

- **Library:** quimb is preferred. The PDF allows "quimb or TensorNetwork subject to technical validation" [PDF §6]. Validation tasks before committing:
  1. Install and run on Python 3.13 on Windows. If not supported, pin Python 3.12 for the engine.
  2. Check the maintenance status of TensorNetwork.
  3. Write a small reference tensor-train implementation in plain NumPy and cross-check it against quimb.
- **Representation:** chosen in Phase 0 between direct tensor train, Born machine and non-negative tensor train. See [../research/mathematical-requirements.md §7](../research/mathematical-requirements.md).
- **Two estimation modes, always reported separately:** direct contraction (deterministic, biased by approximation) and tensor train as an importance-sampling proposal (unbiased after reweighting).
- **Cost accounting:** construction cost is training cost. Building from the full probability tensor is permitted only as a labelled diagnostic.
- **Isolation:** the module may read the model only through `QueryCounter`. It never reads reference values.
- **GPU:** deferred until profiling shows a need. The PDF allows CPU/GPU workers [PDF §6].

### 4.5 Experiment tracking and reproducibility [PDF §3, §5.4, §6, §9]

Each run writes a **manifest** (JSON) with:

| Group | Fields |
|---|---|
| Identity | Run ID, timestamp, parent experiment |
| Configuration | Resolved scenario and run configuration, and its SHA-256 hash |
| Inputs | Dataset hashes, provenance, licence, synthetic flag |
| Code | Git commit, dirty-tree flag, package version, dependency lock hash |
| Method | Algorithm name, parameters, budget type and size |
| Randomness | Root seed, replicate seed derivation |
| Hardware | CPU model, core and thread count, RAM, GPU if used, OS, Python version |
| Cost | Training queries and time; inference queries and time; peak memory |
| Results | Per-replicate and aggregate estimates, intervals and interval method, error against reference when one exists |
| Labels | Model version, assumptions, data source, "decision support only" [PDF §13] |

- **Storage:** the manifest and artifacts go in a run folder. In Phase 2 the same data is also loaded into PostgreSQL.
- **MLflow:** metadata is MLflow-compatible [PDF §6] (parameters, metrics, tags, artifacts). An MLflow server is **optional** and not required.
- **Memory measurement:** each measured run executes in its own process. Peak working set is read via `psutil` on Windows. `tracemalloc` alone misses native (NumPy/BLAS) allocations.
- **Reproducibility:** in the same locked environment with the same seed and thread settings, a run's results must be identical. Results may differ slightly between machines, within a documented tolerance. Wall-time-limited runs record how many samples were actually reached.
- **Containerisation [PDF §6]:** an optional Dockerfile for the engine and its tests gives a reproducible environment. This is not deployment. Docker 28.5.1 is installed.

## 5. Backend (Phase 2)

| Concern | Recommendation |
|---|---|
| Framework | FastAPI, versioned under `/api/v1`; Pydantic v2 schemas; OpenAPI used to generate frontend types |
| Layering | Routers (HTTP only) → services (business rules) → repositories (database). Routers contain no mathematics |
| Engine use | Services never call estimators inside a request. They submit jobs |
| Jobs | PostgreSQL `jobs` table, claimed with `SELECT … FOR UPDATE SKIP LOCKED`. No extra broker. This meets "queue-backed workers" [PDF §6] and runs simply on Windows |
| Worker | Separate Python process that claims jobs and runs each in a **child subprocess** for isolation, timeout and memory measurement |
| Timeouts | Child process killed when the per-job limit is reached [PDF §6] |
| Resource limits | Monitored with `psutil`; the child is terminated if it exceeds its memory limit. Hard limits on Windows (Job Objects) are investigated in Phase 2 |
| Retries | Infrastructure failures only, same configuration and seed, each attempt recorded. Mathematical errors are not retried |
| Artifacts | Local folder behind a `Storage` interface, standing in for object storage [PDF §6] |
| Auth | Local accounts, hashed passwords, roles analyst / reviewer / admin. Enforced in the API, not only the UI |
| Exports | CSV (pandas); PDF (ReportLab). Every export carries the §13 labels and a manifest reference |
| Progress | Status polling at first; server-sent events only if needed |

### 5.1 API endpoints (Phase 2)

| Method and path | Purpose | PDF link |
|---|---|---|
| `GET /health` | Liveness | — |
| `POST /auth/login`, `POST /auth/logout` | Session | §6, §10 |
| `POST /datasets`, `GET /datasets`, `GET /datasets/{id}` | Upload bundle; validation report; provenance | §3, §7, §8 |
| `GET/POST /contracts`, `/portfolios`, `/scenarios` | Versioned configuration; edits create a new version | §3, §6 |
| `POST /scenarios/{id}/validate` | Feasibility and schema checks | §6 |
| `POST /runs`, `GET /runs`, `GET /runs/{id}` | Submit and monitor | §6, §8 |
| `POST /runs/{id}/cancel` | Cancel | — |
| `GET /runs/{id}/results`, `GET /runs/{id}/manifest` | Targets, intervals, resources, provenance | §4, §6 |
| `GET /comparisons?run_ids=…` | Align runs; flag runs that are not comparable | §3, §5.4 |
| `POST /runs/{id}/reviews` | Approve or reject | §8, §13 |
| `GET /runs/{id}/export?format=csv\|pdf` | Labelled export | §3, §8 |

### 5.2 Database (PostgreSQL)

Local PostgreSQL 18 service is installed and running (`postgresql-x64-18`). `psql` is not on `PATH`; credentials not yet tested.

| Table | Key content |
|---|---|
| `users` | Identity, password hash, role |
| `datasets` | Content hash, provenance, licence, classification, synthetic flag, retention, artifact path |
| `contracts`, `portfolios`, `scenarios` | Immutable versions; JSONB document; content hash |
| `model_versions` | Engine version, approval state |
| `reference_values` | Scenario, metric, value, tolerance, source document, version |
| `jobs` | Queue state, lease, attempts, limits |
| `runs` | Immutable configuration and hash, manifest, status |
| `run_trials` | Per-replicate seed and estimates |
| `run_metrics` | Aggregate estimate, interval, interval method, error |
| `run_resources` | Hardware, time, memory, training and inference queries |
| `artifacts` | Files linked to runs and datasets |
| `reviews` | Reviewer, decision, comment |
| `audit_log` | Append-only events |

Tooling: SQLAlchemy 2, Alembic migrations, psycopg 3. Immutability is enforced in the service layer **and** by database rules (no `UPDATE` on completed runs).

## 6. Frontend (Phase 2)

Stack: React + Vite + Tailwind CSS + Recharts [project instruction]. [REC] TypeScript, React Router, TanStack Query for server state, generated API types, Vitest + Testing Library, Playwright. No global state library at first.

| Page | Content | PDF link |
|---|---|---|
| Datasets | Upload, validation report, provenance, licence | §7, §8 |
| Scenario builder | Hazards, dependence, contract parameters, differences from base | §3, §8 |
| Run setup | Method, budget type (queries or wall time), replicates, seed | §5.4, §8 |
| Runs | Queue, status, attempts, failures | §6 |
| Results | Five target cards with intervals, exceedance curve `P(L > t)`, assumptions | §4, §13 |
| Compare scenarios | Side-by-side targets and risk curves | §3, §8 |
| Compare methods | Error vs queries, error vs wall time, memory, ESS, scaling | §5.4, §9 |
| Review and export | Approval, audit reference, PDF/CSV | §8 |

Display rules:
- An estimate never appears without its interval, or an explicit "exact" label.
- Log axes for error-vs-budget and scaling charts. Zero values or zero-hit estimates are marked explicitly (e.g., "no hits; upper bound shown"), never dropped.
- Every result view shows model version, assumptions, data source, uncertainty and, when relevant, a "synthetic data" or "benchmark fixture" banner [PDF §4, §13].
- "Decision support only; requires expert review" on results and exports [PDF §13].

## 7. Security and data governance (local scope)

- Restricted data (any ADB challenge data under the Fair Data Use Agreement) lives in a Git-ignored folder. It is never committed, logged, put in error messages or sent to external services, including AI tools, unless the agreement permits it.
- Secrets come from a local `.env` file, never committed. `.env.example` documents the variables.
- Uploads: size limits, schema validation, no execution of uploaded content.
- Role checks in the API. Append-only audit log.
- Encryption at rest, VPC and similar deployment controls [PDF §6, §13] are out of scope because there is no deployment. The design does not preclude them.

## 8. Windows development environment

| Tool | Found on this machine |
|---|---|
| Python | 3.13.7 |
| Node / npm | 22.19.0 / 10.9.3 |
| Docker | 28.5.1 |
| Git | 2.51.0 |
| PostgreSQL | Service `postgresql-x64-18` running; `psql` not on `PATH` |

Recommendations:
- Python environment and lock file: `uv` (fast, cross-platform lock file). Alternative: `pip-tools`. Decide in the first coding step.
- One-command scripts in PowerShell under `scripts/` (`setup.ps1`, `test.ps1`, `reproduce.ps1`). Paths handled with `pathlib`. No reliance on POSIX-only tools.
- Use `multiprocessing` with the `spawn` start method (the Windows default) and keep worker entry points importable.

## 9. Technical validation needed before commitment

| Item | Why |
|---|---|
| quimb on Python 3.13 / Windows | Library choice is "subject to technical validation" [PDF §6] |
| TensorNetwork maintenance status | Same |
| SciPy `qmc.Sobol` scrambling and dimension limits for the ADB state space | Sobol is an MVP estimator [PDF §3] |
| `psutil` peak-memory accuracy for child processes on Windows | Memory is a required report field [PDF §9] |
| PostgreSQL connection with a project-specific role and database | Phase 2 persistence |

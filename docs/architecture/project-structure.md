# QuantumRisk AI: Project Structure

**Status:** Draft for approval. **Date:** 27 November 2026. Everything here is **[REC]**.

Folders are created only when the roadmap step that needs them begins. No empty scaffolding.

## 1. Folder tree

```text
new-quantumriskai/
├── PROJECT_RULES.md                         # project rules for development
├── README.md                         # created in the first coding step
├── .gitignore                        # restricted data, secrets, run outputs, envs
├── .env.example                      # documented local settings (Phase 2)
│
├── docs/                             # DOCUMENTATION
│   ├── requirements.md
│   ├── architecture/
│   │   ├── system-architecture.md
│   │   ├── project-structure.md
│   │   └── adr/                      # one Architecture Decision Record per decision
│   ├── research/
│   │   ├── mathematical-requirements.md
│   │   ├── adb-benchmark-gaps.md
│   │   └── formulas/                 # one file per formula, each citing its source
│   ├── development/
│   │   └── implementation-roadmap.md
│   ├── testing/
│   │   └── testing-strategy.md
│   └── reports/                      # feasibility memo, technical report
│
├── engine/                           # SCIENTIFIC ENGINE (Phase 0-1), package `quantumrisk`
│   ├── pyproject.toml
│   ├── src/quantumrisk/
│   │   ├── core/                     # shared types, money, units, interfaces, QueryCounter, errors
│   │   ├── ingestion/                # DATA INGESTION (M1)
│   │   │   ├── schemas/              #   hazard, dependence, exposure, contract, reference schemas
│   │   │   ├── loaders/              #   CSV / JSON / Parquet readers
│   │   │   ├── validators/           #   section 7 validation rules
│   │   │   └── provenance.py         #   hashes, licence, synthetic flag
│   │   ├── models/                   # PROBABILITY AND DEPENDENCE MODELS (M2)
│   │   │   ├── hazard/               #   earthquake occurrence and severity; precipitation trigger
│   │   │   ├── dependence/           #   common shocks, conditional triggers, copula/graph
│   │   │   └── term_state/           #   term-state distributions, capped convolution
│   │   ├── payout/                   # INSURANCE PAYOUT ENGINE (M3)
│   │   │   ├── contracts.py          #   attachment, steps, sub-limits, caps, duration
│   │   │   └── portfolio.py          #   aggregation L = Σ c_i
│   │   ├── scenarios/                # SCENARIO MANAGER (M6): base + typed overrides, hashing, sweeps
│   │   ├── engines/
│   │   │   ├── classical/            # CLASSICAL SIMULATION ENGINES (M4)
│   │   │   │   ├── exact.py
│   │   │   │   ├── monte_carlo.py
│   │   │   │   ├── sobol.py
│   │   │   │   ├── stratified.py
│   │   │   │   └── importance.py
│   │   │   └── quantum_inspired/     # QUANTUM-INSPIRED ENGINE (M5)
│   │   │       ├── representations/  #   tensor train, Born MPS, non-negative TT
│   │   │       ├── construction/     #   fitting / cross-approximation, cost counted
│   │   │       ├── sampling/         #   conditional sampling, proposals, reweighting
│   │   │       └── reference_tt/     #   plain-NumPy cross-check implementation
│   │   ├── analytics/                # RISK ANALYTICS (M7)
│   │   │   ├── targets.py            #   R1-R5 definitions (pure)
│   │   │   ├── intervals.py          #   Wilson, Clopper-Pearson, CLT, replicate-based
│   │   │   ├── accuracy.py           #   bias, RMSE, relative error, coverage
│   │   │   └── curves.py             #   exceedance curve P(L > t)
│   │   ├── tracking/                 # EXPERIMENT TRACKING (M8): manifest, seeds, resources, hardware
│   │   ├── harness/                  # equal-query / equal-time comparisons, ablations, scaling
│   │   └── cli/                      # command-line entry points
│   └── tests/                        # ENGINE TESTS
│       ├── unit/
│       ├── boundary/
│       ├── property/
│       ├── statistical/
│       ├── reference/                # compares against canonical fixtures
│       ├── integrity/                # query counting, no reference access
│       └── integration/
│
├── benchmarks/                       # BENCHMARK DATA AND EXPERIMENT DEFINITIONS
│   ├── configs/                      # experiment configs (budgets, replicates, methods)
│   ├── synthetic/                    # labelled synthetic test fixtures
│   └── adb/                          # official material; Git-ignored unless the licence allows
│       └── README.md                 # what goes here and under which agreement (committed)
│
├── backend/                          # BACKEND API (Phase 2)
│   ├── pyproject.toml                # depends on ../engine
│   ├── app/
│   │   ├── main.py
│   │   ├── api/v1/                   # routers: datasets, scenarios, runs, comparisons, reviews, exports
│   │   ├── schemas/                  # Pydantic request / response models
│   │   ├── services/                 # business rules
│   │   ├── db/                       # DATABASE: SQLAlchemy models, session, repositories
│   │   ├── workers/                  # job claiming, subprocess runner, limits
│   │   ├── reporting/                # CSV / PDF exports
│   │   ├── storage/                  # artifact store interface + local implementation
│   │   └── core/                     # settings, security, logging
│   ├── migrations/                   # DATABASE: Alembic migrations
│   └── tests/                        # API, service, DB and worker tests (real PostgreSQL)
│
├── frontend/                         # FRONTEND (Phase 2): React + Vite + Tailwind + Recharts
│   ├── package.json
│   ├── vite.config.ts
│   ├── src/
│   │   ├── app/                      # routing, providers, layout
│   │   ├── features/                 # datasets, scenarios, runs, results, compare, review
│   │   ├── components/
│   │   │   ├── ui/                   # buttons, tables, forms
│   │   │   ├── charts/               # Recharts wrappers (log axes, zero-hit markers)
│   │   │   └── provenance/           # labels required by PDF §13
│   │   ├── api/                      # HTTP client + generated OpenAPI types
│   │   └── lib/                      # formatting only, no risk computation
│   └── tests/                        # Vitest + Testing Library
│
├── e2e/                              # Playwright end-to-end tests (Phase 2)
├── scripts/                          # setup.ps1, test.ps1, reproduce.ps1, db-init.ps1
└── var/                              # LOCAL RUN OUTPUT, Git-ignored
    ├── runs/                         # manifests and artifacts per run
    └── uploads/
```

## 2. Where each required concern lives

| Concern (from the task) | Location |
|---|---|
| Frontend | `frontend/` |
| Backend API | `backend/app/api`, `schemas`, `services` |
| Data ingestion | `engine/src/quantumrisk/ingestion/` |
| Probability and dependence models | `engine/src/quantumrisk/models/` |
| Insurance payout engine | `engine/src/quantumrisk/payout/` |
| Classical simulation engines | `engine/src/quantumrisk/engines/classical/` |
| Quantum-inspired engine | `engine/src/quantumrisk/engines/quantum_inspired/` |
| Risk analytics | `engine/src/quantumrisk/analytics/` |
| Database | `backend/app/db/` and `backend/migrations/` |
| Tests | `engine/tests/`, `backend/tests/`, `frontend/tests/`, `e2e/` |
| Documentation | `docs/` |
| Scenario manager (M6) | `engine/src/quantumrisk/scenarios/` |
| Experiment tracking (M8) | `engine/src/quantumrisk/tracking/`, `harness/` |

## 3. Dependency rules

These keep the mathematics independent and testable. They will be checked automatically (for example with `import-linter`).

| Package | May import | Must not import |
|---|---|---|
| `core` | Standard library, NumPy | Any other `quantumrisk` subpackage |
| `ingestion` | `core`, pandas, Pydantic | `engines`, `analytics` |
| `models` | `core` | `payout`, `engines`, reference values |
| `payout` | `core` | `models`, `engines` |
| `analytics.targets` | `core`, `payout` types | `engines` |
| `engines.*` | `core`, `models`, `payout`, `analytics.targets`, `tracking` | `ingestion` reference fixtures, `backend` |
| `engines.quantum_inspired` | As above, plus quimb | `engines.classical.exact` (results), reference values |
| `harness` | Everything in the engine | `backend` |
| `backend` | `quantumrisk` public API | Engine internals |
| `frontend` | Backend HTTP API only | — |

Only the harness and the reference tests may load reference values. Estimators never see them.

## 4. Naming conventions

| Item | Convention |
|---|---|
| Python modules | `snake_case.py` |
| Python classes | `PascalCase` |
| Target identifiers | `expected_loss`, `joint_attachment`, `exceedance`, `stop_loss`, `both_exhausted` (R1-R5) |
| Scenario keys | `base`, `independent`, `common_shock`, `rain_stress`, `rain_cover` |
| React components | `PascalCase.tsx`; one component per file |
| Hooks | `useSomething.ts` |
| Config files | YAML or JSON with a declared `schema_version` |
| Run folders | `var/runs/<UTC timestamp>_<short config hash>_<method>/` |
| ADRs | `docs/architecture/adr/NNNN-title.md` |

## 5. Git-ignored paths

```text
var/
benchmarks/adb/**          (except benchmarks/adb/README.md)
.env
**/.venv/
**/node_modules/
**/__pycache__/
**/dist/
*.pdf                       (unless explicitly allowed; the specification is confidential)
```

# Project Rules: QuantumRisk AI

QuantumRisk AI is a research toolkit, and later a local web application, for modelling correlated catastrophe losses. Its first target is the ADB Quantum Innovation Challenge benchmark: two countries, earthquake and precipitation, a 3-year term, five scenarios and five risk targets.

## Source of truth

1. The product specification PDF (concept v1.0, 9 Nov 2026). It may become `PROJECT_SPECIFICATION.pdf` in the root; see gap G31.
2. Official ADB challenge material, once obtained.
3. Project documents in `docs/`:
   - requirements: `docs/requirements.md`
   - architecture: `docs/architecture/`
   - mathematics: `docs/research/mathematical-requirements.md`
   - gaps: `docs/research/adb-benchmark-gaps.md`
   - roadmap: `docs/development/implementation-roadmap.md`
   - testing: `docs/testing/testing-strategy.md`

If these conflict, the higher one wins. Record the conflict in the gap register.

## Non-negotiable rules

- **Never invent** formulas, event rates, payout tables, scenario definitions, thresholds, ADB reference answers or tolerances. If a value is missing, stop and record it in `docs/research/adb-benchmark-gaps.md`.
- **Tag claims** in documents: `[PDF §n]` stated in the spec, `[DERIVED]` follows from it, `[REC]` our recommendation, `[STD]` standard maths that is not a claim about ADB's model, `[GAP-nn]` missing.
- **Official parameters live only in config files** under `benchmarks/adb/`, each citing its source section. They never appear as constants in code.
- **Mathematical correctness before appearance.** Do not work on the UI while engine tests fail.
- **No quantum advantage claim** without measured evidence against tuned classical baselines, with all construction and state-preparation costs counted [PDF §5.4].
- **No deployment by the assistant.** On 2026-12-04 the developer asked for the project to be prepared for a free public demonstration on Render (synthetic data only). The developer does the deploying.
- **Work incrementally.** Implement one approved roadmap increment at a time. Never generate the whole application at once. Wait for approval before starting the next increment.

## Architecture conventions

- `engine/` (package `quantumrisk`) holds all mathematics. It never imports FastAPI, SQLAlchemy or other web or database code.
- All probability-model access goes through `QueryCounter`, which counts training and inference separately.
- Estimators never import reference values. Only `harness/` and `tests/reference/` may load them.
- Every estimator implements the shared `Estimator` interface.
- **Money** is stored as integers in a documented minimum unit, because R5 tests exact equality.
- **Probabilities** are float64. Use log space for tiny values. Exact methods report a truncation bound.
- **Randomness** comes only from `numpy.random.Generator`, seeded via `SeedSequence.spawn`. No global RNG.
- Every run writes an immutable manifest: configuration hash, data hashes, git commit, lock hash, seed, hardware, training and inference cost, peak memory, results.
- Outputs carry model version, assumptions, data source and uncertainty. They are never presented as guaranteed payouts [PDF §13].
- The frontend only displays results. It never computes risk values.
- Dependency rules between packages are listed in `docs/architecture/project-structure.md` §3.

## Stack

- Python: NumPy, SciPy, pandas; quimb, pending validation in roadmap 0a.2.
- Backend: FastAPI, SQLAlchemy 2, Alembic, PostgreSQL 18 (local service).
- Frontend: React + Vite + TypeScript, Tailwind CSS, Recharts.
- Tests: pytest, Hypothesis, Vitest, Playwright.

## Windows environment

- The shell is PowerShell. Scripts live in `scripts/*.ps1`.
- Use `pathlib` for paths. Never hard-code `/` or `\`.
- Multiprocessing uses `spawn`, so keep worker entry points importable at module level.
- `psql` is not on `PATH`. Use the full path or the Python driver.

## Commands

Working now:

```powershell
powershell -ExecutionPolicy Bypass -File scripts\setup.ps1   # backend venv + frontend packages
powershell -ExecutionPolicy Bypass -File scripts\test.ps1    # engine + backend + frontend tests
cd engine; ..\backend\.venv\Scripts\python.exe -m pytest     # engine tests only
```

The engine has no environment of its own yet; it uses `backend\.venv`, which already has NumPy and pytest.

Planned, not yet created:
- `scripts\test.ps1 -Slow` for statistical and reference tests.
- `scripts\reproduce.ps1 ID` to replay a run manifest.

## Code style

- Python: ruff (lint and format), mypy (strict for `engine/`), type hints everywhere, docstrings citing the formula source for mathematical functions.
- TypeScript: strict mode, ESLint, Prettier.
- Every formula has a test. Every payout threshold has boundary tests.
- Statistical tests use fixed seeds and pre-set limits. Never replace a failing seed to make a test pass.

## Data and confidentiality

- Restricted or challenge data goes in Git-ignored paths. It is never committed, logged, or sent to external services, including AI tools, unless the data agreement allows it.
- Synthetic data is labelled as synthetic in the data itself and in every result produced from it.
- The specification PDF is confidential. Do not commit it without explicit approval.

## Git

- Commit only when asked. Use small commits, one per roadmap increment.
- Never commit `.env`, `var/`, `benchmarks/adb/` data or credentials.

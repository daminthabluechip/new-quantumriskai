# QuantumRisk AI

Catastrophe risk analytics research toolkit and local web application for modelling correlated losses across countries and perils. The first target is the ADB Quantum Innovation Challenge benchmark.

## Project status

This repository contains the **application foundation and ten engine steps: core, risk targets, uncertainty estimation, generic payouts, candidate hazard tools, candidate common-shock tools, and an exact engine plus four kinds of sampling for synthetic models**.

| Part | Status |
|---|---|
| FastAPI backend: health, version, catalog endpoints, error handling, CORS, configuration | Working |
| **Working demonstration** on made-up data: run a method on the real engine, see the recorded runs, compare them with the exact answers, and print a report. Pages: Home, How it works, Data, Scenarios, Run a test, Results, Past runs, Reports | Working |
| Engine core (`engine/`): exact money, probability types, seeded random streams, evaluation counters, configuration hashing | Working (step E1); not yet connected to the backend |
| Engine risk targets: the five metrics calculated from a supplied joint loss distribution or per outcome | Working (step E2); not yet connected to the backend |
| Engine uncertainty: confidence intervals, repeated-run variability, errors against an exact reference | Implemented (step E3); not connected to the backend |
| Engine payouts: generic step payouts, sub-limits and portfolio totals (**not** the ADB payout terms) | Implemented (step E4); not connected to the backend |
| Engine hazard tools: standard compound Poisson methods (**candidates, not the confirmed ADB model**) | Implemented (step E5); not connected to the backend |
| Engine dependence tools: common-shock event counts (**candidates, not the confirmed ADB model**) | Implemented (step E6); not connected to the backend |
| Engine exact calculation: the five risk targets from a **candidate, synthetic** event model (**not an ADB reproduction**) | Implemented (step E7); not connected to the backend |
| Engine simulation: plain Monte Carlo for **synthetic** models (**not an ADB reproduction**) | Implemented (step E8); used by the demonstration |
| Engine quasi-random simulation: scrambled Sobol for **synthetic** models (**not an ADB reproduction**) | Implemented (step E9); used by the demonstration |
| Engine variance reduction: stratified and importance sampling for **synthetic** models (**not an ADB reproduction**) | Implemented (step E10); used by the demonstration |
| Run records: a manifest and exact replay for synthetic engine runs | Implemented |
| Comparison tool: methods compared under rules read from a file (rules version 1 approved 2 December 2026; draft reports are exploratory) | Implemented, awaiting review |
| Quantum-inspired (**classical**) tensor-train method for synthetic models; one pre-registered comparison found **no credible value**; no advantage claimed; used by the demonstration | Implemented, awaiting review |
| Backend connection: `POST /api/v1/engine/evaluate` evaluates the five risk targets on a **synthetic** distribution you supply. The How it works page uses it | Implemented, awaiting review |
| How it works page: a small **made-up** case solved live by the engine through the backend, with plain-language answers and editable inputs | Implemented, awaiting review |
| **Not in the demo:** the ADB model and data, reviewer approval, accounts, a database, server-side PDF | **Not implemented** |
| **PostgreSQL** | **Not configured** |
| **ADB benchmark reproduction** | **Blocked pending official materials**. See [docs/research/adb-benchmark-gaps.md](docs/research/adb-benchmark-gaps.md) |

**The demonstration** (start at the Dashboard, five steps) runs the real engine on an invented model: **How it works** (`/example`), **Run a test** (`/simulation`: choose a method, press Run), **Past runs**, **Results** and **Reports** (print or CSV). Every number comes from the backend; the browser calculates nothing. Recorded runs go to `var/demo-runs/` (git-ignored). The model is invented, **not** the ADB model, and nothing here is evidence about ADB or about quantum advantage.

Charts and tables marked **DEMO DATA** contain demonstration data only: illustrative placeholder values in arbitrary units. They are not ADB benchmark results and are not produced by any algorithm.

Built for local development. A public demonstration can be hosted from the `Dockerfile` (see "Public demonstration on Render").

## Repository layout

| Path | Contents |
|---|---|
| `engine/` | Standalone mathematical engine package `quantumrisk` (stdlib + NumPy; SciPy for E3 intervals only). See [engine/README.md](engine/README.md) |
| `backend/` | FastAPI API: `app/api`, `app/core`, `app/models`, `app/schemas`, `app/services`, `tests/` |
| `frontend/` | React 19 + Vite + TypeScript + Tailwind CSS + React Router + Recharts |
| `docs/` | Requirements, architecture, mathematics, gap register, roadmap, testing, review |
| `scripts/` | PowerShell helpers: setup, start, test, API verification |
| `.env.example` | Template for the single local configuration file |
| `PROJECT_RULES.md` | Project rules and conventions |

## Prerequisites (Windows 10/11)

| Tool | Required version | Check with |
|---|---|---|
| Python | 3.12 or 3.13 (verified 3.13.7) | `python --version` |
| Node.js | **22.13 or later** (verified 22.19.0). Vitest 5 and jsdom do not support Node 20 | `node --version` |
| npm | Comes with Node (verified 10.9.3) | `npm --version` |
| PowerShell | Windows PowerShell 5.1 or PowerShell 7 | `$PSVersionTable.PSVersion` |

No database, Docker or cloud account is needed.

All commands below are run in PowerShell from the **repository root** (the folder containing this README) unless a step says otherwise.

> **Script execution policy.** The helper scripts are run with `powershell -ExecutionPolicy Bypass -File …`. This allows that one script to run without changing your system policy. If you prefer, use the manual commands shown under each step instead.

## 1. Install dependencies (once)

```powershell
powershell -ExecutionPolicy Bypass -File scripts\setup.ps1
```

This does four things:
- creates the Python virtual environment `backend\.venv`
- installs `backend\requirements-dev.txt` (pinned versions)
- runs `npm ci` in `frontend\` (exact versions from `package-lock.json`)
- creates `.env` from `.env.example` if `.env` does not exist

Manual equivalent:

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
cd ..\frontend
npm ci
cd ..
Copy-Item .env.example .env
```

The `.env` file is optional. Without it, the defaults below are used.

## 2. Start the backend (terminal 1)

```powershell
powershell -ExecutionPolicy Bypass -File scripts\start-backend.ps1
```

Manual equivalent:

```powershell
cd backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

| URL | Purpose |
|---|---|
| <http://localhost:8000/api/v1/health> | Health and component status |
| <http://localhost:8000/api/v1/version> | API, Python and library versions |
| <http://localhost:8000/api/v1/catalog> | Modules, scenarios and risk targets as stated in the specification |
| <http://localhost:8000/api/v1/docs> | Interactive API documentation |

## 3. Start the frontend (terminal 2)

```powershell
powershell -ExecutionPolicy Bypass -File scripts\start-frontend.ps1
```

Manual equivalent:

```powershell
cd frontend
npm run dev
```

Open <http://localhost:5173>. The top bar shows **Connected**, **Limited** or **Not connected**, from the backend's health check. It is re-checked every 30 seconds. For an overview of the whole project, read [docs/PROJECT_OVERVIEW.md](docs/PROJECT_OVERVIEW.md).

Stop either server with `Ctrl+C` in its terminal.

### Using the How it works page

Open **How it works** in the sidebar (the backend must be running). The page has four parts:

1. **The situation:** two bonds and a table of every outcome with its chance.
2. **Change something:** set the line (threshold T) and press *Recalculate*, or press *Hide the rarest outcome* to treat its chance as unknown. Each change is sent to the engine again.
3. **The five answers:** each shows a *Final answer*, *Only a range* (when some chances are unknown) or *Not calculated* (when no threshold is set).
4. **About these numbers:** a short note on how far to trust them, with the technical details (version, source and fingerprints) folded away.

If the page says it could not load, check that the backend is running on the address in `VITE_API_BASE_URL`. An old backend process still holding port 8000 will serve out-of-date code; stop it before starting a new one.

## 4. Run the tests

```powershell
powershell -ExecutionPolicy Bypass -File scripts\test.ps1
```

This runs engine `pytest`, backend `pytest`, the frontend TypeScript check, and frontend `vitest`. It exits with an error if any of them fail.

Manual equivalent:

```powershell
cd engine
..\backend\.venv\Scripts\python.exe -m pytest
cd ..\backend
.\.venv\Scripts\python.exe -m pytest
cd ..\frontend
npm run typecheck
npm test
```

To check a **running** backend the way the browser calls it (all endpoints, plus the CORS header for the frontend origin):

```powershell
powershell -ExecutionPolicy Bypass -File scripts\verify-api.ps1
```

To build the frontend for production (optional; this does not deploy anything):

```powershell
cd frontend
npm run build
```

## Configuration

One `.env` file in the repository root, copied from [.env.example](.env.example), configures both applications. Real environment variables override it.

| Variable | Used by | Default | Notes |
|---|---|---|---|
| `QRAI_ENVIRONMENT` | Backend | `development` | `development` or `test` only. Any other value stops the backend at startup |
| `QRAI_LOG_LEVEL` | Backend | `INFO` | `DEBUG`, `INFO`, `WARNING`, `ERROR` |
| `QRAI_CORS_ORIGINS` | Backend | `http://localhost:5173,http://127.0.0.1:5173` | Comma-separated browser origins allowed to call the API |
| `VITE_API_BASE_URL` | Frontend | `http://localhost:8000` | Read when `npm run dev` starts; restart the dev server after changing it |

Never commit `.env`; it is listed in `.gitignore`. Variables starting with `VITE_` are visible in the browser, so never put secrets in them.

## API error format

Every error response has the same shape and includes the CORS headers, so the frontend can always show the real message:

```json
{ "error": { "code": "not_found", "message": "Not Found", "details": null, "request_id": "…" } }
```

Every response carries an `X-Request-ID` header matching `request_id`. Unexpected server errors return `500` with code `internal_error` and never expose internal details.

## Troubleshooting

| Symptom | Cause and fix |
|---|---|
| The top bar shows **Not connected** | The backend is not running, or is on a different port. Start it (step 2), then reload the page |
| `Port 5173 is in use` | Another Vite server is running. Close it, or find it with `Get-NetTCPConnection -LocalPort 5173` |
| Backend exits with a validation error at startup | An invalid value in `.env`, e.g. `QRAI_ENVIRONMENT=production`. Fix the value (see Configuration) |
| Browser console shows a CORS error | The page's origin is not in `QRAI_CORS_ORIGINS`. Add it and restart the backend |
| `npm test` fails to start on Node 20 | Upgrade to Node 22.13 or later |

## Known issues

- **Test-client deprecation warning.** Starlette suggests replacing `httpx` with a package named `httpx2` for its test client. That package has not been vetted, so `httpx` is kept and only that warning is filtered in `backend/pyproject.toml`.
- **Large frontend bundle.** The production bundle is about 770 kB (228 kB gzipped), mostly Recharts. Route-level code splitting can be added later.
- **Harmless test warnings.** Recharts prints "width(0) and height(0)" warnings during frontend tests because jsdom has no layout engine.

## Documentation

Start with [docs/requirements.md](docs/requirements.md), then [docs/architecture/system-architecture.md](docs/architecture/system-architecture.md) and [docs/development/implementation-roadmap.md](docs/development/implementation-roadmap.md).

## Public demonstration on Render

`Dockerfile` and `render.yaml` describe one free web service that serves both the API and the pages.

1. Push the code to GitHub.
2. In the Render dashboard choose **New > Blueprint**, connect the repository and apply `render.yaml`.
3. When the build finishes, open the service address.

Limits of this setup:

- The address is public and has no login. Enter sample numbers only.
- A free service sleeps after 15 minutes without visitors; the next visit can take about a minute.
- Saved test runs are lost whenever the service restarts or sleeps.
- The server is very small, so it offers fewer samples and repeats than a local run and runs one test at a time.
- Run records name a snapshot commit made inside the image, not the GitHub commit.
- Deploys are manual (`autoDeployTrigger: off`): use **Manual Deploy** after pushing a change.

# Working Demo: Plan

| | |
|---|---|
| Status | Written 2 December 2026 on the developer's instruction ("I want it to work as a demo... finish this project"). **The choices below were not separately approved** |
| Goal | One connected loop on **made-up data** that a person can click through from start to end |
| Rules | `PROJECT_RULES.md`. Synthetic data only, labelled everywhere. No ADB value, scenario, formula or reference is invented. The frontend only displays. No deployment |

## 1. The loop

1. **Simulation Center:** choose a method and a budget, press Run. The real engine runs it and **records** it.
2. **Experiment History:** every recorded run, with its settings, cost, seed and fingerprints, and whether its record is still intact.
3. **Results & Comparison:** pick runs and see each estimate against the **exact** answer, with its interval and error. **No ranking, no winner.**
4. **Reports:** a printable report for one run with every label the specification requires, and a CSV download.
5. **Data Management and Scenario Configuration:** show the demo model honestly (what it is, its parts) and keep the ADB items marked as missing.
6. **Dashboard:** a four-step guide to the demo.

The earlier **Worked Example** page stays as the gentle introduction.

## 2. The demo model

A made-up mixture of 12 units with three hidden regimes (calm, regional, severe) paying two bonds. It is the model of the tensor-train study, so the exact answer is known. **It is not the ADB model.** Its parameters are in `backend/app/demo/demo_model.json`, labelled synthetic.

## 3. Methods offered

Plain Monte Carlo, scrambled Sobol, stratified sampling (by regime), importance sampling, and the tensor train (a **classical** method; no quantum hardware). Each has fixed settings; the user chooses the method, the budget (4,096, 16,384 or 65,536 simulations), the number of repeats (2 to 20) and the seed.

## 4. Choices

| ID | Choice | Reason |
|---|---|---|
| D-1 | A thin engine module `quantumrisk.demo` records runs and summarises them; the backend only calls it and describes the result | The backend must hold no risk mathematics |
| D-2 | Runs go through **run records** (`record_run`) into a separate folder, `var/demo-runs/` (git-ignored) | Every demo run then has a manifest with fingerprints, like any other run |
| D-3 | The exact reference is itself a recorded run, found or created once per model | The comparison is always against the engine's own exact answer |
| D-4 | A record whose fingerprints no longer match is **listed as failed, never shown** | The history cannot show altered numbers |
| D-5 | Errors (bias, RMSE) and "does the interval contain the exact answer" are computed in the engine, not in the browser | Frontend never computes risk values |
| D-6 | Runs are synchronous with a size limit (at most 65,536 simulations and 20 repeats) | Keeps a click under a minute on a laptop |
| D-7 | **Reviewer approval, user accounts, a database and PDF generation are not part of the demo.** Reports are printed from the browser, and say so | The spec asks for them later; building them is a separate increment |
| D-8 | Run ids are checked against a fixed pattern before any file is read | No path tricks |

## 5. Not in the demo

ADB data or reproduction; real data upload; accounts and approvals; PostgreSQL; scheduled or queued jobs; the equal-query comparison; deployment.

## 6. Implementation record

**Implemented 2 December 2026; awaits review.** Nothing was installed.

**Engine:** `quantumrisk/demo.py` (record a run, find or record the exact reference, summarise a run, list runs). Tests: `tests/unit/demo` (28) and `tests/integrity/test_demo_independence.py`. **Two existing integrity tests were edited (planned):** "no module imports the harness" and "no module imports tracking" now allow `demo.py`, the new layer above both.

**Backend:** `GET /api/v1/demo/model`, `GET /api/v1/demo/reference`, `POST /api/v1/demo/runs`, `GET /api/v1/demo/runs`, `GET /api/v1/demo/runs/{id}`; `services/demo_service.py` (the second and last module that imports the engine; the boundary test now lists both); `app/demo/demo_model.json` (made-up model, generated from the synthetic study model); config `demo_runs_dir` (default `var/demo-runs`, git-ignored). The exact answers were checked against a brute-force listing of all 531,441 states, and match the earlier comparison report.

**Frontend:** Simulation Center (choose method, size, repeats and seed, press Run), Experiment History, Results & Comparison, Reports (print and CSV), plus the demonstration dataset on Data Management, the demonstration scenario on Scenario Configuration, and a five-step guide on the Dashboard. The Dashboard roadmap was brought up to date and still shows the ADB benchmark as blocked.

**Existing frontend tests edited (planned):** the experiment-history layout-preview test (the preview is gone); two old Results-page tests (catalog placeholders and a mock chart are gone); the demo-label test now covers every page without a chart.

**Checked in a real browser (Chrome) against the running backend:** the Simulation Center rendered; a tensor-train run was made and recorded (0.73 s for 4,096 simulations x 10 repeats); the Results page showed the exact answers; the report page rendered with its labels and buttons. A first click landed on the wrong element because of screenshot scaling; clicking by element reference fixed it.

**What the demo showed:** in that run the tensor train's estimate of R5 (0.0141%) was outside its range and far from the exact answer (0.0768%), as the earlier study predicted for rare events. The interface shows this plainly and does not hide it.

**Planted-bug check:** 15 bugs (7 in the engine and backend: bias sign, the reference listed as a run, altered records hidden, wrong method label, altered record not refused, budgets not enforced, run ids not checked; 8 in the pages: sign of the miss, wrong method sent, invalid size runnable, failed record openable, CSV exact value wrong, five runs comparable, verdict wrong, exact answer shown as the estimate). In scratch copies that are git repositories, with unmodified controls that passed. **The first pass caught 12 of them by only one test each**; one distinct test was added for each (13 tests) and they were rerun. All 15 are now caught by at least two tests. The frontend runner at first ran only one test file, which hid a second test for the sign bug; it was rerun on all files.

**Not in the demo (D-7):** reviewer approval, accounts, a database, server-side PDF, queued jobs, the ADB model.

## 7. Plain-wording pass (2 December 2026)

Requested: remove extra details so the screens are easy for anyone to follow and do not read as machine-written. **Done; awaits review.**

- **Page names** are plain words: Home, How it works, Data, Scenarios, Run a test, Results, Past runs, Reports.
- **Removed from the screens:** references to the specification, gap codes, module codes and roadmap phases; the developer cards (backend connection, versions, roadmap); the "Local development build" label; the placeholder chart and its "DEMO DATA" banner; the long "made-up / not the ADB model" banners on each page; the table of required data groups and the data-governance text; the ADB benchmark configuration table and its five undefined scenarios; the formula chips; the "Average miss" and verdict columns.
- **Folded away** under one "Technical details" line: seed, queries, memory, run date, software version, record check, run id and fingerprints (open by default in a printed report).
- **Kept, but shorter:** the required labels. A small "Sample data" tag in the top bar; one sentence on Home ("invented example, not real data", "for analysis only, not a guaranteed payout"); the full "Decision support only. Not a guaranteed payout." in reports and CSV; "It has not been reviewed or approved" in reports; one line on Scenarios that the official scenarios are not included. These come from specification section 13 and from the rule that synthetic data is labelled, so they were made small, not removed.
- **Deleted as dead code:** the placeholder chart, the demonstration-data banner, the status tile and the file of placeholder numbers. No placeholder numbers remain in the app.
- **Tests:** 123 frontend tests (was 128). The developer-card tests, the formula and verdict tests, and the signed-difference formatter were removed with the features. Other tests were updated to the new wording.
- Nothing in the screens says who wrote the software; "QuantumRisk AI" is the product name.

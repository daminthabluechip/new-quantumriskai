# E2 Result Seal and Backend Connection: Plan

| | |
|---|---|
| Status | Written 2 December 2026 on the developer's instruction ("Fix the E2 weakness and connect the engine to the backend"). **The choices below were not separately approved** |
| Fixes | R1, open since E3 ([E3 plan §0.2](e3-uncertainty-implementation-plan.md)) |
| Rules | `CLAUDE.md`; [project structure §3](../architecture/project-structure.md): the backend uses the engine's public API only; the engine never imports the backend; the frontend only displays |

## 1. R1: what is wrong and what is changed

E2's `MetricResult` and `MetricsReport` accepted hand-altered states, for example a bounded result relabelled as final. E2 itself never produced them, and E3 was safe only because it recomputes.

| Change | Effect |
|---|---|
| **More consistency rules on `MetricResult`** | A computed result must carry its omitted mass. `BOUNDED` needs omitted mass above 0. `EVALUATED` with omitted mass above 0 is allowed only when the value is exactly 0 (the target cannot be reached, so the missing mass cannot matter) |
| **A seal on `MetricsReport`** | A hash over every result, the labels and the input hash. A report whose contents do not match its seal is rejected when built, and `verify_seal()` checks it again later |
| **`check_report(report, distribution, bonds, threshold)`** | Recomputes from the inputs and requires an identical report. This is the authority |

**Limit, stated plainly.** The seal is not security: anyone can build a report with a matching seal by calling the engine's own builder with forged results. It catches careless or accidental changes. The protection that matters is the rule for consumers: **the backend never accepts a result from outside; it computes one from inputs and checks it with `check_report`.**

## 2. Backend connection (scope)

**Built:**
- `POST /api/v1/engine/evaluate`: the five targets (E2) for a **synthetic** joint loss distribution the caller supplies, two bonds and an optional threshold.
- `GET /api/v1/engine/example`: a worked example (request and response).
- The health report names the engine as available, and says what it does not do.
- The catalog marks the five targets and the risk-analytics module as in progress.

**Not built:** estimators, run records, comparisons, the tensor train, ADB scenarios, a database, storage of requests or results, and any change to the frontend. Frontend pages still show their labelled demonstration values.

## 3. Choices

| ID | Choice | Reason |
|---|---|---|
| B-1 | Only `synthetic: true` is accepted | The rules for restricted data are unknown (MI-39), as for run records. Nothing is stored or logged from a request body |
| B-2 | Bounds are reported as bounds. A bounded result has **no single value** | As in E2: bounds are truncation bounds, not confidence intervals |
| B-3 | Every response states the model version, the caller's source label, the input hash, the assumptions and "Decision support only. Not a guaranteed payout." | Specification §13 |
| B-4 | The engine is imported through its public packages (`quantumrisk.core`, `quantumrisk.analytics`) from one backend module | Project structure §3 |
| B-5 | Strict request schemas: unknown fields rejected, whole-number amounts, at most 10,000 cells | Keeps input unambiguous and bounded |
| B-6 | The backend adds `engine/src` to the import path when `quantumrisk` is not installed | Nothing is installed; the engine has no package install yet |

## 4. Tests

Hand-calculated values for a small distribution (independent of the engine's code); bounded and missing-threshold cases; every rejection; the labels; the guard on the engine side (relabelling, altered results, altered labels, recomputation); a source check that only one backend module imports the engine, and that the engine imports no backend or web code; and planted bugs, each caught by at least two tests.

## 5. Implementation record

**Implemented 2 December 2026; awaits review. Not committed.** Nothing was installed.

**Engine (R1):** `MetricResult` has three new consistency rules; `MetricsReport` has a required `seal` and `verify_seal()`; `seal_report` builds sealed reports; `check_report` is exported from `quantumrisk.analytics`. `evaluate_distribution` is otherwise unchanged. **No existing engine test needed editing**: all 420 analytics-related tests passed unchanged.

**Backend:** `schemas/engine.py`, `services/engine_service.py` (the only module that imports the engine), `api/v1/endpoints/engine.py`. The health report now shows the engine as available with an honest description. The catalog marks the five targets and the risk-analytics module as in progress. Two existing backend tests were edited for that (health detail and catalog status).

**Results:** 29 new engine tests for the seal and the new result rules, and 51 new backend tests (the backend went from 26 to 77), including 4 boundary tests. All 15 planted bugs (8 in the engine guard, 7 in the backend) are caught by at least two tests. The first pass caught one by no test and four by one, so 7 tests were added and those five rerun. One backend control failure (the .env-location test) is an artifact of the scratch copies and was discounted.

**Findings along the way:**
- The engine already refuses a table that does not add to 1 unless the missing probability is declared, so an *undeclared* gap cannot reach E2 through the endpoint. My first test assumed it could.
- A swapped-columns bug in the backend was invisible to my first tests because two cells had equal probabilities.
- The seal needed its own test for relabelling a final zero as bounded: that relabelling is legal for one result alone.

**Limits:** the seal is not security. The endpoint accepts a request body but stores and logs nothing. The frontend does not use the endpoint yet.

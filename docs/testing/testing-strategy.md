# QuantumRisk AI: Testing Strategy

**Status:** Draft for approval. **Date:** 27 November 2026.

Testing priority follows the project rule: **mathematical correctness first.** Frontend appearance is tested last and least.

## 1. Test layers

| Layer | What it covers | Tool [REC] | Location |
|---|---|---|---|
| Unit | Validators, money arithmetic, payouts, targets, interval formulas | pytest | `engine/tests/unit` |
| Boundary | Values just below, at and just above every trigger threshold and payout step; caps; second precipitation trigger in the same term; multiple earthquakes | pytest (parametrised) | `engine/tests/boundary` |
| Property-based | Payout bounds and monotonicity; probability normalisation; consistency identities | Hypothesis | `engine/tests/property` |
| Cross-method | Capped convolution vs brute force on reduced cases; tensor-network contraction vs dense sum; quimb vs NumPy reference | pytest | `engine/tests/unit`, `integration` |
| Reference | Exact engine vs official ADB reference fixtures | pytest | `engine/tests/reference` |
| Statistical | Unbiasedness, interval coverage, variance scaling, importance-weight behaviour, zero-hit handling | pytest, fixed seeds | `engine/tests/statistical` |
| Numerical stability | Tiny probabilities, log-space paths, truncation convergence, ill-conditioned ranks | pytest | `engine/tests/unit` |
| Tail sensitivity | Response of R3–R5 to parameters and tensor rank | Harness | `benchmarks/configs` |
| Integrity | Every `p(x)` evaluation is counted; estimators cannot reach reference values; training and inference costs are separate | pytest + import-linter | `engine/tests/integrity` |
| Reproducibility | Manifest replay gives identical results; clean-environment setup | `scripts/reproduce.ps1` | — |
| API / database / jobs | Endpoint contracts, migrations, immutability, timeout, retry, cancel, concurrent job claim | pytest against real local PostgreSQL | `backend/tests` |
| Frontend | Components, form validation, required labels, zero-hit chart markers | Vitest + Testing Library | `frontend/tests` |
| End-to-end | The five [PDF §8] workflows | Playwright | `e2e/` |
| Security | Upload validation and size limits, role checks, no restricted data in logs, dependency audit (`pip-audit`, `npm audit`) | Mixed | — |

## 2. Rules for mathematical tests

1. **Every formula test cites its source:** [PDF], an official document section, or [STD] with a reference.
2. **No reference values are invented.** Until official values arrive, reference tests for the ADB case are marked `skip` with reason "awaiting official reference (G09)". They are never filled with guesses.
3. **Synthetic fixtures are labelled** as synthetic in the file and in the test name.
4. **Exact equality for money.** Payout tests compare integers, not floats.
5. **Truncation is tested.** Each exact method has a test showing its truncation bound is below the documented margin.

## 3. Statistical test policy

Statistical tests can fail by chance. To keep them meaningful:

| Rule | Detail |
|---|---|
| Fixed seeds | Every statistical test uses a fixed root seed and derived streams |
| Pre-set limits | The acceptance limit (for example, number of standard errors, or a coverage range) is set **before** the test is run and documented in the test |
| False-failure rate | The limit is chosen so that the expected false-failure rate is stated and small |
| No seed shopping | A failing seed is investigated. It is never replaced with a passing one to make a test green |
| Coverage tests | Interval coverage is checked over many replicates against exact values, with a tolerance derived from the binomial distribution of the coverage count |
| Slow tests | Large statistical tests are marked `slow` and run before each increment is approved, not on every save |

## 4. Integrity tests (comparison validity) [PDF §5.4]

| Test | Purpose |
|---|---|
| Uncounted evaluation | Calls to the probability model that bypass `QueryCounter` fail the test |
| Reference isolation | Import-linter forbids estimator packages from importing reference fixtures |
| Training/inference split | Tensor-network construction cost appears as training, sampling cost as inference |
| Full-tensor diagnostic | A tensor train built from the full probability tensor is flagged as a diagnostic and excluded from efficiency tables |
| Same scenario | Comparison refuses runs whose scenario hashes differ |

## 5. MVP acceptance criteria and proposed pass conditions

The acceptance tests are verbatim from [PDF §9]. The pass conditions are **[REC]** and need approval.

| ID | Deliverable | Acceptance test [PDF §9] | Proposed pass condition [REC] |
|---|---|---|---|
| AC-1 | ADB reference implementation | Reproduces five scenarios and all five exact focus targets to documented numerical tolerances | Every official reference value passes within its documented tolerance (G11). Tolerances come from official material or are justified from reference precision and truncation bounds, and are never loosened to force a pass. R5 uses a relative as well as an absolute tolerance |
| AC-2 | Classical estimators | Monte Carlo, Sobol, stratified and importance-sampling implementations with repeated-run statistics | All four estimators run on all five targets in all five scenarios and report mean, spread, RMSE and interval coverage over repeated runs |
| AC-3 | Quantum-inspired prototype | Working executable method and documented ablations; may legitimately fail to outperform baselines | Runs through the shared harness; all costs counted; ablations documented including negative results |
| AC-4 | Reproducibility | One-command setup/run; locked dependencies, saved seeds, configuration and tests | From a clean checkout on Windows, `scripts/setup.ps1` then `scripts/reproduce.ps1` succeeds and reproduces stored results |
| AC-5 | Resource report | CPU/GPU model, elapsed time, memory, queries; quantum estimates only if quantum circuits are actually proposed | Every run's manifest has all fields populated; no quantum resource estimates unless circuits are proposed |
| AC-6 | Scalability experiment | At least three portfolio sizes or state-space regimes with measured accuracy-cost behavior | ≥ 3 regimes, each with a stated reference-truth method (G18) and accuracy-vs-cost curves for every method |

**Go/no-go gate [PDF §9]:** continue only if validation demonstrates credible value over established methods, or a defensible research contribution. The measurable criterion (G19) is agreed before results are seen.

## 6. Comparison validity checklist [PDF §5.4]

A method comparison is reported only if all of these hold:

- [ ] Identical scenario definitions (same hashes)
- [ ] Results at both equal query budgets and equal wall time
- [ ] Training cost reported separately and in a total-cost view
- [ ] Baselines tuned, with tuning effort documented
- [ ] Repeated-run variability reported
- [ ] Exact reference error reported where a reference exists
- [ ] Runtime and peak memory reported
- [ ] Held-out configurations used for final claims
- [ ] State-preparation and construction overheads included

## 7. Platform alpha acceptance [REC]

| ID | Pass condition |
|---|---|
| PA-1 | An authenticated analyst completes upload → configure → run → results → comparison |
| PA-2 | API results equal engine results for the same manifest |
| PA-3 | Configurations and completed runs cannot be changed |
| PA-4 | Timeouts, failures and retries are visible and recorded |
| PA-5 | A reviewer can approve or reject, with an audit record |
| PA-6 | PDF and CSV exports carry model version, assumptions, data source, uncertainty and an audit reference [PDF §13] |
| PA-7 | Role restrictions are enforced by the API, not only the UI |

## 8. Running tests locally (planned)

```powershell
scripts\test.ps1             # fast suite: unit, boundary, property, integrity
scripts\test.ps1 -Slow       # adds statistical and reference tests
scripts\reproduce.ps1 <run>  # replays a manifest
```

There is no CI service, because there is no deployment. The fast suite runs before every commit. The full suite runs before each increment is approved.

# Run Records (Tracking): Implementation Plan

| | |
|---|---|
| Status | Written 1 December 2026. Planned and built in one request. **The developer approved it, including the choices in §5, on 1 December 2026** |
| Roadmap | Increment 0a.5 (minimal tracking), plus the replay command of 1.6 |
| Requirements | `PROJECT_RULES.md` (every run writes an immutable manifest); [system architecture](../architecture/system-architecture.md) §4.5; [testing strategy](../testing/testing-strategy.md) AC-4, AC-5 |
| Test plan | [../testing/run-records-test-plan.md](../testing/run-records-test-plan.md) |

## 1. Scope

A run is described by a **JSON run specification**. Recording it runs the calculation in a **fresh process** and writes a **manifest**. A manifest can be checked and **replayed**.

| Built | Not built |
|---|---|
| Run specification for the exact engine and the four samplers | Comparison harness, error against references |
| Manifest with every group of architecture §4.5 | MLflow, PostgreSQL, a resource report |
| Integrity check and replay, with `scripts/reproduce.ps1` | Records of **failed** runs; time or memory limits |

**Only runs made through `record` are recorded runs.** Calling an estimator directly from Python still works and writes nothing; such results must not be reported as runs. The engine cannot enforce this.

## 2. Modules (`engine/src/quantumrisk/tracking/`)

| Module | Content |
|---|---|
| `spec.py` | Strict run specification: every key required, unknown keys rejected, no hidden defaults |
| `execute.py` | Runs a specification and turns the results into plain JSON |
| `worker.py` | Entry point of the fresh process |
| `environment.py` | Git commit, code fingerprint, dependencies, hardware, thread settings |
| `memory.py` | Peak memory of the current process |
| `manifest.py` | Record, check and replay |
| `__main__.py` | `record`, `verify`, `replay` commands |

`tracking` may use the whole engine except `analytics.accuracy`. **No engine module imports `tracking`.**

## 3. The manifest

| Group | Content | Note |
|---|---|---|
| `identity` | run ID, UTC time, title, parent experiment | The ID is a time plus random characters: no user or machine name |
| `configuration` | the full specification and its SHA-256 | |
| `inputs` | SHA-256 of the model section; source, licence and synthetic flag of each model | Data are stored inside the manifest |
| `code` | git commit, uncommitted-changes flag, **fingerprint of the engine source actually run**, package version, requirements fingerprints, installed packages and their fingerprint, `lock_file: null` | |
| `method` | method settings and budget | |
| `randomness` | root seed, generator, stream key of every run | |
| `hardware` | CPU name, physical and logical cores, RAM, GPU "not used", OS, Python, thread settings | |
| `cost` | wall and CPU time, peak memory, samples drawn, raw evaluation counts, pilot and declared tuning draws | `query_definition: "undecided (MI-42)"` |
| `results` | per-run and combined estimates, intervals and their methods; for exact runs, bounds | |
| `reference_error` | always `not_computed`, with the reason | Bounded references are undecided |
| `labels` | engine version, model status, assumptions, data sources, synthetic, "decision support only" | |
| `manifest_sha256` | fingerprint of everything above | |

## 4. What "immutable" and "reproducible" mean here

- A run folder is **never overwritten**: creating an existing one fails, and the file is set read-only.
- `manifest_sha256` detects accidental or careless changes. **It is not security**: anyone can edit the file and recompute it. There is no signature.
- **Replay** checks the manifest, reruns its specification in a fresh process, and compares the `results` section **exactly**. It also lists differences in code, packages, Python and hardware.
- Identical results are expected on the same code, packages and machine. On another machine small floating-point differences are possible; **no tolerance is defined**, so replay reports them as different.
- With uncommitted changes, the commit does **not** identify the code. The source fingerprint does, but it cannot bring that code back.

## 5. Choices made (approved with run records)

| ID | Choice | Reason |
|---|---|---|
| R-1 | **Only synthetic inputs are accepted.** `synthetic: false` is rejected | The manifest copies the input data. How restricted data may be stored is unknown (MI-39) |
| R-2 | Peak memory is the process **peak working set**, read from Windows with the standard library, not `psutil` | `psutil` is not installed and needs approval. It reports the same Windows counter. The figure **includes Python and its libraries**; the value before the calculation is also recorded |
| R-3 | Linear-algebra libraries are set to **one thread** in the run process | Fixed thread policy (architecture §4.3); MI-47 proposes it |
| R-4 | Stratified and Sobol runs need at least 2 replicates | One of their runs has no interval; results need uncertainty |
| R-5 | A commit must be readable, or nothing is recorded | The manifest requires it |
| R-6 | Training time is not measured separately: pilot draws are inside the run time | The estimators do not time them. Recorded as such |
| R-7 | Default folder `var/runs/`, which git ignores | |

## 6. Known gaps against the requirements

- **No dependency lock file.** Direct packages are pinned; the others are only listed.
- **Queries are not defined** (MI-42).
- **No error against a reference.**
- Peak memory comes from Windows; other systems use a different counter and were **not tested**.
- The testing strategy's AC-4 expects a **clean checkout**: that has **not been tested**.

## 7. Implementation record (1 December 2026)

**Implemented and approved on 1 December 2026.**

- The `tracking/` package, `scripts/reproduce.ps1` and an example specification in `engine/examples/` were added. Nothing was installed. No engine calculation changed; only the package description was edited.
- No existing test was edited.
- **End-to-end check:** the example run was recorded and replayed with the script (identical, exit 0). After a later edit to the package description, replaying the same record reported `code.source_fingerprint` as different and the results as identical.
- That recorded run took 2.6 s with a peak working set of 96 MB, 32 MB of it before the calculation started.
- `PROJECT_RULES.md` still lists `scripts\reproduce.ps1` under planned commands; it was not edited.

Results: [test plan §3](../testing/run-records-test-plan.md).

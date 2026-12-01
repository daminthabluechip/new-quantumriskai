# Run Records: Test Plan

| | |
|---|---|
| Status | Written before the code. Results in §3 |
| Design | [../research/run-records-implementation-plan.md](../research/run-records-implementation-plan.md) |

All inputs are synthetic. No statistical tests: nothing here is random beyond the recorded seeds.

## 1. Tests

| Area | Expected |
|---|---|
| Specification | Each of the five methods and three model types builds; any missing or extra key, at any level, is rejected; wrong types rejected; non-synthetic input rejected; nothing is defaulted |
| **Recorded = direct** | For every method, the recorded results equal calling the engine directly with the same inputs and seed |
| Completeness | A run produces a manifest with every field of design §3 (roadmap 0a.5); removing any required field makes the check fail |
| Code identity | Commit equals `git rev-parse HEAD`; the uncommitted-changes flag follows a temporary repository; the source fingerprint changes with any source change and not with line endings |
| Environment | Hardware fields present and plausible; the run process uses one library thread |
| Peak memory | Never below the value before; a 200 MB allocation in a fresh process raises it by at least 190 MB |
| **Privacy** | No user name, home folder, machine name or absolute path appears in a manifest |
| Immutability | An existing run folder is never overwritten; the file is read-only; any edited value fails the check |
| Failure | A failing run, or an unreadable commit, writes **nothing** |
| Replay | Identical for all five methods; a manifest with an altered result **and a recomputed hash** is reported as different; code, package and Python differences are listed |
| Commands | `record`, `verify`, `replay` exit codes; `scripts/reproduce.ps1` replays a run |
| Integrity | No engine module imports `tracking`; `tracking` never imports `accuracy`; no SciPy import; no random numbers of its own |

## 2. Planted-bug check (one-off, scratch copy)

Each must fail at least two separate test functions: unknown keys accepted; non-synthetic accepted; seed not passed to the estimator; replicate number not advanced; combined results dropped; hash check skipped; existing folder overwritten; manifest left writable; replay compares only hashes of the specification; replay always reports success; dirty flag always false; source fingerprint ignores file contents; peak memory reports current memory; completeness check skipped; a path or user name written into the manifest.

## 3. Results (1 December 2026)

| Suite | Result |
|---|---|
| Engine | **2,422 passed**: 2,227 earlier tests, unchanged, and 195 new tests (about 5 minutes) |
| Backend | 26 passed |
| Frontend | Type check and 29 tests passed; production build succeeded |

| New test file | Tests |
|---|---|
| `unit/tracking/test_run_manifest.py` | 105 |
| `unit/tracking/test_run_spec.py` | 75 |
| `boundary/test_tracking_boundaries.py` | 11 |
| `integrity/test_tracking_independence.py` | 4 |

**First run:** the test files did not load because a test helper had an argument name that clashed with a specification key. After renaming it, the 184 tests then written all passed.

**Planted bugs** (scratch copies that were real git repositories; the unmodified copy passed; the PowerShell script test was excluded; distinct failing test functions): unknown keys accepted 2; non-synthetic accepted 2; seed not passed 2; replicate not advanced 2; combined dropped 2; hash check skipped 2; folder overwritten 2; left writable 2; replay compares only the specification 3; replay always succeeds 3; dirty flag always false 2; fingerprint ignores contents 2; peak is current memory 2; completeness skipped 2; path written 2. Seven were first caught by one test each.

**Not tested:** a clean checkout (AC-4), another machine, systems other than Windows, very large runs, a run that exceeds its time limit, and the accuracy of the memory figure against another tool. The privacy tests look for this machine's user name, machine name and paths, and for path-like text; they cannot prove that no private text can ever appear. **Titles, source names and licence text are copied exactly as written**, so personal details typed there would be stored.

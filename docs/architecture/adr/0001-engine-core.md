# ADR 0001: Engine core (E1)

| | |
|---|---|
| Status | Implemented 27 November 2026; awaiting review |
| Scope | `engine/src/quantumrisk/core/` only |
| Related | [engine-implementation-plan.md](../../research/engine-implementation-plan.md) §2, §3.2, §6 (step E1) |

## Context

The engine needs shared building blocks before any mathematical component can be written: exact money, validated probability types, deterministic randomness, counting of probability-model evaluations, and stable configuration identities. The specification requires:
- reproducibility with saved seeds [§9]
- immutable configurations and result manifests [§6]
- total probability-model evaluations, with training and inference kept separate [§5.4]

No ADB parameters are available, and none are needed for this step.

## Decisions

### D-1. Standalone package in `engine/` (approved decision D1)

- **What:** the package `quantumrisk` lives in `engine/src/quantumrisk/`, with its own `pyproject.toml`.
- **Imports:** it imports only the Python standard library and NumPy, enforced by a test.
- **Isolation:** it never imports FastAPI, Pydantic, SQLAlchemy or backend code, also enforced by a test.

### D-2. Only `core/` is created

- Later folders (`hazard/`, `payout/`, `term_state/`, `engines/` and others) are **not** created, because the layout changes in plan §2.2 (decision D2) are not yet approved.
- Only the `ProbabilityModel` interface exists. Estimator and result interfaces will be designed with the components that use them (E2 onwards), not guessed now.

### D-3. Money is an integer count of an explicit unit (decision D5 handled without choosing a global unit)

| Rule | Reason |
|---|---|
| `Money(amount: int, unit: MoneyUnit)`; `MoneyUnit(currency, value)` where `value` is the currency value of one count (e.g. USD 1, USD 0.01) | R5 (`L_i = P_i`) needs exact equality [SPEC §4] |
| No global unit. Every amount carries its unit; amounts with different units cannot be added or compared | The ADB unit depends on the payout tables (MI-21), which are unknown |
| Floats are rejected for money. Conversions that are not exact raise an error; nothing is rounded | Floating-point money cannot guarantee exact equality |
| Counts are limited to the int64 range; `exact_sum` avoids NumPy's silent int64 overflow | Arrays of payouts will be NumPy int64 |
| Tests use a synthetic USD 1 unit | Recommended in D5 / MI-49; not an ADB assumption |

### D-4. Rates and probabilities are separate types

- `Probability` is a float restricted to [0, 1].
- `Rate(value, period: Duration)` always carries its time basis [SPEC §7 "units", "temporal consistency"].
- **The core contains no conversion from rate to probability.** Any such conversion depends on the occurrence process (e.g. Poisson), which is unconfirmed (MI-04).

### D-5. PMFs carry explicit omitted mass

- `DiscretePMF` and `JointPMF` validate that the probabilities plus `omitted_mass` sum to 1.
- This lets every later exact result report a truncation bound.

### D-6. Numerical tolerance for internal checks

| Point | Detail |
|---|---|
| Value | `NumericalTolerances(normalisation=1e-12)` |
| Basis | A **proposed** default. It is about 4500 times float64 machine epsilon, and sums use `math.fsum` (exactly rounded) |
| Scope | An internal consistency check only. It is **not** a benchmark acceptance tolerance; those come only from official material (MI-31, review W3) |
| Flexibility | Can be overridden per object |

### D-7. Randomness: one root seed, keyed streams

| Point | Detail |
|---|---|
| Source | `SeedManager(root_seed)` issues `numpy.random.Generator(PCG64(SeedSequence(entropy=root_seed, spawn_key=…)))` |
| Keys | Streams are identified by keys such as `("monte_carlo", 3)`. A stream depends only on root seed and key, **not on request order** |
| Key encoding | String parts are hashed (SHA-256, first 8 bytes). Integer and string parts are tagged separately so `1` and `"1"` never collide |
| Reuse guard | A key can be issued once per manager (`SeedReuseError`), preventing accidental stream sharing |
| Manifest data | `describe()` records root seed, bit generator, NumPy version and issued keys for manifests |
| Global state | No global or legacy NumPy random functions are used anywhere in the engine (enforced by a test) |

### D-8. Evaluation counting records raw quantities (query definition MI-42 left open)

`CountingProbabilityModel` wraps any `ProbabilityModel`, and estimators will receive only the wrapper. Because the definition of "one query" is undecided, it records **both** `calls` and `evaluations` (states evaluated), separately for `training` and `inference`.

| Rule | Reason |
|---|---|
| Evaluation is allowed only inside `with counter.phase(Phase.TRAINING/INFERENCE)`; otherwise `CounterPhaseError` | Cost can never go unattributed [SPEC §5.4] |
| Phases cannot be nested | No ambiguous attribution |
| Counted before calling the model; a failing call is still counted | Never under-count |
| Invalid states are rejected before counting | They are not evaluations |
| Optional `EvaluationLimit` per phase; an over-limit call is refused, not counted and not executed | Equal-budget comparisons later |
| Double wrapping refused; no reset method | Integrity |
| Model output validated (length, finite, within [0, 1]) | Catches faulty models |

### D-9. Configuration identity

| Point | Detail |
|---|---|
| Functions | `canonical_json` and `config_hash` (SHA-256) |
| Supported types | Dataclasses, mappings with string keys, sequences, Decimals, enums, NumPy arrays and scalars |
| Determinism | Keys sorted, values type-tagged where Python would otherwise conflate them (`1` vs `1.0`, `"training"` vs `Phase.TRAINING`, list vs array), decimals normalised, NaN and infinity rejected |

### D-10. Environment

- No new dependencies were added.
- Engine tests run with the existing `backend\.venv` Python, which already has NumPy 2.5.5 and pytest 9.2. The engine's `pytest` configuration adds `src/` to the import path, so nothing is installed.
- A separate locked engine environment (roadmap 0a.1) is deferred until installing tooling is approved.

## Consequences

- Later components get exact money, validated probabilities, reproducible streams and counted evaluations by construction.
- Two things remain undecided and are therefore not encoded: the definition of a query (MI-42) and the ADB money unit (MI-21). The counter and money types work with any eventual choice.
- ruff and mypy (PROJECT_RULES.md) are not installed, so the code has **not** been checked by them. All functions carry type hints.

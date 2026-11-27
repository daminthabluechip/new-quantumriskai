# quantumrisk: QuantumRisk AI mathematical engine

A standalone Python package. It imports only the standard library and NumPy, and never imports web, database or backend code.

## Status

| Step | Content | Status |
|---|---|---|
| **E1** | Engine core: money, probability types, PMFs, state spaces, seeded random streams, evaluation counters, configuration hashing | **Implemented** |
| E2 onwards | Risk metrics, intervals, payout, hazard, dependence, exact engine, samplers | Not implemented |
| ADB benchmark | Configuration and reproduction | **Blocked pending official materials** |

This package contains no ADB parameters, scenario definitions or reference values.

## Layout

```text
engine/
  pyproject.toml
  src/quantumrisk/core/
    errors.py        exception hierarchy
    validation.py    strict input checks (no bool-as-number, no float-as-int, no NaN)
    money.py         Money, MoneyUnit, exact_sum
    quantities.py    Probability, Duration, Rate (no rate-to-probability conversion)
    state_space.py   Dimension, StateSpace
    pmf.py           DiscretePMF, JointPMF (with explicit omitted mass)
    rng.py           SeedManager (keyed, order-independent, reproducible streams)
    interfaces.py    ProbabilityModel protocol
    counters.py      CountingProbabilityModel (training / inference counts)
    config.py        NumericalTolerances, canonical_json, config_hash
  tests/
    unit/ reproducibility/ integrity/
```

Design decisions are recorded in [docs/architecture/adr/0001-engine-core.md](../docs/architecture/adr/0001-engine-core.md).

## Running the tests (Windows)

The engine has no separate environment yet. It uses the backend's Python, which already contains NumPy and pytest:

```powershell
cd engine
..\backend\.venv\Scripts\python.exe -m pytest
```

`scripts\test.ps1` in the repository root runs these tests together with the backend and frontend suites.

## Example

```python
from decimal import Decimal
import numpy as np
from quantumrisk.core import (
    CountingProbabilityModel, Money, MoneyUnit, Phase, SeedManager,
)

usd = MoneyUnit("USD", Decimal("1"))
total = Money.of("125", usd) + Money.of("75", usd)      # exact; floats are rejected

seeds = SeedManager(root_seed=12345)
rng = seeds.generator("monte_carlo", 0)                  # reproducible, order-independent

counter = CountingProbabilityModel(model)                # model: any ProbabilityModel
with counter.phase(Phase.INFERENCE):
    p = counter.probability(np.array([[0, 1]]))
counter.snapshot()                                       # calls and evaluations per phase
```

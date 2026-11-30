# quantumrisk: QuantumRisk AI mathematical engine

A standalone Python package. It imports only the standard library and NumPy, and never imports web, database or backend code.

## Status

| Step | Content | Status |
|---|---|---|
| **E1** | Engine core: money, probability types, PMFs, state spaces, seeded random streams, evaluation counters, configuration hashing | **Implemented** |
| **E2** | The five risk targets on a finite joint loss distribution (with bounds for incomplete distributions) and per outcome | **Implemented** |
| E3 onwards | Intervals, payout, hazard, dependence, exact engine, samplers | Not implemented |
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
  src/quantumrisk/analytics/
    inputs.py        Bond, BondPair, LossDistribution, LossOutcomes, validation rules
    targets.py       R1-R5 definitions and per-outcome values
    results.py       ResultStatus, MetricResult, MetricsReport
    expectation.py   evaluation on a finite distribution, with bounds
  tests/
    unit/ numerical/ reproducibility/ integrity/ fixtures/
```

Design decisions are recorded in [ADR 0001](../docs/architecture/adr/0001-engine-core.md) (core) and the [E2 plan](../docs/research/e2-risk-metrics-implementation-plan.md) (risk targets).

## Risk targets (E2): rules to know

- **Engine validation rule:** every bond loss must lie in `0 .. principal`, including grid values with zero probability.
- One optional threshold `T` serves both R3 (`L > T`, strict) and R4 (`max(L − T, 0)`). Without it, both are *not computed*.
- All money must use an identical unit. Nothing is converted.
- For incomplete distributions you get lower and upper bounds, **not** a single value, and probabilities are never rescaled. The bounds are not confidence intervals.
- **Any probability the table does not list counts as missing, even if `omitted_mass` is 0.** Only a shortfall of at most 4 machine epsilons is treated as float rounding, whatever sum tolerance the table was built with. If you know probability is missing, declare it. Tables summing to more than `1 + 1e-12` are rejected.
- Every distribution needs a `term`, a `source` and a `synthetic` flag.
- Samples are not averaged here.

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

Risk targets, on made-up numbers:

```python
from quantumrisk.analytics import Bond, BondPair, LossDistribution, evaluate_distribution
from quantumrisk.core import Duration, JointPMF, Money, MoneyUnit

xts = MoneyUnit("XTS", Decimal("1"))                     # XTS: currency code reserved for testing
bonds = BondPair(Bond("A", Money(10, xts)), Bond("B", Money(10, xts)))
joint = JointPMF((np.array([0, 10]), np.array([0, 10])),
                 np.array([[0.81, 0.09], [0.09, 0.01]]), ("A", "B"))
dist = LossDistribution(joint, xts, Duration(1), source="synthetic example", synthetic=True)

report = evaluate_distribution(dist, bonds, threshold=Money(10, xts))
for result in report.results:
    print(result.target.value, result.status.value, result.lower, result.upper)
```

# quantumrisk: QuantumRisk AI mathematical engine

A standalone Python package. It imports the standard library, NumPy and, in `analytics/intervals.py` only, `scipy.special`. It never imports web, database or backend code.

## Status

| Step | Content | Status |
|---|---|---|
| **E1** | Engine core: money, probability types, PMFs, state spaces, seeded random streams, evaluation counters, configuration hashing | **Implemented** |
| **E2** | The five risk targets on a finite joint loss distribution (with bounds for incomplete distributions) and per outcome | **Implemented** |
| **E3** | Confidence intervals, repeated-run variability, and error and coverage against an exact reference | **Implemented** |
| **E4** | Generic step payouts, accumulation rules, sub-limits, bond and portfolio totals. **No ADB payout terms** | **Implemented** |
| E5 onwards | Hazard, dependence, exact engine, samplers | Not implemented |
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
    intervals.py     E3: two-sided confidence intervals (needs SciPy)
    accuracy.py      E3: errors and coverage against a freshly computed exact reference
  src/quantumrisk/payout/
    steps.py         E4: payout of one event, with inclusivity set on every threshold
    accumulation.py  sum, first-k or largest-k paying events, then the sub-limit
    contracts.py     covers, bond terms, combination rule
    events.py        caller-supplied trigger values per outcome
    portfolio.py     L1, L2 and L per outcome
  tests/
    unit/ boundary/ numerical/ statistical/ reproducibility/ integrity/ fixtures/
```

Design decisions are recorded in [ADR 0001](../docs/architecture/adr/0001-engine-core.md) (core) the [E2 plan](../docs/research/e2-risk-metrics-implementation-plan.md) (risk targets) and the [E3 plan](../docs/research/e3-uncertainty-implementation-plan.md) (uncertainty).

## Risk targets (E2): rules to know

- **Engine validation rule:** every bond loss must lie in `0 .. principal`, including grid values with zero probability.
- One optional threshold `T` serves both R3 (`L > T`, strict) and R4 (`max(L − T, 0)`). Without it, both are *not computed*.
- All money must use an identical unit. Nothing is converted.
- For incomplete distributions you get lower and upper bounds, **not** a single value, and probabilities are never rescaled. The bounds are not confidence intervals.
- **Any probability the table does not list counts as missing, even if `omitted_mass` is 0.** Only a shortfall of at most 4 machine epsilons is treated as float rounding, whatever sum tolerance the table was built with. If you know probability is missing, declare it. Tables summing to more than `1 + 1e-12` are rejected.
- Every distribution needs a `term`, a `source` and a `synthetic` flag.
- E2 does not average samples. Only the E3 modules average, and only values the caller declares independent.

## Uncertainty (E3): rules to know

- Import it explicitly: `quantumrisk.analytics.intervals` and `quantumrisk.analytics.accuracy`. Importing `quantumrisk.analytics` alone does not load SciPy.
- All intervals are **two-sided**. The level defaults to 95% and is recorded on every result.
- For probabilities from independent yes/no trials, **Clopper-Pearson is preferred**. Wilson has no guarantee and can cover only about 84% for rare events.
- An unusable case returns *not available* with a reason, never a zero-width interval. Limits are trimmed to the feasible range, and the trimming is recorded.
- Independence, a fixed sample size and the bound `B` are **your assumptions**. The code cannot check them.
- Confidence intervals describe sampling variability only. They are not E2's truncation bounds, and neither covers model uncertainty.
- An exact reference is given as inputs (`ReferenceProblem`: distribution, bonds, `T`). E3 runs E2 itself and uses the result **only if it is final**. Typed-in values and ready-made results are not accepted.
- `problem_id` is only compared. A match does not prove that an identifier is correct.
- **Open finding R1:** E2 result types can still be altered by hand into a false "final" state. E3 is protected; other consumers are not. Resolve before backend integration.

## Payouts (E4): rules to know

- These are **building blocks, not the ADB contract.** Its payout table, boundary rules and handling of several events are unknown.
- Nothing unknown has a default: you must choose each threshold's inclusivity, the accumulation rule and how covers combine.
- `FirstPayouts` with unequal amounts can pay **less** when an earlier event becomes more severe.
- A *paying* event has a payout above 0. Events that pay nothing use none of the `k` places.
- The engine cannot check event dates or order. Every cover needs an event table, even an empty one.
- Results are per-outcome losses, **not** probabilities or risk estimates.

Details: [E4 plan](../docs/research/e4-payout-implementation-plan.md).

```python
from decimal import Decimal
from quantumrisk.core import Duration, Money, MoneyUnit
from quantumrisk.payout import (
    BondTerms, CombinationRule, EventSet, Inclusivity, PerilCover, PerilEvents,
    Step, StepSchedule, SumOfPayouts, portfolio_losses,
)

xts = MoneyUnit("XTS", Decimal("1"))                     # made-up contract
steps = StepSchedule("index", (Step(5.0, Money(10, xts), Inclusivity.AT_OR_ABOVE),))
cover = PerilCover("quake", steps, SumOfPayouts(), Money(30, xts))
bonds = [BondTerms(n, Money(30, xts), (cover,), CombinationRule.SUBLIMITS_WITHIN_PRINCIPAL,
                   Duration(1), "synthetic example", True) for n in ("A", "B")]
events = EventSet({("A", "quake"): PerilEvents([5.0, 7.0], [0, 0]),
                   ("B", "quake"): PerilEvents([4.9], [1])},
                  n_outcomes=2, term=Duration(1), source="synthetic example", synthetic=True)

result = portfolio_losses(*bonds, events)
print(result.losses_first.tolist(), result.losses_second.tolist(), result.total.tolist())
# [20, 0] [0, 0] [20, 0]
```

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

Uncertainty, continuing with the same made-up numbers:

```python
from quantumrisk.analytics import TargetId
from quantumrisk.analytics.accuracy import ReferenceProblem, measure_coverage
from quantumrisk.analytics.intervals import BinomialCounts, Estimand, clopper_pearson_interval

estimand = Estimand(TargetId.JOINT_ATTACHMENT, bonds, problem_id="synthetic-example")
interval = clopper_pearson_interval(BinomialCounts(successes=1, trials=100), estimand)
print(interval.ci_lower, interval.ci_upper, interval.confidence_level)

reference = ReferenceProblem(dist, bonds, problem_id="synthetic-example")
print(measure_coverage([interval], reference).covering)
```

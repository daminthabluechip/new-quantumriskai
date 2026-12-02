# quantumrisk: QuantumRisk AI mathematical engine

A standalone Python package. It imports the standard library and NumPy. SciPy is used in two files only: `scipy.special` in `analytics/intervals.py`, and `scipy.stats.qmc` in `engines/classical/sobol.py`. It never imports web, database or backend code.

## Status

| Step | Content | Status |
|---|---|---|
| **E1** | Engine core: money, probability types, PMFs, state spaces, seeded random streams, evaluation counters, configuration hashing | **Implemented** |
| **E2** | The five risk targets on a finite joint loss distribution (with bounds for incomplete distributions) and per outcome | **Implemented** |
| **E3** | Confidence intervals, repeated-run variability, and error and coverage against an exact reference | **Implemented** |
| **E4** | Generic step payouts, accumulation rules, sub-limits, bond and portfolio totals. **No ADB payout terms** | **Implemented** |
| **E5** | **Candidate** standard hazard tools: Poisson counts, severity bins, compound Poisson, capped convolution. **Not confirmed as the ADB model** | **Implemented** |
| **E6** | **Candidate** common-shock tools for event **counts**: joint distribution, feasibility, marginal checks. **Not confirmed as the ADB model** | **Implemented** |
| **E7** | Additive joint term state and exact engine for **candidate, synthetic** models. **Not an ADB reproduction** | **Implemented** |
| **E8** | Plain Monte Carlo for **candidate, synthetic** models. Its statistical test limits are **not explicitly approved** | **Implemented** |
| **E9** | Scrambled Sobol for **candidate, synthetic** models. Its statistical test limits are **not explicitly approved** | **Implemented** |
| **E10** | Stratified and importance sampling for **candidate, synthetic** models. Its statistical test limits are **not approved** | **Implemented** |
| **Run records** | Manifest and replay for synthetic runs | **Implemented** |
| **Comparison tool** | Model access counts, and comparisons under rules read from a file. Rules version 1 are approved | **Implemented, awaiting review** |
| **Tensor train** | Quantum-inspired (**classical**) proposal for **synthetic** multi-unit models, in run records and the comparison tool. **The pre-registered comparison has not been run yet** | **Implemented, awaiting review** |
| Later | ADB reproduction | Not implemented |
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
  src/quantumrisk/models/
    hazard/          E5: poisson.py, exceedance.py, compound.py (candidate tools)
    dependence/      E6: common_shock.py, joint.py, thinning.py (candidate tools)
    term_state/      E5: capped convolution; E7: joint_losses.py (additive models only); unit_losses.py
    state_models.py  synthetic models over several discrete variables
  src/quantumrisk/engines/classical/
    event_payouts.py E7: per-event payouts from severity bins and an additive cover
    exact.py         E7: the five targets, distribution of L, exceedance curve
    samplers.py      E8: draw bond losses from an event model or a complete table
    monte_carlo.py   E8: plain Monte Carlo with intervals (needs SciPy)
    sobol.py         E9: scrambled Sobol with intervals across scramblings (needs SciPy)
    stratified.py    E10: stratified sampling, proportional or Neyman allocation
    importance.py    E10: importance sampling with a defensive mixture
    replicates.py    E10: result types and combining independent runs
  src/quantumrisk/engines/quantum_inspired/
    problem.py, born_mps.py            model with payouts; tensor train q(x) = psi(x)^2 / Z
    construction.py                    TT-cross, built only through the query counter
    contraction.py, estimator.py       direct (biased) and reweighted (unbiased) modes
    pipeline.py                        one replicate: build, then estimate, inside one allowance
    diagnostics.py                     fidelity by listing every state (never used by the method)
  src/quantumrisk/tracking/
    spec.py, execute.py, worker.py     run a strict JSON specification in a fresh process
    environment.py, memory.py          code, dependency and hardware details; peak memory
    manifest.py, __main__.py           record, check and replay manifests
  src/quantumrisk/harness/
    protocol.py, compare.py            comparisons under rules read from a file
    criterion.py                       comparison rules version 1, section 5, applied to a report
    accuracy_range.py                  error ranges against a bounded reference
  examples/          example run specification (synthetic)
  tests/
    unit/ boundary/ numerical/ statistical/ reproducibility/ integrity/ fixtures/
```

Design decisions are recorded in [ADR 0001](../docs/architecture/adr/0001-engine-core.md) (core) the [E2 plan](../docs/research/e2-risk-metrics-implementation-plan.md) (risk targets) and the [E3 plan](../docs/research/e3-uncertainty-implementation-plan.md) (uncertainty).

## Risk targets (E2): rules to know

> **Reports are sealed (R1).** A `MetricsReport` carries a hash of everything in it, and a result's status must agree with its omitted probability. A relabelled or altered report is rejected. This is **not security**: use `check_report(report, distribution, bonds, threshold)` wherever a report reaches code that did not compute it. It recomputes from the inputs.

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

## Hazard tools (E5): rules to know

- **Candidates only.** The specification says the ADB earthquake model is compound Poisson; it gives no rates, severities, accumulation or truncation rule.
- Compound totals assume amounts are **added**. They do not describe `FirstPayouts` or `LargestPayouts`.
- Severity bin probabilities are conditional on severity at or above the first threshold, and belong only with `total_rate`.
- Truncated results carry `omitted_mass`, so E2 reports bounds.
- For a **small probability at a cap**, use `compound_poisson_direct`. The capped Panjer method finds it by subtraction and can lose all correct digits.
- The uncapped Panjer omitted mass is not a rigorous bound near floating-point precision.

Details: [E5 plan](../docs/research/e5-hazard-implementation-plan.md).

```python
from quantumrisk.core import DiscretePMF, Duration, Rate
from quantumrisk.models.hazard import (
    EventAmount, EventFrequency, compound_poisson_direct, smallest_count_limit,
)

# Made-up inputs: 0.2 events per year over 3 years; each event adds 1 or 2 units.
frequency = EventFrequency(Rate(0.2, Duration(1)), Duration(3), "synthetic example", True)
each = EventAmount(DiscretePMF([1, 2], [0.7, 0.3]), "synthetic units", "synthetic example", True)

n_max = smallest_count_limit(frequency.mean_count, 1e-12)   # you choose the tolerance
total = compound_poisson_direct(frequency, each, n_max, cap=4)
print(total.distribution.support.tolist(), total.model_status, total.synthetic)
# [0, 1, 2, 3, 4] candidate True
```

## Common shocks (E6): rules to know

- **Candidate only**, and about event **counts**, not losses. Joint totals of amounts are not built yet.
- Say which rates you have: `from_components` takes own rates that **exclude** shared events; `from_marginals` takes country totals that **include** them.
- An infeasible shared rate is rejected, never reduced.
- `without_shared_events` is **not** the ADB "independent" scenario, which is undefined.

Details: [E6 plan](../docs/research/e6-dependence-implementation-plan.md).

```python
from quantumrisk.core import Duration, Rate
from quantumrisk.models.dependence import CommonShockModel, joint_counts, without_shared_events

year = Duration(1)                                       # made-up rates
model = CommonShockModel.from_marginals(Rate(0.3, year), Rate(0.4, year), Rate(0.1, year),
                                        Duration(3), "synthetic example", True)
for name, each in (("shared", model), ("independent", without_shared_events(model))):
    table = joint_counts(each, ("A", "B"), 15, 15).joint.probabilities
    print(name, round(float(table[1:, 1:].sum()), 4))    # P(both countries have an event)
# shared 0.4575
# independent 0.4147
```

## Exact engine (E7): rules to know

- **Check the [worked example](../docs/research/e7-worked-example.md) by hand before trusting any output.** It shows the assumptions the engine makes.
- Exact means exact for the **candidate model you supply**. It is not an ADB reference.
- Payments are **added**. `FirstPayouts` and `LargestPayouts` covers are rejected.
- You must say what a shared event pays both bonds; there is no default.
- Cut-off event counts give **bounds**, not one value. E3's accuracy measures therefore usually report *not available*.
- A second loss block is **assumed** independent. No evaluation counts are recorded.

Details: [E7 plan](../docs/research/e7-exact-engine-implementation-plan.md).

```python
from decimal import Decimal
from quantumrisk.analytics import Bond, BondPair
from quantumrisk.core import DiscretePMF, Duration, Money, MoneyUnit, Rate
from quantumrisk.engines.classical import exact_evaluate
from quantumrisk.models.dependence import CommonShockModel
from quantumrisk.models.hazard import EventAmount
from quantumrisk.models.term_state.joint_losses import (
    SharedEventAmounts, additive_shock_losses, money_quantity,
)

xts, term, ab = MoneyUnit("XTS", Decimal("1")), Duration(1), ("A", "B")   # made up
model = CommonShockModel.from_components(Rate(0.2, term), Rate(0.3, term), Rate(0.1, term),
                                         term, "synthetic example", True)
each = EventAmount(DiscretePMF([10], [1.0]), money_quantity(xts), "synthetic example", True)
state = additive_shock_losses(model, ab, each, each, SharedEventAmounts.same_payout(each, ab),
                              (Money(10, xts), Money(10, xts)), 25, 25, 25)
bonds = BondPair(Bond("A", Money(10, xts)), Bond("B", Money(10, xts)))

result = exact_evaluate(state, bonds, Money(10, xts))
for row in result.report.results:
    print(row.target.name, row.status.value, round(row.lower, 6), round(row.upper, 6))
# EXPECTED_LOSS bounded 5.888617 5.888617
# JOINT_ATTACHMENT bounded 0.137673 0.137673
# EXCEEDANCE bounded 0.137673 0.137673
# STOP_LOSS bounded 1.376734 1.376734
# BOTH_EXHAUSTED bounded 0.137673 0.137673
```

## Monte Carlo (E8): rules to know

- An estimate is **never exact**. Read it with its interval, which covers sampling variation only, not whether the model is right.
- You must name both interval methods. Nothing is switched automatically.
- A table with missing probability cannot be sampled and is never rescaled. Sample the event model instead; its counts are not cut off.
- Rare targets need many samples. With no hits the estimate is 0, but the interval still has a width.
- **What counts as a query is undecided.** Results record samples drawn; do not compare effort between methods yet.
- A result obtained by calling the estimator directly is **not a recorded run**. See *Run records* below.
- Import it by its full name; it needs SciPy.

Details: [E8 plan](../docs/research/e8-monte-carlo-implementation-plan.md). The example uses case A of the worked example, whose exact values are 5.888617 (R1), 0.137673 (R2, R3, R5) and 1.376734 (R4). Output shown for NumPy 2.5.5; another NumPy version may draw different numbers.

```python
from decimal import Decimal
from quantumrisk.analytics import Bond, BondPair
from quantumrisk.analytics.intervals import IntervalMethod
from quantumrisk.core import DiscretePMF, Duration, Money, MoneyUnit, Rate
from quantumrisk.engines.classical.monte_carlo import MonteCarloEstimator
from quantumrisk.engines.classical.samplers import ShockLossSampler
from quantumrisk.models.dependence import CommonShockModel
from quantumrisk.models.hazard import EventAmount
from quantumrisk.models.term_state.joint_losses import SharedEventAmounts, money_quantity

xts, term, ab = MoneyUnit("XTS", Decimal("1")), Duration(1), ("A", "B")   # made up: worked example case A
model = CommonShockModel.from_components(Rate(0.2, term), Rate(0.3, term), Rate(0.1, term),
                                         term, "synthetic example", True)
each = EventAmount(DiscretePMF([10], [1.0]), money_quantity(xts), "synthetic example", True)
sampler = ShockLossSampler(model, ab, each, each, SharedEventAmounts.same_payout(each, ab),
                           (Money(10, xts), Money(10, xts)))
bonds = BondPair(Bond("A", Money(10, xts)), Bond("B", Money(10, xts)))

monte_carlo = MonteCarloEstimator(IntervalMethod.CLOPPER_PEARSON, IntervalMethod.STUDENT_T_IID)
result = monte_carlo.estimate(sampler, bonds, Money(10, xts), samples=100_000,
                              root_seed=1, replicate=0, problem_id="synthetic-example")
for row in result.targets:
    print(row.target.name, round(row.estimate, 4),
          round(row.interval.ci_lower, 4), round(row.interval.ci_upper, 4))
# EXPECTED_LOSS 5.8845 5.8399 5.9291
# JOINT_ATTACHMENT 0.1379 0.1358 0.1401
# EXCEEDANCE 0.1379 0.1358 0.1401
# STOP_LOSS 1.3791 1.3577 1.4005
# BOTH_EXHAUSTED 0.1379 0.1358 0.1401
```

## Scrambled Sobol (E9): rules to know

- **One scrambled sequence gives no interval.** Combine at least two.
- For rare outcomes, all sequences often give the same estimate, and then there is **no interval at all**. Plain Monte Carlo still gives an upper limit.
- The number of points must be a power of two.
- Event counts are **capped**. `truncation_bias_bound` limits the resulting bias, and the interval **does not include it**.
- No claim is made that this is more accurate than Monte Carlo.
- Each scrambled sequence takes about 10 ms to set up when there are 45 inputs.

Details: [E9 plan](../docs/research/e9-sobol-implementation-plan.md). The example uses case A of the worked example; each exact value lies inside its interval, close to the lower end. Columns: estimate, interval, bias bound. Output shown for SciPy 1.18.1 and NumPy 2.5.5.

```python
from decimal import Decimal
from quantumrisk.analytics import Bond, BondPair, TargetId
from quantumrisk.core import DiscretePMF, Duration, Money, MoneyUnit, Rate
from quantumrisk.engines.classical.samplers import ShockLossSampler
from quantumrisk.engines.classical.sobol import ScrambledSobolEstimator, combine_scramblings
from quantumrisk.models.dependence import CommonShockModel
from quantumrisk.models.hazard import EventAmount
from quantumrisk.models.term_state.joint_losses import SharedEventAmounts, money_quantity

xts, term, ab = MoneyUnit("XTS", Decimal("1")), Duration(1), ("A", "B")   # made up: worked example case A
model = CommonShockModel.from_components(Rate(0.2, term), Rate(0.3, term), Rate(0.1, term),
                                         term, "synthetic example", True)
each = EventAmount(DiscretePMF([10], [1.0]), money_quantity(xts), "synthetic example", True)
sampler = ShockLossSampler(model, ab, each, each, SharedEventAmounts.same_payout(each, ab),
                           (Money(10, xts), Money(10, xts)))
bonds = BondPair(Bond("A", Money(10, xts)), Bond("B", Money(10, xts)))

sobol = ScrambledSobolEstimator(count_limits=(8, 8, 8))      # you choose the caps
runs = [sobol.estimate(sampler, bonds, Money(10, xts), samples=2**12, root_seed=1,
                       replicate=i, problem_id="synthetic-example") for i in range(10)]
result = combine_scramblings(runs)
for row in result.targets:
    print(row.target.name, round(row.estimate, 4), round(row.interval.ci_lower, 4),
          round(row.interval.ci_upper, 4), f"{row.truncation_bias_bound:.1e}")
# EXPECTED_LOSS 5.8914 5.8885 5.8943 8.5e-10
# JOINT_ATTACHMENT 0.1378 0.1377 0.138 4.3e-11
# EXCEEDANCE 0.1378 0.1377 0.138 4.3e-11
# STOP_LOSS 1.3782 1.3767 1.3797 4.3e-10
# BOTH_EXHAUSTED 0.1378 0.1377 0.138 4.3e-11
```

## Stratified and importance sampling (E10): rules to know

> **Warning: a poor importance proposal can look reliable when it is not.** On one synthetic model the reported standard error was **5 to 9 times too small**, while the effective sample size (thousands) and the mean weight (1.00) looked healthy. Combining 10 runs did not fix it: the 95% interval held the true value in 444 of 500 trials. With a 25% defensive share it did in 478 of 500. This is one model; it does not show that any share is safe elsewhere.

- The single-run interval with a defensive share is guaranteed, but can be **as wide as the whole possible range**.
- One stratified run has no interval. Combine at least two runs.
- With no hits, a stratified estimate can have no interval at all.
- Neither method is claimed to beat Monte Carlo. Poor strata or proposals can do much worse.
- Every setting is required. `proposal_tuning_samples` is your own declaration and is not checked.

Details: [E10 plan](../docs/research/e10-stratified-importance-implementation-plan.md). The example uses case A of the worked example; the exact value of R5 is **0.137673**. With this seed the **stratified interval misses it**, which a 95% interval is expected to do now and then: with 200 other seeds it contained the value 195 times, and no meaningful bias was seen. The seed was not changed to look better. Output shown for NumPy 2.5.5.

```python
from decimal import Decimal
from quantumrisk.analytics import Bond, BondPair, TargetId
from quantumrisk.core import DiscretePMF, Duration, Money, MoneyUnit, Rate
from quantumrisk.engines.classical.importance import ImportanceEstimator
from quantumrisk.engines.classical.replicates import combine_replicates
from quantumrisk.engines.classical.samplers import ShockLossSampler
from quantumrisk.engines.classical.stratified import Allocation, CountStrata, StratifiedEstimator
from quantumrisk.models.dependence import CommonShockModel
from quantumrisk.models.hazard import EventAmount
from quantumrisk.models.term_state.joint_losses import SharedEventAmounts, money_quantity

xts, term, ab = MoneyUnit("XTS", Decimal("1")), Duration(1), ("A", "B")   # made up: worked example case A
each = EventAmount(DiscretePMF([10], [1.0]), money_quantity(xts), "synthetic example", True)


def sampler(first, second, shared):   # event rates over the term
    model = CommonShockModel.from_components(Rate(first, term), Rate(second, term), Rate(shared, term),
                                             term, "synthetic example", True)
    return ShockLossSampler(model, ab, each, each, SharedEventAmounts.same_payout(each, ab),
                            (Money(10, xts), Money(10, xts)))


model = sampler(0.2, 0.3, 0.1)
bonds = BondPair(Bond("A", Money(10, xts)), Bond("B", Money(10, xts)))
estimators = {
    "stratified": StratifiedEstimator(CountStrata("shared", 3), Allocation.PROPORTIONAL, 100, None, None),
    # the proposal makes shared events more frequent; 25% of draws still come from the model
    "importance": ImportanceEstimator(sampler(0.3, 0.4, 0.5), defensive_weight=0.25, proposal_tuning_samples=0),
}
for name, estimator in estimators.items():
    runs = [estimator.estimate(model, bonds, Money(10, xts), samples=20_000, root_seed=1, replicate=i,
                               problem_id="synthetic-example") for i in range(10)]
    row = combine_replicates(runs).target(TargetId.BOTH_EXHAUSTED)
    print(name, round(row.estimate, 4), round(row.interval.ci_lower, 4), round(row.interval.ci_upper, 4))
# stratified 0.1384 0.1378 0.1389
# importance 0.1372 0.1361 0.1384
```

## Run records

A **recorded run** has a manifest: configuration, inputs, code version, method, seed, hardware, cost, results and labels. Only runs made with `record` are recorded; calling an estimator from Python writes nothing.

From the repository root:

```powershell
cd engine\src
..\..\backend\.venv\Scripts\python.exe -m quantumrisk.tracking record ..\examples\run_case_a_monte_carlo.json
cd ..\..
powershell -ExecutionPolicy Bypass -File scripts\reproduce.ps1 <run id>
```

Records go to `var/runs/` (ignored by git). Replay exit codes: `0` identical, `1` results differ, `2` error.

Rules to know:
- **Commit before recording a run you want to keep.** With uncommitted changes the commit does not identify the code; the manifest says so and stores a source fingerprint, which cannot bring the code back.
- Only **synthetic** inputs are accepted. A manifest contains a copy of the input data.
- A manifest detects careless edits. **It is not tamper-proof**: its fingerprint can be recomputed.
- Replay compares results **exactly**. Another machine or other package versions may differ slightly; no tolerance is defined.
- Peak memory is the Windows peak working set and **includes Python and its libraries**.
- There is **no dependency lock file**, no approved query definition, and a single run record holds no error against a reference.
- Records now hold **model access counts** (reported by the estimators themselves). `probability_model_evaluations` stays 0 and counts only the `ProbabilityModel` interface.

Specification format and manifest fields: [run records plan](../docs/research/run-records-implementation-plan.md).

## Comparing methods

> [Rules, version 1](../docs/research/comparison-rules-v1.md) (`comparison_protocol_v1.json`) were **approved on 2 December 2026**; Claude chose the values under the developer's delegation, and they are not ADB rules. The other file is a **draft**: its reports are marked **exploratory** and support no claim.
> **Equal-time results are unreliable here:** in repeated runs on the development computer, a method used between **37% and 167%** of the same time budget.

From `engine\src`:

```powershell
..\..\backend\.venv\Scripts\python.exe -m quantumrisk.harness compare ..\examples\comparison_protocol_DRAFT.json ..\examples\comparison_study_case_a.json
..\..\backend\.venv\Scripts\python.exe -m quantumrisk.harness verify <report folder>
```

Reports and their run records go to `var/comparisons/` (ignored by git). The example takes about a minute.

Rules to know:
- A time result counts only if a method used a share of the budget inside the protocol's `wall_time_match_range` (version 1: 80% to 125%).
- Every rule comes from the protocol file. An **approved** protocol must be committed and unchanged, with no uncommitted changes. The code cannot check who approved it.
- No ranking or winner is produced.
- Equal-**query** matching is not done. Simulations or time are matched, and queries are reported.
- Errors against a bounded reference are **ranges**. `reference_too_wide` means the protocol's width rule is not met. This does not change E3, which still refuses bounded references.
- A method that cannot meet a budget is listed as **not run** with the reason.

Details: [comparison plan](../docs/research/comparison-harness-implementation-plan.md).

**Tensor train against the classical methods.** The study (`examples/comparison_study_units_v1.json`), every method's settings and the way [rules section 5](../docs/research/comparison-rules-v1.md) is applied were fixed in [this plan](../docs/research/tensor-train-comparison-plan.md) before any result. From `engine\src`, **only once**:

```powershell
..\..\backend\.venv\Scripts\python.exe -m quantumrisk.harness compare ..\examples\comparison_protocol_v1.json ..\examples\comparison_study_units_v1.json
..\..\backend\.venv\Scripts\python.exe -m quantumrisk.harness criterion <report folder>
```

## Tensor train (quantum-inspired)

> This is a **classical** algorithm that borrows a form from quantum physics. **No quantum hardware is involved and no advantage is claimed.** It has **not been compared with any other method**. Models are **synthetic**.

`q(x) = psi(x)^2 / Z` approximates the model's `p(x)`. It is built by TT-cross, which reads `p` only through the query counter (training). Two modes:

| Mode | What you get |
|---|---|
| `direct_contraction` | Targets **of `q`**: biased, **no error bound, no interval** |
| `TensorTrainEstimator` | Draws from `a p + (1 - a) q` and reweights. **Unbiased** for any `q`, because `a > 0` is required |

Rules to know:
- **A close fit overall can be very wrong in the tail.** In the example, rank 2 has total variation 0.009 but gets "both bonds exhausted" wrong by about 530%.
- **Construction can miss a whole region without warning.** In a two-state test model that rank 2 can hold exactly, 7 of 8 construction seeds missed one state; one missed 90% of the probability. Reweighting stays unbiased, but its variance and standard error can then be poor.
- **Cost can exceed the exact answer.** On an 81-state test table, full-rank construction used 1,215 queries. In the example, the reweighted run uses 101,440 queries on a model with 59,049 states, so **listing every state would be cheaper**.
- The example model is highly structured, which favours a tensor train.
- `diagnostics.fidelity` lists every state. It is a check, **not** an efficiency result.
- Plain NumPy only. It has **not been validated against quimb** (not installed).
- Run records and the comparison tool support it, on the model type `units` only. For it, a budget is the **total allowance**: construction queries come out of it, and each replicate builds its own tensor train.
- **Direct contraction is not part of the comparison.**

Example (synthetic), run from `engine\src`:

```python
import numpy as np

from quantumrisk.analytics import Bond, BondPair
from quantumrisk.analytics.targets import TargetId
from quantumrisk.core import Dimension, Duration, Money, MoneyUnit, StateSpace
from quantumrisk.engines.quantum_inspired.construction import TrainingSettings, build_proposal
from quantumrisk.engines.quantum_inspired.diagnostics import fidelity
from quantumrisk.engines.quantum_inspired.estimator import TensorTrainEstimator
from quantumrisk.engines.quantum_inspired.problem import StateLossProblem
from quantumrisk.models.state_models import LatentMixtureModel

# SYNTHETIC: 10 units with 3 levels each and a rare common shock. Not the ADB model.
unit = MoneyUnit("XTS", "1")
space = StateSpace(tuple(Dimension(f"u{i}", 3) for i in range(10)))
calm_and_shock = np.array([[0.97, 0.025, 0.005], [0.55, 0.30, 0.15]])
model = LatentMixtureModel(space, [0.97, 0.03], [calm_and_shock] * 10, "synthetic example", True)
problem = StateLossProblem(
    model, ("A", "B"), unit, Duration(3), tuple(i % 2 for i in range(10)),
    (np.array([0, 1, 3]),) * 10, (Money(10, unit), Money(10, unit)),
)
bonds = BondPair(Bond("A", Money(10, unit)), Bond("B", Money(10, unit)))
T = Money(8, unit)

print(f"states: {space.size}")
for rank in (1, 2, 4, 8):
    proposal = build_proposal(problem, TrainingSettings(rank, 1e-12, 2, 10**6, 0.0, None), construction_seed=1)
    report = fidelity(proposal, problem, bonds, T, tail_level=12)  # DIAGNOSTIC: lists every state
    both = report.targets[-1]
    print(f"rank {rank}: queries {proposal.training_queries:>6}  total variation {report.total_variation:.1e}  "
          f"both-exhausted relative error {both.relative_error:.1e}")

# A deliberately inexact proposal (rank 2), used with reweighting.
proposal = build_proposal(problem, TrainingSettings(2, 1e-12, 2, 10**6, 0.0, None), construction_seed=1)
truth = fidelity(proposal, problem, bonds, T, tail_level=12).targets
run = TensorTrainEstimator(proposal, defensive_weight=0.25).estimate(
    problem, bonds, T, samples=100_000, root_seed=7, replicate=0, problem_id="synthetic-tt-example")
for target, exact in zip(TargetId, truth):
    entry = run.target(target)
    print(f"{target.value:<17} exact {exact.under_model:.6f}  q alone {exact.under_approximation:.6f}  "
          f"reweighted {entry.estimate:.6f} (se {entry.standard_error:.1e})")
print(f"training queries {run.details.training_queries}, inference queries {run.probability_model_evaluations}")
```

Output, from running it on the development computer:

```text
states: 59049
rank 1: queries    405  total variation 2.8e-02  both-exhausted relative error 1.0e+00
rank 2: queries   1440  total variation 9.4e-03  both-exhausted relative error 5.3e+00
rank 4: queries   5040  total variation 7.5e-05  both-exhausted relative error 1.1e-02
rank 8: queries  15552  total variation 4.6e-16  both-exhausted relative error 5.6e-14
expected_loss     exact 0.612491  q alone 0.669727  reweighted 0.613830 (se 4.8e-03)
joint_attachment  exact 0.046414  q alone 0.049642  reweighted 0.046379 (se 6.8e-04)
exceedance        exact 0.010788  q alone 0.016437  reweighted 0.010723 (se 3.1e-04)
stop_loss         exact 0.032262  q alone 0.062586  reweighted 0.031891 (se 9.3e-04)
both_exhausted    exact 0.000008  q alone 0.000051  reweighted 0.000012 (se 4.7e-06)
training queries 1440, inference queries 100000
```

Details: [tensor-train plan](../docs/research/tensor-train-implementation-plan.md) and [test plan](../docs/testing/tensor-train-test-plan.md).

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

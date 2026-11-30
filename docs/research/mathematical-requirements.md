# QuantumRisk AI: Mathematical Requirements

**Status:** Draft for approval. **Date:** 27 November 2026.

Tags follow [../requirements.md](../requirements.md#tag-convention). Pay particular attention to **[STD]**: standard mathematics used for explanation and testing. **[STD] content is not a statement of ADB's model** and must not be implemented as the ADB benchmark without confirmation from official material.

## 1. Baseline model [PDF §5.1]

> Represent each peril-country unit as a random outcome X, with joint distribution p(x). Contracts map outcomes into individual payouts c_i(x). Portfolio loss is L = sum_i c_i(X). Target metrics are expectations of functions of these payouts.

[DERIVED] Interpretation used in this project:

- `X = (X_1, …, X_d)` is a vector with one component per peril-country unit. For the ADB case, `d = 4`: earthquake and precipitation in each of two countries.
- Each `X_u` is the unit's **term state**: the accumulated outcome over the three-year term. Its exact definition (event counts, payout steps reached, or accumulated payout) is unknown → [GAP-10].
- Every target is `θ_f = E_p[f(X)] = Σ_x p(x) f(x)`, where `f` is built from the payouts.

| Target | `f(x)` [DERIVED from PDF §4] |
|---|---|
| R1 | `L(x)` |
| R2 | `1{L_1(x) > 0} · 1{L_2(x) > 0}` |
| R3 | `1{L(x) > T}` |
| R4 | `max(L(x) − T, 0)` |
| R5 | `1{L_1(x) = P_1} · 1{L_2(x) = P_2}` |

## 2. Dependencies between mathematical modules

```mermaid
flowchart TB
  IN[M1 Inputs: rates, severity bins, triggers, contract terms] --> HZ
  IN --> PY
  SC[M6 Scenario overrides] --> HZ
  SC --> DP
  SC --> PY
  HZ[Hazard models: earthquake compound Poisson, precipitation trigger] --> DP
  DP[M2 Dependence: shared shocks, correlated triggers] --> TS
  TS[Term-state joint distribution p over the 3-year term] --> ENG
  PY[M3 Payout c_i: steps, sub-limits, caps, one rain payout] --> TF
  PY --> TS
  TF[M7a Target functionals f for R1-R5] --> ENG
  ENG[M4 / M5 estimators] --> ST[M7b Statistics: intervals, error, efficiency]
  ST --> TR[M8 Manifest]
```

| Module | Consumes | Produces | Must be correct before |
|---|---|---|---|
| M1 Ingestion | Files | Validated, typed, hashed parameters | Everything |
| Hazard models (part of M2) | Rates, severity bins, trigger probabilities | Per-unit event and severity distributions | Dependence, term state |
| M2 Dependence | Hazard distributions, shared-event rates, conditional probabilities | Joint event distribution | Term state |
| M3 Payout | Contract terms | `c_i(x)`, `L(x)` | Target functionals; term state if the state is defined by payout |
| Term-state construction | Joint event distribution, payout increments, caps | `p(x)` over term states | All estimators |
| M7a Targets | `L_i`, `L`, `P_i`, `T` | `f` for R1-R5 | All estimators |
| M4 Exact | `p`, `f` | Reference values with truncation bounds | Validation of every sampler and of M5 |
| M4 Samplers | `p` (via `QueryCounter`), `f` | Estimates | Comparison |
| M5 Tensor network | `p` (via `QueryCounter`), `f` | Approximation, proposal, estimates | Comparison |
| M7b Statistics | Estimator output | Intervals, error, efficiency | Reports |
| M6 Scenarios | Base configuration | Resolved configurations | Running any scenario |

**Critical path:** M1 → hazard → M2 → term state → M4 exact → reference match (acceptance AC-1). Nothing later is meaningful until the exact path reproduces the ADB reference values.

[DERIVED] **Why the dependence must be applied before capping:** the cap acts on accumulated payouts per contract. A shared shock creates simultaneous increments in both countries. Applying dependence after per-country capping would produce a different joint distribution. The correct order for ADB must still be confirmed → [GAP-05], [GAP-10].

## 3. M1: Data ingestion

| Check | Requirement | Tag |
|---|---|---|
| Units | Every rate has a time basis (per year, per term). Rates and probabilities are distinct types | [PDF §7 "Units", "temporal consistency"] / [REC types] |
| Non-negativity | Rates ≥ 0; probabilities in [0, 1] | [STD] |
| Monotonic exceedance | If `Λ(m)` is the rate of events with severity ≥ `m`, then `Λ` is non-increasing in `m` | [PDF §7] / [STD form] |
| Bin rates | Rate in bin `[m_k, m_(k+1))` = `Λ(m_k) − Λ(m_(k+1))`, which must be ≥ 0 | [STD] |
| Normalisation | Discrete distributions sum to 1 within a documented tolerance | [STD] |
| Rate feasibility | Shared-event rates cannot exceed the corresponding marginal rates (if the common-shock form applies) | [PDF §7 "feasibility of rates"] |
| Contract boundaries | Thresholds ordered, payouts within limits, caps ≥ steps | [PDF §7] |

[STD] For a Poisson process with rate `λ` per year, `P(at least one event in τ years) = 1 − exp(−λτ)`. This conversion is applied **only** where the official definition confirms a Poisson process.

## 4. M2: Probability and dependence models

### 4.1 Required by the PDF

- Compound Poisson earthquake model [PDF §5.1]
- Shared-shock structure [PDF §5.1], common shocks [PDF §3]
- Precipitation triggers [PDF §5.1], correlated triggers, conditional trigger probabilities [PDF §3, §7]
- Scenario multipliers; independent and conditional event rates [PDF §3]
- Copula/graph parameters [PDF §7] (family not specified)

### 4.2 Standard forms (for explanation; not confirmed as ADB's)

[STD] **Compound Poisson:** event count `N ~ Poisson(λτ)`. Each event has an independent severity `Y_k` from a fixed distribution. The aggregate is `S = Σ_(k=1..N) g(Y_k)` for some per-event quantity `g`.

[STD] **Common-shock Poisson:**

- `N_1 = M_1 + M_0` and `N_2 = M_2 + M_0`, with `M_0, M_1, M_2` independent Poisson.
- Marginal rates: `λ_i = λ_i^own + λ_0`.
- Feasibility: `0 ≤ λ_0 ≤ min(λ_1, λ_2)`.
- `Cov(N_1, N_2) = λ_0 τ`.

Missing for ADB: whether this form is used, and how severities are drawn jointly in a shared event (identical, independent, or conditionally linked) → [GAP-05].

[DERIVED] **Marginal invariance:** if a scenario keeps each country's marginal loss distribution unchanged, then `E[L] = E[L_1] + E[L_2]` is exactly unchanged, while R2 and R5 can change. The PDF's §2 statement that dependence changes joint risk "even when average expected loss remains similar" is consistent with this. Each scenario must declare whether it preserves marginals. Where it does, this becomes an exact test.

## 5. M3: Payout engine

### 5.1 Required by the PDF

Attachment thresholds, sub-limits, payout steps, caps, contract duration, portfolio aggregation [PDF §3]. ADB: stepwise earthquake payouts, USD 70M earthquake and USD 10M precipitation per country, one precipitation payout per term, 3-year term [PDF §4].

### 5.2 Invariants

| Invariant | Tag |
|---|---|
| `c(x)` is deterministic and contains no probabilities | [PDF §5.1 structure] |
| `0 ≤ earthquake payout ≤ 70M` per country | [DERIVED from PDF §4] |
| `0 ≤ precipitation payout ≤ 10M` per country; at most one payout per term | [DERIVED from PDF §4] |
| `0 ≤ L_i ≤ 80M`; `0 ≤ L ≤ 160M` | [DERIVED] |
| Payout does not decrease when events are added or severity rises | [DERIVED; confirm against official terms] |
| `L_i = P_i` requires both of country `i`'s sub-limits fully used, **if** cover cannot move between perils | [DERIVED; confirm] |

### 5.3 Accumulation and capped convolution

The earthquake **accumulation rule** is unknown → [GAP-03]. Possibilities include additive with a cap, largest event only, or incremental step-up. Each gives a different distribution. It must not be guessed.

[STD, valid **only** for additive accumulation with a cap]:

- Define `a ⊕ b = min(a + b, K)` for cap `K`. For non-negative increments this operation is associative.
- With `N ~ Poisson(λτ)` and independent per-event payouts with distribution `g`, the term-state distribution is
  `P(S = s) = Σ_(n≥0) Pois(n; λτ) · (g^(⊕n))(s)`, where `g^(⊕n)` is the `n`-fold capped convolution.
- **Truncation:** stopping at `n_max` omits probability at most `P(N > n_max)`. This bounds the error of every probability target. For R1 and R4, multiply by the largest possible value. The bound must be far below the smallest target, normally R5.
- **Joint form:** if the components are independent and additive (own events per country plus shared events), the joint term state `(S_1, S_2)` is a two-dimensional capped convolution of the components.

ADB's actual "capped term-state convolution" must be taken from the official definition → [GAP-10].

## 6. M4: Classical engines

All formulas here are [STD].

### 6.1 Exact enumeration [PDF §3]

`θ_f = Σ_x p(x) f(x)` over all states. It must report any truncation bound. It is cross-checked against brute force on tiny cases.

### 6.2 Plain Monte Carlo

- Estimator: `θ̂ = (1/n) Σ_k f(x_k)`, unbiased.
- For a probability `p`, the relative standard error is `sqrt((1−p)/(n p))`.
  - Hypothetical example (not an ADB value): `p = 10⁻⁵` needs about 10⁷ samples for 10% relative error.
- Zero hits: a normal-approximation interval has zero width and is wrong. Use Wilson or Clopper–Pearson. The upper bound depends on **which statement is being made** (corrected 27 November 2026, MI-54):

| Upper bound at 95% with 0 hits in `n` trials | Exact formula | Large-`n` approximation |
|---|---|---|
| **One-sided** 95% (Clopper–Pearson) | `1 − 0.05^(1/n)` | about `3.00/n` (the "rule of three") |
| **Two-sided** 95% (Clopper–Pearson). This is the project's default sidedness | `1 − 0.025^(1/n)` | about `3.69/n` |
| Two-sided 95% (Wilson) | `z² / (n + z²)`, with `z ≈ 1.95996` | about `3.84/n` |

  The approximations are for large `n`. At `n = 10` the exact one-sided and two-sided Clopper–Pearson bounds are 0.259 and 0.308, while `3.00/n` and `3.69/n` give 0.300 and 0.369. A reported bound must always state its sidedness, confidence level and method.

### 6.3 Scrambled Sobol (randomised quasi-Monte Carlo)

- Sample sizes are powers of two.
- Uncertainty comes from **independent scramblings** (replicates), not from points within one sequence.
- Requires a fixed-dimension mapping from uniforms to outcomes. A random event count does not have a fixed dimension. Options: inverse CDF on the term-state marginals and conditionals, or a fixed maximum event count with a reported truncation bound. Variable ordering affects performance and is recorded.

### 6.4 Stratified sampling

- `θ̂ = Σ_h W_h θ̂_h`, with `Var(θ̂) = Σ_h W_h² σ_h² / n_h`.
- Exact stratum weights `W_h` are required.
- Neyman allocation: `n_h ∝ W_h σ_h`. Pilot samples count against the budget.
- The stratification variable is a design choice, made and documented in Phase 1.

### 6.5 Importance sampling

- `θ = E_q[f(X) w(X)]`, with `w = p/q`.
- Support condition: `q(x) > 0` wherever `f(x) p(x) ≠ 0`.
- With normalised `p` and `q`, the weighted mean is unbiased. The self-normalised form is consistent but biased. The implementation must say which it uses.
- Defensive mixture: `q = α p + (1−α) q_tail` bounds weights by `1/α`.
- Effective sample size: `ESS = (Σw)² / Σw²`. ESS can look healthy while one rare target is poorly estimated, so per-target variance is also reported.
- One proposal is unlikely to suit all five targets. Proposals are tuned per target and the tuning cost is recorded.

### 6.6 Baseline strength [PDF §5.4]

Each baseline is tuned with documented effort. Its tuning cost is recorded as training cost.

## 7. M5: Quantum-inspired engine

### 7.1 Required by the PDF [PDF §5.2]

- Tensor-network factorisation (matrix product state or tensor train) of the joint event probability model.
- Preserve dependence and tail structure; measure approximation error and parameter count.
- Tail-aware importance-sampling proposals with unbiased likelihood reweighting where applicable.
- All five targets, repeated independent trials, comparable budgets.
- Evaluate compression, ESS, error per query and scaling against well-tuned classical baselines.

### 7.2 Mathematics

[STD] **Tensor train:**

- `p(x_1, …, x_d) ≈ G_1[x_1] G_2[x_2] ⋯ G_d[x_d]`, where `G_k[x_k]` is an `r_(k−1) × r_k` matrix and `r_0 = r_d = 1`.
- Parameter count: `Σ_k r_(k−1) n_k r_k`.

[REC] **Representation choice** (decided in Phase 0 by experiment):

| Option | Advantage | Risk |
|---|---|---|
| Direct tensor train of `p` | Linear; expectations contract directly | Truncation can produce negative entries, which cannot serve as a proposal |
| Born machine `p(x) = \|ψ(x)\|² / Z` (MPS) | Non-negative by construction; natural for quimb | Harder to fit; small tail probabilities may fit poorly |
| Non-negative tensor train | Valid probabilities | Harder optimisation; larger ranks |

**Fidelity measures [REC]:** total variation distance; KL divergence where defined; relative error on tail states; error on each of R1–R5; ranks; parameter count.

[STD] SVD truncation controls the global (Frobenius) error, **not** the relative error of small tail entries. A small global error can still destroy R5.

[STD] **Sampling:** exact sequential sampling from a non-negative tensor train using conditional marginals computed by partial contractions.

### 7.3 Two estimation modes (reported separately)

| Mode | Property |
|---|---|
| Direct contraction `Σ_x q_TT(x) f(x)` | Deterministic; biased by the approximation error |
| Proposal + reweighting: sample `x ~ q_TT`, weight `p(x)/q_TT(x)` | Unbiased if the support condition holds; a defensive mixture with `p` secures it |

### 7.4 Integrity rules [PDF §5.4]

- Building a tensor train by SVD of the **full** probability tensor evaluates every state. That costs as much as the exact answer. It is allowed only as a labelled diagnostic, never as an efficiency result.
- Scalable construction must use structure, cross-approximation or sample-based fitting, with **every** evaluation counted as training cost.
- Training cost and inference cost are reported separately, and also as a combined total.

### 7.5 Fallback tracks [PDF §5.3]

If the tensor-network route does not improve results: low-rank copula representations, sequential Monte Carlo, rare-event splitting. Gate-based amplitude estimation is an optional theoretical track. Any quantum resource claim must include distribution loading, reversible payout logic, circuit depth, error mitigation and fault-tolerance assumptions.

## 8. M6: Scenario manager

- A scenario = base configuration + typed overrides. It resolves to an immutable document with a content hash [PDF §6].
- Multipliers state their target parameter. Feasibility checks run again after they are applied [PDF §7].
- Each scenario declares whether marginals are preserved (§4.2).
- [STD] Sensitivity: parameter sweeps and finite differences. Use exact values where available; for sampled runs use common random numbers.
- Stress ranges come from approved data → [GAP-24].

## 9. M7: Risk analytics

### 9.1 Intervals by estimator [STD]

| Estimator | Interval |
|---|---|
| Exact | No sampling interval; report truncation and numerical bounds |
| Monte Carlo, probability targets (R2, R3, R5) | Wilson or Clopper–Pearson |
| Monte Carlo, mean targets (R1, R4) | CLT, cross-checked by replicates; unreliable with few tail hits |
| Scrambled Sobol | Student-t across independent scramblings |
| Stratified | Stratified variance formula, cross-checked by replicates |
| Importance sampling, tensor-train proposal | Weighted-sample variance and replicate variability. Binomial intervals do **not** apply |

The confidence level is not given in the PDF → [GAP-14].

### 9.2 Accuracy measures [REC]

Bias, RMSE, relative error, interval width, and **empirical interval coverage** against exact references.

### 9.3 Consistency identities (used as tests) [STD]

| Identity | Holds when |
|---|---|
| `R5 ≤ R2` | `P_1, P_2 > 0` |
| `R4 ≤ (L_max − T) · R3` | Always |
| `R4 = Σ_(t ≥ T) P(L > t) Δt` (integral of the exceedance curve) | Always (sum for discrete money) |
| `R4 = R1` when `T = 0` | `L ≥ 0` |
| `P(L > t)` non-increasing in `t` | Always |
| `R1 = E[L_1] + E[L_2]` | Always (linearity) |

### 9.4 Exceedance curve

`P(L > t)` over a grid of `t`, for the dashboard [PDF §3 "risk curves"]. Exact where available.

## 10. M8: Experiment tracking

- **Query definition.** "Total probability-model evaluations" must be reported [PDF §5.4]. What counts as one evaluation is not defined → [GAP-13]. It must be fixed **before** any comparison, including how the following count:
  - batched evaluations
  - conditional and marginal evaluations
  - tensor contractions
  - cached repeats
- **Seeds.** [REC] Independent replicate streams from `SeedSequence(root).spawn(k)`.
- **Budgets.** Equal-query and equal-wall-time comparisons [PDF §5.4].

## 11. What cannot be done without official material

- Implement the ADB hazard, dependence or payout models.
- Define the five scenarios.
- Compute or check any ADB reference value.
- Set the reference tolerances.

All of these are listed in [adb-benchmark-gaps.md](adb-benchmark-gaps.md).

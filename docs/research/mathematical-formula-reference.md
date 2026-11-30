# QuantumRisk AI: Mathematical Formula Reference

| | |
|---|---|
| Status | Reference for implementation and testing. Nothing here is implemented yet |
| Date | 27 November 2026 |

## Read this first

This reference contains three kinds of formula, and they must not be confused.

| Label | Meaning | May be used for the ADB benchmark? |
|---|---|---|
| **[SPEC]** | Written in the specification. Reproduced exactly | Yes |
| **[STD]** | Standard textbook mathematics, with a citation. Used to build and test generic engine components | **Only after official ADB material confirms that ADB's model uses it** |
| **[ADB-UNKNOWN]** | A formula the benchmark needs but which is not available. Shown as a description of what is missing, never as a formula | No; must be obtained (IDs refer to [missing-research-inputs.md](missing-research-inputs.md)) |

No ADB parameter values, scenario definitions or expected results appear anywhere in this document.

**Conventions.**
- Money is integer-valued in a minimum unit `u`.
- `τ` is the contract term, in the same time unit as the rates.
- `1{·}` is the indicator function.
- `α` is one minus the confidence level, and `z = Φ⁻¹(1 − α/2)`.

---

## 1. Specification formulas [SPEC]

| ID | Formula | Source |
|---|---|---|
| F-P1 | Each peril-country unit is a random outcome `X` with joint distribution `p(x)` | §5.1 |
| F-P2 | Contract payouts `c_i(x)` | §5.1 |
| F-P3 | `L = Σ_i c_i(X)` | §5.1 |
| F-P4 | Targets are expectations of functions of the payouts: `θ_f = E_p[f(X)]` | §5.1 (wording "expectations of functions of these payouts") |
| F-M1 | Expected principal loss: `E[L]` | §4 |
| F-M2 | Joint attachment probability: `P(L1 > 0 and L2 > 0)` | §4 |
| F-M3 | Portfolio exceedance probability: `P(L > T)` | §4 |
| F-M4 | Expected stop-loss: `E[max(L − T, 0)]` | §4 |
| F-M5 | Both bonds exhausted: `P(L1 = P1 and L2 = P2)` | §4 |
| F-M6 | Uncertainty and efficiency: interval width; error; samples; time; memory | §4 |

ADB benchmark fixture values stated in the spec [§4]:
- two countries
- `P1 = P2 =` USD 80 million, each made of USD 70 million earthquake cover and USD 10 million precipitation cover
- term of three years
- stepwise earthquake payouts
- one precipitation payout per term

### 1.1 Targets written as expectations [DERIVED from F-P4 and F-M1 to F-M5]

| Target | `f(x)` |
|---|---|
| R1 | `L(x)` |
| R2 | `1{L1(x) > 0} · 1{L2(x) > 0}` |
| R3 | `1{L(x) > T}` |
| R4 | `max(L(x) − T, 0)` |
| R5 | `1{L1(x) = P1} · 1{L2(x) = P2}` |

On an exact distribution, each target is `Σ_x p(x) f(x)`. On samples, see §5 and §6.

---

## 2. Hazard and probability formulas [STD]

These are candidates for component C1. The spec says only that the ADB earthquake model is "compound Poisson" [§5.1].

| ID | Formula | Notes | Reference |
|---|---|---|---|
| F-H1 | Poisson count over term `τ` with rate `λ`: `P(N = n) = e^{−λτ} (λτ)^n / n!` | Requires a Poisson process; [ADB-UNKNOWN] MI-04 | Ross, *Introduction to Probability Models* |
| F-H2 | `P(N ≥ 1) = 1 − e^{−λτ}` | Use only if a Poisson process is confirmed | Same |
| F-H3 | Compound Poisson: `S = Σ_{k=1}^{N} Y_k`, with `Y_k` i.i.d., independent of `N` | `Y_k` is the per-event quantity (severity or payout): [ADB-UNKNOWN] MI-05, MI-17 | Klugman, Panjer & Willmot, *Loss Models* |
| F-H4 | Panjer recursion for integer `Y` with PMF `f`, Poisson mean `m = λτ`: `g_0 = e^{−m(1 − f_0)}`; `g_s = (m/s) Σ_{j=1}^{s} j f_j g_{s−j}` for `s ≥ 1` | Exact; gives the PMF `g` of `S` | Panjer (1981), *ASTIN Bulletin* 12(1) |
| F-H5 | Severity bins from an exceedance-rate curve `Λ(m)` (rate of events with severity ≥ `m`): bin rate `λ_k = Λ(m_k) − Λ(m_{k+1}) ≥ 0`; conditional bin probability `f_k = λ_k / Λ(m_1)` | Requires `Λ` non-increasing [SPEC §7 "monotonic exceedance curves"]. Whether ADB gives rates or probabilities: MI-02, MI-03 | Standard hazard-curve discretisation |
| F-H6 | Truncation of a count at `n_max`: omitted probability `ε = P(N > n_max) = 1 − Σ_{n=0}^{n_max} P(N = n)` | Bounds the error of any probability target by `ε`, and of R1 or R4 by `ε · L_max` | Elementary |
| F-H7 | Capped convolution with cap `K` (integer, non-negative increments): `(g ⊛_K h)(s) = Σ_{a+b=s} g(a) h(b)` for `s < K`; `(g ⊛_K h)(K) = Σ_{a+b≥K} g(a) h(b)` | Associative for non-negative increments. Equivalent to applying the cap once at the end: `min(min(a+b, K) + c, K) = min(a+b+c, K)` | Elementary |
| F-H8 | Capping a computed PMF: `P(min(S, K) = s) = g_s` for `s < K`, and `P(min(S, K) = K) = 1 − Σ_{s<K} g_s` | Valid **only** for additive accumulation with a single terminal cap | Elementary |

**[ADB-UNKNOWN]:**
- Whether ADB accumulates additively, takes the largest event, or steps up (MI-17).
- What exactly the "capped term-state convolution" convolves (MI-22).
- The precipitation trigger model (MI-06 to MI-08).
- F-H4, F-H7 and F-H8 are **only** valid under additive accumulation.

## 3. Dependence formulas [STD]

Candidates for component C2. The spec says only "shared-shock structure" [§5.1] and "common shocks, correlated triggers" [§3].

| ID | Formula | Notes | Reference |
|---|---|---|---|
| F-D1 | Common-shock Poisson: `N_1 = M_1 + M_0`, `N_2 = M_2 + M_0`, with `M_0, M_1, M_2` independent Poisson with means `μ_0, μ_1, μ_2` | Marginal means `μ_0 + μ_i`; `Cov(N_1, N_2) = μ_0` | Lindskog & McNeil (2003), *ASTIN Bulletin* 33(2) |
| F-D2 | Feasibility: `μ_0, μ_1, μ_2 ≥ 0`. Given marginal means `m_1`, `m_2`, this means `0 ≤ μ_0 ≤ min(m_1, m_2)` | Spec requires a "feasibility of rates" check [§7] | Same |
| F-D3 | Superposition and thinning: the sum of independent Poisson counts is Poisson; marking each event independently with probability `π` gives Poisson(`πμ`) | Useful for splitting events into shared and own components | Ross |
| F-D4 | Independent joint PMF: `p(x_1, x_2) = p_1(x_1) p_2(x_2)` | Basis of an "independent" comparison, but the **ADB "independent" scenario definition is unknown** (MI-33) | Elementary |
| F-D5 | Two-dimensional capped convolution: if `(S_1, S_2) = (A_1 + C_1, A_2 + C_2)` with `A_1`, `A_2`, `(C_1, C_2)` independent, then the joint PMF of `(min(S_1, K_1), min(S_2, K_2))` is the 2-D convolution of the components with each coordinate capped | Valid only for additive accumulation | Elementary |
| F-D6 | Linearity: `E[L] = E[L1] + E[L2]` for any dependence | Dependence changes R2 to R5 but cannot change R1 when the marginals are unchanged | Elementary |

**[ADB-UNKNOWN]:**
- Whether F-D1 is the ADB form.
- The shared rate.
- How severities are drawn in a shared event (identical, independent, or linked).
- Dependence involving precipitation.
- Copula/graph family and parameters.

These are MI-09 to MI-13 and MI-37.

## 4. Payout and portfolio formulas

| ID | Formula | Label |
|---|---|---|
| F-C1 | Step payout: `c(y) = a_k` when `y` falls in step `k`, with ordered thresholds `t_1 < t_2 < …` and amounts `a_1 ≤ a_2 ≤ …` | [STD] form only. Thresholds, amounts, the variable `y` and boundary inclusivity are [ADB-UNKNOWN] (MI-14 to MI-16) |
| F-C2 | Cap and sub-limit: `min(payout, K)` | [STD]. Values: earthquake 70M and precipitation 10M per country [SPEC §4]; whether those are the caps is [DERIVED], to confirm (MI-19) |
| F-C3 | At most one precipitation payout per term: payout = amount × `1{at least one trigger in term}` | [DERIVED] reading of "one precipitation payout per term" [SPEC §4]. Amount and trigger are [ADB-UNKNOWN] (MI-06, MI-18) |
| F-C4 | Bond loss: `L_i = c_i^{EQ} + c_i^{PR}`, with `0 ≤ L_i ≤ P_i` | [DERIVED] from the 70M + 10M = 80M split; confirm (MI-20) |
| F-C5 | Portfolio loss: `L = L1 + L2` | [SPEC] F-P3 applied to two bonds |

## 5. Estimators [STD]

Notation:
- `n` is the number of samples.
- `X_k` is sample `k`.
- `f_k = f(X_k)`.
- `w_k = p(X_k) / q(X_k)` is the importance weight.

| ID | Estimator | Formula | Properties | Reference |
|---|---|---|---|---|
| F-E1 | Exact | `θ = Σ_x p(x) f(x)` over all states | Exact up to truncation `ε` | Elementary |
| F-S1 | Plain Monte Carlo | `θ̂ = (1/n) Σ f_k`; `Var(θ̂) = σ²/n`; standard error `s/√n` | Unbiased. For a probability `p`: relative SE `√((1−p)/(np))` | Glasserman, *Monte Carlo Methods in Financial Engineering* (2003), ch. 1 |
| F-S2 | Discrete inverse CDF | `x = min{k : F(k) ≥ u}`, `u ∈ [0,1)` | Fixed-dimension map needed for Sobol and stratification | Devroye, *Non-Uniform Random Variate Generation* (1986) |
| F-S3 | Randomised QMC (scrambled Sobol) | `R` independent scramblings, each with `n = 2^m` points. `θ̂_r` per scrambling; `θ̄ = (1/R) Σ θ̂_r`; `SE = s_R/√R` | Each `θ̂_r` unbiased. Interval from replicates only | Owen (1995); Joe & Kuo (2008) direction numbers (used by SciPy) |
| F-S4 | Stratified | `θ̂ = Σ_h W_h ȳ_h`; `Var = Σ_h W_h² σ_h² / n_h` | Unbiased if the `W_h` are exact. Proportional allocation never increases variance compared with plain Monte Carlo | Cochran, *Sampling Techniques* (1977) |
| F-S5 | Neyman allocation | `n_h = n · W_h σ_h / Σ_j W_j σ_j` | Minimises variance for fixed `n`. Uses pilot estimates of `σ_h`, whose cost counts against the budget | Neyman (1934) |
| F-S6 | Importance sampling | `θ̂ = (1/n) Σ f_k w_k`, `X_k ~ q` | Unbiased if `q(x) > 0` wherever `f(x) p(x) ≠ 0` | Owen, *Monte Carlo Theory, Methods and Examples*, ch. 9 |
| F-S7 | IS variance estimate | `s²_{fw} / n`, the sample variance of `f_k w_k` divided by `n` | Can be unreliable when weights are heavy-tailed; check with replicates | Same |
| F-S8 | Self-normalised IS | `θ̂ = Σ f_k w_k / Σ w_k` | Consistent, biased in finite samples. Must be labelled if used | Same |
| F-S9 | Defensive mixture | `q_α = α p + (1−α) q_tail`; then `w ≤ 1/α` | Bounds weights | Hesterberg (1995), *Technometrics* 37(2) |
| F-S10 | Effective sample size | `ESS = (Σ w_k)² / Σ w_k²` | A summary only; does not guarantee accuracy for a specific rare target | Kong (1992) |

## 6. Uncertainty formulas [STD]

| ID | Interval | Formula | When used | Reference |
|---|---|---|---|---|
| F-U1 | CLT (normal) | `θ̂ ± z · s/√n` | Means (R1, R4) with enough non-zero values. Unreliable when tail hits are few | Standard |
| F-U2 | Wilson score | Centre `(p̂ + z²/(2n)) / (1 + z²/n)`; half-width `(z / (1 + z²/n)) · √(p̂(1−p̂)/n + z²/(4n²))` | Plain Monte Carlo probabilities (R2, R3, R5) | Wilson (1927), *JASA* 22 |
| F-U3 | Clopper–Pearson | Lower `B(α/2; x, n−x+1)`, upper `B(1−α/2; x+1, n−x)`, with `B` the Beta quantile; lower = 0 if `x = 0`, upper = 1 if `x = n` | Conservative; plain Monte Carlo probabilities, especially with few hits | Clopper & Pearson (1934), *Biometrika* 26 |
| F-U4 | Replicate (Student-t) | `θ̄ ± t_{R−1, 1−α/2} · s_R/√R` | Sobol scramblings, replicated IS or stratified runs | Standard |
| F-U5 | Zero hits | Clopper–Pearson upper bound with `x = 0`: two-sided `1 − (α/2)^{1/n}` ≈ 3.69/n at 95%; one-sided `1 − α^{1/n}` ≈ 3.00/n at 95% | Report a bound, never a zero-width interval | Hanley & Lippman-Hand (1983), *JAMA* 249 ("rule of three") |

**Not valid:** binomial intervals (F-U2, F-U3) for weighted estimators (F-S6, F-S8) or stratified estimators (F-S4). Use F-S7, the stratified variance (F-S4) or F-U4 instead.

### 6.1 Accuracy measures [STD]

Against an exact reference `θ` and `R` replicate estimates `θ̂_r`:

| Measure | Formula |
|---|---|
| Bias | `θ̄ − θ` |
| RMSE | `√((1/R) Σ (θ̂_r − θ)²)` |
| Relative error | `\|θ̂ − θ\| / \|θ\|`, undefined when `θ = 0` |
| Empirical coverage | Share of replicate intervals containing `θ`. If the intervals are exact and independent, the count follows `Binomial(R, 1−α)` |

## 7. Consistency identities (used as tests) [STD]

| ID | Identity | Holds when |
|---|---|---|
| F-M7a | `R5 ≤ R2` | `P1, P2 > 0` |
| F-M7b | `R4 ≤ (L_max − T) · R3` | `T ≤ L_max` (if `T ≥ L_max`, both are 0) |
| F-M7c | `R4 = Σ_{t=T}^{L_max − 1} P(L > t)` | `L` and `T` integer in unit `u`; each term counts one unit |
| F-M7d | `R4 = R1` when `T = 0` | `L ≥ 0` |
| F-M7e | `P(L > t)` is non-increasing in `t` | Always |
| F-M7f | `R1 = E[L1] + E[L2]` | Always (F-D6) |
| F-M7g | `0 ≤ R2, R3, R5 ≤ 1`; `0 ≤ R1 ≤ P1 + P2` | Given `0 ≤ L_i ≤ P_i` |

## 8. Quantum-inspired engine

Tensor-train formulas, representation options and integrity rules are already in [mathematical-requirements.md §7](mathematical-requirements.md). They are not repeated here, because the quantum-inspired engine is outside this review's component list.

## 9. ADB formulas that are not available [ADB-UNKNOWN]

| What is missing | Needed by | ID |
|---|---|---|
| Earthquake occurrence process and its time basis | C1 | MI-01, MI-04 |
| Earthquake severity variable and its distribution | C1 | MI-02, MI-03, MI-05 |
| Precipitation trigger model and probability | C1 | MI-06 to MI-08 |
| Shared-shock definition and joint severity rule | C2 | MI-09 to MI-12 |
| Earthquake payout function (steps, inclusivity, trigger variable) | C3 | MI-14 to MI-16 |
| Accumulation of several events in a term | C3, `term_state` | MI-17 |
| Capped term-state convolution: state variable, discretisation, cap order, truncation | C5 | MI-22, MI-23 |
| Five scenario transformations | C2, scenario manager | MI-32 to MI-36 |
| Threshold `T` | C9 | MI-26 |
| Reference values and tolerances | Acceptance AC-1 | MI-28 to MI-31 |

## 10. Erratum MI-54 (corrected 27 November 2026)

`mathematical-requirements.md` §6.2 used to say that with zero hits "the 95% upper bound is about `3/n`" without saying which bound. It has been corrected:

| 95% upper bound with 0 hits | Large-`n` approximation |
|---|---|
| **One-sided** (Clopper–Pearson), `1 − 0.05^(1/n)` | about `3.00/n` |
| **Two-sided** (Clopper–Pearson), `1 − 0.025^(1/n)` | about `3.69/n` |
| Two-sided Wilson, `z² / (n + z²)` | about `3.84/n` |

The constants are `−ln 0.05 = 2.9957`, `−ln 0.025 = 3.6889` and `z² = 3.8415`. The project default is **95% two-sided**, so a Clopper–Pearson zero-hit result reports the `3.69/n` form. Every reported bound states its method, level and sidedness.

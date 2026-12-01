# E9 Scrambled Sobol: Implementation Plan

| | |
|---|---|
| Status | Written 1 December 2026. E9 was planned and built in one request. **The developer approved it, including the choices in §5, on 1 December 2026** |
| Depends on | E1 to E8 (E8 committed in `7f5443c`) |
| Formulas | [formula reference](mathematical-formula-reference.md): F-S2, F-S3, F-U4 |
| Test plan | [../testing/e9-sobol-test-plan.md](../testing/e9-sobol-test-plan.md) |

## 1. Scope

Randomised quasi-Monte Carlo with scrambled Sobol points for R1 to R5 on **candidate, synthetic** models. **No claim that it is more accurate than Monte Carlo**: that is an experiment result, which needs the comparison rules that are still undecided. Nothing here reproduces ADB.

## 2. One change to an earlier decision

Decision E3-9 limited SciPy to `scipy.special` in one file. E9 uses `scipy.stats.qmc.Sobol`, as the engine plan (C7) proposed, in **one more file**, `engines/classical/sobol.py`. The two tests that enforce E3-9 get that single named exception. SciPy is already installed and declared. Importing the exact engine still loads no SciPy.

## 3. Mapping uniforms to losses (F-S2)

| Model | Inputs per point |
|---|---|
| Complete table | **1**: inverse CDF over the cells in row-major order (first bond, then second) |
| Shock model | **3 + a + b + c** for count limits `a` (own A), `b` (own B), `c` (shared): the three counts first (shared, A, B), then for `k = 1, 2, …` the `k`-th shared pair, `k`-th A payout, `k`-th B payout. A shared event uses **one** input for both payouts |
| Combined | The two layouts one after the other |

The order of inputs affects Sobol accuracy. It is fixed, recorded on every result and hashed.

## 4. Capped event counts: a bias that the interval does not include

A Sobol point has a fixed number of inputs, so each event count is **capped** at its limit: a count above the limit is treated as equal to it. No probability is rescaled.

Dropping events can only lower the losses, and all five targets never decrease when losses rise. So for the supplied model:

> **expected capped estimate ≤ true value ≤ expected capped estimate + ε · s_f**

where `ε` is the probability that **any** count exceeds its limit, and `s_f` is the largest value of the target. Each result reports `ε · s_f` as **`truncation_bias_bound`**.

**The confidence interval is for the capped estimator only. It does not include this bias, and the two are never added together** (E3 rule). Choose limits that make the bound negligible compared with the interval.

## 5. Choices made (approved with E9)

| ID | Choice | Reason |
|---|---|---|
| E9-1 | Count limits are required, with no default (`None` only for models with no event counts) | The truncation rule is unknown (MI-23) |
| E9-2 | Points per scrambling must be a **power of two** | Engine test plan C7 |
| E9-3 | **One scrambling gives no interval.** Combining needs at least 2, using E3's replicate interval | F-S3: uncertainty never comes from points within one sequence |
| E9-4 | Streams are keyed `("scrambled_sobol", replicate)` | As E8 |
| E9-5 | 52-bit points (SciPy's default is 30) | With 30 bits, points lie on a grid of about 10⁻⁹, which matters for very rare outcomes |
| E9-6 | At most 2,000 inputs per point and 2²⁴ points per scrambling | Bounds memory and time |
| E9-7 | The mapping accepts only the three E8 loss samplers | It needs their model contents |

**About "scrambled":** SciPy's scrambling is a random linear matrix scramble with a digital shift, not Owen's full nested scrambling. Each point is still uniformly distributed, so the estimator is unbiased. Variance results from the literature on full Owen scrambling should **not** be assumed to apply.

## 6. Still undecided (unchanged from E8)

What counts as a query (MI-42); accuracy against bounded references; statistical limits (MI-48: the proposed ones, **not explicitly approved**); run manifests (not built, so results are **not manifested runs**).

## 7. Implementation record (1 December 2026)

**E9 is implemented and was approved on 1 December 2026.** The approval did not mention the proposed statistical test limits, so they remain **not explicitly approved**.

- `engines/classical/sobol.py` was added. Nothing was installed. No existing engine behaviour changed; only the package description was edited.
- Existing tests: only the planned edits in test plan §3.
- SciPy gives identical points for the same seed, also when generated in parts (checked before the tests were written, and then by tests).
- **Cost:** setting up one scrambled sequence with 45 inputs took about 10 ms with 52-bit points and 2 ms with 30 bits. Setup dominates small runs. 52 bits was kept (E9-5). Memory was not measured.
- **Limitation found (exploratory):** with one-input table models, and especially rare outcomes, often no interval is available. See test plan §5.

Results: [test plan §5](../testing/e9-sobol-test-plan.md).

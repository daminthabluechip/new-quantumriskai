# Quantum-Inspired Method: Tensor-Train Proposal

| | |
|---|---|
| Status | Written 2 December 2026. The developer asked for the method to be built; the choices below were **not separately approved** |
| Roadmap | 0c.1 (tensor train of a synthetic model) and the method part of 1.8. **0a.2 (library validation) was skipped** |
| Requirements | Specification §5.2 to §5.4; [mathematical requirements](mathematical-requirements.md) §7; `PROJECT_RULES.md` |
| Comparison rules | [comparison-rules-v1.md](comparison-rules-v1.md), written **before** this method existed |
| Test plan | [../testing/tensor-train-test-plan.md](../testing/tensor-train-test-plan.md) |

## 1. What "quantum-inspired" means here

It is a **classical** algorithm. A *Born machine* (matrix product state) borrows its form from quantum physics: `q(x) = ψ(x)² / Z`, with `ψ` a tensor train. **No quantum hardware, circuit or simulator is involved, and no quantum advantage is claimed or implied.**

## 2. Scope

| Built | Not built |
|---|---|
| A probability model over several discrete variables ("units") with payouts to two bonds | ADB model (undefined: MI-01 to MI-37) |
| Born-machine tensor train in plain NumPy | `quimb` / TensorNetwork (**not installed**; needs approval) |
| Construction by two-site **TT-cross**, reading the model only through the query counter | Direct tensor train of `p`; non-negative tensor train; the representation comparison of 0c.1 |
| Both estimation modes: direct contraction, and tensor train as a proposal with reweighting | **Run records and comparison-tool support** for this method and its model type |
| A **diagnostic** that measures fidelity by full enumeration | Any comparison with classical methods; ablations; scaling study |

So **the go/no-go criterion cannot be evaluated yet.**

## 3. Model and payouts

* `ProbabilityModel` (E1) over `d` units, each with finitely many levels. Two synthetic kinds: a **latent mixture** `p(x) = Σ_k w_k Π_u c_u(x_u | k)`, and an arbitrary **table**.
* Each unit belongs to one bond and has a payout per level. A bond's loss is the sum of its units' payouts, capped at its cap (additive only).
* **A latent mixture with few regimes is highly structured, which favours a tensor train.** (`p` has low rank by construction; the fitted `sqrt(p)` need not have the same rank.) Results on it say nothing about harder or real models.

## 4. Method

**Construction (training).** `ψ(x) = √(p(x) · t(x))`, built by two-site TT-cross: alternating sweeps; each two-site block is sampled through `CountingProbabilityModel` in the **training** phase, split by SVD (rank at most `max_rank`, relative tolerance), with pivot rows chosen by maxvol. Every entry is a counted query, **repeats included**. A query limit is enforced by the counter.

**Tail tilt (optional).** `t(x) = 1 + boost · 1{L1(x) + L2(x) ≥ level}` makes large losses more likely under `q` (specification: tail-aware proposals). `boost = 0` means no tilt.

**Mode 1, direct contraction.** The distribution of `(L1, L2)` under `q` is computed exactly **for q** by contracting the tensor train with a running capped-loss state, without listing states. The five targets of **q** are reported. **They are targets of an approximation: biased, with no error bound and no interval.** Not available with a tilt. They are never returned as an E2 result, so they cannot be mistaken for an exact reference.

**Mode 2, proposal with reweighting.** Draws come from the defensive mixture `α p + (1 − α) q`; each term is `f(x) · p(x) / (α p(x) + (1 − α) q(x))`. **Unbiased for any `q`** because `α > 0` is required. `p(x)` is evaluated through the counter in the **inference** phase. Intervals as for E10 importance sampling: the guaranteed bounded interval with `B = s_f / α` per run, and E3's replicate interval across runs.

**Diagnostic.** Total variation, KL divergence, tail-probability error and per-target error, by **listing every state**. It is labelled diagnostic, is never imported by the estimator, and reports whether construction used **more queries than there are states** (in which case the method cost more than the exact answer).

## 5. Choices made

| ID | Choice |
|---|---|
| T-1 | Born machine, because `q ≥ 0` always. The other representations are not compared |
| T-2 | Plain NumPy. This is the "reference tensor train" of the architecture, **not validated against quimb** |
| T-3 | Rank, tolerance, sweeps, query limit, tilt and `α` are required, with no default |
| T-4 | `α` in `(0, 1]`. `α = 0` is refused, because `q` can be 0 where `p` is not |
| T-5 | Training queries are recorded **once** on the proposal, not repeated on each run. The comparison rules charge them to every replicate |
| T-6 | Drawing from `p` uses the model's generator and is not a query |

## 6. Known risks

* SVD truncation controls the overall error, **not** the relative error of rare states: R5 can be badly wrong in direct mode while the distribution looks close.
* TT-cross sees only the entries it samples. **It can miss rare regions entirely**, and gives no warning.
* On small models, construction can use more queries than there are states.
* A poor proposal can report an error far too small (as found for E10).

## 7. Implementation record

**Implemented 2 December 2026; awaits review. Not committed.** Nothing was installed.

Added: `engines/quantum_inspired/` (six modules) and `models/state_models.py`.

**What the work showed (synthetic models only):**

| Finding | Evidence |
|---|---|
| A close overall fit can be badly wrong in the tail | 10-unit example, rank 2: total variation 0.0094, "both exhausted" off by about 530% |
| **Construction can miss a whole region silently** | Two-state table that rank 2 can hold exactly, one sweep: 7 of 8 construction seeds (0 to 7) missed a state, one of them the state holding 90% of the probability |
| Construction can cost more than the exact answer | 81-state table, full rank: 1,215 queries |
| So can estimation | 10-unit example: 1,440 training + 100,000 inference queries against 59,049 states |
| The mixture's rank does not carry over to `sqrt(p)` | The 2-regime mixture needed rank above 4 (exact at 8) |

**Corrections to this plan and the test plan:**
- "Exact recovery of any small table at full rank" is **false as a general statement**. It held for the dense tables tested, and failed for the sparse two-state table (above).
- An earlier draft said a few-regime mixture favours a tensor train "by construction". That holds for `p`, not necessarily for the fitted `sqrt(p)`.
- Importing the estimator **does load the exact engine**, because the existing `engines/classical/__init__.py` imports it and the method reuses the run types in that package (the classical samplers do the same). No method file imports or calls it; that is checked from the source. The package was not restructured.

**Not done:** quimb validation (0a.2); the representation comparison (0c.1); run records and comparison-tool support; any comparison with classical methods, so **the version 1 go/no-go criterion has not been evaluated**; ablations; scaling.

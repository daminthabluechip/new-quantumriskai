# Comparison Rules, Version 1

| | |
|---|---|
| Status | **Approved on 2 December 2026** on the developer's instruction ("Approve the comparison rules, commit them, and run the tensor-train comparison"). The values were **chosen by Claude** under the developer's earlier delegation ("comparison rules do it also as you think"). They are project decisions, not ADB rules |
| Written | **Before** the quantum-inspired (tensor-train) method existed and before any of its results |
| File | `engine/examples/comparison_protocol_v1.json` |
| Gaps addressed | G13 (query), G14 (budgets), part of G19 (go/no-go criterion). These are **project decisions**, not ADB rules |

None of these rules comes from ADB. The specification asks for equal-query and equal-wall-time comparisons against well-tuned classical baselines (§5.4); the details below are choices.

## 1. Queries (G13)

* **One query = one complete state (or history) whose probability is computed.** A batch of 100 states is 100 queries. Repeats count. Nothing is cached for free.
* Each model evaluated is counted separately (model and proposal).
* **Training** queries (construction, pilots, tuning) and **inference** queries are reported separately and as a total.
* Drawing a simulated history is counted separately and is not a query.
* Some classical methods make **no** queries. They cannot be matched on queries, so they are compared at equal **simulations** and equal **time**, with queries reported.

## 2. Budgets (G14)

| Rule | Value | Reason |
|---|---|---|
| Simulation budgets per replicate | 4,096; 16,384; 65,536 | Powers of two, so Sobol can use them; three sizes show a trend |
| **What a method is charged** | Every draw it uses, **plus all its training queries and declared tuning, charged to every replicate** | Each replicate is one complete use of the method. This is deliberately harsh on methods that need training |
| Time budgets per replicate | 0.25 s; 1.0 s | |
| **Time matching** | A time comparison counts only if the method used **80% to 125%** of the budget | Timing here has varied from 37% to 167%. Results outside the range are shown and marked **not matched** |
| Replicates | 100 | Enough to estimate an RMSE with a standard error of roughly 7% |
| Confidence level | 95%, two-sided | Project default |
| Seeds | root seed 2000, not used by any earlier test | |

## 3. Accuracy

* Errors against a bounded reference are **ranges**. They may be used only if the reference width is at most **1%** of the smallest RMSE in the range.
* Rare targets (R3, R4, R5) are the main ones. All five are reported.

## 4. Fairness to the classical methods

* The baselines are: plain Monte Carlo, scrambled Sobol, stratified sampling and importance sampling, **each with settings chosen with comparable effort**, and that effort charged as tuning.
* Settings are fixed **before** the final run. The final run uses new seeds.
* The result is reported even if the new method loses (specification §9: it may legitimately fail to outperform).

## 5. Go/no-go criterion for the tensor-train method

Fixed **before** any tensor-train result. The method shows **credible value on a study** only if **all** of these hold:

1. For **both R3 and R5**, at **every** simulation budget it can run, the **largest** value of its RMSE range is at most **half** the **smallest** value of the best classical method's RMSE range at the same budget.
2. At every time budget where both it and that classical method are time-matched, its RMSE is not larger.
3. Its training queries are charged as in §2.
4. The references pass the 1% width rule.

If any fails, the conclusion is **"no credible value shown on this study"**. Passing on synthetic studies would **not** show value on real or ADB data, and is **never** evidence of quantum advantage.

## 6. Not decided here

Held-out configurations (G15), ablations (G16), scaling regimes and their references (G17, G18), reference hardware (G20), and the statistical test limits (MI-48).

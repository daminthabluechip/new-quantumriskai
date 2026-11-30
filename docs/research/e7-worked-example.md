# E7 Worked Example: Check This by Hand

**Everything here is made up.** It is not ADB data, and matching it says nothing about ADB. It exists so you, or a reviewer, can check **whether the engine models what you mean** without reading its code. A test confirms that the engine returns these values; only a person can confirm that these are the right rules.

## The made-up situation

- Two bonds, **A** and **B**, each with principal **10** money units.
- Over the whole term, event counts are Poisson with these **means**:

| Events that hit | Mean number |
|---|---|
| Both countries (shared) | μ0 = 0.1 |
| Only A | μ1 = 0.2 |
| Only B | μ2 = 0.3 |

So A has on average m1 = 0.3 events and B has m2 = 0.4. The chance of **no event at all** is e^−(0.1+0.2+0.3) = e^−0.6.

- A shared event pays **both** bonds.
- Payments to a bond from different events are **added**, up to its principal.
- Threshold `T = 10` for the two threshold targets.

**Questions to ask yourself:** Do payments really add up? Does one shared event really pay both countries? Should the shared payout be the same for both? These are assumptions, not facts about ADB.

## Case A: one event uses up a bond

Every event pays **10**, the whole principal. So a bond is exhausted as soon as it has any event.

| Value | Formula | Number |
|---|---|---|
| P(A pays) | 1 − e^−0.3 | 0.259182 |
| P(B pays) | 1 − e^−0.4 | 0.329680 |
| **R2** both pay | 1 − e^−0.3 − e^−0.4 + e^−0.6 | **0.137673** |
| **R5** both exhausted | same as R2 here | **0.137673** |
| **R1** expected loss | 10 × (0.259182 + 0.329680) | **5.888617** |
| **R3** P(L > 10) | L is 0, 10 or 20, so only if both pay | **0.137673** |
| **R4** E[max(L − 10, 0)] | 10 × R3 | **1.376734** |

## Case B: two events use up a bond

Every event pays **5**, so a bond needs two events to be exhausted.

**R2** is unchanged (**0.137673**): "pays something" still means at least one event.

**R1.** For one bond, the expected payment is 5 × [P(N ≥ 1) + P(N ≥ 2)], where N is its number of events, with P(N ≥ 1) = 1 − e^−m and P(N ≥ 2) = 1 − e^−m − m·e^−m. Adding both bonds gives **3.436750**.

**R5.** Split by the number of shared events, N0. M1 and M2 are the own-event counts.

| Shared events | Each bond still needs | Probability |
|---|---|---|
| N0 = 0 | 2 own events each | 0.904837 × 0.017523 × 0.036936 = 0.000586 |
| N0 = 1 | 1 own event each | 0.090484 × 0.181269 × 0.259182 = 0.004251 |
| N0 ≥ 2 | nothing | 0.004679 |
| **R5** | sum | **0.009516** |

Shared events supply most of R5 here. That is why the shared rate and what a shared event pays matter so much for the rarest target.

## What the engine shows

Because Poisson counts are cut off at a limit, the engine reports **bounds**: the true model value lies between `lower` and `upper`. With limits of 25 events the two agree with the numbers above to far more than six decimals.

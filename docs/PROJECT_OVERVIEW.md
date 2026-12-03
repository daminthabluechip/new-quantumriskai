# QuantumRisk AI: Project Overview

## 1. What it is

QuantumRisk AI is a tool for studying **catastrophe bonds**. In these bonds an investor can lose money if a disaster, such as an earthquake, happens. Disasters in nearby places are often linked, so the losses on two bonds are linked too.

The tool answers five questions about a portfolio of two bonds:

| Code | Question |
|---|---|
| R1 | On average, how much do the two bonds lose together? |
| R2 | How likely is it that both lose something? |
| R3 | How likely is it that the total loss goes above a chosen line? |
| R4 | How much goes over that line, on average? |
| R5 | How likely is it that both lose everything? |

It also tests a new idea: a **quantum-inspired** method (a tensor train) that runs on an ordinary computer. We compare it with the usual methods. **No quantum computer is used.**

The project follows a challenge from the Asian Development Bank (ADB). The official ADB data and formulas are not available to us, so all results use **invented (sample) data**.

## 2. Architecture

There are three parts. Each one only talks to the next.

```
 Website (React)  ──HTTP/JSON──▶  Backend (FastAPI)  ──function calls──▶  Engine (Python)
 shows results                    checks input,                            does all the maths,
                                  describes results                        records every run
```

| Part | Job | Rule |
|---|---|---|
| **Engine** | All the mathematics | Has no web code at all |
| **Backend** | Receives requests, calls the engine, returns answers | Does no mathematics. Only two small modules may use the engine |
| **Website** | Shows the answers | Never calculates a risk number |

Everything runs on one computer. The backend listens on port 8000 and the website on port 5173. There is no database: each run is saved as a file.

## 3. The engine

| Area | What it does |
|---|---|
| **Core** | Money (whole numbers only), probabilities, random numbers with fixed seeds, and counting of every model look-up |
| **Risk questions** | Calculates R1 to R5 exactly, or gives bounds when some probability is missing |
| **Models** | Event rates, links between events (common shocks), payouts, and the combined loss of the two bonds |
| **Exact method** | Lists every possible outcome. Always right, but only works for small problems |
| **Sampling methods** | Plain Monte Carlo, scrambled Sobol, stratified sampling, importance sampling |
| **Tensor train** | The quantum-inspired method. It builds a compact summary of the model and uses it to draw smarter cases |
| **Run records** | Every run is saved with its settings, cost and a fingerprint, and can be repeated exactly |
| **Comparison tool** | Compares methods under rules that are fixed before any result is seen |
| **Demo layer** | Records demonstration runs and compares them with the exact answers |

Important rules inside the engine:
- Methods never see the exact answers.
- Money is stored as whole numbers, so results are exact.
- All randomness comes from seeded generators, so runs can be repeated.
- A result carries a seal, and the backend re-checks it before sending it.

## 4. The API

The backend is a REST API under `/api/v1`. It sends and receives JSON.

| Method and path | Purpose |
|---|---|
| `GET /health` | Is the backend working? |
| `GET /version` | Versions of the software |
| `GET /catalog` | The modules, scenarios and risk questions of the project |
| `POST /engine/evaluate` | Calculates R1 to R5 for a distribution you send |
| `GET /engine/example` | A small worked example with its answers |
| `GET /demo/model` | The invented demonstration model and the methods on offer |
| `GET /demo/reference` | The exact answers for the demonstration model |
| `POST /demo/runs` | Runs one method, records the run, and returns the results |
| `GET /demo/runs` | Lists the saved runs, newest first |
| `GET /demo/runs/{id}` | One saved run, compared with the exact answers |

Good to know:
- **Strict input.** Unknown fields are refused. Amounts must be whole numbers. Only data marked as sample data is accepted.
- **One error format** for every failure: `{ "error": { "code", "message", "details", "request_id" } }`.
- **Request id.** Every response carries an `X-Request-ID` header.
- **Safe ids.** A run id must match a fixed pattern, so it can never point to another file.
- **Altered records.** If a saved record no longer matches its fingerprint, the API refuses to show its numbers.
- **Interactive documentation** is served at `/api/v1/docs`.

## 5. The website

| Page | What it does |
|---|---|
| **Home** | Five steps to try the demo |
| **How it works** | A small example with two bonds. Change the inputs and watch the answers change |
| **Run a test** | Pick a method and a size, then press Run |
| **Past runs** | Every saved run, with a warning for any run whose record was changed |
| **Results** | The exact answers, and up to four runs compared with them |
| **Reports** | Print a report to PDF, or download the numbers as CSV |
| **Data** and **Scenarios** | What the invented example is made of |

The website is built with React, TypeScript, Vite and Tailwind CSS.

## 6. How one run works

1. On **Run a test**, you choose a method, a size, a number of repeats and a starting number.
2. The website sends `POST /demo/runs`.
3. The backend checks the request and calls the engine.
4. The engine runs the method in a separate process and saves the run with its fingerprint.
5. The engine also finds the exact answers, then works out each error and the likely range.
6. The backend returns the summary.
7. The website shows it. The run also appears in **Past runs** and **Results**.

## 7. Technology

| Area | Tools |
|---|---|
| Engine | Python 3.13, NumPy, SciPy |
| Backend | FastAPI, Pydantic, Uvicorn |
| Website | React 19, TypeScript, Vite, Tailwind CSS, React Router |
| Tests | pytest (engine and backend), Vitest and Testing Library (website) |

## 8. Quality

| Check | Result |
|---|---|
| Engine tests | 2,797 passed |
| Backend tests | 113 passed |
| Website tests | 123 passed |

We also test the tests. For each important check we plant a bug on purpose and confirm that **at least two different tests fail**. The demonstration was also used in a real browser against the real backend.

## 9. What we found

We compared the tensor train with the four usual methods on one invented study. The rules, model and settings were fixed before the run, and it was run only once.

- The tensor train had **5 to 23 times larger errors** than the best usual method on the two hardest questions.
- By our own rule: **no credible value shown on this study.**
- This is one study. It does not prove the idea is bad, and it says nothing about real data or about quantum advantage.

## 10. Limits and rules

**What is not done**
- The ADB benchmark is **not reproduced**. The official data and formulas were never obtained, and the deadline has passed.
- No database, no login, no reviewer approval, and no PDF made on the server.
- Real data cannot be uploaded. Only invented data is accepted, on purpose.
- The tensor train uses plain NumPy. It was not compared with the `quimb` library.

**Rules we follow**
- Never invent numbers for the ADB model.
- Always label invented data as sample data.
- Check every saved record each time it is read.
- Results are for analysis only. They are never a guaranteed payout.
- No deployment: everything stays on one computer.

## 11. Next steps

1. Get the official ADB material and reproduce the benchmark.
2. Design a new study with different settings, with rules fixed in advance.
3. Add a database, accounts and approvals if the project grows beyond a demonstration.

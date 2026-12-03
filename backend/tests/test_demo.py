"""The demonstration endpoints. Expected values come from a brute-force listing of the made-up model."""

import json
import math
import os
import stat
from pathlib import Path

import numpy as np
import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app

CONFIG = json.loads((Path(__file__).resolve().parents[1] / "app" / "demo" / "demo_model.json").read_text(encoding="utf-8"))
BASE = "/api/v1/demo"
KEYS = ["expected_loss", "joint_attachment", "exceedance", "stop_loss", "both_exhausted"]


def brute_force() -> dict[str, float]:
    """R1 to R5 by listing every state of the model (3**12 of them). No engine code is used."""
    model, scenario = CONFIG["scenario"]["model"], CONFIG["scenario"]
    weights = model["weights"]
    units = len(model["payouts"])
    levels = np.indices((3,) * units).reshape(units, -1)
    probability = np.zeros(levels.shape[1])
    for k, weight in enumerate(weights):
        term = np.full(levels.shape[1], weight)
        for u in range(units):
            term = term * np.array(model["conditionals"][u][k])[levels[u]]
        probability += term
    losses = [np.zeros(levels.shape[1], dtype=np.int64), np.zeros(levels.shape[1], dtype=np.int64)]
    for u in range(units):
        losses[model["unit_bond"][u]] += np.array(model["payouts"][u])[levels[u]]
    first, second = (np.minimum(l, cap) for l, cap in zip(losses, model["caps"]))
    total, limit = first + second, scenario["threshold"]
    principal = [b["principal"] for b in scenario["bonds"]]
    return {
        "expected_loss": float(np.dot(probability, total)),
        "joint_attachment": float(probability[(first > 0) & (second > 0)].sum()),
        "exceedance": float(probability[total > limit].sum()),
        "stop_loss": float(np.dot(probability, np.maximum(total - limit, 0))),
        "both_exhausted": float(probability[(first == principal[0]) & (second == principal[1])].sum()),
    }


EXACT = brute_force()


@pytest.fixture(scope="module")
def runs_directory(tmp_path_factory) -> Path:
    return tmp_path_factory.mktemp("demo-runs")


@pytest.fixture(scope="module")
def client(runs_directory) -> TestClient:
    return TestClient(create_app(Settings(_env_file=None, environment="test", demo_runs_dir=runs_directory)))


@pytest.fixture(scope="module")
def mc_run(client) -> dict:
    response = client.post(f"{BASE}/runs", json={"method": "monte_carlo", "samples": 4096, "replicates": 3, "seed": 11})
    assert response.status_code == 200, response.text
    return response.json()


def run_count(directory: Path) -> int:
    return sum(1 for p in directory.iterdir() if (p / "manifest.json").is_file())


# ---------- the model and the exact answers ----------

def test_the_model_is_described_as_made_up_with_five_methods(client: TestClient) -> None:
    body = client.get(f"{BASE}/model").json()
    assert body["synthetic"] is True and "not the ADB model" in body["description"]
    assert [m["key"] for m in body["methods"]] == ["monte_carlo", "scrambled_sobol", "stratified", "importance", "tensor_train"]
    assert {m["kind"] for m in body["methods"]} == {"classical", "quantum_inspired"}
    assert "classical method; no quantum computer is used" in next(m for m in body["methods"] if m["key"] == "tensor_train")["plain"]
    assert body["budgets"] == [4096, 16384, 65536] and (body["replicates_min"], body["replicates_max"]) == (2, 20)
    assert [r["weight"] for r in body["regimes"]] == [0.95, 0.035, 0.015]
    assert body["unit"] == "1 XTS" and body["exposures"] == 12 and body["threshold"] == 18
    assert any("ADB" in line for line in body["not_included"])


def test_the_exact_answers_match_a_brute_force_listing(client: TestClient) -> None:
    body = client.get(f"{BASE}/reference").json()
    assert [t["key"] for t in body["targets"]] == KEYS
    for target in body["targets"]:
        assert target["status"] == "evaluated"
        assert target["lower"] == target["upper"] == pytest.approx(EXACT[target["key"]], rel=1e-9, abs=1e-14)
    assert body["synthetic"] is True and body["use"] == "Decision support only. Not a guaranteed payout."
    assert body["truncation_bound"] == 0.0 or body["truncation_bound"] < 1e-12


def test_the_exact_reference_is_recorded_once(client: TestClient, runs_directory: Path) -> None:
    first = client.get(f"{BASE}/reference").json()["run_id"]
    before = run_count(runs_directory)
    assert client.get(f"{BASE}/reference").json()["run_id"] == first
    assert run_count(runs_directory) == before


# ---------- a recorded run ----------

def test_a_run_reports_what_was_asked_and_the_exact_answers(mc_run: dict) -> None:
    assert (mc_run["method_key"], mc_run["method_label"]) == ("monte_carlo", "Plain Monte Carlo")
    assert (mc_run["samples_per_replicate"], mc_run["replicates"], mc_run["seed"]) == (4096, 3, 11)
    assert [t["key"] for t in mc_run["targets"]] == KEYS and mc_run["threshold"] == 18 and mc_run["unit"] == "1 XTS"
    for target in mc_run["targets"]:
        assert target["reference_status"] == "evaluated"
        assert target["reference_lower"] == target["reference_upper"] == pytest.approx(EXACT[target["key"]], rel=1e-9)


def test_bias_and_error_follow_from_the_repeat_estimates(mc_run: dict) -> None:
    for target in mc_run["targets"]:
        exact, estimates = EXACT[target["key"]], target["replicate_estimates"]
        assert len(estimates) == 3 and target["estimate"] == pytest.approx(sum(estimates) / 3, abs=1e-12)
        assert target["bias"] == pytest.approx(sum(estimates) / 3 - exact, abs=1e-9)
        assert target["rmse"] == pytest.approx(math.sqrt(sum((e - exact) ** 2 for e in estimates) / 3), abs=1e-9)


def test_every_estimate_has_its_interval_and_a_plain_comparison(mc_run: dict) -> None:
    for target in mc_run["targets"]:
        assert target["interval"]["lower"] <= target["estimate"] <= target["interval"]["upper"]
        assert target["interval"]["confidence_level"] == 0.95
        assert target["interval_vs_reference"] in {
            "contains_all_of_reference_range", "outside_reference_range", "overlaps_part_of_reference_range", "no_interval"}


def test_the_cost_and_the_audit_references_are_present(mc_run: dict) -> None:
    assert mc_run["cost"]["simulations_drawn"] == 3 * 4096 and mc_run["cost"]["wall_seconds"] > 0
    assert mc_run["cost"]["training_queries"] == 0
    assert mc_run["verified"] is True and len(mc_run["manifest_sha256"]) == 64
    assert len(mc_run["reference_manifest_sha256"]) == 64 and mc_run["reference_run_id"] != mc_run["run_id"]
    assert mc_run["commit"] is None or len(mc_run["commit"]) >= 7


def test_every_run_carries_the_required_labels(mc_run: dict) -> None:
    assert mc_run["synthetic"] is True and mc_run["model_status"] == "candidate"
    assert mc_run["use"] == "Decision support only. Not a guaranteed payout."
    assert mc_run["assumptions"] and mc_run["data_sources"] and mc_run["engine_version"]


def test_the_run_can_be_fetched_again_and_is_listed(client: TestClient, mc_run: dict) -> None:
    assert client.get(f"{BASE}/runs/{mc_run['run_id']}").json() == mc_run
    rows = client.get(f"{BASE}/runs").json()
    row = next(r for r in rows if r["run_id"] == mc_run["run_id"])
    assert row["verified"] is True and row["method_label"] == "Plain Monte Carlo" and row["replicates"] == 3
    assert [r["run_id"] for r in rows] == sorted((r["run_id"] for r in rows), reverse=True)


def test_the_exact_reference_is_not_listed_as_a_run(client: TestClient, mc_run: dict) -> None:
    reference = client.get(f"{BASE}/reference").json()["run_id"]
    assert reference not in {r["run_id"] for r in client.get(f"{BASE}/runs").json()}


@pytest.mark.parametrize("method", ["scrambled_sobol", "stratified", "importance", "tensor_train"])
def test_every_other_method_runs_and_is_summarised(client: TestClient, method: str) -> None:
    response = client.post(f"{BASE}/runs", json={"method": method, "samples": 4096, "replicates": 2, "seed": 3})
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["method_key"] == method and body["verified"] is True and len(body["targets"]) == 5
    labels = {m["key"]: m["label"] for m in client.get(f"{BASE}/model").json()["methods"]}
    assert body["method_label"] == labels[method] != method
    row = next(r for r in client.get(f"{BASE}/runs").json() if r["run_id"] == body["run_id"])
    assert row["method_label"] == labels[method]
    assert all(t["estimate"] is not None and t["reference_status"] == "evaluated" for t in body["targets"])
    if method == "tensor_train":
        assert body["cost"]["training_queries"] > 0
        assert body["cost"]["simulations_drawn"] + body["cost"]["training_queries"] == 2 * 4096
    else:
        assert body["cost"]["training_queries"] == 0


def test_the_same_request_gives_the_same_estimates(client: TestClient) -> None:
    request = {"method": "scrambled_sobol", "samples": 4096, "replicates": 2, "seed": 99}
    first, second = (client.post(f"{BASE}/runs", json=request).json() for _ in range(2))
    assert first["run_id"] != second["run_id"]
    assert [t["replicate_estimates"] for t in first["targets"]] == [t["replicate_estimates"] for t in second["targets"]]


# ---------- what is refused ----------

@pytest.mark.parametrize("body", [
    {"method": "plain", "samples": 4096, "replicates": 2, "seed": 1},
    {"method": "monte_carlo", "samples": 4096, "replicates": 1, "seed": 1},
    {"method": "monte_carlo", "samples": 4096, "replicates": 21, "seed": 1},
    {"method": "monte_carlo", "samples": 4096, "replicates": 2, "seed": -1},
    {"method": "monte_carlo", "samples": 4096.5, "replicates": 2, "seed": 1},
    {"method": "monte_carlo", "samples": True, "replicates": 2, "seed": 1},
    {"method": "monte_carlo", "samples": 4096, "replicates": 2, "seed": 1, "extra": 1},
    {"method": "monte_carlo", "samples": 4096, "replicates": 2},
    {"method": "exact", "samples": 4096, "replicates": 2, "seed": 1},
])
def test_malformed_requests_are_refused_and_nothing_is_recorded(client: TestClient, runs_directory: Path, body) -> None:
    before = run_count(runs_directory)
    assert client.post(f"{BASE}/runs", json=body).status_code == 422
    assert run_count(runs_directory) == before


def test_only_the_offered_budgets_are_accepted(client: TestClient, runs_directory: Path) -> None:
    before = run_count(runs_directory)
    for samples in (1000, 100_000, 8192):
        response = client.post(f"{BASE}/runs", json={"method": "monte_carlo", "samples": samples, "replicates": 2, "seed": 1})
        assert response.status_code == 422 and response.json()["error"]["code"] == "invalid_demo_run"
        assert "4096" in response.json()["error"]["message"]
    assert run_count(runs_directory) == before


@pytest.mark.parametrize("run_id", ["nope", "..", "20261201T054623Z-ee761b4b1f05", "20261201T054623Z-EE761B4B1F05", "x" * 300])
def test_unknown_or_malformed_run_ids_are_not_found(client: TestClient, run_id: str) -> None:
    response = client.get(f"{BASE}/runs/{run_id}")
    assert response.status_code == 404 and response.json()["error"]["code"] == "not_found"


def test_path_tricks_never_read_other_files(client: TestClient) -> None:
    for trick in ("..%2f..%2fREADME.md", "%2e%2e%2f%2e%2e%2f%2e%2e%2fsecrets", "20261201T054623Z-ee761b4b1f05%2f..%2f.."):
        assert client.get(f"{BASE}/runs/{trick}").status_code == 404


def test_an_altered_record_is_shown_as_failed_and_its_numbers_are_withheld(client: TestClient, runs_directory: Path) -> None:
    run = client.post(f"{BASE}/runs", json={"method": "monte_carlo", "samples": 4096, "replicates": 2, "seed": 5}).json()
    path = runs_directory / run["run_id"] / "manifest.json"
    os.chmod(path, stat.S_IREAD | stat.S_IWRITE)
    text = path.read_text(encoding="utf-8")
    path.write_text(text.replace('"root_seed": 5', '"root_seed": 6', 1), encoding="utf-8")
    assert text != path.read_text(encoding="utf-8")
    detail = client.get(f"{BASE}/runs/{run['run_id']}")
    assert detail.status_code == 409 and detail.json()["error"]["code"] == "record_failed_verification"
    assert "targets" not in detail.text
    row = next(r for r in client.get(f"{BASE}/runs").json() if r["run_id"] == run["run_id"])
    assert row["verified"] is False and row["method_key"] is None and row["manifest_sha256"] is None


def test_the_openapi_description_lists_the_demo_routes(client: TestClient) -> None:
    paths = client.get("/api/v1/openapi.json").json()["paths"]
    for route in ("/api/v1/demo/model", "/api/v1/demo/reference", "/api/v1/demo/runs", "/api/v1/demo/runs/{run_id}"):
        assert route in paths
    assert "post" in paths["/api/v1/demo/runs"] and "get" in paths["/api/v1/demo/runs"]


def test_a_failed_record_is_a_conflict_not_a_missing_run(client: TestClient, runs_directory: Path) -> None:
    run = client.post(f"{BASE}/runs", json={"method": "monte_carlo", "samples": 4096, "replicates": 2, "seed": 8}).json()
    path = runs_directory / run["run_id"] / "manifest.json"
    os.chmod(path, stat.S_IREAD | stat.S_IWRITE)
    path.write_text(path.read_text(encoding="utf-8").replace('"root_seed": 8', '"root_seed": 9', 1), encoding="utf-8")
    response = client.get(f"{BASE}/runs/{run['run_id']}")
    assert response.status_code == 409
    assert "fingerprints" in response.json()["error"]["message"]
    missing = client.get(f"{BASE}/runs/20261201T054623Z-ee761b4b1f05")
    assert missing.status_code == 404 and missing.json()["error"]["code"] == "not_found"


def test_a_budget_the_demo_does_not_offer_never_reaches_the_engine(client: TestClient, monkeypatch) -> None:
    from app.services import demo_service

    calls = []
    monkeypatch.setattr(demo_service, "record_demo_run", lambda *args: calls.append(args))
    response = client.post(f"{BASE}/runs", json={"method": "monte_carlo", "samples": 5000, "replicates": 2, "seed": 1})
    assert response.status_code == 422 and calls == []

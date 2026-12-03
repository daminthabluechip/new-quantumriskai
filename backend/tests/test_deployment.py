"""Behaviour that only matters when the app is served publicly from one service."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app
from app.services import demo_service, engine_service

RUN = {"method": "monte_carlo", "samples": 4096, "replicates": 2, "seed": 1}


def client_for(**values: object) -> TestClient:
    return TestClient(create_app(Settings(_env_file=None, **values)))  # type: ignore[call-arg]


@pytest.fixture
def site(tmp_path: Path) -> Path:
    (tmp_path / "dist" / "assets").mkdir(parents=True)
    (tmp_path / "dist" / "index.html").write_text("<title>page</title>", encoding="utf-8")
    (tmp_path / "dist" / "assets" / "app.js").write_text("let a = 1", encoding="utf-8")
    (tmp_path / "secret.txt").write_text("do not serve", encoding="utf-8")
    return tmp_path / "dist"


@pytest.fixture
def public(site: Path, tmp_path: Path) -> TestClient:
    return client_for(environment="production", static_dir=site, demo_runs_dir=tmp_path / "runs")


def test_pages_and_files_are_served_next_to_the_api(public: TestClient) -> None:
    for address in ("/", "/try", "/experiments/anything"):
        assert public.get(address).text == "<title>page</title>"
    assert public.get("/assets/app.js").text == "let a = 1"
    assert public.get("/api/v1/health").json()["status"] == "ok"


@pytest.mark.parametrize("address", ["/api/v1/nowhere", "/api", "/assets/gone.js"])
def test_unknown_api_paths_and_files_are_errors_not_pages(public: TestClient, address: str) -> None:
    response = public.get(address)
    assert response.status_code == 404 and response.json()["error"]["code"] == "not_found"


@pytest.mark.parametrize("address", ["/%2e%2e/secret.txt", "/..%2fsecret.txt", "/assets/%2e%2e/%2e%2e/secret.txt"])
def test_files_outside_the_built_frontend_are_never_served(public: TestClient, address: str) -> None:
    assert "do not serve" not in public.get(address).text


def test_without_a_static_folder_no_page_is_served() -> None:
    assert client_for(environment="test").get("/").status_code == 404


def test_a_static_folder_without_a_page_is_refused_at_start(tmp_path: Path) -> None:
    with pytest.raises(RuntimeError, match="index.html"):
        client_for(environment="test", static_dir=tmp_path)


def test_the_catalog_is_not_public(public: TestClient) -> None:
    assert public.get("/api/v1/catalog").status_code == 404
    assert client_for(environment="test").get("/api/v1/catalog").status_code == 200


def test_the_public_server_offers_and_accepts_less_work(public: TestClient) -> None:
    model = public.get("/api/v1/demo/model").json()
    assert model["budgets"] == [4096, 16384] and model["replicates_max"] == 10
    assert model["replicates_min"] <= model["replicates_default"] <= model["replicates_max"]
    for change in ({"samples": 65536}, {"replicates": 11}):
        assert public.post("/api/v1/demo/runs", json={**RUN, **change}).status_code == 422
    local = client_for(environment="test").get("/api/v1/demo/model").json()
    assert local["budgets"][-1] == 65536 and local["replicates_max"] == 20


def test_only_one_run_at_a_time(public: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    with demo_service._run_lock:
        response = public.post("/api/v1/demo/runs", json=RUN)
    assert response.status_code == 429 and response.json()["error"]["code"] == "demo_busy"


def test_the_lock_is_released_and_stored_runs_are_limited(public: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(demo_service, "PUBLIC_STORED_RUNS", 1)
    assert public.post("/api/v1/demo/runs", json=RUN).status_code == 200
    for _ in range(2):  # the second attempt shows the refusal did not keep the lock
        response = public.post("/api/v1/demo/runs", json=RUN)
        assert response.status_code == 429 and response.json()["error"]["code"] == "demo_full"


def evaluate(client: TestClient, first: int, second: int):
    count = max(first, second)
    cells = [{"first_loss": i % first, "second_loss": i % second, "probability": 1 / count} for i in range(count)]
    return client.post("/api/v1/engine/evaluate", json={
        "unit": {"currency": "XTS", "value": "1"}, "term_years": 1,
        "bonds": [{"name": "A", "principal": 10_000}, {"name": "B", "principal": 10_000}],
        "cells": cells, "omitted_mass": 0, "source": "sample", "synthetic": True,
    })


def test_a_grid_too_large_for_a_small_server_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(engine_service, "MAX_GRID_CELLS", 12)
    client = client_for(environment="test")
    assert evaluate(client, 4, 3).status_code == 200
    response = evaluate(client, 13, 1)
    assert response.status_code == 422 and "too many different loss amounts" in response.json()["error"]["message"]


def test_the_grid_limit_is_the_documented_one() -> None:
    assert engine_service.MAX_GRID_CELLS == 250_000

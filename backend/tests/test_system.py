from datetime import datetime

from fastapi.testclient import TestClient


def test_health_returns_ok(client: TestClient) -> None:
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["service"] == "QuantumRisk AI API"
    assert body["environment"] == "test"
    datetime.fromisoformat(body["timestamp"])
    assert body["uptime_seconds"] >= 0


def test_health_reports_components_honestly(client: TestClient) -> None:
    components = {c["name"]: c["status"] for c in client.get("/api/v1/health").json()["components"]}
    assert components == {
        "api": "ok",
        "scientific_stack": "ok",
        "risk_engine": "ok",
        "database": "not_configured",
    }


def test_health_states_unimplemented_parts_plainly(client: TestClient) -> None:
    details = {c["name"]: c["detail"] for c in client.get("/api/v1/health").json()["components"]}
    assert "synthetic" in details["risk_engine"]
    assert "blocked pending official materials" in details["risk_engine"]
    assert "not exposed" in details["risk_engine"]
    assert details["database"] == "PostgreSQL not configured."


def test_health_has_request_id_header(client: TestClient) -> None:
    response = client.get("/api/v1/health")
    assert len(response.headers["X-Request-ID"]) > 0


def test_valid_incoming_request_id_is_echoed(client: TestClient) -> None:
    response = client.get("/api/v1/health", headers={"X-Request-ID": "trace-123"})
    assert response.headers["X-Request-ID"] == "trace-123"


def test_invalid_incoming_request_id_is_replaced(client: TestClient) -> None:
    response = client.get("/api/v1/health", headers={"X-Request-ID": "bad id <script>"})
    assert response.headers["X-Request-ID"] != "bad id <script>"


def test_version(client: TestClient) -> None:
    response = client.get("/api/v1/version")
    assert response.status_code == 200
    body = response.json()
    assert body["api_version"] == "v1"
    assert body["app_version"] == "0.1.0"
    for package in ("fastapi", "pydantic", "numpy", "scipy", "pandas"):
        assert body["dependencies"][package], f"{package} version missing"


def test_openapi_schema_served(client: TestClient) -> None:
    response = client.get("/api/v1/openapi.json")
    assert response.status_code == 200
    assert "/api/v1/health" in response.json()["paths"]

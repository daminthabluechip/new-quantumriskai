from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.core.errors import AppError
from app.main import create_app


def _app_with_test_routes(settings: Settings) -> FastAPI:
    app = create_app(settings)

    @app.get("/test/validate")
    def validate(count: int) -> dict[str, int]:
        return {"count": count}

    @app.get("/test/app-error")
    def app_error() -> None:
        raise AppError(409, "conflict_example", "Example conflict.", [{"field": "x"}])

    @app.get("/test/crash")
    def crash() -> None:
        raise RuntimeError("secret internal detail")

    return app


def _assert_error_shape(body: dict, code: str) -> None:
    assert set(body) == {"error"}
    assert body["error"]["code"] == code
    assert isinstance(body["error"]["message"], str)
    assert body["error"]["request_id"]


def test_unknown_route_returns_json_404(client: TestClient) -> None:
    response = client.get("/api/v1/does-not-exist")
    assert response.status_code == 404
    _assert_error_shape(response.json(), "not_found")


def test_wrong_method_returns_405(client: TestClient) -> None:
    response = client.post("/api/v1/health")
    assert response.status_code == 405
    _assert_error_shape(response.json(), "method_not_allowed")


def test_validation_error_does_not_echo_input(settings: Settings) -> None:
    client = TestClient(_app_with_test_routes(settings))
    response = client.get("/test/validate", params={"count": "not-a-number"})
    assert response.status_code == 422
    body = response.json()
    _assert_error_shape(body, "validation_error")
    assert body["error"]["details"][0]["loc"] == ["query", "count"]
    assert "not-a-number" not in response.text


def test_app_error(settings: Settings) -> None:
    client = TestClient(_app_with_test_routes(settings))
    response = client.get("/test/app-error")
    assert response.status_code == 409
    body = response.json()
    _assert_error_shape(body, "conflict_example")
    assert body["error"]["details"] == [{"field": "x"}]


def test_unhandled_error_hides_internal_detail(settings: Settings) -> None:
    client = TestClient(_app_with_test_routes(settings), raise_server_exceptions=False)
    response = client.get("/test/crash")
    assert response.status_code == 500
    _assert_error_shape(response.json(), "internal_error")
    assert "secret internal detail" not in response.text


def test_unhandled_error_is_readable_by_the_browser(settings: Settings) -> None:
    """A 500 must carry CORS and request-ID headers, or the browser hides it as a network error."""
    client = TestClient(_app_with_test_routes(settings), raise_server_exceptions=False)
    response = client.get("/test/crash", headers={"Origin": "http://localhost:5173"})
    assert response.status_code == 500
    assert response.headers["access-control-allow-origin"] == "http://localhost:5173"
    assert response.headers["x-request-id"] == response.json()["error"]["request_id"]


def test_error_responses_carry_cors_headers(client: TestClient) -> None:
    for method, path in [("GET", "/api/v1/does-not-exist"), ("POST", "/api/v1/health")]:
        response = client.request(method, path, headers={"Origin": "http://localhost:5173"})
        assert response.headers["access-control-allow-origin"] == "http://localhost:5173", path
        assert response.headers["x-request-id"] == response.json()["error"]["request_id"], path

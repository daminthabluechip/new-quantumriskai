import pytest
from fastapi.testclient import TestClient

from app.core.config import REPO_ROOT, Settings
from app.main import create_app

DEV_ORIGIN = "http://localhost:5173"


def test_cors_preflight_allows_vite_dev_origin(client: TestClient) -> None:
    response = client.options(
        "/api/v1/health",
        headers={"Origin": DEV_ORIGIN, "Access-Control-Request-Method": "GET"},
    )
    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == DEV_ORIGIN


def test_cors_simple_request_allows_vite_dev_origin(client: TestClient) -> None:
    response = client.get("/api/v1/health", headers={"Origin": DEV_ORIGIN})
    assert response.headers["access-control-allow-origin"] == DEV_ORIGIN
    assert "x-request-id" in response.headers["access-control-expose-headers"].lower()


def test_cors_rejects_unknown_origin(client: TestClient) -> None:
    response = client.get("/api/v1/health", headers={"Origin": "http://evil.example"})
    assert "access-control-allow-origin" not in response.headers


def test_settings_read_from_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("QRAI_CORS_ORIGINS", "http://a.test, http://b.test")
    monkeypatch.setenv("QRAI_ENVIRONMENT", "test")
    settings = Settings(_env_file=None)  # type: ignore[call-arg]
    assert settings.cors_origin_list == ["http://a.test", "http://b.test"]
    assert settings.environment == "test"


def test_settings_reject_unknown_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("QRAI_ENVIRONMENT", "production")
    with pytest.raises(ValueError):
        Settings(_env_file=None)  # type: ignore[call-arg]


def test_env_file_location_is_repository_root() -> None:
    """The backend reads the same root .env file that .env.example documents."""
    assert (REPO_ROOT / ".env.example").is_file()
    assert (REPO_ROOT / "backend" / "app").is_dir()


def test_settings_read_from_env_file(tmp_path) -> None:  # type: ignore[no-untyped-def]
    env_file = tmp_path / ".env"
    env_file.write_text("QRAI_LOG_LEVEL=DEBUG\nVITE_API_BASE_URL=http://ignored\n", encoding="utf-8")
    settings = Settings(_env_file=env_file)  # type: ignore[call-arg]
    assert settings.log_level == "DEBUG"  # VITE_* lines are ignored, not rejected


def test_configured_origin_is_applied() -> None:
    settings = Settings(_env_file=None, cors_origins="http://custom.test")  # type: ignore[call-arg]
    client = TestClient(create_app(settings))
    response = client.get("/api/v1/health", headers={"Origin": "http://custom.test"})
    assert response.headers["access-control-allow-origin"] == "http://custom.test"

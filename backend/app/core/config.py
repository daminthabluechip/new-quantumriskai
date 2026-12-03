"""Environment-based configuration.

Values are read, in order of priority, from:
1. process environment variables (prefix ``QRAI_``),
2. the repository-root ``.env`` file (copy ``.env.example``),
3. the defaults below.
"""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

from app import __version__

# backend/app/core/config.py -> repository root is three levels above "app".
REPO_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="QRAI_",
        env_file=REPO_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",  # the shared .env also holds VITE_* frontend variables
    )

    app_name: str = "QuantumRisk AI API"
    app_version: str = __version__
    api_version: str = "v1"
    environment: Literal["development", "test", "production"] = "development"
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    # Where demonstration runs are recorded (git-ignored). Synthetic data only.
    demo_runs_dir: Path = REPO_ROOT / "var" / "demo-runs"
    # Folder holding the built frontend. Set only where one service serves both (see Dockerfile).
    static_dir: Path | None = None
    # Comma-separated list of origins allowed to call the API from a browser.
    cors_origins: str = Field(default="http://localhost:5173,http://127.0.0.1:5173")

    @property
    def api_prefix(self) -> str:
        return f"/api/{self.api_version}"

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()

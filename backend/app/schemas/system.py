from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

ComponentState = Literal["ok", "unavailable", "not_configured", "not_implemented"]


class ComponentStatus(BaseModel):
    name: str
    status: ComponentState
    detail: str | None = None


class HealthResponse(BaseModel):
    status: Literal["ok", "degraded"]
    service: str
    environment: str
    version: str
    timestamp: datetime = Field(description="Server time in UTC.")
    uptime_seconds: float
    components: list[ComponentStatus]


class VersionResponse(BaseModel):
    name: str
    app_version: str
    api_version: str
    python_version: str
    dependencies: dict[str, str | None] = Field(
        description="Installed versions of key libraries; null if not installed."
    )

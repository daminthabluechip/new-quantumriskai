from fastapi import APIRouter

from app.api.deps import SettingsDep
from app.schemas.common import ErrorResponse
from app.schemas.system import HealthResponse, VersionResponse
from app.services import system_service

router = APIRouter(responses={500: {"model": ErrorResponse}})


@router.get("/health", response_model=HealthResponse, summary="Service health check")
def health(settings: SettingsDep) -> HealthResponse:
    return system_service.get_health(settings)


@router.get("/version", response_model=VersionResponse, summary="API and dependency versions")
def api_version(settings: SettingsDep) -> VersionResponse:
    return system_service.get_version(settings)

from fastapi import APIRouter

from app.schemas.catalog import CatalogResponse
from app.services import catalog_service

router = APIRouter()


@router.get(
    "/catalog",
    response_model=CatalogResponse,
    summary="Modules, scenarios, risk targets and benchmark configuration as stated in the specification",
)
def get_catalog() -> CatalogResponse:
    return catalog_service.get_catalog()

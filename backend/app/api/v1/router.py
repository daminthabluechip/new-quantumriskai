from fastapi import APIRouter

from app.api.v1.endpoints import catalog, system

api_router = APIRouter()
api_router.include_router(system.router, tags=["system"])
api_router.include_router(catalog.router, tags=["catalog"])

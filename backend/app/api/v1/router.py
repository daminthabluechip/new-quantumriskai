from fastapi import APIRouter

from app.api.v1.endpoints import catalog, engine, system

api_router = APIRouter()
api_router.include_router(system.router, tags=["system"])
api_router.include_router(catalog.router, tags=["catalog"])
api_router.include_router(engine.router, tags=["engine"])

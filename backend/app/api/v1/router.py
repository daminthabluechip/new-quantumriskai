from fastapi import APIRouter

from app.api.v1.endpoints import catalog, demo, engine, system

api_router = APIRouter()
api_router.include_router(system.router, tags=["system"])
api_router.include_router(catalog.router, tags=["catalog"])
api_router.include_router(engine.router, tags=["engine"])
api_router.include_router(demo.router, tags=["demo"])

from fastapi import APIRouter

from app.api.v1.endpoints import catalog, demo, engine, system


def build_api_router(*, include_catalog: bool) -> APIRouter:
    """The version 1 routes. The catalog is left out of a public deployment."""
    router = APIRouter()
    router.include_router(system.router, tags=["system"])
    if include_catalog:
        router.include_router(catalog.router, tags=["catalog"])
    router.include_router(engine.router, tags=["engine"])
    router.include_router(demo.router, tags=["demo"])
    return router

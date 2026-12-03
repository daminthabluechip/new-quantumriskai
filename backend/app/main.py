"""FastAPI application factory.

Run locally:  .venv\\Scripts\\python.exe -m uvicorn app.main:app --reload --port 8000
"""

import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.router import build_api_router
from app.core.config import Settings, get_settings
from app.core.errors import register_error_handlers
from app.core.middleware import REQUEST_ID_HEADER, RequestIdMiddleware
from app.core.static import serve_frontend


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    logging.basicConfig(level=settings.log_level)

    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description=(
            "QuantumRisk AI API. The engine evaluates the five risk targets on synthetic loss "
            "distributions supplied by the caller. No endpoint returns ADB benchmark results."
        ),
        openapi_url=f"{settings.api_prefix}/openapi.json",
        docs_url=f"{settings.api_prefix}/docs",
        redoc_url=None,
    )

    # The last middleware added is the outermost. CORS must be outermost so that
    # every response, including 500s converted by RequestIdMiddleware, gets CORS headers.
    app.add_middleware(RequestIdMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=False,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type", "Accept", REQUEST_ID_HEADER],
        expose_headers=[REQUEST_ID_HEADER],
    )

    register_error_handlers(app)
    app.include_router(build_api_router(include_catalog=settings.environment != "production"), prefix=settings.api_prefix)
    if settings.static_dir is not None:
        serve_frontend(app, settings.static_dir)  # last, so it never hides an API route
    app.state.settings = settings
    return app


app = create_app()

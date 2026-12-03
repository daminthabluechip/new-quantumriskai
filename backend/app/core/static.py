"""Serve the built frontend from the same service as the API (used only when ``QRAI_STATIC_DIR`` is set)."""

from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from starlette.exceptions import HTTPException


def serve_frontend(app: FastAPI, directory: Path) -> None:
    root = Path(directory).resolve()
    index = root / "index.html"
    if not index.is_file():
        raise RuntimeError("QRAI_STATIC_DIR does not contain a built frontend (index.html is missing)")

    @app.get("/{path:path}", include_in_schema=False)
    def frontend(path: str) -> FileResponse:
        if path == "api" or path.startswith("api/"):
            raise HTTPException(404)  # an unknown API path stays an API error, not a web page
        target = (root / path).resolve()
        if target.is_relative_to(root) and target.is_file():
            return FileResponse(target)
        if path.startswith("assets/"):
            raise HTTPException(404)
        return FileResponse(index)  # page addresses such as /try are handled by the frontend

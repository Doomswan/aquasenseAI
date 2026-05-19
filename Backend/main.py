from __future__ import annotations

import pathlib

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from Backend.api import models  # noqa: F401 — register ORM models before create_all runs
from Backend.api.database import Base, engine
from Backend.api.routes import router

_DIST = pathlib.Path(__file__).parent.parent / "frontend" / "dist"

# Create tables for results, analyses, alerts, and reports on startup.
# Idempotent: SQLAlchemy skips tables that already exist.
Base.metadata.create_all(bind=engine)

app = FastAPI(title="AquaSense AI Backend", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(router)


@app.get("/ready")
def ready() -> dict[str, str]:
    """Returns a readiness signal once the app has finished startup."""
    return {"status": "ready"}


if _DIST.exists():
    # /assets/* serves the compiled JS/CSS bundles Vite outputs there.
    app.mount("/assets", StaticFiles(directory=_DIST / "assets"), name="assets")

    @app.get("/")
    def serve_frontend() -> FileResponse:
        """Serves the React SPA entry point."""
        return FileResponse(_DIST / "index.html")

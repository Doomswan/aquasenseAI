from __future__ import annotations

import asyncio
import logging

import pathlib
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
import uvicorn

#from api import models  # noqa: F401 — register ORM models before create_all runs
from api.database import Base, engine
from api.routes import router
from reporting.generator import create_pending_report, generate_report

logger = logging.getLogger(__name__)

_DIST = pathlib.Path(__file__).parent.parent / "frontend" / "dist"
_DAILY_INTERVAL_SECONDS = 24 * 60 * 60
from api.routes import router

_DIST = pathlib.Path(__file__).parent.parent / "Frontend" / "dist"

# Create tables for results, analyses, alerts, and reports on startup.
# Idempotent: SQLAlchemy skips tables that already exist.
Base.metadata.create_all(bind=engine)


async def _daily_report_loop() -> None:
    """Generate a 24h report once per day in the background, sleeping between runs."""
    while True:
        try:
            await asyncio.sleep(_DAILY_INTERVAL_SECONDS)
            report_id = await asyncio.to_thread(create_pending_report)
            await asyncio.to_thread(generate_report, report_id)
            logger.info("Daily report %s generated", report_id)
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("Daily report loop iteration failed; continuing")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Start the daily report loop on app startup and cancel it cleanly on shutdown."""
    task = asyncio.create_task(_daily_report_loop())
    try:
        yield
    finally:
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass


app = FastAPI(title="AquaSense AI Backend", version="1.0.0", lifespan=lifespan)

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

if __name__ == "__main__":
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
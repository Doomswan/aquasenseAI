from __future__ import annotations

import asyncio
import logging
import pathlib
from contextlib import asynccontextmanager

import uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from Backend.api import models  # noqa: F401 - register ORM models before create_all runs
from Backend.api.database import Base, engine
from Backend.api.routes import router
from Backend.reporting.generator import create_pending_report, generate_report

logger = logging.getLogger(__name__)

_DIST = pathlib.Path(__file__).parent.parent / "Frontend" / "aquasenseAI" / "dist"
_DAILY_INTERVAL_SECONDS = 24 * 60 * 60

# Create tables for results, analyses, alerts, and reports on startup.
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
    """Start the daily report loop on startup and cancel it cleanly on shutdown."""
    task = asyncio.create_task(_daily_report_loop())
    try:
        yield
    finally:
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass


app = FastAPI(
    title="AquaSense AI Backend",
    description="Wastewater compliance monitoring, simulation, and ML analysis API.",
    version="1.0.0",
    lifespan=lifespan,
)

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
    """Return a readiness signal once the app has finished startup."""
    return {"status": "ready"}


if _DIST.exists():
    app.mount("/assets", StaticFiles(directory=_DIST / "assets"), name="assets")

    @app.get("/")
    def serve_frontend() -> FileResponse:
        """Serve the React SPA entry point."""
        return FileResponse(_DIST / "index.html")


if __name__ == "__main__":
    uvicorn.run("Backend.main:app", host="0.0.0.0", port=8000, reload=True)

from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from Backend.api.routes import router


app = FastAPI(
    title="AquaSense AI Backend",
    description="Wastewater compliance monitoring, simulation, and ML analysis API.",
    version="1.0.0",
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
    return {"status": "ready"}

from __future__ import annotations

import asyncio
import logging
import os
from collections import deque
from datetime import datetime, timezone

from fastapi import APIRouter, BackgroundTasks, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, HTMLResponse

from Backend.ML1.compliance import check_compliance
from Backend.ML1.predictor import BreachPredictor
from Backend.api.database import SessionLocal
from Backend.api.models import Report, ReportStatus
from Backend.api.schemas import ComplianceRequest, PredictionRequest, ScenarioRequest
from Backend.api.temp import html, html2
from Backend.reporting.generator import create_pending_report, generate_report
from Backend.reporting.persistence import persist_reading
from Backend.services.pipeline import ProcessingPipeline
from Backend.simulator.generator import WastewaterSimulator
from Backend.simulator.scenarios import AnomalyManager, SCENARIO_TYPES


router = APIRouter()
logger = logging.getLogger(__name__)

anomaly_manager = AnomalyManager(auto_inject=True)
simulator = WastewaterSimulator(
    facility_id="FACILITY_001",
    anomaly_manager=anomaly_manager,
    sample_interval_seconds=600,
)
pipeline = ProcessingPipeline(prediction_min_points=5)

latest_reading: dict | None = None
alert_history: deque[dict] = deque(maxlen=200)


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def enrich_reading(payload: dict) -> dict:
    """
    Run a simulator/API reading through all analysis layers and persist the result.

    This is the central processing step for REST and WebSocket ingestion.
    """
    enriched = pipeline.process_reading(payload)

    if enriched["alert_level"] != "COMPLIANT":
        alert_history.appendleft({
            "timestamp": enriched["timestamp"],
            "facility_id": enriched["facility_id"],
            "alert_level": enriched["alert_level"],
            "compliance_status": enriched["compliance"]["status"],
            "anomaly": enriched["anomaly"],
            "predictions": enriched["predictions"],
            "risk_score": enriched["risk_score"],
            "alerts": enriched["alerts"],
        })

    try:
        persist_reading(payload, enriched)
    except Exception:
        logger.exception("persist_reading raised; continuing ingestion")

    return enriched


@router.get("/health")
def health() -> dict[str, str]:
    """Return a health check response for load balancers and uptime monitors."""
    return {"status": "ok", "service": "aquasense-ai-backend"}


@router.post("/compliance")
def compliance(payload: ComplianceRequest) -> dict:
    """Check sensor readings against consent limits."""
    return check_compliance(payload.readings)


@router.post("/predict")
def predict(payload: PredictionRequest) -> dict:
    """Feed one reading into a fresh predictor and return breach predictions."""
    manual_predictor = BreachPredictor(window_size=40, horizon_minutes=60)
    manual_predictor.add_reading(payload.timestamp or _utc_now(), payload.readings)
    return {
        "status": "ok",
        "predictions": manual_predictor.predict_breaches(min_points=1),
        "risk_score": manual_predictor.get_risk_score(),
        "input": payload.readings,
    }


@router.post("/analyze")
def analyze(payload: PredictionRequest) -> dict:
    """Run a manually submitted reading through the full analysis pipeline."""
    synthetic_payload = {
        "timestamp": payload.timestamp or _utc_now(),
        "facility_id": "MANUAL_INPUT",
        "readings": payload.readings,
    }
    return enrich_reading(synthetic_payload)


@router.get("/sensors/latest")
def sensors_latest() -> dict:
    """Return the most recent enriched sensor reading, generating one if needed."""
    global latest_reading
    if latest_reading is None:
        latest_reading = enrich_reading(simulator.generate())
    return latest_reading


@router.get("/alerts")
def alerts() -> dict:
    """Return the alert history, limited to the 200 most recent events."""
    return {"alerts": list(alert_history)}


@router.get("/reports/summary")
def report_summary() -> dict:
    """Return a dashboard snapshot of latest reading, alert count, and scenario state."""
    return {
        "latest_reading": latest_reading,
        "alert_count": len(alert_history),
        "predictor_summary": pipeline.predictor.get_parameter_summary(),
        "scenario_status": anomaly_manager.status,
    }


def _report_dto(report: Report) -> dict:
    """Serialize a Report row into the JSON shape returned by report endpoints."""
    return {
        "id": report.id,
        "facility_id": report.facility_id,
        "generated_at": report.generated_at.isoformat() if report.generated_at else None,
        "start_period": report.start_period.isoformat(),
        "end_period": report.end_period.isoformat(),
        "total_readings": report.total_readings,
        "status": report.generation_status.value
        if hasattr(report.generation_status, "value")
        else str(report.generation_status),
        "error_message": report.error_message,
        "has_file": bool(report.report_path) and os.path.exists(report.report_path),
    }


@router.post("/reports/generate")
def reports_generate(background_tasks: BackgroundTasks) -> dict:
    """Schedule a PDF report covering the last 24 hours for FACILITY_001."""
    report_id = create_pending_report()
    background_tasks.add_task(generate_report, report_id)
    return {"id": report_id, "status": ReportStatus.PENDING.value}


@router.get("/reports/latest")
def reports_latest() -> dict:
    """Return metadata for the most recently completed report, or 404 if none exist."""
    db = SessionLocal()
    try:
        report = (
            db.query(Report)
            .filter(Report.generation_status == ReportStatus.COMPLETED)
            .order_by(Report.generated_at.desc())
            .first()
        )
        if report is None:
            raise HTTPException(status_code=404, detail="No completed reports yet.")
        return _report_dto(report)
    finally:
        db.close()


@router.get("/reports/download/{report_id}")
def reports_download(report_id: int) -> FileResponse:
    """Stream the generated PDF for one completed report."""
    db = SessionLocal()
    try:
        report = db.get(Report, report_id)
        if report is None:
            raise HTTPException(status_code=404, detail="Report not found.")
        if not report.report_path or not os.path.exists(report.report_path):
            raise HTTPException(status_code=404, detail="Report file not available yet.")
        filename = os.path.basename(report.report_path)
        return FileResponse(report.report_path, media_type="application/pdf", filename=filename)
    finally:
        db.close()


@router.get("/reports/{report_id}")
def reports_get(report_id: int) -> dict:
    """Return metadata and status for one report."""
    db = SessionLocal()
    try:
        report = db.get(Report, report_id)
        if report is None:
            raise HTTPException(status_code=404, detail="Report not found.")
        return _report_dto(report)
    finally:
        db.close()


@router.post("/scenarios/trigger")
def trigger_scenario(payload: ScenarioRequest) -> dict:
    """Manually inject an anomaly scenario into the live simulator."""
    if payload.scenario_type not in SCENARIO_TYPES:
        raise HTTPException(status_code=400, detail=f"Unknown scenario type: {payload.scenario_type}")

    anomaly_manager.trigger(payload.scenario_type)
    return {"status": "ok", "scenario_status": anomaly_manager.status}


@router.websocket("/ws/readings")
async def websocket_readings(websocket: WebSocket) -> str | None:
    """Stream enriched sensor readings to the client every 3 seconds."""
    global latest_reading
    await websocket.accept()
    try:
        while True:
            latest_reading = await asyncio.to_thread(enrich_reading, simulator.generate())
            await websocket.send_json(latest_reading)
            await asyncio.sleep(3)
    except WebSocketDisconnect:
        return None
    except Exception as exc:
        logger.exception("Unexpected websocket error")
        return str(exc)


@router.get("/ws_echo")
async def ws_echo() -> HTMLResponse:
    return HTMLResponse(html)


@router.get("/readings")
async def get_readings() -> HTMLResponse:
    return HTMLResponse(html2)


@router.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket) -> None:
    await websocket.accept()
    while True:
        data = await websocket.receive_text()
        await websocket.send_text(f"Message text was: {data}")

from __future__ import annotations

import asyncio
import os
from collections import deque
from datetime import datetime, timezone

from fastapi import APIRouter, BackgroundTasks, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, HTMLResponse

from Backend.ML1.anomaly import AnomalyDetector
from Backend.ML1.compliance import check_compliance
from Backend.ML1.predictor import BreachPredictor
from Backend.api.database import SessionLocal
from Backend.api.models import Report, ReportStatus
from Backend.api.schemas import ComplianceRequest, PredictionRequest, ScenarioRequest
from Backend.api.temp import html, html2
from Backend.reporting.generator import create_pending_report, generate_report
from Backend.reporting.persistence import persist_reading
from Backend.simulator.generator import WastewaterSimulator
from Backend.simulator.scenarios import AnomalyManager, SCENARIO_TYPES


router = APIRouter()

anomaly_manager = AnomalyManager(auto_inject=True)
simulator = WastewaterSimulator(facility_id="FACILITY_001", anomaly_manager=anomaly_manager)
predictor = BreachPredictor(window_size=40, horizon_minutes=60)
detector = AnomalyDetector()
detector.fit_from_uci_simulation()

latest_reading: dict | None = None
alert_history: deque[dict] = deque(maxlen=200)


def enrich_reading(payload: dict) -> dict:
    """
    Runs a simulator reading through all analysis layers and returns an enriched payload.

    Checks compliance, scores for anomalies, feeds the predictor, and appends to
    alert history if any issue is detected. This is the central processing step that
    every data path — REST and WebSocket — passes through before returning to the client.
    """
    readings = payload["readings"]
    compliance_result = check_compliance(readings)
    anomaly_result = detector.score_with_details(readings)

    predictor.add_reading(payload["timestamp"], readings)
    predictions = predictor.predict_breaches()
    risk_score = predictor.get_risk_score()

    if compliance_result["status"] != "VIOLATION" and not anomaly_result["is_anomaly"]:
        detector.add_to_buffer(readings, is_safe=True)

    enriched = {
        **payload,
        "compliance": compliance_result,
        "anomaly": anomaly_result,
        "predictions": predictions,
        "risk_score": risk_score,
        "scenario_status": anomaly_manager.status,
    }

    if compliance_result["status"] != "COMPLIANT" or anomaly_result["is_anomaly"] or predictions:
        alert_history.appendleft({
            "timestamp": payload["timestamp"],
            "facility_id": payload["facility_id"],
            "compliance_status": compliance_result["status"],
            "anomaly": anomaly_result,
            "predictions": predictions,
            "risk_score": risk_score,
        })

    # Persist before any websocket emission so reports reflect what the dashboard saw.
    # persist_reading swallows its own DB errors; this outer guard catches anything else
    # (import errors, mocked failures, etc.) so the ingestion pipeline never crashes.
    try:
        persist_reading(payload, enriched)
    except Exception:
        import logging
        logging.getLogger(__name__).exception("persist_reading raised; continuing ingestion")

    return enriched


# @router.get("/")
# def root() -> dict[str, str]:
#     """Returns a simple liveness message confirming the backend is running."""
#     return {"message": "Aquasense AI backend is running", "status": "ok"}


@router.get("/health")
def health() -> dict[str, str]:
    """Returns a health check response for load balancers and uptime monitors."""
    return {"status": "ok", "service": "aquasense-ai-backend"}


@router.post("/compliance")
def compliance(payload: ComplianceRequest) -> dict:
    """Checks a set of sensor readings against consent limits and returns violations and warnings."""
    return check_compliance(payload.readings)


@router.post("/predict")
def predict(payload: PredictionRequest) -> dict:
    """Feeds a reading into the predictor and returns current breach predictions and risk score."""
    predictor.add_reading(payload.timestamp, payload.readings)
    return {
        "status": "ok",
        "predictions": predictor.predict_breaches(),
        "risk_score": predictor.get_risk_score(),
        "input": payload.readings,
    }


@router.post("/analyze")
def analyze(payload: PredictionRequest) -> dict:
    """
    Runs a manually submitted reading through the full analysis pipeline.

    Wraps the input in a synthetic payload so it can pass through enrich_reading
    in the same way a live simulator reading would. Useful for testing and one-off
    analysis without needing a running simulator.
    """
    synthetic_payload = {
        "timestamp": payload.timestamp or datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z"),
        "facility_id": "MANUAL_INPUT",
        "readings": payload.readings,
    }
    return enrich_reading(synthetic_payload)


@router.get("/sensors/latest")
def sensors_latest() -> dict:
    """Returns the most recent enriched sensor reading, generating one if none exists yet."""
    global latest_reading
    if latest_reading is None:
        latest_reading = enrich_reading(simulator.generate())
    return latest_reading


@router.get("/alerts")
def alerts() -> dict:
    """Returns the alert history, limited to the 200 most recent events."""
    return {"alerts": list(alert_history)}


@router.get("/reports/summary")
def report_summary() -> dict:
    """Returns a dashboard snapshot: latest reading, alert count, predictor summary, and scenario state."""
    return {
        "latest_reading": latest_reading,
        "alert_count": len(alert_history),
        "predictor_summary": predictor.get_parameter_summary(),
        "scenario_status": anomaly_manager.status,
    }


def _report_dto(report: Report) -> dict:
    """Serialise a Report row into the JSON shape returned by the report endpoints."""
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
    """
    Schedule a PDF report covering the last 24 hours for FACILITY_001.

    Creates a PENDING report row immediately and returns its id, then runs the
    full generation pipeline (aggregation, risk score, chart, PDF) in the
    background. The client polls GET /reports/{id} to learn when status flips
    to COMPLETED or FAILED.
    """
    report_id = create_pending_report()
    background_tasks.add_task(generate_report, report_id)
    return {"id": report_id, "status": ReportStatus.PENDING.value}


@router.get("/reports/latest")
def reports_latest() -> dict:
    """Return metadata for the most recently completed report, or 404 if none exist yet."""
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
    """Stream the generated PDF for one completed report, or 404 if it is not ready on disk."""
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
    """Return metadata + status for one report (used by the frontend to poll generation progress)."""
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
    """
    Manually injects an anomaly scenario into the live simulator.

    Valid scenario types are defined in SCENARIO_TYPES. The scenario runs for a
    randomised duration and then recovers automatically. Returns 400 if the
    scenario type is not recognised.
    """
    if payload.scenario_type not in SCENARIO_TYPES:
        raise HTTPException(status_code=400, detail=f"Unknown scenario type: {payload.scenario_type}")

    anomaly_manager.trigger(payload.scenario_type)
    return {"status": "ok", "scenario_status": anomaly_manager.status}


@router.websocket("/ws/readings")
async def websocket_readings(websocket: WebSocket) -> str | None:
    """
    Streams enriched sensor readings to the client every 3 seconds.

    Generates a new simulator reading on each tick, runs it through the full
    analysis pipeline, and pushes the result as JSON. Closes cleanly on disconnect.
    """
    global latest_reading
    await websocket.accept()
    try:
        while True:
            # Run enrichment + persistence in a threadpool so SQL writes do not block the event loop.
            latest_reading = await asyncio.to_thread(enrich_reading, simulator.generate())
            await websocket.send_json(latest_reading)
            await asyncio.sleep(3)
    except WebSocketDisconnect as e:
        return
    except Exception as e:
        print("unexpected error")
        return str(e)

@router.get("/ws_echo")
async def ws_echo():
    return HTMLResponse(html)

@router.get("/readings")
async def get_readings():
    return HTMLResponse(html2)

@router.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await websocket.accept()
    while True:
        data = await websocket.receive_text()
        await websocket.send_text(f"Message text was: {data}")


from __future__ import annotations

import asyncio
import itertools
import os
from collections import deque
from datetime import datetime, timezone

from fastapi import APIRouter, BackgroundTasks, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, HTMLResponse

from ML1.anomaly import AnomalyDetector
from ML1.compliance import check_compliance
from ML1.predictor import BreachPredictor
from api.database import SessionLocal
from api.models import Report, ReportStatus
from api.schemas import ComplianceRequest, PredictionRequest, ScenarioRequest
from api.temp import html, html2
from reporting.generator import create_pending_report, generate_report
from reporting.persistence import persist_reading
from simulator.generator import WastewaterSimulator
from simulator.scenarios import AnomalyManager, SCENARIO_TYPES


router = APIRouter()

anomaly_manager = AnomalyManager(auto_inject=True)
simulator = WastewaterSimulator(facility_id="FACILITY_001", anomaly_manager=anomaly_manager)
predictor = BreachPredictor(window_size=40, horizon_minutes=60)
detector = AnomalyDetector()
detector.fit_from_uci_simulation()

latest_reading: dict | None = None
alert_history: deque[dict] = deque(maxlen=500)
_alert_id_seq = itertools.count(1)

# Human-facing parameter labels. The old monolithic frontend rendered these
# strings directly in the alert feed; reusing them here keeps operator-facing
# messages stable across the refactor.
_PARAM_LABELS = {
    "ph": "pH",
    "cod": "COD",
    "bod": "BOD",
    "tss": "TSS",
    "temperature": "Temp",
    "toxicity": "Toxicity",
}


def _label(parameter: str) -> str:
    """Return the operator-facing label for a parameter, falling back to the raw key."""
    return _PARAM_LABELS.get(parameter, parameter)


def _fmt_value(value) -> str:
    """Format a numeric reading for display, mirroring the old frontend's toFixed(2)."""
    try:
        return f"{float(value):.2f}"
    except (TypeError, ValueError):
        return str(value)


def _build_flat_alerts(
    payload: dict,
    compliance_result: dict,
    anomaly_result: dict,
    predictions: list[dict],
) -> list[dict]:
    """
    Build flat, one-row-per-alert dicts from an enriched reading's analysis layers.

    Emits one record per compliance violation, one per warning, one per breach
    prediction, and one when the anomaly detector flags the reading. Each record
    carries a monotonic id so clients can dedupe seamlessly across REST seed and
    websocket deltas. Messages are formatted to match the strings the previous
    frontend rendered, so operator-facing text is unchanged.
    """
    timestamp = payload.get("timestamp")
    facility_id = payload.get("facility_id")
    alerts: list[dict] = []

    for violation in compliance_result.get("violations", []) or []:
        parameter = violation.get("parameter")
        value = violation.get("value")
        limit = violation.get("limit")
        alerts.append({
            "id": next(_alert_id_seq),
            "timestamp": timestamp,
            "facility_id": facility_id,
            "type": "VIOLATION",
            "severity": "VIOLATION",
            "parameter": parameter,
            "message": f"{_label(parameter)} breached: {_fmt_value(value)} (limit: {limit})",
            "value": value,
            "limit": limit,
            "minutes_until": None,
        })

    for warning in compliance_result.get("warnings", []) or []:
        parameter = warning.get("parameter")
        value = warning.get("value")
        limit = warning.get("limit")
        alerts.append({
            "id": next(_alert_id_seq),
            "timestamp": timestamp,
            "facility_id": facility_id,
            "type": "WARNING",
            "severity": "WARNING",
            "parameter": parameter,
            "message": f"{_label(parameter)} approaching threshold: {_fmt_value(value)}",
            "value": value,
            "limit": limit,
            "minutes_until": None,
        })

    for prediction in predictions or []:
        parameter = prediction.get("parameter")
        minutes_until = prediction.get("minutes_until_breach")
        try:
            minutes_str = f"{int(round(float(minutes_until)))}"
        except (TypeError, ValueError):
            minutes_str = "?"
        alerts.append({
            "id": next(_alert_id_seq),
            "timestamp": timestamp,
            "facility_id": facility_id,
            "type": "PREDICTION",
            "severity": "PREDICTION",
            "parameter": parameter,
            "message": f"{_label(parameter)} predicted breach in ~{minutes_str}min",
            "value": prediction.get("current_value"),
            "limit": prediction.get("limit"),
            "minutes_until": minutes_until,
        })

    if anomaly_result.get("is_anomaly"):
        driving = anomaly_result.get("driving_feature")
        reason = anomaly_result.get("reason") or "Anomalous sensor pattern detected"
        alerts.append({
            "id": next(_alert_id_seq),
            "timestamp": timestamp,
            "facility_id": facility_id,
            "type": "ANOMALY",
            "severity": "ANOMALY",
            "parameter": driving,
            "message": reason,
            "value": None,
            "limit": None,
            "minutes_until": None,
        })

    return alerts


def enrich_reading(payload: dict) -> dict:
    """
    Runs a simulator reading through all analysis layers and returns an enriched payload.

    Checks compliance, scores for anomalies, feeds the predictor, and appends any
    triggered alerts to the persistent alert history as flat one-row-per-event
    records. The same flat list is attached to the returned payload as `new_alerts`
    so websocket clients receive canonical, dedupable alert events alongside the
    enriched reading. This is the central processing step that every data path —
    REST and WebSocket — passes through before returning to the client.
    """
    readings = payload["readings"]
    compliance_result = check_compliance(readings)
    anomaly_result = detector.score_with_details(readings)

    predictor.add_reading(payload["timestamp"], readings)
    predictions = predictor.predict_breaches()
    risk_score = predictor.get_risk_score()

    if compliance_result["status"] != "VIOLATION" and not anomaly_result["is_anomaly"]:
        detector.add_to_buffer(readings, is_safe=True)

    new_alerts = _build_flat_alerts(payload, compliance_result, anomaly_result, predictions)
    # appendleft preserves newest-first order in the history deque.
    for alert in new_alerts:
        alert_history.appendleft(alert)

    enriched = {
        **payload,
        "compliance": compliance_result,
        "anomaly": anomaly_result,
        "predictions": predictions,
        "risk_score": risk_score,
        "scenario_status": anomaly_manager.status,
        "new_alerts": new_alerts,
    }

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
#     """Returns a simple liveness message confirming the  is running."""
#     return {"message": "Aquasense AI  is running", "status": "ok"}


@router.get("/health")
def health() -> dict[str, str]:
    """Returns a health check response for load balancers and uptime monitors."""
    return {"status": "ok", "service": "aquasense-ai-"}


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


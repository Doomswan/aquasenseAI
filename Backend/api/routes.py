from __future__ import annotations

import asyncio
from collections import deque
from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException, WebSocket, WebSocketDisconnect

from Backend.ML1.anomaly import AnomalyDetector
from Backend.ML1.compliance import check_compliance
from Backend.ML1.predictor import BreachPredictor
from Backend.api.schemas import ComplianceRequest, PredictionRequest, ScenarioRequest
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

    return enriched


@router.get("/")
def root() -> dict[str, str]:
    return {"message": "Aquasense AI backend is running", "status": "ok"}


@router.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "aquasense-ai-backend"}


@router.post("/compliance")
def compliance(payload: ComplianceRequest) -> dict:
    return check_compliance(payload.readings)


@router.post("/predict")
def predict(payload: PredictionRequest) -> dict:
    predictor.add_reading(payload.timestamp, payload.readings)
    return {
        "status": "ok",
        "predictions": predictor.predict_breaches(),
        "risk_score": predictor.get_risk_score(),
        "input": payload.readings,
    }


@router.post("/analyze")
def analyze(payload: PredictionRequest) -> dict:
    synthetic_payload = {
        "timestamp": payload.timestamp or datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z"),
        "facility_id": "MANUAL_INPUT",
        "readings": payload.readings,
    }
    return enrich_reading(synthetic_payload)


@router.get("/sensors/latest")
def sensors_latest() -> dict:
    global latest_reading
    if latest_reading is None:
        latest_reading = enrich_reading(simulator.generate())
    return latest_reading


@router.get("/alerts")
def alerts() -> dict:
    return {"alerts": list(alert_history)}


@router.get("/reports/summary")
def report_summary() -> dict:
    return {
        "latest_reading": latest_reading,
        "alert_count": len(alert_history),
        "predictor_summary": predictor.get_parameter_summary(),
        "scenario_status": anomaly_manager.status,
    }


@router.post("/scenarios/trigger")
def trigger_scenario(payload: ScenarioRequest) -> dict:
    if payload.scenario_type not in SCENARIO_TYPES:
        raise HTTPException(status_code=400, detail=f"Unknown scenario type: {payload.scenario_type}")

    anomaly_manager.trigger(payload.scenario_type)
    return {"status": "ok", "scenario_status": anomaly_manager.status}


@router.websocket("/ws/readings")
async def websocket_readings(websocket: WebSocket) -> None:
    global latest_reading
    await websocket.accept()
    try:
        while True:
            latest_reading = enrich_reading(simulator.generate())
            await websocket.send_json(latest_reading)
            await asyncio.sleep(3)
    except WebSocketDisconnect:
        return

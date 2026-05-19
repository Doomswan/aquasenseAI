from __future__ import annotations

import asyncio
from collections import deque

from fastapi import APIRouter, HTTPException, WebSocket, WebSocketDisconnect

from Backend.ML1.compliance import check_compliance
from Backend.ML1.predictor import BreachPredictor
from Backend.api.schemas import ComplianceRequest, PredictionRequest, ScenarioRequest
from Backend.services.pipeline import ProcessingPipeline
from Backend.simulator.generator import WastewaterSimulator
from Backend.simulator.scenarios import AnomalyManager, SCENARIO_TYPES


router = APIRouter()

anomaly_manager = AnomalyManager(auto_inject=True)
simulator = WastewaterSimulator(
    facility_id="FACILITY_001",
    anomaly_manager=anomaly_manager,
    sample_interval_seconds=600,
)
pipeline = ProcessingPipeline(prediction_min_points=5)

latest_reading: dict | None = None
alert_history: deque[dict] = deque(maxlen=200)


def enrich_reading(payload: dict) -> dict:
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
    manual_predictor = BreachPredictor(window_size=40, horizon_minutes=60)
    manual_predictor.add_reading(payload.timestamp, payload.readings)
    return {
        "status": "ok",
        "predictions": manual_predictor.predict_breaches(min_points=1),
        "risk_score": manual_predictor.get_risk_score(),
        "input": payload.readings,
    }


@router.post("/analyze")
def analyze(payload: PredictionRequest) -> dict:
    synthetic_payload = {
        "timestamp": payload.timestamp,
        "facility_id": "MANUAL_INPUT",
        "readings": payload.readings,
    }
    return pipeline.process_reading(synthetic_payload)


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
        "predictor_summary": pipeline.predictor.get_parameter_summary(),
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

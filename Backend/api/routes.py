from __future__ import annotations

from fastapi import APIRouter, HTTPException

from Backend.ML1.compliance import check_compliance
from Backend.ML1.predictor import BreachPredictor
from Backend.api.schemas import ComplianceRequest, PredictionRequest

router = APIRouter()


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
    predictor = BreachPredictor(window_size=40, horizon_minutes=60)
    predictor.add_reading(payload.timestamp, payload.readings)
    return {
        "status": "ok",
        "predictions": predictor.predict_breaches(),
        "input": payload.readings,
    }


@router.post("/analyze")
def analyze(payload: PredictionRequest) -> dict:
    compliance_result = check_compliance(payload.readings)
    predictor = BreachPredictor(window_size=40, horizon_minutes=60)
    predictor.add_reading(payload.timestamp, payload.readings)
    return {
        "status": "ok",
        "compliance": compliance_result,
        "predictions": predictor.predict_breaches(),
    }

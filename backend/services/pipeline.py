"""Single processing pipeline connecting generated data to ML1 analysis."""

from __future__ import annotations

from datetime import datetime, timezone
from uuid import uuid4

<<<<<<< HEAD:Backend/services/pipeline.py
from ML1.anomaly import AnomalyDetector
from ML1.compliance import CONSENT_LIMITS, check_compliance
from ML1.predictor import BreachPredictor
=======
from backend.ML1.anomaly import AnomalyDetector
from backend.ML1.compliance import CONSENT_LIMITS, check_compliance
from backend.ML1.predictor import BreachPredictor
>>>>>>> 4614cf521b8516070bebd6b6371fcb957b7e09e8:backend/services/pipeline.py


MODEL_VERSION = "ml1_v1"


class ProcessingPipeline:
    """Run compliance, anomaly detection, prediction, risk, and alert shaping."""

    def __init__(
        self,
        *,
        prediction_min_points: int = 5,
        predictor_window_size: int = 40,
        horizon_minutes: int = 60,
    ):
        self.prediction_min_points = prediction_min_points
        self.anomaly_detector = AnomalyDetector()
        self.anomaly_detector.fit_from_uci_simulation()
        self.predictor = BreachPredictor(
            window_size=predictor_window_size,
            horizon_minutes=horizon_minutes,
        )

    def process_reading(self, payload: dict) -> dict:
        """Process one raw simulator/API payload into an enriched backend result."""
        timestamp = payload.get("timestamp") or _utc_now()
        readings = payload.get("readings", payload)

        compliance = check_compliance(readings)
        anomaly = self.anomaly_detector.score_with_details(readings)

        self.predictor.add_reading(timestamp, readings)
        predictions = self.predictor.predict_breaches(min_points=self.prediction_min_points)
        risk_score = self.predictor.get_risk_score()

        is_safe_for_anomaly_training = (
            compliance["status"] == "COMPLIANT"
            and not anomaly["is_anomaly"]
            and not predictions
        )
        self.anomaly_detector.add_to_buffer(readings, is_safe=is_safe_for_anomaly_training)

        alerts = build_alerts(compliance, anomaly, predictions)
        alert_level = derive_alert_level(compliance, anomaly, predictions)

        return {
            "id": payload.get("id") or str(uuid4()),
            "timestamp": timestamp,
            "facility_id": payload.get("facility_id", "FACILITY_001"),
            "readings": readings,
            "scenario": payload.get("scenario"),
            "scenario_status": payload.get("scenario"),
            "compliance": compliance,
            "anomaly": anomaly,
            "predictions": predictions,
            "risk_score": risk_score,
            "alert_level": alert_level,
            "alerts": alerts,
            "parameter_summary": self.predictor.get_parameter_summary(),
            "consent_limits": CONSENT_LIMITS,
            "model_version": MODEL_VERSION,
        }

    def reset(self) -> None:
        """Clear stateful rolling predictors."""
        self.predictor.reset()


def derive_alert_level(compliance: dict, anomaly: dict, predictions: list[dict]) -> str:
    """Return one frontend-friendly severity level."""
    if compliance["status"] == "VIOLATION":
        return "VIOLATION"
    if anomaly.get("is_anomaly"):
        return "ANOMALY"
    if predictions:
        return "PREDICTED_BREACH"
    if compliance["status"] == "WARNING":
        return "WARNING"
    return "COMPLIANT"


def build_alerts(compliance: dict, anomaly: dict, predictions: list[dict]) -> list[dict]:
    """Create a single alert list from compliance, anomaly, and prediction outputs."""
    alerts = []

    for violation in compliance.get("violations", []):
        alerts.append({
            "type": "COMPLIANCE_VIOLATION",
            "severity": "VIOLATION",
            "parameter": violation.get("parameter"),
            "message": violation.get("message"),
            "details": violation,
        })

    for warning in compliance.get("warnings", []):
        alerts.append({
            "type": "COMPLIANCE_WARNING",
            "severity": "WARNING",
            "parameter": warning.get("parameter"),
            "message": warning.get("message"),
            "details": warning,
        })

    if anomaly.get("is_anomaly"):
        alerts.append({
            "type": "ANOMALY",
            "severity": "ANOMALY",
            "parameter": anomaly.get("driving_feature"),
            "message": anomaly.get("reason"),
            "details": anomaly,
        })

    for prediction in predictions:
        alerts.append({
            "type": "PREDICTED_BREACH",
            "severity": prediction.get("urgency", "WARNING"),
            "parameter": prediction.get("parameter"),
            "message": prediction.get("message"),
            "details": prediction,
        })

    return alerts


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")

"""Persistence helpers that write enriched readings and derived alerts to the database."""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any

from sqlalchemy.orm import Session

<<<<<<< HEAD:Backend/reporting/persistence.py
from api.database import SessionLocal
from api.models import Alert, Analysis, AlertLevel, ComplianceStatus, Result
=======
from backend.api.database import SessionLocal
from backend.api.models import Alert, Analysis, AlertLevel, ComplianceStatus, Result
>>>>>>> 4614cf521b8516070bebd6b6371fcb957b7e09e8:backend/reporting/persistence.py

logger = logging.getLogger(__name__)


_COMPLIANCE_MAP = {
    "COMPLIANT": ComplianceStatus.COMPLIANT,
    "WARNING": ComplianceStatus.WARNING,
    "VIOLATION": ComplianceStatus.VIOLATION,
}


def _parse_timestamp(value: Any) -> datetime:
    """Parse an ISO-8601 timestamp string into a tz-naive UTC datetime, falling back to now() on failure."""
    if isinstance(value, datetime):
        return value.replace(tzinfo=None) if value.tzinfo else value
    if isinstance(value, str):
        try:
            cleaned = value.replace("Z", "+00:00")
            parsed = datetime.fromisoformat(cleaned)
            if parsed.tzinfo is not None:
                parsed = parsed.astimezone(timezone.utc).replace(tzinfo=None)
            return parsed
        except ValueError:
            logger.warning("Could not parse timestamp %r; falling back to utcnow()", value)
    return datetime.utcnow()


def _alert_level_for(compliance_status: str, is_anomaly: bool, predictions: list[dict]) -> AlertLevel:
    """Map enrichment outputs to a coarse alert level for the Analysis row."""
    if compliance_status == "VIOLATION":
        return AlertLevel.HIGH
    if is_anomaly or any(p.get("urgency") == "HIGH" for p in predictions):
        return AlertLevel.HIGH
    if compliance_status == "WARNING" or any(p.get("urgency") == "MEDIUM" for p in predictions):
        return AlertLevel.MEDIUM
    if predictions:
        return AlertLevel.LOW
    return AlertLevel.OK


def _derive_alerts(timestamp: datetime, facility_id: str, enriched: dict) -> list[Alert]:
    """Build Alert rows from violations, warnings, anomaly flags, and predicted breaches in one enriched payload."""
    alerts: list[Alert] = []
    compliance = enriched.get("compliance") or {}
    anomaly = enriched.get("anomaly") or {}
    predictions = enriched.get("predictions") or []

    for violation in compliance.get("violations", []) or []:
        alerts.append(
            Alert(
                timestamp=timestamp,
                facility_id=facility_id,
                severity="VIOLATION",
                parameter=violation.get("parameter"),
                event_type="threshold_violation",
                message=violation.get("message"),
            )
        )

    for warning in compliance.get("warnings", []) or []:
        alerts.append(
            Alert(
                timestamp=timestamp,
                facility_id=facility_id,
                severity="WARNING",
                parameter=warning.get("parameter"),
                event_type="threshold_warning",
                message=warning.get("message"),
            )
        )

    if anomaly.get("is_anomaly"):
        alerts.append(
            Alert(
                timestamp=timestamp,
                facility_id=facility_id,
                severity="WARNING",
                parameter=None,
                event_type="anomaly",
                message=anomaly.get("message") or "Anomalous multivariate sensor pattern detected.",
            )
        )

    for prediction in predictions:
        severity = "VIOLATION" if prediction.get("urgency") == "HIGH" else "WARNING"
        alerts.append(
            Alert(
                timestamp=timestamp,
                facility_id=facility_id,
                severity=severity,
                parameter=prediction.get("parameter"),
                event_type="predicted_breach",
                message=prediction.get("message"),
            )
        )

    return alerts


def persist_reading(payload: dict, enriched: dict, session: Session | None = None) -> int | None:
    """
    Persist one enriched reading as a Result + Analysis pair, plus derived Alert rows.

    Runs synchronously against a fresh SQLAlchemy session by default. Returns the
    new Result.id on success, or None on any error — persistence failures are
    swallowed and logged so they cannot crash the ingestion pipeline.
    """
    own_session = session is None
    db = session or SessionLocal()
    try:
        timestamp = _parse_timestamp(payload.get("timestamp"))
        readings = payload.get("readings") or {}
        facility_id = payload.get("facility_id") or "FACILITY_001"

        result = Result(
            site_id=facility_id,
            sensor_timestamp=timestamp,
            ph=readings.get("ph"),
            cod=readings.get("cod"),
            bod=readings.get("bod"),
            tss=readings.get("tss"),
            temperature=readings.get("temperature"),
            toxicity=readings.get("toxicity"),
            raw_payload=payload,
        )
        db.add(result)
        db.flush()

        compliance = enriched.get("compliance") or {}
        anomaly = enriched.get("anomaly") or {}
        predictions = enriched.get("predictions") or []

        compliance_status_str = compliance.get("status", "COMPLIANT")
        compliance_status = _COMPLIANCE_MAP.get(compliance_status_str, ComplianceStatus.COMPLIANT)

        analysis = Analysis(
            result_id=result.id,
            analyzed_at=timestamp,
            compliance_status=compliance_status,
            compliance_json=compliance,
            anomaly_score=min(1.0, max(0.0, float(anomaly.get("anomaly_score", 0.0) or 0.0) / 100.0)),
            is_anomaly=bool(anomaly.get("is_anomaly", False)),
            anomaly_json=anomaly,
            risk_score=float(enriched.get("risk_score", 0.0) or 0.0),
            predictions_json=predictions,
            alert_level=_alert_level_for(compliance_status_str, bool(anomaly.get("is_anomaly")), predictions),
            alerts_json=[],
        )
        db.add(analysis)

        for alert in _derive_alerts(timestamp, facility_id, enriched):
            db.add(alert)

        db.commit()
        return result.id
    except Exception:
        logger.exception("Failed to persist reading; continuing without DB write")
        try:
            db.rollback()
        except Exception:
            logger.exception("Rollback also failed")
        return None
    finally:
        if own_session:
            db.close()

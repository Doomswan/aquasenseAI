"""Thin repository layer for fetching readings and alerts inside a time window."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Optional

from sqlalchemy.orm import Session

<<<<<<< HEAD:Backend/reporting/repositories.py
from api.models import Alert, Analysis, Result
=======
from backend.api.models import Alert, Analysis, Result
>>>>>>> 4614cf521b8516070bebd6b6371fcb957b7e09e8:backend/reporting/repositories.py


@dataclass
class ReadingRow:
    """One result row joined with its analysis output, flat-shaped for aggregation."""

    timestamp: datetime
    ph: Optional[float]
    cod: Optional[float]
    bod: Optional[float]
    tss: Optional[float]
    temperature: Optional[float]
    toxicity: Optional[float]
    risk_score: float
    compliance_status: str
    anomaly_score: float
    is_anomaly: bool


class ReadingRepository:
    """Fetch enriched readings (Result + Analysis) inside a time window."""

    def __init__(self, db: Session):
        self.db = db

    def get_window(self, start: datetime, end: datetime) -> list[ReadingRow]:
        """Return readings with their analysis for the window [start, end], ordered by timestamp ascending."""
        rows = (
            self.db.query(Result, Analysis)
            .join(Analysis, Analysis.result_id == Result.id)
            .filter(Result.sensor_timestamp >= start)
            .filter(Result.sensor_timestamp <= end)
            .order_by(Result.sensor_timestamp.asc())
            .all()
        )
        return [
            ReadingRow(
                timestamp=result.sensor_timestamp,
                ph=result.ph,
                cod=result.cod,
                bod=result.bod,
                tss=result.tss,
                temperature=result.temperature,
                toxicity=result.toxicity,
                risk_score=analysis.risk_score,
                compliance_status=analysis.compliance_status.value
                if hasattr(analysis.compliance_status, "value")
                else str(analysis.compliance_status),
                anomaly_score=analysis.anomaly_score,
                is_anomaly=analysis.is_anomaly,
            )
            for result, analysis in rows
        ]


class AlertRepository:
    """Fetch alert events inside a time window."""

    def __init__(self, db: Session):
        self.db = db

    def get_window(self, start: datetime, end: datetime) -> list[Alert]:
        """Return alerts for the window [start, end], newest first."""
        return (
            self.db.query(Alert)
            .filter(Alert.timestamp >= start)
            .filter(Alert.timestamp <= end)
            .order_by(Alert.timestamp.desc())
            .all()
        )

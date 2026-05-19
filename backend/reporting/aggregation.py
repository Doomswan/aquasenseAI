"""Deterministic aggregation over a window of readings — produces inputs for the risk engine and PDF."""

from __future__ import annotations

from collections import Counter
from typing import Optional

from pydantic import BaseModel

<<<<<<< HEAD:Backend/reporting/aggregation.py
from reporting.repositories import ReadingRow
=======
from backend.reporting.repositories import ReadingRow
>>>>>>> 4614cf521b8516070bebd6b6371fcb957b7e09e8:backend/reporting/aggregation.py

PARAMETERS = ("ph", "cod", "bod", "tss", "temperature", "toxicity")


class ParameterStats(BaseModel):
    minimum: Optional[float] = None
    maximum: Optional[float] = None
    mean: Optional[float] = None


class AggregatedWindow(BaseModel):
    """Numeric summary of a reading window. All fields deterministic given the same rows."""

    total_readings: int
    total_alerts: int
    compliance_uptime_pct: float
    violation_count: int
    warning_count: int
    anomaly_count: int
    highest_risk_parameter: Optional[str]
    per_parameter: dict[str, ParameterStats]
    mean_risk_score: float
    peak_risk_score: float


def _safe_mean(values: list[float]) -> Optional[float]:
    """Return the arithmetic mean of values, or None if the list is empty."""
    return sum(values) / len(values) if values else None


def aggregate_window(rows: list[ReadingRow], total_alerts: int, violations_by_parameter: dict[str, int]) -> AggregatedWindow:
    """
    Reduce a list of reading rows into the typed AggregatedWindow used by the risk engine and PDF.

    The highest_risk_parameter is the parameter with the most violations in the window. If no
    violations occurred, it falls back to the parameter whose mean value sits closest to its
    consent limit — but here we keep it simple: violations only.
    """
    if not rows:
        return AggregatedWindow(
            total_readings=0,
            total_alerts=total_alerts,
            compliance_uptime_pct=100.0,
            violation_count=0,
            warning_count=0,
            anomaly_count=0,
            highest_risk_parameter=None,
            per_parameter={p: ParameterStats() for p in PARAMETERS},
            mean_risk_score=0.0,
            peak_risk_score=0.0,
        )

    per_parameter: dict[str, ParameterStats] = {}
    for param in PARAMETERS:
        values = [getattr(row, param) for row in rows if getattr(row, param) is not None]
        per_parameter[param] = ParameterStats(
            minimum=min(values) if values else None,
            maximum=max(values) if values else None,
            mean=_safe_mean(values),
        )

    violation_count = sum(1 for r in rows if r.compliance_status == "VIOLATION")
    warning_count = sum(1 for r in rows if r.compliance_status == "WARNING")
    anomaly_count = sum(1 for r in rows if r.is_anomaly)

    compliance_uptime_pct = round(
        sum(1 for r in rows if r.compliance_status == "COMPLIANT") / len(rows) * 100.0,
        2,
    )

    highest_risk_parameter = None
    if violations_by_parameter:
        highest_risk_parameter = Counter(violations_by_parameter).most_common(1)[0][0]

    risk_scores = [r.risk_score for r in rows]

    return AggregatedWindow(
        total_readings=len(rows),
        total_alerts=total_alerts,
        compliance_uptime_pct=compliance_uptime_pct,
        violation_count=violation_count,
        warning_count=warning_count,
        anomaly_count=anomaly_count,
        highest_risk_parameter=highest_risk_parameter,
        per_parameter=per_parameter,
        mean_risk_score=round(sum(risk_scores) / len(risk_scores), 2),
        peak_risk_score=round(max(risk_scores), 2),
    )

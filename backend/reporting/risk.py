"""Deterministic 0-100 risk score derived from an aggregated window."""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from pydantic import BaseModel

<<<<<<< HEAD:Backend/reporting/risk.py
from reporting.aggregation import AggregatedWindow
from reporting.repositories import ReadingRow
=======
from backend.reporting.aggregation import AggregatedWindow
from backend.reporting.repositories import ReadingRow
>>>>>>> 4614cf521b8516070bebd6b6371fcb957b7e09e8:backend/reporting/risk.py


class RiskSummary(BaseModel):
    score: float
    severity: str
    highest_risk_parameter: Optional[str]
    trend_direction: str
    peak_timestamp: Optional[datetime]


def _severity_for(score: float) -> str:
    """Map a 0-100 risk score to a coarse severity label used in the PDF header."""
    if score >= 75:
        return "critical"
    if score >= 50:
        return "high"
    if score >= 25:
        return "moderate"
    return "low"


def _trend_direction(rows: list[ReadingRow]) -> str:
    """Compare the mean risk score of the first and second halves of the window to label the trend."""
    if len(rows) < 4:
        return "flat"
    midpoint = len(rows) // 2
    first_mean = sum(r.risk_score for r in rows[:midpoint]) / midpoint
    second_mean = sum(r.risk_score for r in rows[midpoint:]) / (len(rows) - midpoint)
    delta = second_mean - first_mean
    if delta > 5:
        return "rising"
    if delta < -5:
        return "falling"
    return "flat"


def compute_risk(window: AggregatedWindow, rows: list[ReadingRow]) -> RiskSummary:
    """
    Combine window aggregates and the per-reading risk score series into a single RiskSummary.

    Weights: active violations carry the most weight, followed by anomaly frequency, then the
    headline metric of mean risk score across the window. Output is clamped to [0, 100] so the
    PDF can render it as a single number without further bounds checks.
    """
    if window.total_readings == 0:
        return RiskSummary(
            score=0.0,
            severity="low",
            highest_risk_parameter=None,
            trend_direction="flat",
            peak_timestamp=None,
        )

    violation_pct = window.violation_count / window.total_readings * 100.0
    anomaly_pct = window.anomaly_count / window.total_readings * 100.0

    score = (
        violation_pct * 1.5
        + anomaly_pct * 0.8
        + window.mean_risk_score * 0.5
        + window.peak_risk_score * 0.2
    )
    score = max(0.0, min(100.0, score))

    peak_row = max(rows, key=lambda r: r.risk_score)

    return RiskSummary(
        score=round(score, 1),
        severity=_severity_for(score),
        highest_risk_parameter=window.highest_risk_parameter,
        trend_direction=_trend_direction(rows),
        peak_timestamp=peak_row.timestamp,
    )

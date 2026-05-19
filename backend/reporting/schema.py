"""ComplianceReport DTO — the only object the PDF renderer consumes."""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from pydantic import BaseModel

<<<<<<< HEAD:Backend/reporting/schema.py
from reporting.aggregation import AggregatedWindow
from reporting.risk import RiskSummary
=======
from backend.reporting.aggregation import AggregatedWindow
from backend.reporting.risk import RiskSummary
>>>>>>> 4614cf521b8516070bebd6b6371fcb957b7e09e8:backend/reporting/schema.py


class ReportMetadata(BaseModel):
    facility_id: str
    generated_at: datetime
    start_period: datetime
    end_period: datetime


class ExecutiveSummary(BaseModel):
    total_readings: int
    total_alerts: int
    compliance_uptime_pct: float
    headline: str


class ComplianceReport(BaseModel):
    """Self-contained report payload. PDF renderer must not reach past this boundary."""

    metadata: ReportMetadata
    executive_summary: ExecutiveSummary
    risk_summary: RiskSummary
    aggregates: AggregatedWindow
    hero_chart_path: Optional[str] = None


def build_headline(aggregates: AggregatedWindow, risk: RiskSummary) -> str:
    """Pick a one-line operational headline that surfaces the most important fact about the window."""
    if aggregates.violation_count > 0 and risk.highest_risk_parameter:
        return (
            f"{aggregates.violation_count} compliance violation"
            f"{'s' if aggregates.violation_count != 1 else ''} recorded; "
            f"{risk.highest_risk_parameter.upper()} was the dominant breach driver."
        )
    if aggregates.anomaly_count > 0:
        return (
            f"{aggregates.anomaly_count} anomalous reading"
            f"{'s' if aggregates.anomaly_count != 1 else ''} detected; "
            f"compliance held at {aggregates.compliance_uptime_pct:.1f}% uptime."
        )
    return (
        f"Plant operated within consent limits for the full window "
        f"({aggregates.compliance_uptime_pct:.1f}% compliant readings)."
    )

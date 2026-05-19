"""Report orchestration — composes aggregation, risk, chart, and PDF rendering for a single window."""

from __future__ import annotations

import logging
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path

<<<<<<< HEAD:Backend/reporting/generator.py
from api.database import SessionLocal
from api.models import Report, ReportStatus, Result
from reporting.aggregation import aggregate_window
from reporting.charts import render_hero_chart
from reporting.pdf import render_pdf
from reporting.repositories import AlertRepository, ReadingRepository
from reporting.risk import compute_risk
from reporting.schema import (
=======
from backend.api.database import SessionLocal
from backend.api.models import Report, ReportStatus, Result
from backend.reporting.aggregation import aggregate_window
from backend.reporting.charts import render_hero_chart
from backend.reporting.pdf import render_pdf
from backend.reporting.repositories import AlertRepository, ReadingRepository
from backend.reporting.risk import compute_risk
from backend.reporting.schema import (
>>>>>>> 4614cf521b8516070bebd6b6371fcb957b7e09e8:backend/reporting/generator.py
    ComplianceReport,
    ExecutiveSummary,
    ReportMetadata,
    build_headline,
)

logger = logging.getLogger(__name__)

DEFAULT_FACILITY = "FACILITY_001"
REPORTS_DIR = Path("data/reports")


def _filename_for(facility_id: str, end: datetime) -> str:
    """Return the canonical PDF filename: FACILITY_<facility>_<YYYY-MM-DD>_daily_report.pdf."""
    return f"{facility_id}_{end.strftime('%Y-%m-%d')}_daily_report.pdf"


def generate_report(report_id: int) -> None:
    """
    Run the end-to-end report pipeline for a single Report row, updating its status as we go.

    Reads the persisted window the Report row points to, builds the ComplianceReport DTO,
    renders the hero chart and the PDF, and writes the resulting path back to the row.
    Any exception is caught and recorded as FAILED so the background task never crashes
    the API worker. This function is intentionally pure — no FastAPI types touched here.
    """
    db = SessionLocal()
    try:
        report_row = db.get(Report, report_id)
        if report_row is None:
            logger.error("Report %s not found", report_id)
            return

        start = report_row.start_period
        end = report_row.end_period
        facility_id = report_row.facility_id

        try:
            rows = ReadingRepository(db).get_window(start, end)
            alerts = AlertRepository(db).get_window(start, end)

            violations_by_param = Counter(
                a.parameter for a in alerts if a.severity == "VIOLATION" and a.parameter
            )
            aggregates = aggregate_window(rows, len(alerts), dict(violations_by_param))
            risk = compute_risk(aggregates, rows)

            chart_path = REPORTS_DIR / f"{facility_id}_{end.strftime('%Y-%m-%d')}_hero.png"
            render_hero_chart(rows, risk.highest_risk_parameter, chart_path)

            dto = ComplianceReport(
                metadata=ReportMetadata(
                    facility_id=facility_id,
                    generated_at=datetime.now(timezone.utc).replace(tzinfo=None),
                    start_period=start,
                    end_period=end,
                ),
                executive_summary=ExecutiveSummary(
                    total_readings=aggregates.total_readings,
                    total_alerts=aggregates.total_alerts,
                    compliance_uptime_pct=aggregates.compliance_uptime_pct,
                    headline=build_headline(aggregates, risk),
                ),
                risk_summary=risk,
                aggregates=aggregates,
                hero_chart_path=str(chart_path),
            )

            pdf_path = REPORTS_DIR / _filename_for(facility_id, end)
            render_pdf(dto, pdf_path)

            report_row.report_path = str(pdf_path)
            report_row.total_readings = aggregates.total_readings
            report_row.generation_status = ReportStatus.COMPLETED
            report_row.error_message = None
            db.commit()
            logger.info("Report %s generated at %s", report_id, pdf_path)
        except Exception as exc:
            logger.exception("Report %s failed", report_id)
            report_row.generation_status = ReportStatus.FAILED
            report_row.error_message = str(exc)[:1000]
            db.commit()
    finally:
        db.close()


def create_pending_report(
    facility_id: str = DEFAULT_FACILITY,
    window_hours: int = 24,
    now: datetime | None = None,
) -> int:
    """Insert a PENDING report row covering the last `window_hours` and return its id."""
    db = SessionLocal()
    try:
        latest_reading_at = (
            db.query(Result.sensor_timestamp)
            .filter(Result.site_id == facility_id)
            .order_by(Result.sensor_timestamp.desc())
            .limit(1)
            .scalar()
        )
        anchor = now or latest_reading_at or datetime.now(timezone.utc).replace(tzinfo=None)
        if anchor.tzinfo is not None:
            anchor = anchor.astimezone(timezone.utc).replace(tzinfo=None)

        # Pad both ends so reports include readings generated in the same minute as the trigger.
        end = anchor + timedelta(minutes=1)
        start = end - timedelta(hours=window_hours) - timedelta(minutes=1)

        report = Report(
            facility_id=facility_id,
            start_period=start,
            end_period=end,
            total_readings=0,
            generation_status=ReportStatus.PENDING,
        )
        db.add(report)
        db.commit()
        db.refresh(report)
        return report.id
    finally:
        db.close()

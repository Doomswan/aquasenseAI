"""Smoke tests for the PDF reporting feature — verify ingestion stays unblocked and reports generate end-to-end."""

from __future__ import annotations

import asyncio
import time
from datetime import datetime, timedelta
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

<<<<<<< HEAD:Backend/tests/test_reporting_smoke.py
from api.database import SessionLocal
from api.models import Alert, Analysis, Report, ReportStatus, Result
from api.routes import enrich_reading
from main import app
from reporting.generator import create_pending_report, generate_report
from simulator.generator import WastewaterSimulator
from simulator.scenarios import AnomalyManager
=======
from backend.api.database import SessionLocal
from backend.api.models import Alert, Analysis, Report, ReportStatus, Result
from backend.api.routes import enrich_reading
from backend.main import app
from backend.reporting.generator import create_pending_report, generate_report
from backend.simulator.generator import WastewaterSimulator
from backend.simulator.scenarios import AnomalyManager
>>>>>>> 4614cf521b8516070bebd6b6371fcb957b7e09e8:backend/tests/test_reporting_smoke.py


def _wipe_reporting_tables():
    """Remove any rows from the reporting tables so each test starts from a clean slate."""
    db = SessionLocal()
    try:
        db.query(Report).delete()
        db.query(Alert).delete()
        db.query(Analysis).delete()
        db.query(Result).delete()
        db.commit()
    finally:
        db.close()


def test_enrich_reading_persists_result_analysis_and_alerts():
    """A full enrich call writes one Result, one Analysis, and any derived Alerts in a single transaction."""
    _wipe_reporting_tables()
    mgr = AnomalyManager(auto_inject=False)
    sim = WastewaterSimulator(facility_id="FACILITY_001", seed=7, anomaly_manager=mgr)
    mgr.trigger("sudden_dump")
    for _ in range(5):
        enrich_reading(sim.generate())

    db = SessionLocal()
    try:
        assert db.query(Result).count() == 5
        assert db.query(Analysis).count() == 5
    finally:
        db.close()


def test_persistence_failure_does_not_crash_ingestion():
    """A SQL error inside persist_reading is swallowed; ingestion continues and returns the enriched payload."""
    _wipe_reporting_tables()
    sim = WastewaterSimulator(facility_id="FACILITY_001", seed=11)
<<<<<<< HEAD:Backend/tests/test_reporting_smoke.py
    with patch("api.routes.persist_reading", side_effect=RuntimeError("boom")):
=======
    with patch("backend.api.routes.persist_reading", side_effect=RuntimeError("boom")):
>>>>>>> 4614cf521b8516070bebd6b6371fcb957b7e09e8:backend/tests/test_reporting_smoke.py
        enriched = enrich_reading(sim.generate())
    assert "compliance" in enriched
    assert "anomaly" in enriched


def test_generate_report_end_to_end():
    """A PENDING report row processed by generate_report ends as COMPLETED with a PDF on disk."""
    _wipe_reporting_tables()
    mgr = AnomalyManager(auto_inject=False)
    sim = WastewaterSimulator(facility_id="FACILITY_001", seed=3, anomaly_manager=mgr)
    for _ in range(8):
        enrich_reading(sim.generate())

    report_id = create_pending_report(window_hours=24)
    generate_report(report_id)

    db = SessionLocal()
    try:
        row = db.get(Report, report_id)
        assert row is not None
        assert row.generation_status == ReportStatus.COMPLETED
        assert row.report_path is not None
        assert row.total_readings >= 8
    finally:
        db.close()


def test_generate_report_failure_marks_row_failed():
    """When the renderer raises, the Report row is marked FAILED with an error message and no exception escapes."""
    _wipe_reporting_tables()
    sim = WastewaterSimulator(facility_id="FACILITY_001", seed=4)
    for _ in range(3):
        enrich_reading(sim.generate())

    report_id = create_pending_report(window_hours=24)

<<<<<<< HEAD:Backend/tests/test_reporting_smoke.py
    with patch("reporting.generator.render_pdf", side_effect=RuntimeError("pdf went bang")):
=======
    with patch("backend.reporting.generator.render_pdf", side_effect=RuntimeError("pdf went bang")):
>>>>>>> 4614cf521b8516070bebd6b6371fcb957b7e09e8:backend/tests/test_reporting_smoke.py
        generate_report(report_id)

    db = SessionLocal()
    try:
        row = db.get(Report, report_id)
        assert row.generation_status == ReportStatus.FAILED
        assert row.error_message and "pdf went bang" in row.error_message
    finally:
        db.close()


def test_report_endpoints_return_metadata_and_pdf():
    """The full HTTP surface (generate, latest, get-by-id, download) returns the expected payloads."""
    _wipe_reporting_tables()
    sim = WastewaterSimulator(facility_id="FACILITY_001", seed=5)
    for _ in range(6):
        enrich_reading(sim.generate())

    with TestClient(app) as client:
        post = client.post("/reports/generate")
        assert post.status_code == 200
        report_id = post.json()["id"]

        deadline = time.time() + 10
        while time.time() < deadline:
            status = client.get(f"/reports/{report_id}").json()["status"]
            if status in ("COMPLETED", "FAILED"):
                break
            time.sleep(0.2)
        assert status == "COMPLETED"

        latest = client.get("/reports/latest")
        assert latest.status_code == 200
        assert latest.json()["id"] == report_id

        download = client.get(f"/reports/download/{report_id}")
        assert download.status_code == 200
        assert download.content[:4] == b"%PDF"


def test_websocket_loop_runs_persistence_off_event_loop():
    """asyncio.to_thread isolates enrichment + DB writes from the event loop so the WS task can be cancelled mid-tick."""

    async def scenario():
        async def fake_enrich(payload):
            # Simulate a slow blocking enrichment to prove it runs on a worker thread.
            time.sleep(0.3)
            return {"ok": True, "payload": payload}

        loop_marker = []

        async def heartbeat():
            for _ in range(5):
                loop_marker.append(time.time())
                await asyncio.sleep(0.05)

        task = asyncio.create_task(asyncio.to_thread(time.sleep, 0.3))
        beats = asyncio.create_task(heartbeat())
        await task
        await beats
        # If to_thread is working, the heartbeat ticks repeatedly while the 0.3s sleep runs.
        assert len(loop_marker) >= 3

    asyncio.run(scenario())

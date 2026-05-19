# Implementation Plan — PDF Reporting Feature (Demo Scope)

This plan is intended for autonomous implementation by Claude/Codex agents.

## Delivery context

This is a **hackathon/demo build**, not a production system. Optimise for:

* working happy path
* visual impact in the generated PDF
* not breaking the existing live dashboard

Single facility (`FACILITY_001`). Simulated data. One judge/reviewer clicks the button, gets a PDF.

The reporting system must NOT interfere with:

* websocket responsiveness
* live dashboard rendering
* ingestion throughput

Report generation runs as a `FastAPI BackgroundTasks` job. ([Better Stack][1])

---

# Phase 0 — Repository Discovery

Before writing code, read:

* `backend/main.py` — app entry, websocket wiring
* `backend/api/routes.py` — current endpoints
* `backend/api/database.py` — current DB stub (assume green-field, no working models yet)
* `backend/api/schemas.py` — existing Pydantic schemas to extend, not duplicate
* `backend/simulator/generator.py` — where readings originate
* `backend/ML1/compliance.py`, `predictor.py`, `anomaly.py` — enrichment entrypoints
* `frontend/` — locate the dashboard component that will host the "Generate Report" button

Output: a one-paragraph note in the PR description tracing the path of a single reading from simulator → enrichment → websocket emission. No separate architecture doc.

---

# Phase 1 — Persistence Layer

## Goal

Persist enough data to compute a 24-hour executive summary and one hero chart.

## Step 1.1 — Create SQLAlchemy models

Green-field. Define in `backend/api/models.py` (or extend if a stub already exists):

### sensor_readings

```
id
timestamp
facility_id            # always "FACILITY_001" for demo
ph
cod
bod
tss
temperature
toxicity
risk_score
compliance_status
anomaly_score
```

### alerts

```
id
timestamp
facility_id
severity
parameter
message
event_type
```

(Drop `resolved_at` — no resolution UX in the demo.)

### reports

```
id
facility_id
generated_at
start_period
end_period
total_readings
report_path
generation_status      # PENDING | COMPLETED | FAILED
```

**Cut from original plan:** `prediction_events` table. The existing predictor runs in-memory; persisted predictions are not used by the v1 PDF.

## Step 1.2 — Persist readings during ingestion

Updated ingestion order:

```
sensor input → validation → enrichment → persist reading → websocket broadcast
```

Requirements:

* persistence runs **after** enrichment so `risk_score` / `compliance_status` / `anomaly_score` are populated
* persistence runs **before** websocket emission so reports reflect what the dashboard showed
* persistence failures are caught and logged; ingestion continues
* DB writes use a session that does not block the websocket event loop (run sync writes in a threadpool or use an async driver — whichever fits the existing setup)

## Step 1.3 — Persist alerts only

Persist threshold violations and anomaly detections via a single helper in the alerts module. Skip websocket-degradation / reconnect / stale-data events — they aren't surfaced in the v1 PDF.

---

# Phase 2 — Query + Aggregation Layer

## Goal

One clean entrypoint that returns the data needed to build a report.

## Step 2.1 — Repositories

Two thin repositories in `backend/api/repositories.py`:

* `ReadingRepository.get_window(start, end)` → list of readings, ordered by timestamp
* `AlertRepository.get_window(start, end)` → list of alerts

No pagination, no facility filtering (single facility), no generic ORM helpers. Just what the report needs.

## Step 2.2 — Aggregation utilities

In `backend/reporting/aggregation.py`:

* per-parameter `min / max / mean` over the window
* `total_readings`, `total_alerts`
* `compliance_uptime_pct` — fraction of readings where `compliance_status == "ok"`
* `highest_risk_parameter` — parameter with the most violations in the window

Return a typed Pydantic model. **No rolling averages, threshold-exceedance durations, or trend slopes** — not used in v1 sections.

---

# Phase 3 — Risk Score Engine

## Goal

A deterministic 0–100 score for the executive summary header.

## Step 3.1 — Risk score

In `backend/reporting/risk.py`. Inputs: aggregated stats from Phase 2. Output:

```
score                  # 0–100
severity               # low | moderate | high | critical
highest_risk_parameter
trend_direction        # rising | falling | flat
peak_timestamp
```

Weights (tune until visually believable on demo data):

* active violations: heaviest weight
* anomaly frequency
* mean threshold proximity
* trend slope of the highest-risk parameter

Pure function. No DB calls. Easy to unit test.

**Cut from original plan:** recommendation engine. Hardcoded suggestion lines, if any, live in the PDF template — not a separate engine.

---

# Phase 4 — Report DTO

## Goal

One typed object that the PDF renderer consumes. No DB access below this line.

## Step 4.1 — `ComplianceReport` schema

In `backend/reporting/schema.py`:

```
metadata               # facility_id, generated_at, start_period, end_period
executive_summary      # total_readings, total_alerts, uptime_pct, headline string
risk_summary           # output of Phase 3
hero_chart_path        # absolute path to the PNG produced in Phase 5
```

That's the whole DTO. **Cut:** prediction timeline, incident chronology, recommendations list, statistics block, multi-chart asset references.

---

# Phase 5 — Hero Chart

## Goal

One PNG that carries the visual weight of the PDF.

## Step 5.1 — Render the hero chart

In `backend/reporting/charts.py`. Use **matplotlib** with a dark theme matching the dashboard palette.

Single combined chart showing the **highest-risk parameter** over the 24h window:

* time on x-axis, parameter value on y-axis
* warning + legal threshold as horizontal reference lines
* shaded breach zone
* small markers at violation timestamps

Export as PNG to a temp path. Return the path. No SVG. No per-parameter charts.

**Cut:** prediction overlays, ETA labels, anomaly markers, 6-parameter chart grid.

---

# Phase 6 — PDF Rendering

## Goal

Three-page max PDF that looks like it came from the same product as the dashboard.

## Step 6.1 — Engine

**ReportLab.** Pure-Python, no system deps — Windows-friendly. WeasyPrint dropped.

## Step 6.2 — Layout

In `backend/reporting/pdf.py`. Dark/slate palette, compact spacing, sans-serif. No decorative elements.

Sections, in order:

1. **Header** — facility id, report period, generation timestamp
2. **Executive summary** — total readings, total alerts, uptime %, one-line headline ("Compliance held above 98% across the window" / "COD breached legal limit 4× in the last 24h")
3. **Risk score block** — large numeric score, severity label, highest-risk parameter, trend arrow
4. **Hero chart** — full-width embedded PNG with caption

Cut from the original required-sections list: prediction timeline, incident chronology, auto recommendations.

## Step 6.3 — Output

* write PDF to `data/reports/` with filename `FACILITY_001_<YYYY-MM-DD>_daily_report.pdf`
* insert a `reports` row with `generation_status = COMPLETED` and `report_path` set
* on exception: set status `FAILED`, log, do not raise out of the background task

---

# Phase 7 — Async Generation

## Goal

Generation never blocks the websocket or any API request.

## Step 7.1 — Background execution

Use `FastAPI BackgroundTasks` directly. **No abstraction layer** for Celery/Dramatiq/TaskIQ — this is a demo. ([Better Stack][1])

The report-generation function is a plain function that takes a DB session factory and a 24h window. Background task wires it up. If we ever needed to swap queues, the function is already pure enough.

## Step 7.2 — Triggers

Two paths only:

* **Button:** `POST /api/reports/generate` schedules the task, returns `{report_id, status: "PENDING"}` immediately
* **Daily interval:** on app startup, register a simple asyncio task that calls the same generation function once every 24h

Skip: reading-threshold triggers, debouncing logic, duplicate-suppression. If the button is clicked twice, two reports get generated. Fine for demo.

## Step 7.3 — Status

Three states: `PENDING`, `COMPLETED`, `FAILED`. (Drop `RUNNING` — not surfaced anywhere.) Failures log + persist status; they don't crash the worker. No retries.

---

# Phase 8 — API

## Step 8.1 — Endpoints

```
POST /api/reports/generate     # trigger background generation, return report id + status
GET  /api/reports/latest       # metadata for the most recent COMPLETED report
GET  /api/reports/{id}         # metadata for one report (for polling status)
GET  /api/reports/download/{id} # stream the PDF file
```

No list endpoint, no pagination. The dashboard only ever shows "latest".

---

# Phase 9 — Frontend Integration

## Step 9.1 — Single button on the existing dashboard

Add to the existing dashboard component (no new route):

* **"Generate Report"** button → `POST /api/reports/generate`, then poll `GET /api/reports/{id}` every 2s
* Inline status pill: `Generating… / Ready / Failed`
* When ready: **"Download latest"** link → `GET /api/reports/download/{id}`

Skip: reports list page, per-report status table, facility selector.

---

# Phase 10 — Smoke Validation

Not a separate hardening phase. Fold these checks into the slices above:

* manually click the button while the websocket is streaming; confirm the dashboard doesn't stall
* generate a report against ~24h of simulator data; confirm the PDF opens and the chart is legible
* kill the generation mid-flight (raise inside the task); confirm the row ends up `FAILED` and the API keeps serving

No load tests, no large-dataset perf work, no restart-recovery tests.

Long-running synchronous PDF generation inside request handlers is prohibited. ([Techbuddies Studio][3])

---

# Architectural Constraints

## Required

* persist readings before websocket emission
* aggregation + risk in pure functions, no DB calls from the renderer
* PDF renderer consumes only the `ComplianceReport` DTO
* background execution for generation
* deterministic risk score

## Avoid

* rendering directly from DB queries
* synchronous report generation inside request handlers
* LLM-generated compliance text
* abstraction layers for task queues we won't use
* multi-facility code paths
* per-parameter chart proliferation

---

# Delivery Order

Vertical slices. Each slice should leave the app runnable.

1. models + persist-during-ingestion (Phase 1)
2. repositories + aggregation (Phase 2)
3. risk score + DTO (Phases 3–4)
4. hero chart (Phase 5)
5. ReportLab PDF + file output (Phase 6)
6. background task + endpoints (Phases 7–8)
7. dashboard button + status pill (Phase 9)
8. smoke checks (Phase 10)

Do not attempt full end-to-end implementation in a single iteration.

[1]: https://betterstack.com/community/guides/scaling-python/background-tasks-in-fastapi/?utm_source=chatgpt.com "How to Use Background Tasks in FastAPI | Better Stack Community"
[3]: https://www.techbuddies.io/2026/01/05/top-7-fastapi-asyncio-best-practices-for-non-blocking-web-apis/?utm_source=chatgpt.com "Top 7 FastAPI asyncio Best Practices for Non‑Blocking Web APIs - techbuddies.io"

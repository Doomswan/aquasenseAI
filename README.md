# AquaSense AI

Real-time industrial wastewater compliance monitoring, breach prediction, and PDF reporting prototype.

<img width="1863" height="942" alt="original" src="https://github.com/user-attachments/assets/d21795c1-65b3-46fb-b3a3-4a43f7a52be5" />


## Current Status

This repo is a working demo build. It can:

- simulate wastewater sensor readings for one facility
- check readings against consent limits
- detect anomalous multivariate sensor patterns
- forecast likely breach risk from recent trends
- stream enriched readings to a React dashboard over WebSockets
- persist readings, analyses, alerts, and generated report metadata to SQLite
- generate downloadable PDF compliance reports with all monitored parameters

It is not yet production-ready. The remaining work is listed near the bottom.

## Stack

Backend:

- Python
- FastAPI
- SQLAlchemy
- SQLite by default
- scikit-learn
- matplotlib
- ReportLab

Frontend:

- React
- Vite
- Recharts

Data:

- UCI Water Treatment Plant dataset
- calibrated simulator baselines in `data/baselines.json`

## Repository Layout

```text
backend/
  api/              FastAPI routes, schemas, database, ORM models
  ML1/              compliance, anomaly detection, breach prediction
  reporting/        aggregation, risk scoring, charts, PDF generation
  services/         processing pipeline
  simulator/        calibrated wastewater simulator and scenarios
  tests/            backend tests

frontend/aquasenseAI/
  src/              Vite React dashboard
  package.json      frontend scripts/dependencies

data/               calibration artifacts and local generated assets
prompts/            implementation notes/plans
scripts/            dataset preprocessing/validation utilities
```

## Run Locally

Install backend dependencies:

```powershell
python -m pip install -r requirements.txt
```

Install frontend dependencies:

```powershell
cd frontend/aquasenseAI
npm install
```

Start the backend from the repo root:

```powershell
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

Start the frontend:

```powershell
cd frontend/aquasenseAI
npm run dev -- --host 127.0.0.1 --port 5173
```

Open:

```text
http://127.0.0.1:5173
```

Useful backend URLs:

```text
http://127.0.0.1:8000/ready
http://127.0.0.1:8000/health
ws://localhost:8000/ws/readings
```

## Main API Surface

- `GET /ready` - readiness check
- `GET /health` - API health check
- `GET /sensors/latest` - latest enriched simulator reading
- `GET /alerts` - recent in-memory alert feed
- `POST /compliance` - check a submitted reading
- `POST /predict` - run prediction on a submitted reading
- `POST /analyze` - run a submitted reading through the full pipeline
- `POST /scenarios/trigger` - trigger a simulator anomaly scenario
- `POST /reports/generate` - start PDF report generation
- `GET /reports/{report_id}` - report status/metadata
- `GET /reports/latest` - latest completed report metadata
- `GET /reports/download/{report_id}` - download a generated PDF
- `WS /ws/readings` - live enriched readings stream

## What Is Done

- Calibrated wastewater simulator with six monitored parameters.
- Scenario injection for sudden dump, gradual leak, and sensor drift.
- Rule-based compliance engine.
- Isolation Forest anomaly detector.
- Breach predictor and composite risk score.
- Unified processing pipeline for simulator/API readings.
- FastAPI backend with REST and WebSocket endpoints.
- SQLite persistence for readings, analyses, alerts, and reports.
- Background PDF report generation.
- All-parameter report chart and parameter summary table.
- React dashboard wired to live WebSocket readings.
- Dashboard controls for scenario triggering and report generation/download.
- Responsive dashboard sidebar/topbar behavior.
- backend tests for compliance, predictor, pipeline, integration, and reporting smoke paths.

## Still Missing

- Production authentication and authorization.
- Real IoT ingestion instead of simulator-only input.
- Database migrations; tables are currently created directly through SQLAlchemy metadata.
- Deployment configuration.
- Robust environment configuration for frontend/backend URLs.
- Stronger report history UI beyond latest status/download.
- More complete responsive QA across phones/tablets.
- More frontend tests.
- More realistic regulatory/legal copy for final presentation.
- CI pipeline for tests/builds.
- Push/deploy workflow for sharing the demo outside local development.

## Useful Checks

Backend tests:

```powershell
python -m pytest backend/tests
```

Frontend build:

```powershell
cd frontend/aquasenseAI
npm run build
```

Frontend lint:

```powershell
cd frontend/aquasenseAI
npm run lint
```

## Notes

- The default database is `aquasense.db` in the repo root and is ignored by Git.
- Generated reports are written under `data/reports/` and are ignored by Git.
- The app currently assumes one demo facility: `FACILITY_001`.

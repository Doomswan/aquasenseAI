# AquaSense AI

Real-time wastewater compliance monitoring and breach prediction prototype.

## Current Backend Scope

- UCI Water Treatment Plant calibration data in `data/`
- Sensor simulation in `Backend/Simulator/`
- Compliance, anomaly detection, and breach prediction in `Backend/ML1/`
- Processing pipeline in `Backend/services/pipeline.py`
- Early FastAPI routes in `Backend/API/`
- Unit tests in `Backend/tests/`

## Useful Commands

```powershell
.\.venv\Scripts\python.exe -m unittest discover Backend/tests
.\.venv\Scripts\python.exe -m uvicorn Backend.main:app --reload
```

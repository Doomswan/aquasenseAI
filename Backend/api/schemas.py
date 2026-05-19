from __future__ import annotations

from typing import Dict

from pydantic import BaseModel, Field


class ComplianceRequest(BaseModel):
    readings: Dict[str, float] = Field(
        ..., examples=[{
            "ph": 7.2,
            "cod": 380,
            "bod": 210,
            "tss": 290,
            "temperature": 18.4,
            "toxicity": 0.12,
        }]
    )


class PredictionRequest(BaseModel):
    timestamp: str | None = Field(None, examples=["2026-05-18T12:00:00Z"])
    readings: Dict[str, float] = Field(
        ..., examples=[{
            "ph": 7.2,
            "cod": 380,
            "bod": 210,
            "tss": 290,
            "temperature": 18.4,
            "toxicity": 0.12,
        }]
    )


class ScenarioRequest(BaseModel):
    scenario_type: str = Field(..., examples=["sudden_dump"])

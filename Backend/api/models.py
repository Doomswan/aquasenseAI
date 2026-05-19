"""ORM models for raw sensor data (`results`), ML output (`analyses`), reporting alerts, and generated reports."""

from __future__ import annotations

import enum
from datetime import datetime
from typing import Any, Optional

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
    func,
)
from sqlalchemy.ext.mutable import MutableDict, MutableList
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base


class ReportStatus(str, enum.Enum):
    PENDING = "PENDING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"


class ComplianceStatus(str, enum.Enum):
    COMPLIANT = "COMPLIANT"
    WARNING = "WARNING"
    VIOLATION = "VIOLATION"


class AlertLevel(str, enum.Enum):
    OK = "OK"
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"


class Result(Base):
    """Raw sensor sample as ingested from the field. One row per reading event."""

    __tablename__ = "results"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)

    site_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)

    sensor_timestamp: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    received_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), nullable=False
    )

    ph: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    cod: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    bod: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    tss: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    temperature: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    toxicity: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    raw_payload: Mapped[Optional[dict[str, Any]]] = mapped_column(
        MutableDict.as_mutable(JSON), nullable=True
    )

    analysis: Mapped[Optional["Analysis"]] = relationship(
        back_populates="result",
        uselist=False,
        cascade="all, delete-orphan",
        passive_deletes=True,
    )

    __table_args__ = (
        Index("ix_results_sensor_timestamp", "sensor_timestamp"),
    )


class Analysis(Base):
    """ML output (compliance, anomaly, predictions, risk, alerts) for one Result."""

    __tablename__ = "analyses"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)

    result_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("results.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
    )

    analyzed_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), nullable=False
    )

    compliance_status: Mapped[ComplianceStatus] = mapped_column(
        Enum(ComplianceStatus, native_enum=False, length=16), nullable=False
    )
    compliance_json: Mapped[dict[str, Any]] = mapped_column(
        MutableDict.as_mutable(JSON), nullable=False
    )

    anomaly_score: Mapped[float] = mapped_column(Float, nullable=False)
    is_anomaly: Mapped[bool] = mapped_column(Boolean, nullable=False)
    anomaly_json: Mapped[Optional[dict[str, Any]]] = mapped_column(
        MutableDict.as_mutable(JSON), nullable=True
    )

    risk_score: Mapped[float] = mapped_column(Float, nullable=False)

    predictions_json: Mapped[list[Any]] = mapped_column(
        MutableList.as_mutable(JSON), nullable=False, default=list
    )

    alert_level: Mapped[AlertLevel] = mapped_column(
        Enum(AlertLevel, native_enum=False, length=16), nullable=False
    )
    alerts_json: Mapped[list[Any]] = mapped_column(
        MutableList.as_mutable(JSON), nullable=False, default=list
    )

    result: Mapped[Result] = relationship(back_populates="analysis")

    __table_args__ = (
        CheckConstraint(
            "anomaly_score >= 0 AND anomaly_score <= 100",
            name="ck_analyses_anomaly_score_range",
        ),
        CheckConstraint(
            "risk_score >= 0 AND risk_score <= 100",
            name="ck_analyses_risk_score_range",
        ),
    )


class Alert(Base):
    """One operational alert event derived from a reading (violation, warning, anomaly, predicted breach)."""

    __tablename__ = "alerts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)

    timestamp: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    facility_id: Mapped[str] = mapped_column(String(64), nullable=False, default="FACILITY_001")

    severity: Mapped[str] = mapped_column(String(16), nullable=False)
    parameter: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    event_type: Mapped[str] = mapped_column(String(32), nullable=False)
    message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    __table_args__ = (
        Index("ix_alerts_timestamp", "timestamp"),
        Index("ix_alerts_facility_timestamp", "facility_id", "timestamp"),
    )


class Report(Base):
    """One generated PDF report, with status + filesystem path for download."""

    __tablename__ = "reports"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)

    facility_id: Mapped[str] = mapped_column(String(64), nullable=False, default="FACILITY_001")

    generated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), nullable=False
    )
    start_period: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    end_period: Mapped[datetime] = mapped_column(DateTime, nullable=False)

    total_readings: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    report_path: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)

    generation_status: Mapped[ReportStatus] = mapped_column(
        Enum(ReportStatus, native_enum=False, length=16),
        nullable=False,
        default=ReportStatus.PENDING,
    )
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    __table_args__ = (
        Index("ix_reports_generated_at", "generated_at"),
    )

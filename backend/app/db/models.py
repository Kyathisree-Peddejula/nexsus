from datetime import datetime, timezone
from typing import Any

from sqlalchemy import Boolean, DateTime, Float, Integer, JSON, String, Text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class IncidentRecord(Base):
    __tablename__ = "incidents"

    event_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    domain: Mapped[str] = mapped_column(String(32), index=True)
    event_type: Mapped[str] = mapped_column(String(128))
    event_time: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    ingested_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
    entity_refs: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list)
    model_name: Mapped[str] = mapped_column(String(128))
    model_version: Mapped[str] = mapped_column(String(64))
    score: Mapped[float] = mapped_column(Float)
    risk_level: Mapped[str] = mapped_column(String(32), index=True)
    evidence_refs: Mapped[list[str]] = mapped_column(JSON, default=list)
    dataset_id: Mapped[str] = mapped_column(String(128))
    review_status: Mapped[str] = mapped_column(String(32), default="new")
    extra_metadata: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)


class CaseRecord(Base):
    __tablename__ = "cases"

    case_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    incident_ids: Mapped[list[str]] = mapped_column(JSON, default=list)
    shared_entities: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list)
    correlation_rule: Mapped[str] = mapped_column(String(128))
    window_minutes: Mapped[int] = mapped_column(Integer, default=60)
    severity: Mapped[str] = mapped_column(String(32), default="medium")
    status: Mapped[str] = mapped_column(String(32), default="open")
    latest_report: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)


class AnalystReviewRecord(Base):
    __tablename__ = "analyst_reviews"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    timestamp: Mapped[str] = mapped_column(String(64))
    case_id: Mapped[str] = mapped_column(String(128), index=True)
    analyst_id: Mapped[str] = mapped_column(String(128))
    verdict: Mapped[str] = mapped_column(String(32))
    notes: Mapped[str] = mapped_column(Text, default="")


class ActionLogRecord(Base):
    __tablename__ = "action_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    timestamp: Mapped[str] = mapped_column(String(64))
    case_id: Mapped[str] = mapped_column(String(128), index=True)
    action_type: Mapped[str] = mapped_column(String(128))
    risk_level: Mapped[str] = mapped_column(String(64))
    approved_by: Mapped[str | None] = mapped_column(String(128), nullable=True)
    allowed: Mapped[bool] = mapped_column(Boolean)
    reason: Mapped[str] = mapped_column(Text)
    result: Mapped[str] = mapped_column(String(64))
    verified_result: Mapped[bool] = mapped_column(Boolean, default=False)

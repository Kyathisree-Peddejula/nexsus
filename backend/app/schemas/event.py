from datetime import datetime, timezone
from typing import Any, Literal
from pydantic import BaseModel, Field


class EntityRef(BaseModel):
    entity_type: str
    canonical_value: str
    is_synthetic: bool = False


class SharedEvent(BaseModel):
    event_id: str
    domain: Literal["fraud", "network"]
    event_type: str
    event_time: datetime
    ingested_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    entity_refs: list[EntityRef] = Field(default_factory=list)
    model_name: str
    model_version: str
    score: float
    risk_level: Literal["low", "medium", "high", "critical"] = "medium"
    evidence_refs: list[str] = Field(default_factory=list)
    dataset_id: str
    review_status: Literal["new", "under_review", "confirmed", "dismissed", "escalated"] = "new"
    correlation_group_id: str | None = None
    extra_metadata: dict[str, Any] = Field(default_factory=dict)

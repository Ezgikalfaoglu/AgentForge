"""Versioned research event schema. The live UI is driven only by these events."""
from __future__ import annotations

from datetime import datetime
from typing import Literal
from uuid import uuid4

from pydantic import BaseModel, Field

from .models import utcnow

EVENT_SCHEMA_VERSION = "1.0"

EventType = Literal[
    "research_started", "plan_created", "subquestion_created", "agent_started", "agent_finished",
    "source_discovered", "evidence_extracted", "claim_created", "verification_completed",
    "contradiction_detected", "research_gap_detected", "additional_search_started", "insight_created",
    "report_generated", "research_completed", "research_failed", "research_cancelled",
]


class ResearchEvent(BaseModel):
    schema_version: str = EVENT_SCHEMA_VERSION
    id: str = Field(default_factory=lambda: "ev_" + uuid4().hex[:10])
    session_id: str
    type: EventType
    agent: str | None = None
    timestamp: datetime = Field(default_factory=utcnow)
    status: Literal["info", "running", "done", "warning", "error"] = "info"
    entity_ids: list[str] = Field(default_factory=list)
    payload: dict = Field(default_factory=dict)

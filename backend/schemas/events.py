"""Versioned project event schema. The live UI is driven only by these events."""
from __future__ import annotations

from datetime import datetime
from typing import Literal
from uuid import uuid4

from pydantic import BaseModel, Field

from .models import utcnow

EVENT_SCHEMA_VERSION = "1.0"

EventType = Literal[
    "project_started", "agent_started", "agent_finished",
    "requirements_created", "story_created", "design_created", "file_planned",
    "code_generated", "tests_written", "test_run_completed", "fix_round_started",
    "review_completed", "traceability_updated", "package_ready",
    "project_completed", "project_failed", "project_cancelled",
    "budget_warning", "app_ui_created", "app_ui_skipped",
]


class ProjectEvent(BaseModel):
    schema_version: str = EVENT_SCHEMA_VERSION
    id: str = Field(default_factory=lambda: "ev_" + uuid4().hex[:10])
    session_id: str
    type: EventType
    agent: str | None = None
    timestamp: datetime = Field(default_factory=utcnow)
    status: Literal["info", "running", "done", "warning", "error"] = "info"
    entity_ids: list[str] = Field(default_factory=list)
    payload: dict = Field(default_factory=dict)

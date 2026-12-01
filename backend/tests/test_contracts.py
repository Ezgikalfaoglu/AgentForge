"""Shared contracts: owners must keep these passing when they change schemas."""
import pytest
from pydantic import ValidationError

from backend.schemas.events import EVENT_SCHEMA_VERSION, ResearchEvent
from backend.schemas.models import ResearchRequest


def test_request_limits():
    with pytest.raises(ValidationError):
        ResearchRequest(question="short")
    with pytest.raises(ValidationError):
        ResearchRequest(question="A long enough research question?", branches=9)


def test_event_is_versioned():
    ev = ResearchEvent(session_id="rs_1", type="plan_created")
    assert ev.schema_version == EVENT_SCHEMA_VERSION and ev.id.startswith("ev_")

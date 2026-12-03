import json

import pytest

from backend.config import Settings
from backend.core.llm import FIXTURE, BudgetedLLM, OfflineLLM
from backend.core.state import ProjectState
from backend.schemas.models import ProjectRequest, ProjectSession

REQUEST = json.loads(FIXTURE.read_text(encoding="utf-8"))["request"]


@pytest.fixture
def settings(tmp_path):
    return Settings(mode="offline", db_path=str(tmp_path / "test.db"))


@pytest.fixture
def state():
    req = ProjectRequest(description=REQUEST, mode="quick")
    return ProjectState(session=ProjectSession(id="pj_test", title="test", request=req))


@pytest.fixture
def llm():
    return BudgetedLLM(OfflineLLM(), 120_000)

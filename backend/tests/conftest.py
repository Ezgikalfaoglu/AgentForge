import json

import pytest

from backend.config import Settings
from backend.core.llm import FIXTURE, BudgetedLLM, OfflineLLM
from backend.core.orchestrator import Orchestrator
from backend.core.state import ProjectState
from backend.schemas.models import ProjectRequest, ProjectSession

REQUEST = json.loads(FIXTURE.read_text(encoding="utf-8"))["request"]


def pytest_configure(config):
    config.addinivalue_line("markers", "app_ui: test runs the optional app interface step after the review")


@pytest.fixture(autouse=True)
def core_pipeline_only(request, monkeypatch):
    """Most tests check the core pipeline call by call (the offline demo makes 6 model calls). The optional
    app interface step after the review is switched off for them and tested on its own in test_app_ui.py."""
    if "app_ui" not in request.keywords:
        monkeypatch.setattr(Orchestrator, "generate_app_ui", False)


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

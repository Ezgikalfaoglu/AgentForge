import pytest

from backend.config import Settings
from backend.core.llm import BudgetedLLM, OfflineLLM
from backend.core.state import ResearchState
from backend.schemas.models import ResearchRequest, ResearchSession
from backend.services.search import FixtureSearch

QUESTION = "How do multi-agent AI systems improve research quality compared with single-agent LLM systems, and what limitations remain?"


@pytest.fixture
def settings(tmp_path):
    return Settings(mode="offline", db_path=str(tmp_path / "test.db"))


@pytest.fixture
def state():
    req = ResearchRequest(question=QUESTION, mode="deep", branches=3)
    return ResearchState(session=ResearchSession(id="rs_test", title="test", request=req))


@pytest.fixture
def llm():
    return BudgetedLLM(OfflineLLM(), 120_000)


@pytest.fixture
def search():
    return FixtureSearch()

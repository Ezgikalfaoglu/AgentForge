"""CA-01: every failure ends the project as "failed" with a stored message, steps have a time limit,
and the state is saved after every step."""
import asyncio
import time

from fastapi.testclient import TestClient

from backend.config import get_settings
from backend.core.llm import BudgetedLLM, LLMResponse, OfflineLLM
from backend.core.orchestrator import Orchestrator
from backend.database import Database


class ScriptedLLM:
    """The offline demo answers, except for the agents named in `script`.

    script[agent] is a list: each call takes the next item. An exception is raised, a string is
    returned as the raw answer, a number means "sleep that many seconds, then answer normally".
    When the list is used up the normal offline answer is returned.
    """

    name = "scripted"

    def __init__(self, **script):
        self.inner = OfflineLLM()
        self.script = {k: list(v) for k, v in script.items()}
        self.calls: list[str] = []

    def chat(self, agent: str, system: str, user: str) -> LLMResponse:
        self.calls.append(agent)
        steps = self.script.get(agent)
        if steps:
            item = steps.pop(0)
            if isinstance(item, Exception):
                raise item
            if isinstance(item, str):
                return LLMResponse(item, 10, 10)
            time.sleep(item)
        return self.inner.chat(agent, system, user)


def orchestrator(state, settings, llm, budget=120_000, save=None):
    orch = Orchestrator(state, BudgetedLLM(llm, budget), settings, save=save)
    orch.step_grace_seconds = orch.retry_wait_seconds = 0
    return orch


async def test_agent_error_fails_the_project_with_a_message(state, settings):
    llm = ScriptedLLM(architect=[RuntimeError("model server said no")])
    st = await orchestrator(state, settings, llm).run()

    assert st.session.status == "failed"
    assert "model server said no" in st.session.error
    last = st.events[-1]
    assert last.type == "project_failed" and last.status == "error"
    assert "model server said no" in last.payload["error"] and last.payload["failed_agent"] == "architect"
    failed = st.executions[-1]
    assert (failed.agent, failed.status) == ("architect", "failed") and "model server said no" in failed.error
    assert failed.finished_at is not None
    # nothing after the failed step ran, and nothing is reported as finished
    assert st.requirements is not None and st.design is None and st.code is None and not st.test_runs
    assert "developer" not in llm.calls
    assert not any(e.type in ("project_completed", "package_ready") for e in st.events)


async def test_invalid_output_is_retried_once_then_the_project_fails(state, settings):
    llm = ScriptedLLM(analyst=["this is not json", '{"summary": "no stories"}'])
    st = await orchestrator(state, settings, llm).run()

    assert st.session.status == "failed" and "invalid output after 2 attempts" in st.session.error
    assert llm.calls == ["analyst", "analyst"]  # exactly one retry, then stop
    assert st.executions[0].attempts == 2 and st.executions[0].status == "failed"
    assert st.events[-1].type == "project_failed"


async def test_one_invalid_answer_is_recovered_and_recorded(state, settings):
    llm = ScriptedLLM(analyst=["this is not json"])
    st = await orchestrator(state, settings, llm).run()

    assert st.session.status == "completed", st.session.error
    assert st.executions[0].attempts == 2 and "retried once" in st.executions[0].note


async def test_step_that_runs_over_its_time_limit_fails_the_project(state, settings):
    settings.llm_timeout_seconds = 0.05  # agent step limit = 2 x 0.05 s
    llm = ScriptedLLM(developer=[0.6])
    started = time.monotonic()
    st = await orchestrator(state, settings, llm).run()

    assert time.monotonic() - started < 0.5  # we did not wait for the slow call
    assert st.session.status == "failed" and "did not finish" in st.session.error
    assert st.events[-1].payload["reason"] == "timeout"
    assert st.executions[-1].agent == "developer" and st.executions[-1].status == "failed"

    await asyncio.sleep(0.7)  # the slow call finishes now: its late answer must change nothing
    assert st.code is None and st.session.status == "failed" and st.events[-1].type == "project_failed"


async def test_budget_used_up_stops_the_project_with_a_clear_message(state, settings):
    st = await orchestrator(state, settings, OfflineLLM(), budget=50).run()

    assert st.session.status == "failed" and "token budget for this project is used up" in st.session.error
    assert st.events[-1].type == "project_failed" and st.events[-1].payload["reason"] == "budget"
    assert st.session.tokens_used >= 50


async def test_state_is_saved_after_every_step(state, settings):
    seen: list[tuple] = []

    def save(st):
        seen.append((st.session.status, st.requirements is not None, st.design is not None,
                     len(st.code_history), st.tests is not None, len(st.test_runs), st.review is not None))

    await orchestrator(state, settings, OfflineLLM(), save=save).run()

    for snapshot in [("running", False, False, 0, False, 0, False),   # started
                     ("running", True, False, 0, False, 0, False),    # requirements
                     ("running", True, True, 0, False, 0, False),     # design
                     ("running", True, True, 1, False, 0, False),     # code v1
                     ("running", True, True, 1, True, 0, False),      # tests written
                     ("running", True, True, 1, True, 1, False),      # first test run
                     ("running", True, True, 2, True, 1, False),      # fix round code
                     ("running", True, True, 2, True, 2, False),      # second test run
                     ("running", True, True, 2, True, 2, True),       # review
                     ("completed", True, True, 2, True, 2, True)]:    # end
        assert snapshot in seen, snapshot


async def test_failed_project_can_be_reopened_from_sqlite(state, settings):
    db = Database(settings.db_path)
    llm = ScriptedLLM(reviewer=[RuntimeError("review service down")])
    await orchestrator(state, settings, llm, save=db.save).run()

    loaded = Database(settings.db_path).load(state.session.id)
    assert loaded.session.status == "failed" and "review service down" in loaded.session.error
    assert len(loaded.test_runs) == 2 and len(loaded.code_history) == 2 and loaded.review is None
    assert loaded.events[-1].type == "project_failed"
    assert loaded.session.tokens_used > 0


async def test_broken_save_at_the_end_is_reported_not_hidden(state, settings):
    calls = {"n": 0}

    def save(st):
        calls["n"] += 1
        if st.session.status == "completed":
            raise OSError("disk full")

    st = await orchestrator(state, settings, OfflineLLM(), save=save).run()
    assert st.session.status == "failed" and "disk full" in st.session.error
    assert st.events[-1].type == "project_failed"


def test_error_message_is_visible_in_the_api(monkeypatch, tmp_path):
    monkeypatch.setenv("AGENTFORGE_MODE", "offline")
    monkeypatch.setenv("DB_PATH", str(tmp_path / "api.db"))
    get_settings.cache_clear()
    from backend.api import routes
    from backend.main import app

    monkeypatch.setattr(routes, "make_llm", lambda s, request=None: ScriptedLLM(analyst=[RuntimeError("no model today")]))
    with TestClient(app) as client:
        sid = client.post("/api/projects", json={"description": "Build a to-do list REST API with add and list."}).json()["id"]
        for _ in range(100):
            session = client.get(f"/api/projects/{sid}").json()["session"]
            if session["status"] in ("completed", "failed"):
                break
            time.sleep(0.05)
        body = client.get(f"/api/projects/{sid}").json()
        assert body["session"]["status"] == "failed"
        assert "no model today" in body["session"]["error"]
        assert body["executions"][0]["status"] == "failed" and "no model today" in body["executions"][0]["error"]
    get_settings.cache_clear()


async def test_network_failure_ends_with_a_message_the_user_can_read(state, settings):
    from backend.core.llm import LLMError

    llm = ScriptedLLM(qa=[LLMError("Could not reach the model API at https://api.example/v1. Check the internet "
                                   "connection and LLM_BASE_URL. Tried 3 times.")])
    st = await orchestrator(state, settings, llm).run()
    assert st.session.status == "failed"
    assert "Could not reach the model API" in st.session.error and "Tried 3 times" in st.session.error
    assert llm.calls.count("qa") == 1  # a network failure is not an invalid answer: no agent-level retry


def test_default_agent_step_limit_covers_two_calls_and_their_retry_waits(state, settings):
    orch = Orchestrator(state, BudgetedLLM(OfflineLLM(), 1000), settings)
    assert orch.agent_timeout() == 2 * (settings.llm_timeout_seconds + 30 + 90) + 5
    assert orch.test_timeout() == settings.test_timeout_seconds + 5

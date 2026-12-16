"""CA-03: a running project can be cancelled. It ends as "cancelled", no further step starts and no
further model call is made; everything finished before the cancel is kept and saved."""
import asyncio
import json
import threading
import time

import pytest
from fastapi.testclient import TestClient

from backend.benchmark.baseline import SingleAgentBaseline
from backend.config import get_settings
from backend.core import orchestrator as orchestrator_module
from backend.core.llm import BudgetedLLM, LLMResponse, LLMStopped, OfflineLLM
from backend.core.orchestrator import CANCEL_MESSAGE, CANCELLED_STEP_MESSAGE, Orchestrator, request_cancel
from backend.core.state import ProjectState
from backend.database import Database
from backend.tests.test_llm import answer, client, rate_limit

SLOW = 0.6  # seconds a "slow" model call takes in these tests; a cancel must not wait for it


class SlowLLM:
    """The offline demo answers; calls of the agents in `slow` take SLOW seconds first.
    `started` is set when a slow call begins, so a test can cancel exactly while it is running."""

    name = "slow"

    def __init__(self, *slow: str, answers: dict | None = None):
        self.inner, self.slow, self.answers = OfflineLLM(), set(slow), answers or {}
        self.calls: list[str] = []
        self.finished: list[str] = []
        self.started = threading.Event()

    def chat(self, agent, system, user):
        self.calls.append(agent)
        if agent in self.slow:
            self.started.set()
            time.sleep(SLOW)
        self.finished.append(agent)
        if agent in self.answers:
            return LLMResponse(self.answers[agent], 10, 10)
        return self.inner.chat(agent, system, user)


def make(state, settings, llm, save=None, cls=Orchestrator):
    orch = cls(state, BudgetedLLM(llm, 120_000), settings, save=save)
    orch.step_grace_seconds = orch.retry_wait_seconds = 0
    return orch


async def run_and_cancel_during(orch, llm, how=None):
    """Starts the project, cancels while the slow call is running, returns (state, seconds from cancel to end)."""
    task = asyncio.create_task(orch.run())
    assert await asyncio.to_thread(llm.started.wait, 5)
    started = time.monotonic()
    accepted = (how or orch.cancel)()
    st = await task
    return st, time.monotonic() - started, accepted


# ---- cancel while a step is running ------------------------------------------------------------------
async def test_cancel_during_a_step_ends_the_project_as_cancelled_at_once(state, settings):
    llm = SlowLLM("architect")
    st, seconds, accepted = await run_and_cancel_during(make(state, settings, llm), llm)

    assert accepted is True and st.session.status == "cancelled"
    assert seconds < SLOW / 2  # did not wait for the model call to come back
    assert st.session.stop_reason == CANCEL_MESSAGE and st.session.error is None
    last = st.events[-1]
    assert last.type == "project_cancelled" and last.status == "warning"
    assert last.payload == {"note": CANCEL_MESSAGE, "interrupted_agent": "architect",
                            "interrupted_task": "Plan components, files and interfaces", "completed_steps": 1}
    assert last.entity_ids == [st.executions[-1].id]
    assert not [e for e in st.events if e.type in ("project_failed", "project_completed", "package_ready")]


async def test_work_finished_before_the_cancel_is_kept_and_the_cancelled_step_is_marked(state, settings):
    llm = SlowLLM("developer")
    st, _, _ = await run_and_cancel_during(make(state, settings, llm), llm)

    assert [(x.agent, x.status) for x in st.executions] == [("analyst", "done"), ("architect", "done"),
                                                           ("developer", "failed")]
    stopped = st.executions[-1]
    assert stopped.error == CANCELLED_STEP_MESSAGE and stopped.finished_at is not None
    assert stopped.input and stopped.output is None  # CA-08: what it received is still shown
    assert st.requirements and st.design and st.code is None and st.review is None
    assert st.events[-2].type == "agent_finished" and st.events[-2].status == "error"


async def test_no_further_step_and_no_further_model_call_after_cancel(state, settings):
    llm = SlowLLM("architect")
    st, _, _ = await run_and_cancel_during(make(state, settings, llm), llm)
    await asyncio.sleep(SLOW + 0.2)  # let the abandoned call come back

    assert llm.calls == ["analyst", "architect"]  # developer, qa and reviewer were never called
    assert llm.finished == ["analyst", "architect"]
    assert st.design is None and len(st.executions) == 2  # the late answer changed nothing
    assert st.session.status == "cancelled"


async def test_an_invalid_answer_is_not_retried_after_cancel(state, settings):
    """The agent would ask again after an invalid answer; after a cancel that second call is refused."""
    llm = SlowLLM("architect", answers={"architect": "this is not json"})
    orch = make(state, settings, llm)
    st, _, _ = await run_and_cancel_during(orch, llm)
    await asyncio.sleep(SLOW + 0.2)

    assert llm.calls.count("architect") == 1
    with pytest.raises(LLMStopped):
        orch.llm.chat("architect", "sys", "user")


async def test_cancel_during_a_test_run(state, settings, monkeypatch):
    began = threading.Event()

    def slow_tests(*args, **kwargs):
        began.set()
        time.sleep(SLOW)
        raise AssertionError("the result of a cancelled test run must be ignored")

    monkeypatch.setattr(orchestrator_module, "run_tests", slow_tests)
    orch = make(state, settings, OfflineLLM())
    task = asyncio.create_task(orch.run())
    assert await asyncio.to_thread(began.wait, 5)
    orch.cancel()
    st = await task

    assert st.session.status == "cancelled" and st.test_runs == []
    assert st.code and st.tests  # written before the cancel
    assert st.events[-1].payload["interrupted_task"] == "Run tests (round 0)"
    await asyncio.sleep(SLOW + 0.2)
    assert st.session.status == "cancelled" and st.session.error is None


# ---- cancel between steps, before the start, after the end --------------------------------------------
async def test_cancel_between_two_steps_starts_no_new_step(state, settings):
    llm = SlowLLM()
    box = {}

    def save(st):  # the orchestrator saves after every step: cancel right after the Analyst's save
        if st.requirements and not st.design and "orch" in box:
            box["orch"].cancel()

    orch = box["orch"] = make(state, settings, llm, save=save)
    st = await orch.run()

    assert st.session.status == "cancelled" and llm.calls == ["analyst"]
    assert [(x.agent, x.status) for x in st.executions] == [("analyst", "done")]  # no half-started step
    last = st.events[-1]
    assert last.type == "project_cancelled" and last.entity_ids == []
    assert last.payload["interrupted_agent"] is None and last.payload["completed_steps"] == 1


async def test_cancel_before_the_project_starts(state, settings):
    llm = SlowLLM()
    orch = make(state, settings, llm)
    assert request_cancel(state.session.id) is True  # still "queued"
    st = await orch.run()

    assert st.session.status == "cancelled" and llm.calls == [] and st.executions == []
    assert [e.type for e in st.events] == ["project_started", "project_cancelled"]


async def test_cancel_accepted_during_the_last_step_still_ends_as_cancelled(state, settings):
    box = {}

    class CancelsInReview(SlowLLM):
        def chat(self, agent, system, user):
            if agent == "reviewer":
                box["accepted"] = box["orch"].cancel()
            return super().chat(agent, system, user)

    orch = box["orch"] = make(state, settings, CancelsInReview())
    st = await orch.run()
    assert box["accepted"] is True and st.session.status == "cancelled"
    assert st.events[-1].type == "project_cancelled"
    assert not [e for e in st.events if e.type == "project_completed"]


async def test_cancel_after_the_end_changes_nothing(state, settings):
    orch = make(state, settings, OfflineLLM())
    st = await orch.run()
    events = len(st.events)

    assert orch.cancel() is False and request_cancel(st.session.id) is False
    assert st.session.status == "completed" and len(st.events) == events
    assert request_cancel("pj_does_not_exist") is False


async def test_a_failed_project_cannot_be_cancelled_afterwards(state, settings):
    orch = make(state, settings, SlowLLM(answers={"architect": "not json"}))
    st = await orch.run()
    assert st.session.status == "failed" and orch.cancel() is False and st.session.status == "failed"


async def test_cancelling_twice_gives_one_event(state, settings):
    llm = SlowLLM("architect")
    orch = make(state, settings, llm)
    task = asyncio.create_task(orch.run())
    assert await asyncio.to_thread(llm.started.wait, 5)
    assert orch.cancel() is True and orch.cancel() is True and request_cancel(state.session.id) is True
    st = await task
    assert [e.type for e in st.events].count("project_cancelled") == 1


# ---- from another thread, saved state, baseline ---------------------------------------------------------
async def test_request_cancel_works_from_another_thread(state, settings):
    """A plain `def` route runs in a worker thread, not on the event loop."""
    llm = SlowLLM("architect")
    result = {}

    def from_thread():
        t = threading.Thread(target=lambda: result.update(accepted=request_cancel(state.session.id)))
        t.start()
        t.join()
        return result["accepted"]

    st, seconds, accepted = await run_and_cancel_during(make(state, settings, llm), llm, how=from_thread)
    assert accepted is True and st.session.status == "cancelled" and seconds < SLOW / 2


async def test_cancelled_project_is_saved_and_can_be_reopened(state, settings):
    database = Database(settings.db_path)
    llm = SlowLLM("developer")
    st, _, _ = await run_and_cancel_during(make(state, settings, llm, save=database.save), llm)

    loaded = database.load(st.session.id)
    assert loaded.session.status == "cancelled" and loaded.session.stop_reason == CANCEL_MESSAGE
    assert loaded.requirements == st.requirements and loaded.design == st.design
    assert loaded.events[-1].type == "project_cancelled"
    assert ProjectState.from_json(st.to_json()).session.status == "cancelled"


async def test_the_single_agent_baseline_can_be_cancelled_the_same_way(state, settings):
    llm = SlowLLM("baseline")
    st, seconds, _ = await run_and_cancel_during(make(state, settings, llm, cls=SingleAgentBaseline), llm)
    assert st.session.status == "cancelled" and seconds < SLOW / 2 and st.code is None
    assert st.events[-1].type == "project_cancelled"


# ---- the model client --------------------------------------------------------------------------------
def test_budgeted_llm_refuses_calls_after_stop_and_tells_the_client():
    inner = SlowLLM()
    inner.stop = lambda: setattr(inner, "was_told", True)
    llm = BudgetedLLM(inner, 1000)
    llm.stop()
    with pytest.raises(LLMStopped) as err:
        llm.chat("analyst", "sys", "user")
    assert "cancelled" in str(err.value) and inner.calls == [] and inner.was_told and llm.used == 0


def test_client_does_not_send_the_request_again_when_stopped_while_waiting():
    """Cancelled during a rate-limit wait: the wait ends, but no second request goes out."""
    c, api, _ = client(rate_limit(7), answer())
    c._sleep = lambda seconds: c.stop()
    with pytest.raises(LLMStopped):
        c.chat("analyst", "sys", "user")
    assert len(api.calls) == 1


# ---- through the running app --------------------------------------------------------------------------
def test_cancel_of_a_project_started_through_the_api(monkeypatch, tmp_path):
    """The route itself is FS-09 (Nisa); this checks what it will call, on a project the API started."""
    monkeypatch.setenv("AGENTFORGE_MODE", "offline")
    monkeypatch.setenv("DB_PATH", str(tmp_path / "api.db"))
    get_settings.cache_clear()
    from backend.api import routes
    from backend.main import app

    llm = SlowLLM("architect")
    monkeypatch.setattr(routes, "make_llm", lambda s, request=None: llm)
    with TestClient(app) as api:
        sid = api.post("/api/projects", json={"description": "Build a to-do list REST API with add and list."}).json()["id"]
        assert llm.started.wait(5)
        assert request_cancel(sid) is True
        for _ in range(100):
            body = api.get(f"/api/projects/{sid}").json()
            if body["session"]["status"] != "running":
                break
            time.sleep(0.02)
        assert body["session"]["status"] == "cancelled" and body["session"]["stop_reason"] == CANCEL_MESSAGE
        assert [x["status"] for x in body["executions"]] == ["done", "failed"]
        stream = api.get(f"/api/projects/{sid}/events").text  # a finished project: replay, then the stream ends
        assert stream.rstrip().split("event: ")[-1].startswith("project_cancelled")
        assert json.loads(stream.rstrip().split("data: ")[-1])["payload"]["interrupted_agent"] == "architect"
        assert request_cancel(sid) is False
    get_settings.cache_clear()

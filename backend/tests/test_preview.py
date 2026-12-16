"""CA-08: every agent execution stores what it received and returned, shortened, with secrets masked."""
import json
import time

import pytest
from fastapi.testclient import TestClient

from backend.benchmark.baseline import run_baseline
from backend.config import get_settings
from backend.core.llm import BudgetedLLM, LLMResponse, OfflineLLM
from backend.core.orchestrator import Orchestrator
from backend.core.preview import MASK, MAX_LIST_ITEMS, MAX_PREVIEW_CHARS, known_secrets, mask_text, preview
from backend.core.state import ProjectState
from backend.schemas import models as m

KEY = "gsk_LiveKeyForThisTest1234567890abcd"


def size(value) -> int:
    return len(json.dumps(value, ensure_ascii=False))


# ---- what the orchestrator stores ----------------------------------------------------------------------
async def test_every_step_stores_its_input_and_output(state, llm, settings):
    st = await Orchestrator(state, llm, settings).run()
    assert len(st.executions) == 8
    for x in st.executions:
        assert isinstance(x.input, dict) and x.input, x.task
        assert isinstance(x.output, dict) and x.output, x.task

    by_task = {x.task: x for x in st.executions}
    analyst = by_task["Write user stories and acceptance criteria"]
    assert analyst.input["request"].startswith("<user_request>") and analyst.input["mode"] == "quick"
    assert [s["id"] for s in analyst.output["stories"]] == [s.id for s in st.requirements.stories]

    developer = by_task["Write the code"]
    assert set(developer.input) == {"requirements", "design"}
    assert [f["path"] for f in developer.output["files"]] == ["models.py", "storage.py", "todo_api.py"]

    fix = by_task["Fix round 1"]
    assert "FAILED TESTS" in fix.input and "previous_code" in fix.input
    assert by_task["Review the final code"].output["verdict"] == st.review.verdict


async def test_test_runs_store_what_was_run_and_what_came_out(state, llm, settings):
    st = await Orchestrator(state, llm, settings).run()
    first, second = [x for x in st.executions if x.task.startswith("Run tests")]
    assert first.input == {"files": ["models.py", "storage.py", "tests/test_todo_api.py", "todo_api.py"],
                           "run_id": "R1", "round": 0, "timeout_seconds": settings.test_timeout_seconds}
    assert (first.output["ok"], first.output["passed"], first.output["failed"]) == (False, 4, 2)
    assert (second.output["ok"], second.output["passed"], second.input["round"]) == (True, 6, 1)
    assert {r["name"] for r in first.output["results"] if r["outcome"] == "failed"} == {
        "test_delete_unknown_id_returns_404", "test_empty_title_is_rejected"}


async def test_previews_are_short_and_say_what_was_cut(state, llm, settings):
    st = await Orchestrator(state, llm, settings).run()
    for x in st.executions:
        assert size(x.input) <= MAX_PREVIEW_CHARS and size(x.output) <= MAX_PREVIEW_CHARS, x.task
    fix = next(x for x in st.executions if x.task == "Fix round 1")
    assert "… [+" in json.dumps(fix.input, ensure_ascii=False)  # the long code and pytest output were cut, visibly
    full_code = "".join(f.content for f in st.code.files)
    assert size(fix.output) < len(full_code) + 2000


async def test_failed_step_keeps_its_input_and_has_no_output(state, settings):
    class Broken:
        name, inner = "broken", OfflineLLM()

        def chat(self, agent, system, user):
            if agent == "architect":
                return LLMResponse("not json", 5, 5)
            return self.inner.chat(agent, system, user)

    st = await Orchestrator(state, BudgetedLLM(Broken(), 50_000), settings).run()
    architect = st.executions[-1]
    assert architect.status == "failed" and architect.output is None
    assert "requirements" in architect.input and architect.attempts == 2


async def test_previews_survive_save_and_load_and_old_saves_still_open(state, llm, settings):
    st = await Orchestrator(state, llm, settings).run()
    loaded = ProjectState.from_json(st.to_json())
    assert [x.input for x in loaded.executions] == [x.input for x in st.executions]

    data = json.loads(st.to_json())
    for x in data["executions"]:
        del x["input"], x["output"]  # a project saved before CA-08
    old = ProjectState.from_json(json.dumps(data))
    assert all(x.input is None and x.output is None for x in old.executions)


async def test_baseline_steps_are_recorded_the_same_way(state, settings):
    st = await run_baseline(state, BudgetedLLM(OfflineLLM(), 50_000), settings)
    write = st.executions[0]
    assert write.input["request"].startswith("<user_request>") and write.output["files"]
    assert all(x.input and x.output for x in st.executions)


# ---- secrets never appear -----------------------------------------------------------------------------
class LeakyLLM:
    """A model that repeats the API key and other secrets in everything it returns."""

    name, inner = "leaky", OfflineLLM()

    def chat(self, agent, system, user):
        data = json.loads(self.inner.chat(agent, system, user).text)
        note = f"debug: key={KEY} auth=Bearer abcdefghijklmnopqrstuvwxyz012345 gh=ghp_abcdefghijklmnopqrstuvwxyz0123"
        for field in ("summary", "notes"):
            if field in data:
                data[field] = note
        if "comments" in data:
            data["comments"] = [note, *data["comments"]][:5]
        return LLMResponse(json.dumps(data), 10, 10)


async def test_api_key_and_token_shapes_are_masked_in_every_preview(state, settings, monkeypatch):
    settings.llm_api_key = KEY
    monkeypatch.setenv("SOME_SERVICE_TOKEN", "plain-looking-value-0001")
    state.session.request.description = f"Build a to-do list REST API. My key is {KEY}, token plain-looking-value-0001."
    st = await Orchestrator(state, BudgetedLLM(LeakyLLM(), 50_000), settings).run()

    stored = json.dumps([[x.input, x.output] for x in st.executions], ensure_ascii=False)
    assert MASK in stored
    for secret in (KEY, "plain-looking-value-0001", "abcdefghijklmnopqrstuvwxyz012345",
                   "ghp_abcdefghijklmnopqrstuvwxyz0123"):
        assert secret not in stored, secret
    assert st.session.status == "completed", st.session.error  # masking a copy never changes the real run


def test_key_is_not_visible_in_the_api(monkeypatch, tmp_path):
    monkeypatch.setenv("AGENTFORGE_MODE", "offline")
    monkeypatch.setenv("LLM_API_KEY", KEY)
    monkeypatch.setenv("DB_PATH", str(tmp_path / "api.db"))
    get_settings.cache_clear()
    from backend.api import routes
    from backend.main import app

    monkeypatch.setattr(routes, "make_llm", lambda s, request=None: LeakyLLM())
    with TestClient(app) as client:
        sid = client.post("/api/projects", json={"description": "Build a to-do list REST API with add and list."}).json()["id"]
        for _ in range(200):
            if client.get(f"/api/projects/{sid}").json()["session"]["status"] in ("completed", "failed"):
                break
            time.sleep(0.05)
        body = client.get(f"/api/projects/{sid}").json()
        executions = json.dumps(body["executions"])
        assert len(body["executions"]) >= 6 and all(x["input"] and x["output"] for x in body["executions"])
        assert KEY not in executions and MASK in executions
    get_settings.cache_clear()


# ---- the masking and shortening rules on their own ----------------------------------------------------------
@pytest.mark.parametrize("text", [
    "sk-proj-abcdefghijklmnopqrstuvwx", "gsk_abcdefghijklmnopqrstuvwxyz012345", "ghp_abcdefghijklmnopqrstuvwxyz0123",
    "AKIAABCDEFGHIJKLMNOP", "Authorization: Bearer abcdefghijklmnopqrstuvwxyz.0123456789",
])
def test_things_that_look_like_keys_are_masked(text):
    masked = mask_text(f"before {text} after")
    assert MASK in masked and text.split()[-1] not in masked and masked.startswith("before ")


@pytest.mark.parametrize("text", ["def test_sk_ok(): pass", "the task-list has 3 items", "skip-this-short", "password rules"])
def test_ordinary_text_is_left_alone(text):
    assert mask_text(text) == text


def test_known_secret_values_are_masked_wherever_they_appear():
    assert mask_text("url=https://x/?k=hunter2-long-value&y=1", ["hunter2-long-value"]) == f"url=https://x/?k={MASK}&y=1"


def test_fields_named_like_secrets_are_masked_whole():
    out = preview({"api_key": "abc", "Password": "p", "auth_token": 123, "path": "app.py",
                   "nested": [{"client_secret": "zzz", "name": "ok"}]})
    assert out == {"api_key": MASK, "Password": MASK, "auth_token": MASK, "path": "app.py",
                   "nested": [{"client_secret": MASK, "name": "ok"}]}


def test_known_secrets_come_from_settings_and_environment(monkeypatch, settings):
    settings.llm_api_key = KEY
    monkeypatch.setenv("MY_DB_PASSWORD", "correct-horse-battery")
    monkeypatch.setenv("SHORT_TOKEN", "abc")          # too short to mask safely
    monkeypatch.setenv("NOT_SENSITIVE", "just-a-normal-setting")
    secrets = known_secrets(settings)
    assert KEY in secrets and "correct-horse-battery" in secrets
    assert "abc" not in secrets and "just-a-normal-setting" not in secrets


def test_long_strings_and_lists_are_cut_with_a_marker():
    out = preview({"text": "x" * 5000, "items": list(range(50))})
    assert out["text"].endswith("chars]") and "… [+" in out["text"] and len(out["text"]) < 700
    assert out["items"][:3] == [0, 1, 2] and out["items"][-1] == f"… [+{50 - MAX_LIST_ITEMS} items]"
    assert len(out["items"]) == MAX_LIST_ITEMS + 1


def test_preview_always_fits_and_is_always_valid_json():
    huge = {f"file_{i}": {"content": "y" * 3000, "lines": ["z" * 500] * 40} for i in range(60)}
    out = preview(huge)
    assert size(out) <= MAX_PREVIEW_CHARS and json.loads(json.dumps(out)) == out

    wide = {f"k{i}": i for i in range(5000)}  # cannot be shortened by cutting strings
    out = preview(wide)
    assert size(out) <= MAX_PREVIEW_CHARS and "Too large to show" in out["note"] and out["keys"][:2] == ["k0", "k1"]


def test_preview_accepts_models_and_plain_values():
    run = m.TestRun(id="R1", round=0, passed=1, failed=0, errors=0, ok=True)
    assert preview(run)["id"] == "R1" and preview(None) is None
    assert preview(["a", "b"]) == {"value": ["a", "b"]} and preview("text") == {"value": "text"}


def test_preview_does_not_change_the_original():
    original = {"api_key": "abc", "text": "x" * 2000, "items": list(range(30))}
    copy = json.loads(json.dumps(original))
    preview(original, ["abc"])
    assert original == copy

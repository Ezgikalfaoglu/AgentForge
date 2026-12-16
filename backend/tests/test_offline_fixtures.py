"""Offline demo fixtures (QA-01). Owner: Berfin.

The offline demo must never show the code of another project: each fixture answers one request, the
fixture is chosen by the request text, and a request without a fixture is refused with the supported ones.
"""
import json
import time

import pytest
from fastapi.testclient import TestClient

from backend.benchmark.baseline import BaselineAnswer, run_baseline
from backend.config import Settings, get_settings
from backend.core.llm import (FIXTURE, BudgetedLLM, OfflineLLM, OfflineRequestUnsupported, make_llm,
                              offline_fixtures, offline_requests)
from backend.core.orchestrator import Orchestrator
from backend.core.state import ProjectState
from backend.schemas import models as m
from backend.schemas.models import CodeBundle, Design, ProjectRequest, ProjectSession, Requirements, Review

TODO = json.loads(FIXTURE.read_text(encoding="utf-8"))["request"]
BOOK = "Build a REST API for a book library: add a book, list books, find a book by ISBN."  # docs/demo/demo-script.md
OTHER = "Create a calculator that parses expressions like 2 + 3 * 4 without using eval."


def project(request: str) -> ProjectState:
    req = ProjectRequest(description=request, mode="quick")
    return ProjectState(session=ProjectSession(id="pj_fixture", title=request[:80], request=req))


# ---- the fixtures themselves ----------------------------------------------------------------------
def test_the_demo_request_has_a_fixture_and_the_to_do_one_stays_the_default():
    assert offline_requests() == [TODO, BOOK]


@pytest.mark.parametrize("fixture", offline_fixtures(), ids=lambda f: f["request"][:32])
def test_every_fixture_answer_fits_the_agent_output_models(fixture):
    Requirements.model_validate(fixture["analyst"])
    Design.model_validate(fixture["architect"])
    CodeBundle.model_validate(fixture["developer"])
    CodeBundle.model_validate(fixture["developer_fix"])
    m.TestBundle.model_validate(fixture["qa"])
    Review.model_validate(fixture["reviewer"])
    BaselineAnswer.model_validate(fixture["baseline"])
    assert fixture["match"] and all(p == p.lower() for p in fixture["match"])
    assert any(p in fixture["request"].lower() for p in fixture["match"]), "a fixture must select itself"
    assert "Offline demo only" in fixture["_note"]


# ---- choosing a fixture ---------------------------------------------------------------------------
@pytest.mark.parametrize("request_text, expected", [
    (None, TODO),                                                     # the tests build OfflineLLM() with no request
    ("Build a to-do list REST API with add and list.", TODO),         # shorter wording used by the API tests
    ("  Build a TODO app with   delete.  ", TODO),                    # case and spacing do not matter
    (BOOK, BOOK),
    ("Make a REST API for my BOOK shelf, please", BOOK),
])
def test_the_fixture_is_chosen_by_the_request_text(request_text, expected):
    assert OfflineLLM(request_text).request == expected


def test_a_request_without_a_fixture_is_refused_and_the_message_names_the_supported_ones():
    with pytest.raises(OfflineRequestUnsupported) as err:
        make_llm(Settings(mode="offline"), OTHER)
    message = str(err.value)
    assert TODO in message and BOOK in message and "AGENTFORGE_MODE=live" in message


def test_live_mode_does_not_look_at_the_request():
    client = make_llm(Settings(mode="live", llm_api_key="test-key"), OTHER)
    assert not isinstance(client, OfflineLLM)


# ---- the book library demo really runs ------------------------------------------------------------
async def test_book_library_demo_fails_first_and_passes_after_one_fix_round(settings):
    st = await Orchestrator(project(BOOK), BudgetedLLM(OfflineLLM(BOOK), 120_000), settings).run()
    assert st.session.status == "completed" and st.fix_rounds == 1
    first, last = st.test_runs
    assert (first.passed, first.failed, first.errors) == (7, 2, 0) and not first.ok
    assert sorted(r.name for r in first.results if r.outcome == "failed") == ["test_us_2_1", "test_us_3_2"]
    assert (last.passed, last.failed, last.errors) == (9, 0, 0) and last.ok
    assert {f.path for f in st.code.files} == {"models.py", "library_api.py"}
    assert [f.path for f in st.tests.files] == ["tests/test_library_api.py"]
    assert st.review.verdict == "approve"
    criteria = [c for s in st.traceability for c in s.criteria]
    assert len(criteria) == 9 and all(c.status == "passed" for c in criteria)
    dump = json.dumps(st.model_dump(mode="json"))
    assert "todo" not in dump.lower(), "nothing of the to-do project may appear in the book library demo"


async def test_book_library_baseline_passes_its_own_tests(settings):
    st = await run_baseline(project(BOOK), BudgetedLLM(OfflineLLM(BOOK), 120_000), settings)
    assert st.session.status == "completed" and st.fix_rounds == 0
    assert (st.last_run.passed, st.last_run.failed, st.last_run.errors) == (7, 0, 0) and st.last_run.ok
    assert [f.path for f in st.code.files] == ["library_api.py"]
    assert [f.path for f in st.tests.files] == ["tests/test_library_api.py"]


# ---- through the API ------------------------------------------------------------------------------
def test_api_refuses_an_unknown_request_in_offline_mode_and_runs_the_book_demo(monkeypatch, tmp_path):
    monkeypatch.setenv("AGENTFORGE_MODE", "offline")
    monkeypatch.setenv("DB_PATH", str(tmp_path / "api.db"))
    get_settings.cache_clear()
    from backend.main import app

    with TestClient(app) as client:
        assert client.get("/api/health").json()["offline_requests"] == [TODO, BOOK]

        refused = client.post("/api/projects", json={"description": OTHER})
        assert refused.status_code == 422
        assert BOOK in refused.json()["detail"] and TODO in refused.json()["detail"]
        assert client.get("/api/projects/history").json() == [], "a refused request leaves no project behind"

        sid = client.post("/api/projects", json={"description": BOOK}).json()["id"]
        for _ in range(300):
            if client.get(f"/api/projects/{sid}").json()["session"]["status"] in ("completed", "failed"):
                break
            time.sleep(0.1)
        assert client.get(f"/api/projects/{sid}").json()["session"]["status"] == "completed"
        code = client.get(f"/api/projects/{sid}/code").json()
        assert code["versions"] == 2
        assert {f["path"] for f in code["code"]["files"]} == {"models.py", "library_api.py"}
        tests = client.get(f"/api/projects/{sid}/tests").json()
        assert tests["fix_rounds"] == 1 and [r["passed"] for r in tests["runs"]] == [7, 9]
        assert client.get(f"/api/projects/{sid}/review").json()["verdict"] == "approve"
    get_settings.cache_clear()

"""App interface: the Developer writes one web page for a tested web API, after the review.

Checks the agent's rules, the orchestrator step (never fails a project, off in the benchmark), the app
runner (starts the generated API with its page, without secrets) and the ZIP (static/index.html, run_app.py).
"""
import io
import json
import os
import subprocess
import sys
import urllib.request
import zipfile

import pytest

from backend.agents.app_ui import APP_UI_PATH, ui_problems
from backend.core.llm import BudgetedLLM, LLMResponse, OfflineLLM
from backend.core.orchestrator import Orchestrator
from backend.core.state import ProjectState
from backend.schemas.models import ProjectRequest, ProjectSession
from backend.services import export
from backend.services.app_runner import AppNotAvailable, AppRunner, app_ui_reason, find_api_module

pytestmark = pytest.mark.app_ui
BOOK = "Build a REST API for a book library: add a book, list books, find a book by ISBN."
PAGE = '<!doctype html><html><body><script>fetch("books").then(r => r.json())</script></body></html>'


def book_state() -> ProjectState:
    req = ProjectRequest(description=BOOK, mode="quick")
    return ProjectState(session=ProjectSession(id="pj_book", title="book", request=req))


async def run_book(settings, llm=None) -> ProjectState:
    return await Orchestrator(book_state(), llm or BudgetedLLM(OfflineLLM(BOOK), 120_000), settings).run()


# ---- the agent's rules ----------------------------------------------------------------------------
def test_a_good_page_has_no_problems():
    assert ui_problems(APP_UI_PATH, PAGE) == []


@pytest.mark.parametrize("page, problem", [
    (PAGE.replace('fetch("books")', 'fetch("/books")'), "relative paths"),
    (PAGE.replace('fetch("books")', 'fetch("http://evil.example/x")'), "outside the API"),
    (PAGE.replace("<body>", '<body><script src="https://cdn.example/x.js"></script>'), "outside the API"),
    (PAGE.replace("<body>", '<body><link href="//fonts.example/a.css">'), "outside the API"),
    ("<p>no html</p><script>fetch('books')</script>", "HTML page"),
    (PAGE.replace("fetch", "get"), "fetch()"),
])
def test_unsafe_or_broken_pages_are_refused(page, problem):
    assert any(problem in p for p in ui_problems(APP_UI_PATH, page))


def test_the_path_must_be_static_index_html():
    assert any("static/index.html" in p for p in ui_problems("index.html", PAGE))


# ---- the orchestrator step ---------------------------------------------------------------------------
async def test_a_tested_web_api_gets_a_page_after_the_review(settings):
    st = await run_book(settings)
    assert st.session.status == "completed"
    assert [f.path for f in st.app_ui.files] == [APP_UI_PATH]
    order = [e.type for e in st.events]
    assert order.index("review_completed") < order.index("app_ui_created") < order.index("package_ready")
    step = st.executions[-1]
    assert (step.agent, step.task, step.status) == ("developer", "Write the app interface", "done")


async def test_the_page_does_not_change_tests_review_or_traceability(settings, monkeypatch):
    with_ui = await run_book(settings)
    monkeypatch.setattr(Orchestrator, "generate_app_ui", False)
    without = await run_book(settings)
    assert without.app_ui is None
    assert [(r.passed, r.failed) for r in with_ui.test_runs] == [(r.passed, r.failed) for r in without.test_runs]
    assert with_ui.review == without.review
    assert [t.status for t in with_ui.traceability] == [t.status for t in without.traceability]


class BrokenUI:
    """The offline demo, except that the app interface answer is never valid."""
    name = "broken-ui"

    def __init__(self):
        self.inner = OfflineLLM(BOOK)

    def chat(self, agent, system, user):
        if agent == "app_ui":
            return LLMResponse(json.dumps({"files": [{"path": APP_UI_PATH, "content": "<html>no api calls</html>"}]}), 10, 10)
        return self.inner.chat(agent, system, user)


async def test_a_failed_page_never_fails_the_project(settings):
    st = await run_book(settings, BudgetedLLM(BrokenUI(), 120_000))
    assert st.session.status == "completed" and st.app_ui is None
    skipped = [e for e in st.events if e.type == "app_ui_skipped"]
    assert skipped and "could not be built" in skipped[0].payload["reason"]
    assert st.events[-1].type == "project_completed"


async def test_a_used_up_budget_skips_the_page_but_completes(settings):
    probe = await run_book(settings)
    core_tokens = probe.session.tokens_used - sum(x.tokens_in + x.tokens_out for x in probe.executions[-1:])
    st = await run_book(settings, BudgetedLLM(OfflineLLM(BOOK), core_tokens))
    assert st.session.status == "completed" and st.app_ui is None
    assert any(e.type == "app_ui_skipped" for e in st.events)


async def test_failing_tests_get_no_page(settings, monkeypatch):
    monkeypatch.setattr(settings, "max_fix_rounds_quick", 0)  # the first run fails and is never fixed
    st = await run_book(settings)
    assert st.app_ui is None
    [skipped] = [e for e in st.events if e.type == "app_ui_skipped"]
    assert "did not pass" in skipped.payload["reason"]


def test_the_benchmark_turns_the_page_off():
    from backend.benchmark.baseline import SingleAgentBaseline
    from backend.benchmark import runner
    assert SingleAgentBaseline.generate_app_ui is False
    assert "orch.generate_app_ui = False" in open(runner.__file__, encoding="utf-8").read()


def test_only_fastapi_apps_are_web_apis():
    assert find_api_module({"api.py": "from fastapi import FastAPI\napp = FastAPI()\n"}) == "api"
    assert find_api_module({"calc.py": "def add(a, b):\n    return a + b\n"}) is None
    assert find_api_module({"tests/test_x.py": "app = FastAPI()"}) is None


def test_reason_for_an_old_project():
    assert app_ui_reason(book_state()) == "There is no code to build an interface for."


# ---- the app runner ---------------------------------------------------------------------------------
@pytest.fixture
async def finished_book(settings):
    return await run_book(settings)


def _post(url, body):
    req = urllib.request.Request(url, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=5) as r:
        return r.status, json.loads(r.read())


async def test_the_app_runs_with_its_page_and_without_secrets(finished_book, monkeypatch):
    monkeypatch.setenv("LLM_API_KEY", "sk-test-should-not-leak-123456")
    runner = AppRunner()
    try:
        info = runner.start(finished_book)
        assert info["status"] == "running" and info["url"].endswith("/ui")
        with urllib.request.urlopen(info["url"], timeout=5) as r:
            assert r.status == 200 and "Book Library" in r.read().decode()
        base = info["url"].rsplit("/ui", 1)[0]
        assert _post(base + "/books", {"isbn": "1", "title": "T", "author": "A"})[0] == 201
        app = runner._apps[finished_book.session.id]
        if sys.platform.startswith("linux"):
            env = open(f"/proc/{app.proc.pid}/environ", "rb").read()
            assert b"LLM_API_KEY" not in env and b"sk-test-should-not-leak" not in env
        assert runner.status(finished_book.session.id)["status"] == "running"
    finally:
        assert runner.stop(finished_book.session.id) is True
    assert runner.status(finished_book.session.id) == {"status": "stopped"}


def test_a_project_without_a_page_cannot_start():
    with pytest.raises(AppNotAvailable):
        AppRunner().start(book_state())


async def test_unsafe_code_is_not_started(finished_book):
    st = finished_book.model_copy(deep=True)
    api = next(f for f in st.code.files if f.path == "library_api.py")
    api.content = "import os\n" + api.content + "\nos.system('echo hi')\n"
    with pytest.raises(AppNotAvailable, match="static safety check"):
        AppRunner().start(st)


# ---- the ZIP -----------------------------------------------------------------------------------------
async def test_the_zip_has_the_page_and_a_working_run_app(finished_book, tmp_path):
    z = zipfile.ZipFile(io.BytesIO(export.export_package(finished_book)))
    names = z.namelist()
    assert APP_UI_PATH in names and "run_app.py" in names
    assert "## Run the app" in z.read("README.md").decode()
    z.extractall(tmp_path)
    check = "import run_app; assert any(r.path == '/ui' for r in run_app.app.routes)"
    assert subprocess.run([sys.executable, "-c", check], cwd=tmp_path, capture_output=True).returncode == 0
    tests = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider"], cwd=tmp_path,
                           capture_output=True, text=True, env={**os.environ, "PYTHONPATH": str(tmp_path)})
    assert "passed" in tests.stdout and "failed" not in tests.stdout


def test_a_zip_without_a_page_is_unchanged(state):
    st = state.model_copy(deep=True)
    assert export._app_files(st) == {}

"""CA-02: a saved project comes back exactly as it was (JSON and SQLite)."""
import json

import pytest

from backend.core.orchestrator import Orchestrator
from backend.core.state import STATE_VERSION, ProjectState, StateVersionError
from backend.database import Database
from backend.schemas import models as m


@pytest.fixture
async def finished(state, llm, settings):
    """A real offline run: two code versions, two test runs, review and traceability."""
    return await Orchestrator(state, llm, settings).run()


def assert_same(a: ProjectState, b: ProjectState) -> None:
    assert a.requirements == b.requirements
    assert a.design == b.design
    assert a.code_history == b.code_history and a.code == b.code
    assert a.tests == b.tests
    assert a.test_runs == b.test_runs
    assert a.traceability == b.traceability
    assert a.review == b.review
    assert a.executions == b.executions
    assert a.events == b.events
    assert a.session == b.session
    assert a.fix_rounds == b.fix_rounds


async def test_json_round_trip_keeps_everything(finished):
    assert len(finished.code_history) == 2 and len(finished.test_runs) == 2  # the run really has history
    loaded = ProjectState.from_json(finished.to_json())
    assert_same(finished, loaded)
    assert loaded == finished
    assert loaded.last_run.id == "R2" and loaded.last_run.results  # per-test results survive


async def test_sqlite_round_trip_keeps_everything(finished, settings):
    db = Database(settings.db_path)
    db.save(finished)
    loaded = Database(settings.db_path).load(finished.session.id)  # a fresh connection, like a restart
    assert_same(finished, loaded)
    assert loaded.state_version == STATE_VERSION


async def test_state_is_saved_with_its_version(finished):
    assert json.loads(finished.to_json())["state_version"] == STATE_VERSION


def test_old_save_without_version_still_loads(state):
    data = json.loads(state.to_json())
    del data["state_version"]
    loaded = ProjectState.from_json(json.dumps(data))
    assert loaded.state_version == 1 and loaded.session.id == state.session.id


def test_save_from_a_newer_build_is_refused(state):
    data = json.loads(state.to_json())
    data["state_version"] = STATE_VERSION + 1
    with pytest.raises(StateVersionError, match="state version"):
        ProjectState.from_json(json.dumps(data))


def test_tests_can_never_overwrite_code(state):
    state.code = m.CodeBundle(files=[m.SourceFile(path="app.py", content="REAL = 1\n")])
    state.tests = m.TestBundle(files=[m.SourceFile(path="app.py", content="FAKE = 1\n"),
                                      m.SourceFile(path="tests/test_app.py", content="def test_a():\n    pass\n")])
    files = state.all_files()
    assert files["app.py"] == "REAL = 1\n"
    assert set(files) == {"app.py", "tests/test_app.py"}


def test_empty_state_has_no_last_run_and_no_files(state):
    assert state.last_run is None and state.all_files() == {}

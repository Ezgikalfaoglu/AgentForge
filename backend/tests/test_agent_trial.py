"""Live trial script for the Developer and QA agents.

Owner: Eda
Task: RK-01, RK-04 (the measuring script; the live numbers come from running it with the shared key)
These tests use the fixed offline answers, so they cost nothing and need no key.
"""
from datetime import datetime, timezone

import pytest

from backend.benchmark import agent_trial, runner
from backend.config import Settings
from backend.core.llm import OfflineLLM
from backend.core.state import ProjectState
from backend.schemas.models import CodeBundle, ProjectRequest, ProjectSession


def offline(_settings):
    return OfflineLLM()


@pytest.fixture(autouse=True)
def no_reference_interfaces(tmp_path_factory, monkeypatch):
    """These tests check the trial script, not the benchmark data. The offline answers are a fixed to-do
    API, so the real interfaces of evaluation/reference_tests (another file name for every request) would
    make the agents refuse them. Same approach as test_benchmark_runner (CA-10)."""
    monkeypatch.setattr(runner, "REFERENCE_TESTS", tmp_path_factory.mktemp("no_reference_tests"))


@pytest.fixture
def offline_settings(tmp_path):
    return Settings(mode="offline", db_path=str(tmp_path / "t.db"))


async def test_trial_measures_every_request(offline_settings, tmp_path):
    rows = await agent_trial.run_trial(["R1", "R2"], offline_settings, llm_factory=offline,
                                       states_dir=tmp_path / "states")
    assert [r.request_id for r in rows] == ["R1", "R2"]
    for r in rows:
        assert r.status == "completed"
        assert r.imports_ok is True
        assert r.criteria_total > 0 and r.criteria_with_test == r.criteria_total
        assert r.first_run_pass_rate is not None and r.tokens_used > 0
    assert sorted(p.name for p in (tmp_path / "states").iterdir()) == ["R1.json", "R2.json"]


async def test_trial_projects_stay_out_of_the_library(offline_settings, tmp_path):
    await agent_trial.run_trial(["R1"], offline_settings, llm_factory=offline)
    assert not (tmp_path / "t.db").exists()


async def test_unknown_request_is_refused(offline_settings):
    with pytest.raises(ValueError, match="R99"):
        await agent_trial.run_trial(["R99"], offline_settings, llm_factory=offline)


def project(files: dict[str, str]) -> ProjectState:
    st = ProjectState(session=ProjectSession(id="p", title="t", request=ProjectRequest(description="x" * 20)))
    st.code = CodeBundle(files=[{"path": p, "content": c} for p, c in files.items()])
    return st


def test_import_check_passes_for_good_code():
    ok, out = agent_trial.import_check(project({"app.py": "X = 1\n", "pkg/util.py": "Y = 2\n"}))
    assert ok is True and out == "all modules import"


def test_import_check_catches_a_broken_module():
    ok, out = agent_trial.import_check(project({"app.py": "import not_a_real_module\n", "ok.py": "Z = 3\n"}))
    assert ok is False and "app" in out


def test_import_check_catches_a_syntax_error():
    ok, _ = agent_trial.import_check(project({"app.py": "def broken(:\n"}))
    assert ok is False


def test_import_check_without_code_is_none():
    st = ProjectState(session=ProjectSession(id="p", title="t", request=ProjectRequest(description="x" * 20)))
    assert agent_trial.import_check(st) == (None, "no code")


def row(rid, imports=True, covered=3, total=3, **kw):
    return agent_trial.TrialRow(request_id=rid, status="completed", imports_ok=imports,
                                criteria_with_test=covered, criteria_total=total, **kw)


def test_report_says_whether_the_goals_are_met(offline_settings):
    rows = [row("R1"), row("R2"), row("R3"), row("R4", imports=False, import_output="failed: x"), row("R6")]
    text = agent_trial.report(rows, offline_settings, datetime(2026, 12, 12, tzinfo=timezone.utc))
    assert "**4 of 5** (goal: at least 4 of 5) → met" in text
    assert "**5 of 5** (goal: 5 of 5) → met" in text
    assert "| R4 | completed | no |" in text


def test_report_shows_untested_criteria(offline_settings):
    rows = [row("R1", covered=2, total=3, untested=["US-2.1"])] + [row(f"R{i}") for i in (2, 3, 4, 6)]
    text = agent_trial.report(rows, offline_settings, datetime(2026, 12, 12, tzinfo=timezone.utc))
    assert "**4 of 5** (goal: 5 of 5) → not met" in text
    assert "Criteria without a test: US-2.1" in text


def test_command_refuses_offline_mode(monkeypatch, capsys, offline_settings):
    monkeypatch.setattr(agent_trial, "get_settings", lambda: offline_settings)
    assert agent_trial.main(["--yes"]) == 2
    assert "AGENTFORGE_MODE=live" in capsys.readouterr().err


def test_command_asks_for_confirmation(monkeypatch, capsys):
    live = Settings(mode="live", llm_api_key="test-key-not-real")
    monkeypatch.setattr(agent_trial, "get_settings", lambda: live)
    assert agent_trial.main([]) == 2
    assert "--yes" in capsys.readouterr().err


# ---- measuring saved benchmark runs (no model call) ------------------------------------------------------
def write_results(tmp_path, live, state):
    folder = tmp_path / "b1" / "states"
    folder.mkdir(parents=True)
    (folder / "s1.json").write_text(state.to_json(), encoding="utf-8")
    row = {"run_id": "b1", "request_id": "R1", "system": "multi_agent", "run": 1, "counted": True,
           "status": state.session.status, "session_id": "s1", "metrics": {}}
    import json
    (tmp_path / "b1.json").write_text(json.dumps({"settings": {"live": live, "model": "m", "mode": "quick",
                                                               "runs_per_request": 1, "commit": "abc"},
                                                  "results": [row]}), encoding="utf-8")


async def test_from_benchmark_measures_first_and_last_versions(state, llm, settings, tmp_path):
    from backend.core.orchestrator import Orchestrator
    st = await Orchestrator(state, llm, settings).run()
    write_results(tmp_path, True, st)
    text = agent_trial.from_benchmark("b1", tmp_path)
    assert "First code version (before any fix round): **1/1 (100%)**" in text
    assert "| R1-1 (completed) | yes | yes | yes |" in text


def test_from_benchmark_refuses_offline_and_missing_results(state, tmp_path):
    write_results(tmp_path, False, state)
    with pytest.raises(ValueError, match="not a live run"):
        agent_trial.from_benchmark("b1", tmp_path)
    with pytest.raises(ValueError, match="no result file"):
        agent_trial.from_benchmark("nothing", tmp_path)

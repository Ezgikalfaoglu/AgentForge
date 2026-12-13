"""CA-10: the benchmark runner runs both systems under the same settings and writes the result file itself."""
import asyncio
import json

import pytest

from backend.benchmark import runner
from backend.benchmark.runner import (BenchmarkError, cancel_benchmark, load_results, request_text, result_path,
                                      run_benchmark_async, start_benchmark, states_dir)
from backend.config import Settings
from backend.core.llm import LLMError, LLMResponse, OfflineLLM
from backend.core.state import ProjectState
from backend.schemas.models import BenchmarkResult, BenchmarkRun
from evaluation import evaluation_runner

KEY = "gsk_BenchmarkKeyForThisTest1234567890"
METRICS = {"final_pass_rate", "first_run_pass_rate", "criteria_coverage", "criteria_passed", "fix_rounds",
           "tokens_used", "execution_seconds", "review_approved"}


class CountingLLM:
    """Offline answers; counts the projects each system started and can fail on chosen calls."""

    name = "counting"

    def __init__(self, fail=None):
        self.inner, self.fail, self.first_calls = OfflineLLM(), fail or {}, []

    def chat(self, agent, system, user):
        first_step = agent in ("analyst", "baseline") and "FAILED TESTS" not in user
        if first_step and "Your previous answer was invalid" not in user:  # a retry is not a new project
            self.first_calls.append(agent)
        error = self.fail.get(len(self.first_calls))
        if error:
            if isinstance(error, Exception):
                raise error
            return LLMResponse(error, 5, 5)
        return self.inner.chat(agent, system, user)


def factory(llm):
    return lambda settings: llm


@pytest.fixture(autouse=True)
def no_reference_interfaces(tmp_path_factory, monkeypatch):
    """These tests check the runner, not the benchmark data. The offline answers are a fixed to-do API,
    so the real interfaces of evaluation/reference_tests (another file name for every request) would make
    the agents refuse them. Interfaces are tested on their own below, with their own folder."""
    monkeypatch.setattr(runner, "REFERENCE_TESTS", tmp_path_factory.mktemp("no_reference_tests"))


async def bench(tmp_path, llm=None, run_id="b1", requests=("R1", "R2"), runs=1, **kw):
    kw.setdefault("allow_offline", True)
    kw.setdefault("settings", Settings(mode="offline", db_path=str(tmp_path / "x.db")))
    return await run_benchmark_async(run_id, list(requests) if requests else None, runs=runs, results_dir=tmp_path,
                                     llm_factory=factory(llm or CountingLLM()), **kw)


# ---- what is run and what is written -------------------------------------------------------------------
async def test_every_request_runs_through_both_systems_the_asked_number_of_times(tmp_path):
    llm = CountingLLM()
    data = await bench(tmp_path, llm, runs=2)

    assert data["run"]["status"] == "completed" and data["planned"] == 8 and len(data["results"]) == 8
    keys = [(r["request_id"], r["run"], r["system"]) for r in data["results"]]
    assert keys == [("R1", 1, "multi_agent"), ("R1", 1, "single_agent"), ("R1", 2, "multi_agent"),
                    ("R1", 2, "single_agent"), ("R2", 1, "multi_agent"), ("R2", 1, "single_agent"),
                    ("R2", 2, "multi_agent"), ("R2", 2, "single_agent")]
    assert llm.first_calls == ["analyst", "baseline"] * 4  # really ran both systems, back to back
    assert data["counts"] == {s: {"rows": 4, "counted": 4, "completed": 4, "failed": 0, "not_counted": 0}
                              for s in ("multi_agent", "single_agent")}


async def test_rows_follow_the_contract_and_carry_measured_metrics(tmp_path):
    data = await bench(tmp_path, requests=["R1"])
    BenchmarkRun.model_validate(data["run"])
    team, single = data["results"]
    for row in (team, single):
        assert BenchmarkResult.model_validate(row).run_id == "b1"
        assert set(row["metrics"]) == METRICS and row["status"] == "completed" and row["counted"] is True
        assert row["tokens"] > 0 and row["error"] is None and row["seconds"] > 0
    assert team["metrics"]["final_pass_rate"] == 1.0 and team["metrics"]["first_run_pass_rate"] == pytest.approx(4 / 6)
    assert team["metrics"]["review_approved"] == 1.0 and team["metrics"]["fix_rounds"] == 1.0
    # the offline baseline answer keeps its two failing tests: the row says so instead of hiding it
    assert single["metrics"]["final_pass_rate"] == pytest.approx(4 / 6) and "Tests still fail" in single["stop_reason"]
    assert single["metrics"]["review_approved"] is None  # the baseline has no reviewer: not measured, not 0
    assert team["session_id"] == "b1_R1_multi_agent_1"


async def test_both_systems_get_the_same_request_budget_and_rules(tmp_path, monkeypatch):
    seen = []
    real = runner.BudgetedLLM

    class Spy(real):
        def __init__(self, inner, budget):
            super().__init__(inner, budget)
            seen.append(budget)

    monkeypatch.setattr(runner, "BudgetedLLM", Spy)
    settings = Settings(mode="offline", db_path=str(tmp_path / "x.db"), token_budget_quick=33_333)
    data = await bench(tmp_path, requests=["R3"], settings=settings)

    assert seen == [33_333, 33_333]  # a fresh, equal budget for each project
    states = [ProjectState.from_json(p.read_text(encoding="utf-8")) for p in sorted(states_dir("b1", tmp_path).iterdir())]
    assert len(states) == 2 and len({s.session.request.description for s in states}) == 1
    assert states[0].session.request.description == request_text({"id": "R3", **next(
        r for r in runner.load_requests() if r["id"] == "R3")})
    assert data["settings"]["token_budget"] == 33_333 and data["settings"]["max_fix_rounds"] == 1


async def test_settings_are_recorded_and_the_key_is_not(tmp_path):
    settings = Settings(mode="live", llm_api_key=KEY, llm_model="test-model", llm_base_url="https://api.example/v1",
                        db_path=str(tmp_path / "x.db"), llm_reasoning_effort="low")
    data = await bench(tmp_path, requests=["R1"], settings=settings, allow_offline=False)

    s = data["settings"]
    assert (s["live"], s["model"], s["base_url"], s["mode"]) == (True, "test-model", "https://api.example/v1", "quick")
    assert s["runs_per_request"] == 1 and s["systems"] == ["multi_agent", "single_agent"] and s["python"]
    assert s["max_output_tokens"] == 6000 and s["reasoning_effort"] == "low" and s["test_timeout_seconds"] == 60
    everything = result_path("b1", tmp_path).read_text(encoding="utf-8") + "".join(
        p.read_text(encoding="utf-8") for p in states_dir("b1", tmp_path).iterdir())
    assert KEY not in everything


async def test_full_states_are_saved_for_later_checks(tmp_path):
    await bench(tmp_path, requests=["R1"])
    files = sorted(p.name for p in states_dir("b1", tmp_path).iterdir())
    assert files == ["b1_R1_multi_agent_1.json", "b1_R1_single_agent_1.json"]
    st = ProjectState.from_json((states_dir("b1", tmp_path) / files[0]).read_text(encoding="utf-8"))
    assert st.code.files and st.tests.files and st.test_runs and st.session.status == "completed"


async def test_mode_and_systems_can_be_chosen(tmp_path):
    data = await bench(tmp_path, requests=["R1"], mode="deep", systems=["single_agent"])
    assert [r["system"] for r in data["results"]] == ["single_agent"] and data["run"]["mode"] == "deep"
    assert data["settings"]["max_fix_rounds"] == 3 and data["settings"]["token_budget"] == 120_000


async def test_default_is_all_ten_requests_three_runs_two_systems():
    assert len(runner.plan(None, runner.RUNS_PER_REQUEST, list(runner.SYSTEMS))) == 60


# ---- failed projects are results ----------------------------------------------------------------------
async def test_a_failed_project_is_recorded_and_the_benchmark_goes_on(tmp_path):
    llm = CountingLLM(fail={1: "this is not json"})  # the first project's Analyst answers nonsense, twice
    data = await bench(tmp_path, llm)

    first = data["results"][0]
    assert first["status"] == "failed" and first["counted"] is True and "analyst" in first["error"]
    assert first["metrics"]["final_pass_rate"] is None  # nothing ran: not measured, never 0 or 1 by guess
    assert [r["status"] for r in data["results"][1:]] == ["completed"] * 3
    assert data["run"]["status"] == "completed" and data["counts"]["multi_agent"]["failed"] == 1


async def test_provider_errors_are_not_counted_and_two_in_a_row_stop_the_run(tmp_path):
    down = LLMError("Could not reach the model API at https://api.example/v1. Tried 3 times.")
    llm = CountingLLM(fail={2: down, 3: down})
    data = await bench(tmp_path, llm, runs=2)

    assert [r["status"] for r in data["results"]] == ["completed", "provider_error", "provider_error"]
    assert [r["counted"] for r in data["results"]] == [True, False, False]
    assert data["run"]["status"] == "failed" and "failed 2 times in a row" in data["stopped_because"]
    assert "start the same run id again" in data["stopped_because"] and len(llm.first_calls) == 3


async def test_one_provider_error_does_not_stop_the_run(tmp_path):
    llm = CountingLLM(fail={2: LLMError("The model API is rate limiting. Waited 90 seconds for it to clear.")})
    data = await bench(tmp_path, llm)
    assert [r["status"] for r in data["results"]] == ["completed", "provider_error", "completed", "completed"]
    assert data["run"]["status"] == "completed" and data["counts"]["single_agent"]["not_counted"] == 1


# ---- stop and continue ----------------------------------------------------------------------------------
async def test_resume_runs_only_what_is_missing_and_repeats_uncounted_rows(tmp_path):
    down = LLMError("Could not reach the model API.")
    first = await bench(tmp_path, CountingLLM(fail={2: down, 3: down}))
    assert len(first["results"]) == 3 and first["run"]["status"] == "failed"
    kept = first["results"][0]

    llm = CountingLLM()
    data = await bench(tmp_path, llm)

    assert data["run"]["status"] == "completed" and data["stopped_because"] is None
    assert len(data["results"]) == 4 and all(r["counted"] for r in data["results"])
    assert data["results"][0] == kept  # the finished project was not run again
    assert llm.first_calls == ["baseline", "analyst", "baseline"]  # only the three missing ones


async def test_a_finished_benchmark_started_again_runs_nothing(tmp_path):
    await bench(tmp_path, requests=["R1"])
    llm = CountingLLM()
    data = await bench(tmp_path, llm, requests=["R1"])
    assert llm.first_calls == [] and len(data["results"]) == 2 and data["run"]["status"] == "completed"


async def test_more_requests_can_be_added_to_the_same_run(tmp_path):
    await bench(tmp_path, requests=["R1"])
    data = await bench(tmp_path, requests=["R1", "R2"])
    assert [r["request_id"] for r in data["results"]] == ["R1", "R1", "R2", "R2"]
    assert data["run"]["request_ids"] == ["R1", "R2"] and data["planned"] == 4


async def test_resume_with_other_settings_is_refused(tmp_path):
    await bench(tmp_path, requests=["R1"])
    other = Settings(mode="offline", db_path=str(tmp_path / "x.db"), token_budget_quick=99)
    with pytest.raises(BenchmarkError) as err:
        await bench(tmp_path, requests=["R1", "R2"], settings=other)
    assert "token_budget: 40000 -> 99" in str(err.value) and "new run id" in str(err.value)
    with pytest.raises(BenchmarkError, match="mode: 'quick' -> 'deep'"):
        await bench(tmp_path, requests=["R1"], mode="deep")
    assert len(load_results("b1", tmp_path)["results"]) == 2  # the file was not touched


async def test_file_is_written_after_every_project(tmp_path):
    seen = []

    def progress(row, done, total):
        on_disk = load_results("b1", tmp_path)
        seen.append((done, total, len(on_disk["results"]), on_disk["run"]["status"], on_disk["finished_at"]))

    await bench(tmp_path, on_progress=progress)
    assert seen == [(1, 4, 1, "running", None), (2, 4, 2, "running", None), (3, 4, 3, "running", None),
                    (4, 4, 4, "running", None)]
    assert load_results("b1", tmp_path)["finished_at"] is not None
    assert not list(tmp_path.glob("*.tmp"))


async def test_cancel_stops_the_running_project_and_keeps_the_results(tmp_path):
    def progress(row, done, total):
        if done == 1:
            assert cancel_benchmark("b1") is True

    llm = CountingLLM()
    data = await bench(tmp_path, llm, on_progress=progress)
    assert data["run"]["status"] == "cancelled" and data["stopped_because"] == "Cancelled by the user."
    assert len(data["results"]) == 1 and data["results"][0]["counted"] is True
    assert cancel_benchmark("b1") is False and not runner.is_running("b1")

    data = await bench(tmp_path, llm)  # and it can be continued
    assert data["run"]["status"] == "completed" and len(data["results"]) == 4


async def test_cancel_in_the_middle_of_a_project_marks_it_not_counted(tmp_path):
    class CancelsItself(CountingLLM):
        def chat(self, agent, system, user):
            if agent == "architect":
                cancel_benchmark("b1")
            return super().chat(agent, system, user)

    data = await bench(tmp_path, CancelsItself(), requests=["R1"])
    assert data["run"]["status"] == "cancelled"
    assert [(r["status"], r["counted"]) for r in data["results"]] == [("cancelled", False)]


# ---- refusing bad starts -------------------------------------------------------------------------------
async def test_offline_mode_is_refused_because_results_must_be_real(tmp_path):
    with pytest.raises(BenchmarkError, match="only produced by live runs"):
        await bench(tmp_path, allow_offline=False)
    assert load_results("b1", tmp_path) is None


@pytest.mark.parametrize("kwargs, message", [
    ({"requests": ["R1", "R99"]}, "Unknown request id"),
    ({"run_id": "../escape"}, "run id may contain"),
    ({"run_id": ""}, "run id may contain"),
    ({"runs": 0}, "at least 1"),
    ({"systems": ["three_agents"]}, "Unknown system"),
    ({"mode": "turbo"}, "Mode must be"),
])
async def test_bad_arguments_are_refused_before_anything_runs(tmp_path, kwargs, message):
    llm = CountingLLM()
    with pytest.raises(BenchmarkError, match=message):
        await bench(tmp_path, llm, **kwargs)
    assert llm.first_calls == [] and not list(tmp_path.iterdir())


async def test_two_runs_with_the_same_id_cannot_run_at_once(tmp_path):
    errors = []

    def progress(row, done, total):
        try:
            start_benchmark("b1", ["R1"], results_dir=tmp_path, allow_offline=True)
        except BenchmarkError as exc:
            errors.append(str(exc))

    await bench(tmp_path, requests=["R1"], on_progress=progress)
    assert errors == ["Benchmark b1 is already running."] * 2


# ---- the hidden-test interface (RK-10) --------------------------------------------------------------------
def test_interface_file_is_added_to_the_request_for_both_systems(tmp_path):
    req = {"id": "R1", "request": "Build a to-do list REST API."}
    assert request_text(req, tmp_path) == "Build a to-do list REST API."
    (tmp_path / "R1").mkdir()
    (tmp_path / "R1" / "INTERFACE.md").write_text("File todo.py with add(title) and list_all().\n", encoding="utf-8")
    text = request_text(req, tmp_path)
    assert text.startswith("Build a to-do list REST API.\n\nRequired interface")
    assert text.endswith("File todo.py with add(title) and list_all().")


# ---- background start (for the API) and the command line --------------------------------------------------
async def test_start_benchmark_runs_in_the_background_and_results_can_be_read(tmp_path):
    settings = Settings(mode="offline", db_path=str(tmp_path / "x.db"))
    task = start_benchmark("api1", ["R1"], runs=1, results_dir=tmp_path, allow_offline=True, settings=settings,
                           llm_factory=factory(CountingLLM()))
    assert isinstance(task, asyncio.Task)
    data = await task
    assert data == load_results("api1", tmp_path) and data["run"]["status"] == "completed"
    assert load_results("unknown", tmp_path) is None


async def test_start_benchmark_refuses_bad_requests_at_once(tmp_path):
    with pytest.raises(BenchmarkError, match="only produced by live runs"):
        start_benchmark("api2", ["R1"], results_dir=tmp_path, settings=Settings(mode="offline"))
    with pytest.raises(BenchmarkError, match="Unknown request id"):
        start_benchmark("api2", ["nope"], results_dir=tmp_path, allow_offline=True)


def test_command_line_runs_and_prints_a_line_per_project(tmp_path, monkeypatch, capsys):
    real = runner.run_benchmark_async

    def offline(run_id, request_ids=None, mode="quick", **kw):
        return real(run_id, request_ids, mode, results_dir=tmp_path, allow_offline=True,
                    settings=Settings(mode="offline", db_path=str(tmp_path / "x.db")),
                    llm_factory=factory(CountingLLM()), **kw)

    monkeypatch.setattr(runner, "run_benchmark_async", offline)
    code = evaluation_runner.main(["--requests", "R1", "--runs", "1", "--run-id", "cli1"])
    out = capsys.readouterr().out
    assert code == 0
    assert "[1/2] R1 multi_agent  run 1: completed" in out and "[2/2] R1 single_agent run 1: completed" in out
    assert "completed: 2 of 2 projects" in out and "multi_agent  completed 1, failed 0, not counted 0" in out
    assert json.loads((tmp_path / "cli1.json").read_text(encoding="utf-8"))["run"]["id"] == "cli1"


def test_command_line_explains_why_it_cannot_start(monkeypatch, capsys):
    monkeypatch.setenv("AGENTFORGE_MODE", "offline")
    from backend.config import get_settings
    get_settings.cache_clear()
    assert evaluation_runner.main(["--requests", "R1"]) == 2
    assert "only produced by live runs" in capsys.readouterr().err
    get_settings.cache_clear()

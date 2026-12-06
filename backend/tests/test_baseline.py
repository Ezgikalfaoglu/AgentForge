"""CA-09: the single-agent baseline gives a result in the same ProjectState shape as the team, the
benchmark metrics can be computed on it, and it runs under the same rules (sandbox, budget, fix loop)."""
import json

import pytest

from backend.agents.base import UNTRUSTED_RULE
from backend.benchmark import metrics
from backend.benchmark.baseline import SingleAgentBaseline, is_baseline, is_test_file, run_baseline, split_answer
from backend.core import orchestrator as orch_module
from backend.core.llm import BudgetedLLM, LLMResponse, OfflineLLM
from backend.core.orchestrator import Orchestrator
from backend.core.state import ProjectState
from backend.schemas import models as m

FIXTURE = OfflineLLM().data
BUGGY = FIXTURE["baseline"]  # code with two real bugs + its tests, in one answer
FIXED = {"files": FIXTURE["developer_fix"]["files"], "notes": "fixed"}  # the corrected code files


class OneAgentLLM:
    """Answers the single agent from a script; when the script is used up it repeats the buggy answer."""

    name = "one-agent"

    def __init__(self, *script):
        self.script, self.calls, self.prompts, self.systems = list(script), [], [], []

    def chat(self, agent, system, user):
        self.calls.append(agent)
        self.prompts.append(user)
        self.systems.append(system)
        item = self.script.pop(0) if self.script else BUGGY
        return LLMResponse(item if isinstance(item, str) else json.dumps(item), 60, 40)


def deep(state):
    state.session.request.mode = "deep"
    return state


async def baseline(state, settings, llm, budget=100_000):
    return await run_baseline(state, BudgetedLLM(llm, budget), settings)


def answer(*files, notes=""):
    return {"files": [{"path": p, "content": c} for p, c in files], "notes": notes}


CALC = ("calc.py", "def add(a, b):\n    return a + b\n")
CALC_TEST = "from calc import add\n\ndef test_add():\n    assert add(1, 2) == 3\n"


# ---- same result shape as the team --------------------------------------------------------------------
async def test_baseline_returns_a_finished_project_state(state, settings):
    llm = OneAgentLLM(BUGGY, FIXED)
    st = await baseline(state, settings, llm)

    assert isinstance(st, ProjectState) and st.session.status == "completed", st.session.error
    assert [f.path for f in st.code.files] == ["models.py", "storage.py", "todo_api.py"]
    assert [f.path for f in st.tests.files] == ["tests/test_todo_api.py"]
    assert [r.ok for r in st.test_runs] == [False, True] and st.fix_rounds == 1
    assert len(st.code_history) == 2 and st.session.stop_reason is None
    assert st.session.tokens_used == 200 and st.session.run_label == "offline_demo"
    assert ProjectState.from_json(st.to_json()) == st  # it saves and loads like any project


async def test_baseline_is_labelled_as_the_single_agent_run(state, settings, llm):
    st = await baseline(state, settings, OneAgentLLM(BUGGY, FIXED))
    assert is_baseline(st)
    assert st.events[0].type == "project_started" and st.events[0].payload["system"] == "single_agent"
    assert {x.agent for x in st.executions} == {"baseline"}
    assert st.requirements is None and st.design is None and st.review is None and st.traceability == []

    team_state = ProjectState(session=m.ProjectSession(id="pj_team", title="t", request=state.session.request))
    team = await Orchestrator(team_state, llm, settings).run()
    assert not is_baseline(team) and team.events[0].payload["system"] == "multi_agent"


async def test_one_model_call_plus_one_per_fix_round(state, settings):
    llm = OneAgentLLM(BUGGY, FIXED)
    st = await baseline(state, settings, llm)
    assert llm.calls == ["baseline", "baseline"] and len(llm.calls) == 1 + st.fix_rounds
    model_steps = [x for x in st.executions if not x.task.startswith("Run tests")]
    assert [(x.task, x.tokens_in, x.tokens_out) for x in model_steps] == [
        ("Write the code and the tests", 60, 40), ("Fix round 1", 60, 40)]


# ---- metrics can be computed ----------------------------------------------------------------------------
async def test_metrics_can_be_computed_on_the_baseline_state(state, settings):
    st = await baseline(state, settings, OneAgentLLM(BUGGY, FIXED))
    measured = metrics.measure(st)
    assert set(measured) == set(metrics.ALL)
    assert measured["final_pass_rate"] == 1.0
    assert measured["first_run_pass_rate"] == pytest.approx(4 / 6)
    assert measured["fix_rounds"] == 1.0 and measured["tokens_used"] == 200.0
    assert measured["execution_seconds"] is not None and measured["execution_seconds"] >= 0
    # not measurable for a single agent: reported as None, never as a made-up number
    assert measured["criteria_coverage"] is None and measured["criteria_passed"] is None
    assert measured["review_approved"] is None


# ---- same rules as the team ------------------------------------------------------------------------------
async def test_quick_mode_gives_the_baseline_one_fix_round(state, settings):
    llm = OneAgentLLM()  # never fixes anything
    st = await baseline(state, settings, llm)
    assert st.fix_rounds == 1 and len(st.test_runs) == 2 and len(llm.calls) == 2
    assert st.session.stop_reason == "Tests still fail after 1 fix round(s), the limit for this mode."
    assert st.session.status == "completed" and not st.last_run.ok


async def test_deep_mode_stops_early_exactly_like_the_team(state, settings):
    llm = OneAgentLLM()
    st = await baseline(deep(state), settings, llm)
    assert st.fix_rounds == 2 and len(st.test_runs) == 3 and len(llm.calls) == 3
    assert st.session.stop_reason == \
        "Stopped early after fix round 2: the same 2 test(s) failed in 2 fix rounds in a row."


async def test_baseline_uses_the_same_sandbox_function_as_the_team(state, settings, monkeypatch):
    seen = []

    def fake(files, run_id, round_no, timeout_s=60):
        seen.append((sorted(files), run_id, round_no, timeout_s))
        return m.TestRun(id=run_id, round=round_no, passed=1, failed=0, errors=0, ok=True,
                         results=[m.TestResult(name="test_x", outcome="passed")])

    monkeypatch.setattr(orch_module, "run_tests", fake)  # the team's orchestrator module: one shared code path
    st = await baseline(state, settings, OneAgentLLM())
    assert st.last_run.ok and len(seen) == 1
    assert seen[0] == (["models.py", "storage.py", "tests/test_todo_api.py", "todo_api.py"], "R1", 0,
                       settings.test_timeout_seconds)


async def test_fix_feedback_has_the_same_shape_as_the_developers(state, settings):
    class TeamLLM:  # the offline team, but the Developer never fixes: we only want its fix prompt
        name, inner, developer_prompts = "team", OfflineLLM(), []

        def chat(self, agent, system, user):
            if agent == "developer":
                self.developer_prompts.append(user)
                return LLMResponse(json.dumps(self.inner.data["developer"]), 1, 1)
            return self.inner.chat(agent, system, user)

    team_llm = TeamLLM()
    team_state = ProjectState(session=m.ProjectSession(id="pj_team", title="t", request=state.session.request))
    await Orchestrator(team_state, BudgetedLLM(team_llm, 100_000), settings).run()
    developer_feedback = json.loads(team_llm.developer_prompts[1])["FAILED TESTS"]

    llm = OneAgentLLM()
    await baseline(state, settings, llm)
    first, fix = json.loads(llm.prompts[0]), json.loads(llm.prompts[1])
    assert "FAILED TESTS" not in first and "previous_code" not in first
    feedback = fix["FAILED TESTS"]
    assert feedback.keys() == developer_feedback.keys()
    assert feedback["instruction"] == developer_feedback["instruction"]
    # same tests failed, with the same fields per test (the messages hold memory addresses, so compare the rest)
    assert [t["name"] for t in feedback["failing"]] == [t["name"] for t in developer_feedback["failing"]]
    assert [t.keys() for t in feedback["failing"]] == [t.keys() for t in developer_feedback["failing"]]
    assert all(t["message"].startswith("AssertionError") for t in feedback["failing"])
    assert [f["path"] for f in fix["previous_code"]["files"]] == ["models.py", "storage.py", "todo_api.py"]


async def test_request_is_fenced_and_the_untrusted_rule_is_in_the_prompt(state, settings):
    llm = OneAgentLLM(BUGGY, FIXED)
    await baseline(state, settings, llm)
    assert json.loads(llm.prompts[0])["request"].startswith("<user_request>")
    assert UNTRUSTED_RULE in llm.systems[0] and "single AI software engineer" in llm.systems[0]


async def test_token_budget_stops_the_baseline_like_the_team(state, settings):
    st = await baseline(state, settings, OneAgentLLM(), budget=100)  # used up by the first answer
    assert st.session.status == "failed" and st.events[-1].payload["reason"] == "budget"
    assert "token budget for this project is used up" in st.session.error
    assert len(st.test_runs) == 1  # the first answer was still tested before the stop


async def test_invalid_answer_gets_one_retry_then_the_baseline_fails(state, settings):
    ok = await baseline(state, settings, OneAgentLLM("not json", BUGGY, FIXED))
    assert ok.session.status == "completed" and ok.executions[0].attempts == 2

    state2 = ProjectState(session=m.ProjectSession(id="pj_b2", title="t", request=state.session.request))
    llm = OneAgentLLM("not json", '{"files": []}')
    bad = await baseline(state2, settings, llm)
    assert bad.session.status == "failed" and "invalid output after 2 attempts" in bad.session.error
    assert len(llm.calls) == 2


# ---- the tests are frozen after the first answer -----------------------------------------------------------
async def test_fix_answer_cannot_change_add_or_remove_tests(state, settings):
    cheating_fix = answer(CALC, ("tests/test_calc.py", "def test_add():\n    assert True\n"),
                          ("tests/test_more.py", "def test_x():\n    assert True\n"),
                          ("test_root.py", "def test_y():\n    assert True\n"))
    first = answer(("calc.py", "def add(a, b):\n    return a - b\n"), ("tests/test_calc.py", CALC_TEST))
    st = await baseline(state, settings, OneAgentLLM(first, cheating_fix))

    assert [(f.path, f.content) for f in st.tests.files] == [("tests/test_calc.py", CALC_TEST)]
    assert [f.path for f in st.code.files] == ["calc.py"]
    assert st.last_run.ok and [r.name for r in st.last_run.results] == ["test_add"]  # the real test, really fixed


async def test_fix_answer_with_only_tests_is_retried_once_then_fails_clearly(state, settings):
    first = answer(("calc.py", "def add(a, b):\n    return a - b\n"), ("tests/test_calc.py", CALC_TEST))
    only_tests = answer(("tests/test_calc.py", "def test_add():\n    assert True\n"))
    llm = OneAgentLLM(first, only_tests, only_tests)
    st = await baseline(state, settings, llm)
    assert st.session.status == "failed" and "no code files, only tests" in st.session.error
    assert len(llm.calls) == 3 and "no code files" in llm.prompts[2]  # the retry said what was missing

    state2 = ProjectState(session=m.ProjectSession(id="pj_b3", title="t", request=state.session.request))
    recovered = await baseline(state2, settings, OneAgentLLM(first, only_tests, answer(CALC)))
    assert recovered.session.status == "completed" and recovered.last_run.ok


# ---- splitting one answer into code and tests ---------------------------------------------------------------
@pytest.mark.parametrize("path, expected", [
    ("tests/test_app.py", True), ("tests/helpers.py", True), ("tests/conftest.py", True), ("Tests/test_app.py", True),
    ("test_app.py", True), ("app_test.py", True), ("conftest.py", True), ("src/test_app.py", True),
    ("app.py", False), ("testing.py", False), ("contest.py", False), ("src/latest.py", False),
])
def test_is_test_file(path, expected):
    assert is_test_file(path) is expected


def test_split_answer_moves_stray_test_files_into_tests():
    bundle = m.CodeBundle(files=[m.SourceFile(path=p, content=p) for p in
                                 ["app.py", "pkg/util.py", "tests/test_app.py", "test_root.py", "src/app_test.py"]])
    code, tests = split_answer(bundle)
    assert [f.path for f in code] == ["app.py", "pkg/util.py"]
    assert [f.path for f in tests] == ["tests/test_app.py", "tests/test_root.py", "tests/app_test.py"]


async def test_tests_left_in_the_project_root_still_run(state, settings):
    st = await baseline(state, settings, OneAgentLLM(answer(CALC, ("test_calc.py", CALC_TEST))))
    assert [f.path for f in st.tests.files] == ["tests/test_calc.py"] and st.last_run.ok and st.fix_rounds == 0


async def test_stray_strings_in_the_file_list_are_removed_and_noted(state, settings):
    """The shape two live answers had on 6 Dec 2026: good files with bare strings between them."""
    raw = json.dumps({"files": [{"path": CALC[0], "content": CALC[1]}, "",
                                {"path": "tests/test_calc.py", "content": CALC_TEST}, "notes", ":"]})
    st = await baseline(state, settings, OneAgentLLM(raw))
    assert st.session.status == "completed" and st.last_run.ok
    step = st.executions[0]
    assert step.attempts == 1 and step.note == "3 stray item(s) between the objects of a list were removed from the answer."


async def test_tests_in_a_separate_tests_list_are_accepted(state, settings):
    """Another shape a live answer had: {"files": [code], "tests": [tests]}."""
    raw = {"files": [{"path": CALC[0], "content": CALC[1]}],
           "tests": [{"path": "test_calc.py", "content": CALC_TEST}, {"path": "tests/test_two.py", "content": CALC_TEST}]}
    st = await baseline(state, settings, OneAgentLLM(raw))
    assert [f.path for f in st.code.files] == ["calc.py"]
    assert [f.path for f in st.tests.files] == ["tests/test_calc.py", "tests/test_two.py"]
    assert st.last_run.ok and st.last_run.passed == 2


async def test_a_file_given_as_bare_strings_is_retried_not_dropped(state, settings):
    gutted = json.dumps({"files": [{"path": "__init__.py", "content": ""}, "calc.py", CALC[1],
                                   "tests/test_calc.py", CALC_TEST]})
    llm = OneAgentLLM(gutted, answer(CALC, ("tests/test_calc.py", CALC_TEST)))
    st = await baseline(state, settings, llm)
    assert st.executions[0].attempts == 2 and "files.2" in llm.prompts[1]  # told what was wrong, then fixed
    assert [f.path for f in st.code.files] == ["calc.py"] and st.last_run.ok


async def test_answer_without_tests_is_reported_as_untested_not_as_passing(state, settings):
    st = await baseline(state, settings, OneAgentLLM(answer(CALC), answer(CALC)))
    assert st.session.status == "completed" and st.tests is None
    assert not st.last_run.ok and st.last_run.passed == 0
    assert metrics.final_pass_rate(st) != 1.0 and st.session.stop_reason


async def test_answer_without_code_is_retried_once_then_fails_clearly(state, settings):
    only_tests = answer(("tests/test_calc.py", CALC_TEST))
    llm = OneAgentLLM(only_tests, only_tests)
    st = await baseline(state, settings, llm)
    assert st.session.status == "failed" and "no code files, only tests" in st.session.error
    assert st.test_runs == [] and len(llm.calls) == 2 and st.executions[0].attempts == 2

    state2 = ProjectState(session=m.ProjectSession(id="pj_b4", title="t", request=state.session.request))
    ok = await baseline(state2, settings, OneAgentLLM(only_tests, answer(CALC, ("tests/test_calc.py", CALC_TEST))))
    assert ok.session.status == "completed" and ok.last_run.ok and ok.executions[0].attempts == 2


def test_baseline_class_is_the_teams_orchestrator_with_one_agent():
    assert issubclass(SingleAgentBaseline, Orchestrator)
    for shared in ("step", "run", "_test_and_fix", "_run_tests", "_fail", "save", "agent_timeout", "test_timeout"):
        assert getattr(SingleAgentBaseline, shared) is getattr(Orchestrator, shared), shared

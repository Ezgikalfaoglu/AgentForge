"""CA-04: the fix loop is bounded (Quick 1 round, Deep 3), stops early when two fix rounds in a row
end with the same failing tests, records why it stopped, and never lets the Developer change tests."""
import json

import pytest

from backend.core import orchestrator as orch_module
from backend.core.fix_loop import NO_RESULTS, failing_tests, next_stop
from backend.core.llm import BudgetedLLM, LLMResponse, OfflineLLM
from backend.core.orchestrator import Orchestrator
from backend.core.sandbox import run_tests as real_run_tests
from backend.core.state import in_tests_folder
from backend.schemas import models as m


# ---- helpers ----------------------------------------------------------------------------------------
def a_run(*failing: str, ok: bool = False, results: bool = True, n: int = 0) -> m.TestRun:
    res = [m.TestResult(name=name, outcome="failed") for name in failing] if results else []
    res += [m.TestResult(name="test_fine", outcome="passed")] if results else []
    return m.TestRun(id=f"R{n + 1}", round=n, passed=1 if results else 0, failed=len(failing),
                     errors=0 if results else 1, ok=ok, results=res)


class StubbornLLM:
    """The offline demo, but the Developer never fixes anything: every fix round returns the buggy code."""

    name = "stubborn"

    def __init__(self):
        self.inner, self.developer_prompts = OfflineLLM(), []

    def chat(self, agent, system, user):
        if agent == "developer":
            self.developer_prompts.append(user)
            return LLMResponse(json.dumps(self.inner.data["developer"]), 10, 10)
        return self.inner.chat(agent, system, user)


def deep(state):
    state.session.request.mode = "deep"
    return state


async def run(state, settings, llm):
    return await Orchestrator(state, BudgetedLLM(llm, 500_000), settings).run()


def scripted_sandbox(monkeypatch, *failing_sets):
    """Replaces the real pytest run with scripted results, one per test run; () means all tests pass."""
    script = list(failing_sets)

    def fake(files, run_id, round_no, timeout_s=60):
        failing = script.pop(0)
        return a_run(*failing, ok=not failing, n=round_no).model_copy(update={"id": run_id})

    monkeypatch.setattr(orch_module, "run_tests", fake)
    return script


def stop_events(st):
    return [e for e in st.events if e.type == "test_run_completed" and e.agent == "orchestrator"]


# ---- the rules on their own ---------------------------------------------------------------------------
S, T, U, V = ("test_a", "test_b"), ("test_a",), ("test_c",), ("test_d",)


@pytest.mark.parametrize("failing_per_run, limit, expected", [
    ([S], 1, None),                       # Quick: first run failed -> one fix round
    ([S, S], 1, "round_limit"),           # Quick: still failing after it -> stop
    ([S], 3, None),
    ([S, S], 3, None),                    # Deep: one round without progress is not enough to stop
    ([S, S, S], 3, "no_progress"),        # Deep: two fix rounds in a row ended the same -> stop before round 3
    ([S, T, T], 3, "no_progress"),
    ([S, S, T], 3, None),                 # the failing set changed in round 2: keep going
    ([S, T, U], 3, None),
    ([S, T, U, V], 3, "round_limit"),     # Deep: the limit always wins in the end
    ([S, S, S, S], 3, "round_limit"),
    ([S], 0, "round_limit"),              # no fix rounds allowed
    ([S], -5, "round_limit"),             # a broken setting can never make the loop endless
])
def test_stop_rule(failing_per_run, limit, expected):
    runs = [a_run(*f, n=i) for i, f in enumerate(failing_per_run)]
    stop = next_stop(runs, fix_rounds=len(runs) - 1, limit=limit)
    assert (stop.code if stop else None) == expected


def test_stop_messages_say_what_happened():
    runs = [a_run(*S, n=i) for i in range(3)]
    assert next_stop(runs, 2, 3).message == \
        "Stopped early after fix round 2: the same 2 test(s) failed in 2 fix rounds in a row."
    assert next_stop(runs[:2], 1, 1).message == "Tests still fail after 1 fix round(s), the limit for this mode."
    assert next_stop(runs[:1], 0, 0).message == "Tests fail and no fix round is allowed."


def test_code_that_cannot_be_tested_twice_in_a_row_is_no_progress():
    broken = [a_run(results=False, n=i) for i in range(3)]  # import / syntax error: no per-test results
    assert failing_tests(broken[0]) == {NO_RESULTS}
    stop = next_stop(broken, 2, 3)
    assert stop.code == "no_progress" and "still cannot be tested" in stop.message
    mixed = [a_run(results=False, n=0), a_run(results=False, n=1), a_run(*S, n=2)]
    assert next_stop(mixed, 2, 3) is None  # the code runs now: that is progress


def test_failing_tests_ignores_passed_and_skipped():
    run = m.TestRun(id="R1", round=0, passed=1, failed=1, errors=1, ok=False, results=[
        m.TestResult(name="p", outcome="passed"), m.TestResult(name="f", outcome="failed"),
        m.TestResult(name="e", outcome="error"), m.TestResult(name="s", outcome="skipped")])
    assert failing_tests(run) == {"f", "e"}


# ---- the loop in the orchestrator, real pytest runs ---------------------------------------------------
async def test_quick_mode_allows_exactly_one_fix_round(state, settings):
    llm = StubbornLLM()
    st = await run(state, settings, llm)

    assert st.fix_rounds == 1 and len(st.test_runs) == 2 and len(st.code_history) == 2
    assert len(llm.developer_prompts) == 2  # first version + one fix, never more
    assert st.session.stop_reason == "Tests still fail after 1 fix round(s), the limit for this mode."
    [stop] = stop_events(st)
    assert stop.payload["stop_code"] == "round_limit" and stop.payload["fix_rounds"] == 1
    assert stop.payload["failing"] == ["test_delete_unknown_id_returns_404", "test_empty_title_is_rejected"]
    assert stop.entity_ids == [st.last_run.id] and stop.status == "warning"


async def test_deep_mode_stops_early_when_two_fix_rounds_change_nothing(state, settings):
    llm = StubbornLLM()
    st = await run(deep(state), settings, llm)

    assert st.fix_rounds == 2 and len(st.test_runs) == 3  # round 3 was allowed but not used
    assert len(llm.developer_prompts) == 3
    assert st.session.stop_reason == \
        "Stopped early after fix round 2: the same 2 test(s) failed in 2 fix rounds in a row."
    [stop] = stop_events(st)
    assert stop.payload["stop_code"] == "no_progress"


async def test_reviewer_still_runs_after_a_stop_and_does_not_approve(state, settings):
    st = await run(deep(state), settings, StubbornLLM())
    assert st.session.status == "completed"  # the project finishes; the failing tests are reported, not hidden
    assert st.review is not None and st.review.verdict == "changes_requested"
    order = [e.type for e in st.events]
    assert order.index("review_completed") > max(i for i, e in enumerate(st.events) if e in stop_events(st))
    assert st.events[-1].type == "project_completed" and st.events[-1].payload["tests_ok"] is False
    statuses = {c.status for t in st.traceability for c in t.criteria}
    assert "failing" in statuses  # traceability shows the real last run


async def test_developer_gets_only_the_failing_tests_and_cannot_touch_the_tests(state, settings):
    llm = StubbornLLM()
    st = await run(state, settings, llm)

    feedback = json.loads(llm.developer_prompts[1])["FAILED TESTS"]
    assert {t["name"] for t in feedback["failing"]} == {"test_delete_unknown_id_returns_404",
                                                         "test_empty_title_is_rejected"}
    assert "Do not change the tests" in feedback["instruction"]
    assert "FAILED TESTS" not in json.loads(llm.developer_prompts[0])
    test_files = {f.path: f.content for f in st.tests.files}
    assert all(st.all_files()[path] == content for path, content in test_files.items())


async def test_a_successful_fix_leaves_no_stop_reason(state, llm, settings):
    st = await Orchestrator(deep(state), llm, settings).run()  # the normal offline demo: fixed in round 1
    assert st.fix_rounds == 1 and st.last_run.ok and st.session.stop_reason is None
    assert stop_events(st) == []


# ---- the loop in the orchestrator, scripted test results -------------------------------------------------
async def test_deep_mode_uses_all_three_rounds_while_the_failures_keep_changing(state, settings, monkeypatch):
    left = scripted_sandbox(monkeypatch, S, T, U, V)
    st = await run(deep(state), settings, StubbornLLM())
    assert st.fix_rounds == 3 and len(st.test_runs) == 4 and left == []
    assert stop_events(st)[0].payload["stop_code"] == "round_limit"
    assert "after 3 fix round(s)" in st.session.stop_reason
    assert [e.payload["round"] for e in st.events if e.type == "fix_round_started"] == [1, 2, 3]


async def test_deep_mode_stops_as_soon_as_the_tests_pass(state, settings, monkeypatch):
    scripted_sandbox(monkeypatch, S, T, ())
    st = await run(deep(state), settings, StubbornLLM())
    assert st.fix_rounds == 2 and st.last_run.ok and st.session.stop_reason is None


async def test_the_loop_can_never_run_forever(state, settings, monkeypatch):
    endless = [(f"test_{i}",) for i in range(50)]  # a different failure every time: never "no progress"
    left = scripted_sandbox(monkeypatch, *endless)
    settings.max_fix_rounds_deep = 3
    st = await run(deep(state), settings, StubbornLLM())
    assert len(st.test_runs) == 4 and len(left) == 46


async def test_no_fix_round_when_the_limit_is_zero(state, settings, monkeypatch):
    scripted_sandbox(monkeypatch, S)
    settings.max_fix_rounds_quick = 0
    llm = StubbornLLM()
    st = await run(state, settings, llm)
    assert st.fix_rounds == 0 and len(llm.developer_prompts) == 1
    assert st.session.stop_reason == "Tests fail and no fix round is allowed."


# ---- the Developer can never change the tests ------------------------------------------------------------
@pytest.mark.parametrize("path, inside", [("tests/test_a.py", True), ("./tests/test_a.py", True),
                                          ("tests\\test_a.py", True), ("Tests/test_a.py", True),
                                          ("app.py", False), ("src/tests.py", False), ("mytests/test_a.py", False),
                                          ("src/tests/test_a.py", False)])
def test_in_tests_folder(path, inside):
    assert in_tests_folder(path) is inside


def test_code_bundle_cannot_add_replace_or_shadow_tests(state):
    real_test = "from app import f\n\ndef test_f():\n    assert f() == 1\n"
    state.code = m.CodeBundle(files=[
        m.SourceFile(path="app.py", content="def f():\n    return 2\n"),                    # the bug
        m.SourceFile(path="tests/test_app.py", content="def test_f():\n    assert True\n"),   # tries to replace
        m.SourceFile(path="Tests/test_app.py", content="def test_f():\n    assert True\n"),   # same, other case
        m.SourceFile(path="tests/test_extra.py", content="def test_x():\n    assert True\n"),  # tries to add
    ])
    state.tests = m.TestBundle(files=[m.SourceFile(path="tests/test_app.py", content=real_test),
                                      m.SourceFile(path="app.py", content="def f():\n    return 1\n")])
    files = state.all_files()
    assert files == {"app.py": "def f():\n    return 2\n", "tests/test_app.py": real_test}
    run = real_run_tests(files, "R1", 0)
    assert not run.ok and run.failed == 1  # the real test ran against the real code

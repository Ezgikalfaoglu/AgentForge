"""Tests for our own system (not the generated code). They use the mock LLM, so no API key is needed."""
from devteam.config import load_settings
from devteam.llm import BudgetedLLM, BudgetExceeded, MockLLM
from devteam.orchestrator import Orchestrator

DEMO = "Build a to-do list REST API with add, list and delete, plus unit tests."


def run(**overrides):
    events = []
    state = Orchestrator(load_settings(provider="mock", **overrides), on_event=events.append).run(DEMO)
    return state, events


def test_demo_request_succeeds_after_one_fix_round():
    state, _ = run()
    assert state.status == "success"
    assert state.fix_rounds == 1
    assert state.first_run.failed == 2
    assert state.last_run.ok and state.last_run.passed == 6


def test_every_agent_reports_progress():
    _, events = run()
    assert {"analyst", "architect", "developer", "qa"} <= {e.agent for e in events}


def test_fix_loop_stops_at_the_cap():
    state, _ = run(max_fix_rounds=0)
    assert state.status == "failed"
    assert "after 0 fix rounds" in state.stop_reason


def test_token_budget_stops_the_run():
    state, _ = run(token_budget=1)
    assert state.status == "stopped"


def test_budget_wrapper_counts_tokens():
    llm = BudgetedLLM(MockLLM(), token_budget=10**6)
    llm.chat("analyst", "system", "user")
    assert llm.tokens_used > 0
    llm.token_budget = 0
    try:
        llm.chat("analyst", "system", "user")
        raise AssertionError("expected BudgetExceeded")
    except BudgetExceeded:
        pass


def test_report_and_zip_are_built():
    state, _ = run()
    assert "Test runs" in state.report_markdown()
    assert len(state.to_zip()) > 500

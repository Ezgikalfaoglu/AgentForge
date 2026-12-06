"""CA-07: one warning at 80% of the token budget, a clear stop when it is used up, and correct
token counts on every agent execution.

The offline demo makes 6 model calls: analyst, architect, developer, qa, developer (fix round),
reviewer. FixedCostLLM makes every call cost exactly 60 + 40 = 100 tokens, so the budget maths in
these tests can be checked by hand.
"""
import pytest

from backend.core.llm import BudgetedLLM, BudgetExceeded, LLMInvalidOutput, LLMResponse, OfflineLLM
from backend.core.orchestrator import Orchestrator


class FixedCostLLM:
    name = "fixed-cost"

    def __init__(self, invalid_first: str | None = None):
        self.inner, self.calls, self.invalid_first = OfflineLLM(), [], invalid_first

    def chat(self, agent, system, user):
        self.calls.append(agent)
        if agent == self.invalid_first:
            self.invalid_first = None
            return LLMResponse("not json", 60, 40)
        return LLMResponse(self.inner.chat(agent, system, user).text, 60, 40)


async def run(state, settings, budget, llm=None):
    llm = llm or FixedCostLLM()
    st = await Orchestrator(state, BudgetedLLM(llm, budget), settings).run()
    return st, llm


def warnings(st):
    return [e for e in st.events if e.type == "budget_warning"]


# ---- warning --------------------------------------------------------------------------------------
async def test_no_warning_while_the_budget_is_far_away(state, settings):
    st, _ = await run(state, settings, budget=1000)  # 600 used = 60%
    assert st.session.status == "completed" and warnings(st) == []
    assert st.session.tokens_used == 600


async def test_one_warning_when_80_percent_is_reached(state, settings):
    st, llm = await run(state, settings, budget=600)  # 80% = 480, crossed by call 5 (500 tokens)
    assert st.session.status == "completed", st.session.error
    [w] = warnings(st)  # exactly one, even though call 6 is also above 80%
    assert (w.status, w.agent) == ("warning", "orchestrator")
    assert w.payload["used"] == 500 and w.payload["budget"] == 600
    assert w.payload["remaining"] == 100 and w.payload["percent"] == 83
    assert "500 of 600 tokens" in w.payload["note"]

    fix_round = next(x for x in st.executions if x.task == "Fix round 1")
    assert w.entity_ids == [fix_round.id]  # the step that crossed the line
    order = [e.type for e in st.events]
    assert order.index("budget_warning") < order.index("review_completed")  # warned while there was still time


async def test_warning_comes_at_exactly_80_percent(state, settings):
    st, _ = await run(state, settings, budget=500)  # 80% = 400 = after call 4
    [w] = warnings(st)
    assert w.payload["used"] == 400 and w.payload["percent"] == 80


# ---- budget used up -------------------------------------------------------------------------------
async def test_project_stops_with_a_clear_message_when_the_budget_is_used_up(state, settings):
    st, llm = await run(state, settings, budget=500)  # used up after call 5, so the reviewer never runs

    assert st.session.status == "failed"
    assert "token budget for this project is used up: 500 of 500 tokens" in st.session.error
    assert "TOKEN_BUDGET_QUICK" in st.session.error
    assert st.session.stop_reason == "Token budget used up."
    assert st.session.tokens_used == 500

    last = st.events[-1]
    assert last.type == "project_failed" and last.payload["reason"] == "budget"
    assert (last.payload["used"], last.payload["budget"], last.payload["failed_agent"]) == (500, 500, "reviewer")
    assert "reviewer" not in llm.calls and len(llm.calls) == 5  # no model call after the stop
    assert st.review is None and len(st.test_runs) == 2          # real work done before the stop is kept
    assert len(warnings(st)) == 1


async def test_tiny_budget_still_warns_once_and_then_stops(state, settings):
    st, llm = await run(state, settings, budget=50)  # the first call already goes over
    assert llm.calls == ["analyst"] and st.session.status == "failed"
    assert len(warnings(st)) == 1 and st.events[-1].payload["used"] == 100


# ---- token counts per execution ---------------------------------------------------------------------
async def test_every_execution_records_its_own_tokens(state, settings):
    st, _ = await run(state, settings, budget=10_000)
    model_steps = [x for x in st.executions if not x.task.startswith("Run tests")]
    test_runs = [x for x in st.executions if x.task.startswith("Run tests")]

    assert [x.agent for x in model_steps] == ["analyst", "architect", "developer", "qa", "developer", "reviewer"]
    assert all((x.tokens_in, x.tokens_out) == (60, 40) for x in model_steps)
    assert len(test_runs) == 2 and all((x.tokens_in, x.tokens_out) == (0, 0) for x in test_runs)  # pytest costs none
    assert sum(x.tokens_in + x.tokens_out for x in st.executions) == st.session.tokens_used == 600


async def test_a_retried_answer_is_counted_on_the_step_that_retried(state, settings):
    st, _ = await run(state, settings, budget=10_000, llm=FixedCostLLM(invalid_first="architect"))
    architect = next(x for x in st.executions if x.agent == "architect")
    assert (architect.attempts, architect.tokens_in, architect.tokens_out) == (2, 120, 80)
    assert sum(x.tokens_in + x.tokens_out for x in st.executions) == st.session.tokens_used == 700


async def test_tokens_of_a_failed_step_are_still_recorded(state, settings):
    llm = FixedCostLLM()
    llm.inner.data["analyst"] = {"summary": "no stories"}  # invalid on both attempts
    st, _ = await run(state, settings, budget=10_000, llm=llm)
    assert st.session.status == "failed"
    assert (st.executions[0].status, st.executions[0].tokens_in, st.executions[0].tokens_out) == ("failed", 120, 80)
    assert st.session.tokens_used == 200


# ---- BudgetedLLM on its own --------------------------------------------------------------------------
def test_budgeted_llm_counts_warns_and_stops():
    llm = BudgetedLLM(FixedCostLLM(), 250)
    assert (llm.remaining, llm.warning_reached) == (250, False)
    llm.chat("analyst", "s", "u")
    assert (llm.used_in, llm.used_out, llm.used, llm.remaining, llm.warning_reached) == (60, 40, 100, 150, False)
    llm.chat("analyst", "s", "u")
    assert (llm.used, llm.warning_reached) == (200, True)  # 200 >= 80% of 250
    llm.chat("analyst", "s", "u")                           # 200 < 250: still allowed, ends above the budget
    assert (llm.used, llm.remaining) == (300, 0)
    with pytest.raises(BudgetExceeded) as err:
        llm.chat("analyst", "s", "u")
    assert (err.value.used, err.value.budget) == (300, 250) and "300 of 250 tokens" in str(err.value)
    assert llm.used == 300  # the refused call cost nothing


def test_unusable_answers_count_towards_the_warning():
    class Broken:
        name = "broken"

        def chat(self, agent, system, user):
            raise LLMInvalidOutput("the model returned an empty answer", "", 70, 10)

    llm = BudgetedLLM(Broken(), 100)
    with pytest.raises(LLMInvalidOutput):
        llm.chat("qa", "s", "u")
    assert llm.used == 80 and llm.warning_reached


def test_a_zero_budget_never_warns_and_never_calls_the_model():
    inner = FixedCostLLM()
    llm = BudgetedLLM(inner, 0)
    assert not llm.warning_reached
    with pytest.raises(BudgetExceeded):
        llm.chat("analyst", "s", "u")
    assert inner.calls == []

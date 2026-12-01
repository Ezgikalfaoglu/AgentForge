"""Orchestrator: runs the agents in order, keeps the shared state and applies the stop rules.

Flow: Analyst -> Architect -> Developer -> QA writes tests -> run tests
      -> (failed) Developer fixes -> run tests ... up to MAX_FIX_ROUNDS -> QA review
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any, Callable

from .agents import AnalystAgent, ArchitectAgent, DeveloperAgent, QAReviewerAgent
from .agents.base import AgentOutputError
from .config import Settings, load_settings
from .llm import BudgetedLLM, BudgetExceeded, LLMClient, make_client
from .sandbox import UnsafePathError, run_tests
from .state import LogEntry, ProjectState


@dataclass
class Event:
    agent: str  # analyst | architect | developer | qa | orchestrator
    status: str  # running | done | failed | info
    message: str
    data: Any = field(default=None, repr=False)


EventHandler = Callable[[Event], None]


class Orchestrator:
    def __init__(self, settings: Settings | None = None, llm: LLMClient | None = None,
                 on_event: EventHandler | None = None):
        self.settings = settings or load_settings()
        self.llm = BudgetedLLM(llm or make_client(self.settings), self.settings.token_budget)
        self.on_event = on_event or (lambda e: None)

    def _emit(self, agent: str, status: str, message: str, data: Any = None) -> None:
        self.on_event(Event(agent, status, message, data))

    def run(self, request: str) -> ProjectState:
        state = ProjectState(request=request, llm=self.llm.name)
        log: Callable[[LogEntry], None] = state.log.append
        analyst, architect = AnalystAgent(self.llm, log), ArchitectAgent(self.llm, log)
        developer, qa = DeveloperAgent(self.llm, log), QAReviewerAgent(self.llm, log)
        start = time.perf_counter()
        step = "orchestrator"
        try:
            step = "analyst"
            self._emit(step, "running", "Writing user stories")
            state.requirements = analyst.run(request)
            self._emit(step, "done", f"{len(state.requirements.stories)} user stories", state.requirements)

            step = "architect"
            self._emit(step, "running", "Planning the design")
            state.design = architect.run(state.requirements)
            self._emit(step, "done", f"{len(state.design.files)} files planned", state.design)

            step = "developer"
            self._emit(step, "running", "Writing the code")
            state.code = developer.run(state.requirements, state.design)
            self._emit(step, "done", f"{len(state.code.files)} code files generated", state.code)

            step = "qa"
            self._emit(step, "running", "Writing unit tests")
            state.tests = qa.write_tests(state.requirements, state.design, state.code)
            self._emit(step, "info", f"{len(state.tests.files)} test file(s) written", state.tests)

            while True:
                run = run_tests(state.all_files(), state.fix_rounds, self.settings.test_timeout_s)
                state.test_runs.append(run)
                if run.ok:
                    self._emit("qa", "done", f"{run.passed}/{run.total} tests passed", run)
                    break
                self._emit("qa", "info", f"{run.failed + run.errors} tests failed in round {run.round}", run)
                if state.fix_rounds >= self.settings.max_fix_rounds:
                    state.stop_reason = f"Tests still fail after {state.fix_rounds} fix rounds."
                    self._emit("qa", "failed", state.stop_reason, run)
                    break
                state.fix_rounds += 1
                step = "developer"
                self._emit(step, "running", f"Fix round {state.fix_rounds}")
                state.code = developer.run(state.requirements, state.design, state.code, run)
                self._emit(step, "done", f"Fix round {state.fix_rounds} done", state.code)
                step = "qa"

            self._emit("qa", "running", "Reviewing the code")
            state.review = qa.review(state.requirements, state.code, state.last_run)
            self._emit("qa", "done", f"Review: {state.review.verdict}", state.review)
            state.status = "success" if state.last_run and state.last_run.ok else "failed"

        except BudgetExceeded as exc:
            state.status, state.stop_reason = "stopped", str(exc)
            self._emit("orchestrator", "failed", state.stop_reason)
        except (AgentOutputError, UnsafePathError) as exc:
            state.status, state.stop_reason = "failed", str(exc)
            self._emit(step, "failed", state.stop_reason)
        except Exception as exc:  # network errors, wrong API key ...
            state.status, state.stop_reason = "failed", f"{type(exc).__name__}: {exc}"
            self._emit(step, "failed", state.stop_reason)
        finally:
            state.tokens_used = self.llm.tokens_used
            state.seconds = round(time.perf_counter() - start, 1)
        return state

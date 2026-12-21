"""Software team orchestrator.  Owner: Berfin.

Flow:  Analyst -> Architect -> Developer -> QA writes tests -> run tests
       -> bounded fix loop: failed tests -> Developer fixes -> run tests (max 1 quick / 3 deep)
       -> Reviewer -> traceability -> app interface (web APIs only) -> package ready

App interface (optional last step): when the project is a FastAPI app and its tests passed, the
Developer writes one web page for it (static/index.html, agents/app_ui.py). The step comes after the
Reviewer, so tests, review and traceability are exactly what they were without it. It never fails the
project: if it cannot be built (budget, time, invalid answer), an app_ui_skipped event says why and the
project still completes. The benchmark turns it off (generate_app_ui = False) so its numbers do not change.

Every step is an AgentExecution and publishes ProjectEvent records. No fixed timers:
the UI only moves when a real step finishes.

Failure rules (CA-01):
- Every step has a time limit. An agent step may take two model calls (one retry on invalid
  output), and each call may wait between network retries, so its limit is
  2 x (LLM_TIMEOUT_SECONDS + the client's retry wait) plus a short grace; a test run gets
  TEST_TIMEOUT_SECONDS plus the same grace. A step that runs over is reported as failed.
- Any error ends the project as "failed" with a project_failed event and the message stored in
  session.error, so the API and the UI can show it. Nothing is reported as passed after an error.
- The state is saved after every step, so a project can be reopened at the point it reached.

Fix loop rules (CA-04): see core/fix_loop.py. Quick mode allows 1 fix round, Deep mode 3; the loop
also stops early when two fix rounds in a row end with the same failing tests. The reason is
written to session.stop_reason and sent as an event. The Reviewer always runs afterwards.

What each step received and returned (CA-08): every AgentExecution stores a shortened copy of its
input and output with secrets masked (core/preview.py), for the Agent Observatory. A failed step
keeps its input and has no output.

Budget rules (CA-07):
- Each AgentExecution records the tokens its own model calls used (also retried and unusable answers).
- When the project has used 80% of its token budget one budget_warning event is published.
- When the budget is used up the project stops as "failed" with reason "budget": the message says
  how many tokens were used, and no further model call is made.

Cancel rules (CA-03): request_cancel(session_id) or Orchestrator.cancel() stops a project.
- The step that is running is given up at once and its result is dropped; no further step starts and
  no further model call is made (the LLM wrapper refuses calls after a cancel, also a retry).
- The project ends as "cancelled" with a project_cancelled event; everything finished before the
  cancel stays in the state and is saved. A request that was already on its way to the model cannot
  be taken back; its answer is ignored and its tokens are not counted.
- A cancel that arrives after the project has ended changes nothing and returns False.
"""
from __future__ import annotations

import asyncio
import threading
import weakref
from typing import Callable

from ..agents.analyst import AnalystAgent
from ..agents.app_ui import AppUIAgent
from ..agents.architect import ArchitectAgent
from ..agents.developer import DeveloperAgent
from ..agents.qa import QAAgent
from ..agents.reviewer import ReviewerAgent
from ..config import Settings
from ..schemas.events import ProjectEvent
from ..schemas.models import AgentExecution, utcnow
from ..services.app_runner import app_ui_reason
from .events import bus
from .fix_loop import failing_tests, next_stop
from .llm import MAX_CALL_WAIT_SECONDS, BudgetedLLM, BudgetExceeded
from .preview import known_secrets, preview
from .sandbox import run_tests
from .state import ProjectState
from .traceability import build_traceability


class StepTimeout(RuntimeError):
    """A step did not finish inside its time limit."""


class Cancelled(Exception):
    """The user cancelled the project (CA-03)."""


CANCEL_MESSAGE = "Cancelled by the user."
CANCELLED_STEP_MESSAGE = "Cancelled by the user before this step finished."

# Orchestrators that can still be cancelled, by session id. Weak: one that is never run just disappears.
_active: "weakref.WeakValueDictionary[str, Orchestrator]" = weakref.WeakValueDictionary()


def request_cancel(session_id: str) -> bool:
    """Asks the running project with this id to stop. For the API route (POST /projects/{id}/cancel).

    Returns True when the project was running (or about to run) and will now end as "cancelled",
    False when there is nothing to cancel: unknown id, or the project has already ended.
    Safe to call from any thread and more than once."""
    orch = _active.get(session_id)
    return orch.cancel() if orch is not None else False


class Orchestrator:
    system = "multi_agent"       # benchmark label; the single-agent baseline overrides it
    tests_run_by = "qa"          # agent name recorded on test-run steps
    fixes_written_by = "developer"
    output_attempts = 2          # BaseAgent: first answer + one retry on invalid output
    retry_wait_seconds = MAX_CALL_WAIT_SECONDS  # most time one model call waits (network retries + rate limit)
    step_grace_seconds = 5.0     # added to every step limit for our own (non-model) work
    generate_app_ui = True       # write a web page for web APIs after the review; off in the benchmark

    def __init__(self, state: ProjectState, llm: BudgetedLLM, settings: Settings,
                 save: Callable[[ProjectState], None] | None = None):
        self.state, self.llm, self.settings = state, llm, settings
        self._save_fn = save or (lambda s: None)
        self._budget_warned = False
        self._secrets = known_secrets(settings)
        self._cancel_requested = threading.Event()  # set from any thread
        self._cancel_wake = asyncio.Event()         # wakes the step that is waiting, on the event loop
        self._loop: asyncio.AbstractEventLoop | None = None
        self._ended = False
        self._make_agents(llm)
        _active[state.session.id] = self

    # ---- cancel (CA-03) -----------------------------------------------------------------
    @property
    def cancel_requested(self) -> bool:
        return self._cancel_requested.is_set()

    def cancel(self) -> bool:
        """Stops the project. True if it will now end as cancelled, False if it has already ended."""
        if self._ended:
            return False
        self._cancel_requested.set()
        self.llm.stop()
        loop = self._loop
        if loop is not None and not loop.is_closed():
            loop.call_soon_threadsafe(self._cancel_wake.set)
        return True

    def _stop_if_cancelled(self) -> None:
        if self.cancel_requested:
            raise Cancelled()

    async def _work(self, fn, args, limit: float):
        """Runs fn in a worker thread and waits for the first of: its result, the time limit, a cancel.
        The thread cannot be killed, but its result is dropped after a timeout or a cancel: only the
        orchestrator writes to the state, so a late answer can never change an ended project."""
        work = asyncio.ensure_future(asyncio.to_thread(fn, *args))
        wake = asyncio.ensure_future(self._cancel_wake.wait())
        try:
            done, _ = await asyncio.wait({work, wake}, timeout=limit, return_when=asyncio.FIRST_COMPLETED)
        finally:
            wake.cancel()
        if work in done:
            if work.exception() is None:
                return work.result()
            if self.cancel_requested:  # the step failed because the cancel closed the model client
                raise Cancelled()
            raise work.exception()
        work.cancel()
        if self.cancel_requested:
            raise Cancelled()
        raise asyncio.TimeoutError

    def _make_agents(self, llm: BudgetedLLM) -> None:
        self.analyst = AnalystAgent(llm)
        self.architect = ArchitectAgent(llm)
        self.developer = DeveloperAgent(llm)
        self.qa = QAAgent(llm)
        self.reviewer = ReviewerAgent(llm)
        self.app_ui = AppUIAgent(llm)

    # ---- events -------------------------------------------------------------------------
    def emit(self, type_: str, agent: str | None = None, status: str = "info", entity_ids=(), **payload) -> None:
        ev = ProjectEvent(session_id=self.state.session.id, type=type_, agent=agent, status=status,
                          entity_ids=list(entity_ids), payload=payload)
        self.state.events.append(ev)
        bus.publish(ev)

    def save(self, state: ProjectState | None = None) -> None:
        self.state.session.tokens_used = self.llm.used
        self.state.session.updated_at = utcnow()
        self._save_fn(state or self.state)

    def agent_timeout(self) -> float:
        per_call = self.settings.llm_timeout_seconds + self.retry_wait_seconds
        return per_call * self.output_attempts + self.step_grace_seconds

    def test_timeout(self) -> float:
        return self.settings.test_timeout_seconds + self.step_grace_seconds

    async def step(self, agent: str, task: str, owner, fn, *args, timeout: float | None = None,
                   received: dict | None = None):
        """Runs one step. `received` describes the input of a step that is not a model call (a test
        run); for agent steps the input is the payload the agent sent to the model."""
        self._stop_if_cancelled()  # a cancelled project starts no further step
        limit = self.agent_timeout() if timeout is None else timeout
        if owner is not None:
            owner.last_input = None
        x = AgentExecution(id=f"X{len(self.state.executions) + 1}", agent=agent, task=task)
        self.state.executions.append(x)
        self.emit("agent_started", agent, "running", [x.id], task=task)
        before_in, before_out = self.llm.used_in, self.llm.used_out
        try:
            result = await self._work(fn, args, limit)
            x.status = "done"
            x.output = preview(result, self._secrets)
            return result
        except asyncio.TimeoutError:
            x.status = "failed"
            x.error = f"{agent} did not finish \"{task}\" within {limit:g} seconds."
            raise StepTimeout(x.error) from None
        except Cancelled:
            x.status, x.error = "failed", CANCELLED_STEP_MESSAGE
            raise
        except Exception as exc:
            x.status, x.error = "failed", str(exc)
            raise
        finally:
            x.finished_at = utcnow()
            x.input = preview(received if received is not None else getattr(owner, "last_input", None), self._secrets)
            x.tokens_in = self.llm.used_in - before_in
            x.tokens_out = self.llm.used_out - before_out
            x.attempts = getattr(owner, "last_attempts", 1) or 1
            notes = []
            if x.attempts > 1:
                notes.append("Output was invalid on the first attempt and was retried once.")
            repairs = getattr(owner, "last_repairs", 0) or 0
            if repairs and x.status == "done":
                notes.append(f"{repairs} stray item(s) between the objects of a list were removed from the answer.")
            x.note = " ".join(notes) or None
            self.emit("agent_finished", agent, "done" if x.status == "done" else "error", [x.id], task=task)
            self._warn_if_budget_is_low(x)

    def _warn_if_budget_is_low(self, execution: AgentExecution) -> None:
        if self._budget_warned or not self.llm.warning_reached:
            return
        self._budget_warned = True
        used, budget = self.llm.used, self.llm.budget
        self.emit("budget_warning", "orchestrator", "warning", [execution.id], used=used, budget=budget,
                  remaining=self.llm.remaining, percent=round(100 * used / budget),
                  note=f"{used} of {budget} tokens are used. The project stops when the budget is used up.")

    # ---- pipeline -----------------------------------------------------------------------
    async def run(self) -> ProjectState:
        st = self.state
        self._loop = asyncio.get_running_loop()
        if self.cancel_requested:  # cancelled between "queued" and the first step
            self._cancel_wake.set()
        st.session.status = "running"
        self.emit("project_started", "orchestrator", "running", description=st.session.request.description,
                  mode=st.session.request.mode, run_label=st.session.run_label, system=self.system)
        try:
            self.save(st)
            await self._pipeline()
            self._stop_if_cancelled()  # a cancel that was accepted always ends the project as cancelled
            st.session.status = "completed"
            self.emit("package_ready", "orchestrator", "done", [f.path for f in st.code.files])
            self.emit("project_completed", "orchestrator", "done", tests_ok=bool(st.last_run and st.last_run.ok),
                      verdict=st.review.verdict if st.review else None)
        except Cancelled:
            self._cancelled()
        except BudgetExceeded as exc:
            st.session.stop_reason = "Token budget used up."
            self._fail(str(exc), reason="budget", used=exc.used, budget=exc.budget)
        except StepTimeout as exc:
            self._fail(str(exc), reason="timeout")
        except Exception as exc:  # noqa: BLE001 - every failure is reported, never hidden
            self._fail(f"{type(exc).__name__}: {exc}", reason="error")
        finally:
            try:
                self.save(st)
            except Exception as exc:  # noqa: BLE001 - a broken database must not hide the run's outcome
                if st.session.status != "failed":
                    self._fail(f"Could not save the project: {type(exc).__name__}: {exc}", reason="save")
            self._ended = True
            if _active.get(st.session.id) is self:
                del _active[st.session.id]
        return st

    def _cancelled(self) -> None:
        st = self.state
        st.session.status, st.session.stop_reason = "cancelled", CANCEL_MESSAGE
        stopped = next((x for x in reversed(st.executions) if x.error == CANCELLED_STEP_MESSAGE), None)
        self.emit("project_cancelled", "orchestrator", "warning", [stopped.id] if stopped else [],
                  note=CANCEL_MESSAGE, interrupted_agent=stopped.agent if stopped else None,
                  interrupted_task=stopped.task if stopped else None,
                  completed_steps=sum(1 for x in st.executions if x.status == "done"))

    async def _pipeline(self) -> None:
        await self._requirements()
        await self._design()
        await self._code()
        await self._tests()
        await self._test_and_fix()
        await self._review()
        if self.generate_app_ui:
            await self._app_interface()

    def _fail(self, message: str, reason: str, **details) -> None:
        st = self.state
        st.session.status, st.session.error = "failed", message
        failed = next((x for x in reversed(st.executions) if x.status == "failed"), None)
        self.emit("project_failed", "orchestrator", "error", [failed.id] if failed else [],
                  error=message, reason=reason, failed_agent=failed.agent if failed else None, **details)

    async def _requirements(self) -> None:
        req = await self.step("analyst", "Write user stories and acceptance criteria", self.analyst,
                              self.analyst.run, self.state.session.request)
        self.state.requirements = req
        self.emit("requirements_created", "analyst", "done", [s.id for s in req.stories], summary=req.summary)
        for s in req.stories:
            self.emit("story_created", "analyst", "done", [s.id], story=s.story,
                      criteria=[c.model_dump() for c in s.acceptance_criteria])
        self.save(self.state)

    async def _design(self) -> None:
        design = await self.step("architect", "Plan components, files and interfaces", self.architect,
                                 self.architect.run, self.state.requirements)
        self.state.design = design
        self.emit("design_created", "architect", "done", [f.path for f in design.files],
                  components=design.components, interfaces=design.interfaces)
        for f in design.files:
            self.emit("file_planned", "architect", "done", [f.path, *f.stories], purpose=f.purpose)
        self.save(self.state)

    async def _code(self) -> None:
        code = await self.step("developer", "Write the code", self.developer, self.developer.run,
                               self.state.requirements, self.state.design)
        self.state.code = code
        self.state.code_history.append(code)
        self.emit("code_generated", "developer", "done", [f.path for f in code.files], version=1, notes=code.notes)
        self.save(self.state)

    async def _tests(self) -> None:
        st = self.state
        tests = await self.step("qa", "Write unit tests", self.qa, self.qa.write_tests,
                                st.requirements, st.design, st.code)
        st.tests = tests
        st.traceability = build_traceability(st)
        self.emit("tests_written", "qa", "done", [f.path for f in tests.files],
                  tests=[c.test for c in tests.coverage])
        self.save(st)

    async def _run_tests(self) -> None:
        st = self.state
        run_id = f"R{len(st.test_runs) + 1}"
        run = await self.step(self.tests_run_by, f"Run tests (round {st.fix_rounds})", None, run_tests,
                              st.all_files(), run_id,
                              st.fix_rounds, self.settings.test_timeout_seconds, timeout=self.test_timeout(),
                              received={"files": sorted(st.all_files()), "run_id": run_id, "round": st.fix_rounds,
                                        "timeout_seconds": self.settings.test_timeout_seconds})
        st.test_runs.append(run)
        st.traceability = build_traceability(st)
        self.emit("test_run_completed", self.tests_run_by, "done" if run.ok else "warning", [run.id], round=run.round,
                  passed=run.passed, failed=run.failed, errors=run.errors, ok=run.ok,
                  results=[r.model_dump() for r in run.results])
        self.emit("traceability_updated", self.tests_run_by, "done", [t.story_id for t in st.traceability],
                  stories={t.story_id: t.status for t in st.traceability})
        self.save(st)

    async def _test_and_fix(self) -> None:
        st = self.state
        limit = self.settings.max_fix_rounds(st.session.request.mode)
        await self._run_tests()
        while not st.last_run.ok:
            stop = next_stop(st.test_runs, st.fix_rounds, limit)
            if stop:
                st.session.stop_reason = stop.message
                self.emit("test_run_completed", "orchestrator", "warning", [st.last_run.id],
                          note=stop.message, stop_code=stop.code, round=st.last_run.round, ok=False,
                          fix_rounds=st.fix_rounds, failing=sorted(failing_tests(st.last_run)))
                self.save(st)
                return
            st.fix_rounds += 1
            self.emit("fix_round_started", "orchestrator", "running", [st.last_run.id], round=st.fix_rounds,
                      failing=[r.name for r in st.last_run.results if r.outcome in ("failed", "error")])
            code = await self._fix_code()
            st.code = code
            st.code_history.append(code)
            self.emit("code_generated", self.fixes_written_by, "done", [f.path for f in code.files],
                      version=len(st.code_history), notes=code.notes)
            self.save(st)
            await self._run_tests()

    async def _fix_code(self):
        """One fix round: the failing tests go to the Developer, who returns all code files again."""
        st = self.state
        return await self.step("developer", f"Fix round {st.fix_rounds}", self.developer, self.developer.run,
                               st.requirements, st.design, st.code, st.last_run)

    async def _review(self) -> None:
        st = self.state
        review = await self.step("reviewer", "Review the final code", self.reviewer, self.reviewer.review,
                                 st.requirements, st.code, st.last_run)
        st.review = review
        self.emit("review_completed", "reviewer", "done" if review.verdict == "approve" else "warning",
                  verdict=review.verdict, comments=review.comments, security_notes=review.security_notes)
        self.save(st)

    async def _app_interface(self) -> None:
        """Optional: one web page for a tested web API. Never fails the project (see the module docstring)."""
        st = self.state
        reason = app_ui_reason(st)
        if reason:
            self.emit("app_ui_skipped", "developer", "info", reason=reason)
            return
        try:
            ui = await self.step("developer", "Write the app interface", self.app_ui, self.app_ui.run,
                                 st.session.request, st.requirements, st.design, st.code)
        except Cancelled:
            raise
        except Exception as exc:  # noqa: BLE001 - the interface is extra; the tested delivery stands without it
            reason = str(exc) if not isinstance(exc, BudgetExceeded) else "The token budget was used up before the interface."
            self.emit("app_ui_skipped", "developer", "warning", reason=f"The app interface could not be built: {reason}")
            self.save(st)
            return
        st.app_ui = ui
        self.emit("app_ui_created", "developer", "done", [f.path for f in ui.files], notes=ui.notes)
        self.save(st)

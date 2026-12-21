"""Single-agent baseline.  Owner: Berfin.

One agent with one prompt (prompts/baseline.md) writes the code and the tests in a single answer.
It is used only by the Benchmark Lab, to compare against the multi-agent team.

The baseline is a subclass of the team's Orchestrator on purpose: the sandbox, the time limits,
the token counting, the budget stop and the fix loop rules are not copied, they are the same code.

Kept equal to the team (docs/architecture/evaluation.md has the full list):
- request text, model, temperature, output limit, token budget for the project
- the test sandbox and its time limit
- the fix loop: same round limit, same early stop, same failing-test feedback to the code writer
- the tests are frozen after the first answer: a fix answer can change code files only
- one retry when an answer is not valid JSON

Not equal, by design:
- model calls: 1 + fix rounds (the team: 5 + fix rounds)
- the tests are written in the same answer as the code, by the same agent
- no user stories, no design, no coverage map, no review. `requirements`, `design`, `review` and
  `traceability` stay empty in the returned state, so criteria metrics are None for the baseline
  until RK-09 defines how to map its tests to criteria.
"""
from __future__ import annotations

from typing import Callable

from ..agents.base import BaseAgent, fence
from ..config import Settings
from ..core.llm import BudgetedLLM
from ..core.orchestrator import Orchestrator
from ..core.state import ProjectState, in_tests_folder
from pydantic import Field, model_validator

from ..schemas.models import CodeBundle, ProjectRequest, SourceFile, TestBundle, TestRun

SYSTEM = "single_agent"


class BaselineAnswer(CodeBundle):
    """One answer of the single agent. The prompt asks for everything in "files", but the model
    sometimes puts its tests in a separate "tests" list. That is accepted too, so the baseline never
    loses its tests over the shape of the answer."""

    tests: list[SourceFile] = Field(default_factory=list)

    @model_validator(mode="after")
    def has_code(self):
        # Part of validation, so an answer without code gets the same single retry as any invalid answer.
        if not any(not is_test_file(f.path) for f in self.files):
            raise ValueError('The answer has no code files, only tests. Put the application code in "files" '
                             "with paths in the project root (for example app.py).")
        return self

    def all_files(self) -> CodeBundle:
        moved = [SourceFile(path=f.path if in_tests_folder(f.path) else "tests/" + f.path.replace("\\", "/").split("/")[-1],
                            content=f.content) for f in self.tests]
        return CodeBundle(files=[*self.files, *moved], notes=self.notes)


def is_test_file(path: str) -> bool:
    """In tests/, or a file whose name pytest would collect (test_*.py, *_test.py) or conftest.py."""
    name = path.replace("\\", "/").split("/")[-1].lower()
    return in_tests_folder(path) or name.startswith("test_") or name.endswith("_test.py") or name == "conftest.py"


def split_answer(bundle: CodeBundle) -> tuple[list[SourceFile], list[SourceFile]]:
    """Splits one answer into code files and test files. Tests always end up in tests/ (a test file
    left in the project root is moved there), exactly where the team's QA Engineer puts them."""
    code, tests = [], []
    for f in bundle.files:
        if not is_test_file(f.path):
            code.append(f)
        elif in_tests_folder(f.path):
            tests.append(f)
        else:
            tests.append(SourceFile(path="tests/" + f.path.replace("\\", "/").split("/")[-1], content=f.content))
    return code, tests


class BaselineAgent(BaseAgent):
    name = "baseline"
    prompt_file = "baseline.md"
    output_model = BaselineAnswer

    def write(self, request: ProjectRequest) -> CodeBundle:
        return self.call({"request": fence(request.description), "language": request.language}).all_files()

    def fix(self, request: ProjectRequest, previous: CodeBundle, failed_run: TestRun) -> CodeBundle:
        """Same feedback as the team's Developer gets: the failing tests and the pytest output."""
        return self.call({
            "request": fence(request.description),
            "language": request.language,
            "previous_code": previous.model_dump(mode="json"),
            "FAILED TESTS": {
                "round": failed_run.round,
                "failing": [r.model_dump() for r in failed_run.results if r.outcome in ("failed", "error")],
                "pytest_output": failed_run.output[-3000:],
                "instruction": "Fix the code so that these tests pass. Do not change the tests. Return all code files.",
            },
        }).all_files()


class SingleAgentBaseline(Orchestrator):
    system = SYSTEM
    tests_run_by = "baseline"
    fixes_written_by = "baseline"
    generate_app_ui = False

    def _make_agents(self, llm: BudgetedLLM) -> None:
        self.agent = BaselineAgent(llm)

    async def _pipeline(self) -> None:
        await self._write_code_and_tests()
        await self._test_and_fix()

    async def _write_code_and_tests(self) -> None:
        st = self.state
        answer = await self.step("baseline", "Write the code and the tests", self.agent, self.agent.write,
                                 st.session.request)
        code, tests = split_answer(answer)
        st.code = CodeBundle(files=code, notes=answer.notes)
        st.code_history.append(st.code)
        self.emit("code_generated", "baseline", "done", [f.path for f in code], version=1, notes=answer.notes)
        if tests:  # no tests is a valid (bad) answer: the test run then reports that nothing ran
            st.tests = TestBundle(files=tests)
            self.emit("tests_written", "baseline", "done", [f.path for f in tests], tests=[])
        self.save(st)

    async def _fix_code(self) -> CodeBundle:
        st = self.state
        answer = await self.step("baseline", f"Fix round {st.fix_rounds}", self.agent, self.agent.fix,
                                 st.session.request, st.code, st.last_run)
        code, _ignored_tests = split_answer(answer)  # the tests are frozen: only code may change
        return CodeBundle(files=code, notes=answer.notes)


async def run_baseline(state: ProjectState, llm: BudgetedLLM, settings: Settings,
                       save: Callable[[ProjectState], None] | None = None) -> ProjectState:
    """Runs the single-agent baseline for the request in `state`. Give it the same kind of
    BudgetedLLM (same model, same budget) and the same settings as the team run it is compared with."""
    return await SingleAgentBaseline(state, llm, settings, save=save).run()


def is_baseline(state: ProjectState) -> bool:
    """True when the state was produced by the single-agent baseline (its project_started event says so)."""
    return any(e.type == "project_started" and e.payload.get("system") == SYSTEM for e in state.events)

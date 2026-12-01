"""Developer agent: design -> source code. In the fix loop it also gets the failed test output."""
from __future__ import annotations

from ..schemas import CodeBundle, Design, Requirements, TestRun
from .base import Agent, as_json


class DeveloperAgent(Agent):
    def run(self, requirements: Requirements, design: Design,
            previous: CodeBundle | None = None, failed_run: TestRun | None = None) -> CodeBundle:
        parts = [f"Requirements (JSON):\n{as_json(requirements)}", f"Design (JSON):\n{as_json(design)}"]
        if previous is not None and failed_run is not None:
            parts.append(f"Your previous code (JSON):\n{as_json(previous)}")
            parts.append(f"FAILED TESTS (pytest output, round {failed_run.round}):\n{failed_run.output}")
            parts.append("Fix the code so that these tests pass. Do not change the tests. Return all code files.")
        return self.ask("developer", "\n\n".join(parts), CodeBundle)

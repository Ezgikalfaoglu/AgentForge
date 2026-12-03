"""Developer agent: design -> source code. In the fix loop it also gets the failed test output.
Owner: Eda.

TODO(eda, RK-02): refuse a bundle that contains test files or paths outside the design, and
report which planned files are missing.
"""
from __future__ import annotations

from ..schemas.models import CodeBundle, Design, Requirements, TestRun
from .base import BaseAgent, as_payload


class DeveloperAgent(BaseAgent):
    name = "developer"
    prompt_file = "developer.md"
    output_model = CodeBundle

    def run(self, requirements: Requirements, design: Design,
            previous: CodeBundle | None = None, failed_run: TestRun | None = None) -> CodeBundle:
        payload: dict = {"requirements": as_payload(requirements), "design": as_payload(design)}
        if previous is not None and failed_run is not None:
            payload["previous_code"] = as_payload(previous)
            payload["FAILED TESTS"] = {
                "round": failed_run.round,
                "failing": [r.model_dump() for r in failed_run.results if r.outcome in ("failed", "error")],
                "pytest_output": failed_run.output[-3000:],
                "instruction": "Fix the code so that these tests pass. Do not change the tests. Return all code files.",
            }
        bundle: CodeBundle = self.call(payload)
        # Code may never live in tests/, so the developer can never edit the QA tests.
        bundle.files = [f for f in bundle.files if not f.path.replace("\\", "/").startswith("tests/")]
        return bundle

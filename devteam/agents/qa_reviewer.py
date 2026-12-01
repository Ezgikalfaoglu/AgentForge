"""QA & Review agent: writes the unit tests and reviews the final code."""
from __future__ import annotations

from ..schemas import CodeBundle, Design, Requirements, Review, TestBundle, TestRun
from .base import Agent, as_json


class QAReviewerAgent(Agent):
    def write_tests(self, requirements: Requirements, design: Design, code: CodeBundle) -> TestBundle:
        message = "\n\n".join([
            f"Requirements (JSON):\n{as_json(requirements)}",
            f"Design (JSON):\n{as_json(design)}",
            f"Code (JSON):\n{as_json(code)}",
        ])
        tests = self.ask("qa_tests", message, TestBundle)
        # Tests may only live in the tests/ folder, so they can never overwrite application code.
        for f in tests.files:
            name = f.path.replace("\\", "/").split("/")[-1]
            f.path = f"tests/{name if name.startswith('test_') else 'test_' + name}"
        return tests

    def review(self, requirements: Requirements, code: CodeBundle, last_run: TestRun) -> Review:
        message = "\n\n".join([
            f"Requirements (JSON):\n{as_json(requirements)}",
            f"Code (JSON):\n{as_json(code)}",
            f"Last test run: passed={last_run.passed}, failed={last_run.failed}, errors={last_run.errors}\n{last_run.output[-2000:]}",
        ])
        return self.ask("qa_review", message, Review)

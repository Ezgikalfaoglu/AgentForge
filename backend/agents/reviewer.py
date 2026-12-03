"""Reviewer agent: reviews the final code against the requirements and the last test run.  Owner: Azra.

TODO(azra, GA-06): pass the static safety findings (Eda, RK-05) into the review input, and force
"changes_requested" in code when the last test run failed, whatever the model says.
"""
from __future__ import annotations

from ..schemas.models import CodeBundle, Requirements, Review, TestRun
from .base import BaseAgent, as_payload


class ReviewerAgent(BaseAgent):
    name = "reviewer"
    prompt_file = "qa_review.md"
    output_model = Review

    def review(self, requirements: Requirements, code: CodeBundle, last_run: TestRun | None) -> Review:
        run = None
        if last_run:
            run = {"passed": last_run.passed, "failed": last_run.failed, "errors": last_run.errors,
                   "output": last_run.output[-2000:]}
        return self.call({"requirements": as_payload(requirements), "code": as_payload(code), "last_test_run": run})

"""Reviewer agent: reviews final code against requirements and tests.

Owner: Azra
Task: GA-06

Static safety findings integration depends on RK-05.
"""

from __future__ import annotations

from typing import Self

from pydantic import model_validator

from ..schemas.models import (
    CodeBundle,
    Requirements,
    Review,
    TestRun,
)
from .base import BaseAgent, as_payload


class ValidatedReview(Review):
    """Reviewer-specific output validation."""

    @model_validator(mode="after")
    def validate_review(self) -> Self:

        # The reviewer must provide 2 to 5 comments.
        if not 2 <= len(self.comments) <= 5:
            raise ValueError("Review must contain between 2 and 5 comments.")

        # Comments must contain meaningful text.
        if any(not comment.strip() for comment in self.comments):
            raise ValueError("Review comments must not be empty.")

        # Security findings must not contain empty entries.
        if any(not note.strip() for note in self.security_notes):
            raise ValueError("Security notes must not contain empty entries.")

        return self


class ReviewerAgent(BaseAgent):
    name = "reviewer"
    prompt_file = "qa_review.md"
    output_model = Review

    def review(
        self,
        requirements: Requirements,
        code: CodeBundle,
        last_run: TestRun | None,
    ) -> Review:

        run = None

        if last_run is not None:
            run = {
                "id": last_run.id,
                "round": last_run.round,
                "passed": last_run.passed,
                "failed": last_run.failed,
                "errors": last_run.errors,
                "ok": last_run.ok,
                "output": last_run.output[-2000:],
            }

        # Generate and validate the LLM review.
        result = self.call(
            {
                "requirements": as_payload(requirements),
                "code": as_payload(code),
                "last_test_run": run,
            },
            output_model=ValidatedReview,
        )

        # Determine whether the test run permits approval.
        blocking_reasons = []

        if last_run is None:
            blocking_reasons.append("No test run has been recorded.")

        else:
            if last_run.failed > 0:
                blocking_reasons.append(
                    f"The latest test run contains {last_run.failed} failed tests."
                )

            if last_run.errors > 0:
                blocking_reasons.append(
                    f"The latest test run contains {last_run.errors} errors."
                )

            if last_run.passed <= 0:
                blocking_reasons.append("No passing tests were recorded.")

            if not last_run.ok:
                blocking_reasons.append("The latest test run was not successful.")

        # A failed or missing test run cannot be approved,
        # regardless of the LLM verdict.
        if blocking_reasons:
            comments = [
                "Approval blocked: " + " ".join(blocking_reasons),
                (
                    "Resolve the test problems and rerun "
                    "the tests before requesting approval."
                ),
            ]

            # Preserve useful model observations without
            # exceeding the five-comment limit.
            if result.verdict == "changes_requested":
                comments.extend(result.comments[:3])

            result = result.model_copy(
                update={
                    "verdict": "changes_requested",
                    "comments": comments,
                }
            )

        # Return the unchanged shared data contract.
        return Review.model_validate(result.model_dump())

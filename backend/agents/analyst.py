
"""Requirements Analyst agent: request -> user stories + testable acceptance criteria.
Owner: Azra.
"""

from __future__ import annotations

from typing import Self

from pydantic import model_validator

from ..schemas.models import ProjectRequest, Requirements
from .base import BaseAgent, fence


INTERFACE_MARKER = (
    "Required interface (file and function names must match exactly):"
)


class AnalystRequirements(Requirements):
    """Analyst-specific validation without changing shared contracts."""

    @model_validator(mode="after")
    def validate_requirements(self) -> Self:
        if not self.summary.strip():
            raise ValueError("Requirements summary cannot be empty.")

        if not 3 <= len(self.stories) <= 7:
            raise ValueError(
                "Requirements must contain between 3 and 7 user stories."
            )

        for story_index, story in enumerate(self.stories, start=1):
            expected_story_id = f"US-{story_index}"

            if story.id != expected_story_id:
                raise ValueError(
                    f"Invalid story id: {story.id}. "
                    f"Expected {expected_story_id}."
                )

            if not story.story.strip():
                raise ValueError(
                    f"{story.id}: user story cannot be empty."
                )

            for criterion_index, criterion in enumerate(
                story.acceptance_criteria, start=1
            ):
                expected_criterion_id = (
                    f"{story.id}.{criterion_index}"
                )

                if criterion.id != expected_criterion_id:
                    raise ValueError(
                        f"Invalid criterion id: {criterion.id}. "
                        f"Expected {expected_criterion_id}."
                    )

                if not criterion.text.strip():
                    raise ValueError(
                        f"{criterion.id}: acceptance criterion "
                        "cannot be empty."
                    )

        return self


class AnalystAgent(BaseAgent):
    name = "analyst"
    prompt_file = "analyst.md"
    output_model = Requirements

    def run(self, request: ProjectRequest) -> Requirements:
        out = self.call(
            {
                "request": fence(request.description),
                "mode": request.mode,
                "language": request.language,
            },
            output_model=AnalystRequirements,
        )

        result = Requirements.model_validate(out.model_dump())

        description = request.description or ""
        marker_index = description.find(INTERFACE_MARKER)
        if marker_index < 0:
            return result

        # The marked contract is specification data. Preserve it byte for byte
        # (within the request string) and never interpret its contents here.
        interface_section = description[marker_index:]
        if not any(
            interface_section in assumption
            for assumption in result.assumptions
        ):
            result.assumptions.append(interface_section)

        return result


"""Architect agent: user stories -> components, file plan, interfaces.

Owner: Azra
Task: GA-03
"""

from __future__ import annotations

import re
from typing import Self

from pydantic import model_validator

from ..schemas.models import Design, Requirements
from .base import BaseAgent, as_payload


def create_design_validator(requirements: Requirements) -> type[Design]:
    """Create an Architect-specific validator for the current requirements."""

    required_story_ids = {
        story.id for story in requirements.stories
    }

    class ValidatedDesign(Design):

        @model_validator(mode="after")
        def validate_plan(self) -> Self:

            paths = [file.path for file in self.files]

            # File paths must be unique.
            if len(paths) != len(set(paths)):
                raise ValueError(
                    "Design contains duplicate file paths."
                )

            # Exactly one Python test file is required.
            test_files = [
                file
                for file in self.files
                if file.path.startswith("tests/")
            ]

            if len(test_files) != 1:
                raise ValueError(
                    "Design must contain exactly one "
                    "test file in tests/."
                )

            if not test_files[0].path.endswith(".py"):
                raise ValueError(
                    "The planned test file must be a Python file."
                )

            # Only application files implement user stories.
            application_files = [
                file
                for file in self.files
                if not file.path.startswith("tests/")
            ]

            # Application file count must be between 2 and 4.
            if not 2 <= len(application_files) <= 4:
                raise ValueError(
                    "Design must contain between 2 and 4 "
                    "application code files, excluding the test file."
                )

            implemented_story_ids = {
                story_id
                for file in application_files
                for story_id in file.stories
            }

            # Reject story ids that do not exist.
            planned_story_ids = {
                story_id
                for file in self.files
                for story_id in file.stories
            }

            unknown_story_ids = (
                planned_story_ids - required_story_ids
            )

            if unknown_story_ids:
                raise ValueError(
                    "Design references unknown user stories: "
                    + ", ".join(sorted(unknown_story_ids))
                )

            # Every required story must be implemented.
            missing_story_ids = (
                required_story_ids - implemented_story_ids
            )

            if missing_story_ids:
                raise ValueError(
                    "User stories without an application file: "
                    + ", ".join(sorted(missing_story_ids))
                )

            # Look for explicitly described in-memory state.
            design_text = " ".join(
                [
                    requirements.summary,
                    *requirements.assumptions,
                    *self.components,
                    self.notes,
                    *self.interfaces,
                    *[
                        file.purpose
                        for file in self.files
                    ],
                ]
            ).lower()

            # Normalize common Unicode hyphens.
            design_text = (
                design_text
                .replace("\u2011", "-")
                .replace("\u2013", "-")
                .replace("\u2010", "-")
            )

            memory_markers = (
                "in-memory",
                "in memory",
                "memory storage",
                "memory state",
                "memory store",
                "global state",
                "global dictionary",
                "global list",
            )

            # Remove explicit negative memory-state expressions.
            # A stateless application does not require reset().
            for marker in memory_markers:
                design_text = re.sub(
                    r"\b(?:no|without)\s+"
                    + re.escape(marker)
                    + r"\b",
                    "",
                    design_text,
                )

            uses_memory_state = any(
                marker in design_text
                for marker in memory_markers
            )

            # Stateful applications need a reset interface.
            if uses_memory_state:
                has_reset = any(
                    re.search(r"\breset\s*\(\s*\)", interface)
                    for interface in self.interfaces
                )

                if not has_reset:
                    raise ValueError(
                        "In-memory state requires a reset() "
                        "function in the interfaces list."
                    )

            return self

    return ValidatedDesign


class ArchitectAgent(BaseAgent):
    name = "architect"
    prompt_file = "architect.md"
    output_model = Design

    def run(self, requirements: Requirements) -> Design:

        validation_model = create_design_validator(
            requirements
        )

        out = self.call(
            {
                "requirements": as_payload(requirements)
            },
            output_model=validation_model,
        )

        return Design.model_validate(out.model_dump())

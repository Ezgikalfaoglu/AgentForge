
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


INTERFACE_MARKER = (
    "Required interface (file and function names must match exactly):"
)


def _required_root_python_files(requirements: Requirements) -> set[str]:
    """Return only file paths explicitly declared at the project root.

    Required function signatures and module-level reset placement remain
    prompt-enforced; they are not fully validated programmatically.
    """
    paths: set[str] = set()
    declaration = re.compile(
        r"(?im)^\s*File:\s*`([A-Za-z0-9_.-]+\.py)`\s+"
        r"in the project root\.\s*$"
    )
    for assumption in requirements.assumptions:
        marker_index = assumption.find(INTERFACE_MARKER)
        if marker_index < 0:
            continue
        contract = assumption[marker_index + len(INTERFACE_MARKER):]
        paths.update(match.group(1) for match in declaration.finditer(contract))
    return paths


def create_design_validator(requirements: Requirements) -> type[Design]:
    """Create an Architect-specific validator for the current requirements."""

    required_story_ids = {
        story.id for story in requirements.stories
    }
    required_files = _required_root_python_files(requirements)

    class ValidatedDesign(Design):

        @model_validator(mode="after")
        def validate_plan(self) -> Self:

            paths = [file.path for file in self.files]

            missing_required_files = required_files - set(paths)
            if missing_required_files:
                raise ValueError(
                    "Design is missing explicitly required application file(s): "
                    + ", ".join(sorted(missing_required_files))
                )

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
            )

            shared_state_markers = (
                "global state",
                "global dictionary",
                "global list",
                "global storage",
                "shared state",
                "shared mutable state",
                "shared storage",
                "shared in-memory",
                "module-level state",
                "module-level storage",
                "module-level dictionary",
                "module-level list",
                "class-level state",
                "class-level mutable state",
                "class-level storage",
                "class-level dictionary",
                "class-level list",
                "class variables",
            )

            instance_state_markers = (
                "instance state",
                "instance-level state",
                "instance-specific state",
                "per-instance state",
                "per-instance",
                "instance attributes",
                "instance variables",
                "each instance",
                "each object",
                "fresh instance",
                "new instance",
                "object-specific state",
            )

            # Remove explicitly negated state descriptions.
            for marker in (
                *memory_markers,
                *shared_state_markers,
                *instance_state_markers,
            ):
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

            uses_shared_state = any(
                marker in design_text
                for marker in shared_state_markers
            )

            uses_instance_state = any(
                marker in design_text
                for marker in instance_state_markers
            )

            # Shared state must be reset between tests.
            # Isolated instance state can use fresh objects.
            requires_reset = (
                uses_shared_state
                or (
                    uses_memory_state
                    and not uses_instance_state
                )
            )

            if requires_reset:
                has_reset = any(
                    re.search(
                        r"\breset\s*\(\s*(?:cls)?\s*\)",
                        interface,
                    )
                    for interface in self.interfaces
                )

                if not has_reset:
                    raise ValueError(
                        "Shared in-memory state requires a "
                        "reset() function or reset(cls) "
                        "class method in the interfaces list."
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

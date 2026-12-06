"""Shared project state.  Owner: Berfin (core).

One ProjectState per session. Agents read from it and the orchestrator writes their validated
outputs into it. It is saved to SQLite after every step (see database.py).

The saved form is JSON. `state_version` says which shape that JSON has, so a project saved by an
older build can still be reopened and a project saved by a newer build is refused with a clear
message instead of being read wrongly.
"""
from __future__ import annotations

import json

from pydantic import BaseModel, Field

from ..schemas.events import ProjectEvent
from ..schemas.models import (AgentExecution, CodeBundle, Design, ProjectSession, Requirements, Review,
                              StoryTrace, TestBundle, TestRun)

STATE_VERSION = 1


class StateVersionError(ValueError):
    """The saved project was written by a newer version of AgentForge."""


class ProjectState(BaseModel):
    state_version: int = Field(default=STATE_VERSION, description="Shape of the saved JSON. Bump on breaking changes.")
    session: ProjectSession
    requirements: Requirements | None = None
    design: Design | None = None
    code: CodeBundle | None = None
    code_history: list[CodeBundle] = Field(default_factory=list, description="Every code version, first one first")
    tests: TestBundle | None = None
    test_runs: list[TestRun] = Field(default_factory=list)
    review: Review | None = None
    traceability: list[StoryTrace] = Field(default_factory=list)
    executions: list[AgentExecution] = Field(default_factory=list)
    events: list[ProjectEvent] = Field(default_factory=list)
    fix_rounds: int = 0

    @property
    def last_run(self) -> TestRun | None:
        return self.test_runs[-1] if self.test_runs else None

    def all_files(self) -> dict[str, str]:
        """Code + tests, as the sandbox writes them to disk. Tests can never overwrite code."""
        files: dict[str, str] = {}
        if self.code:
            files.update({f.path: f.content for f in self.code.files})
        if self.tests:
            for f in self.tests.files:
                files.setdefault(f.path, f.content)
        return files

    # ---- save / load ------------------------------------------------------------------------
    def to_json(self) -> str:
        return self.model_dump_json()

    @classmethod
    def from_json(cls, text: str) -> "ProjectState":
        """Loads a saved project. JSON written before state_version existed counts as version 1."""
        data = json.loads(text)
        version = data.get("state_version", 1) if isinstance(data, dict) else 1
        if not isinstance(version, int) or version > STATE_VERSION:
            raise StateVersionError(
                f"This project was saved with state version {version}; this build reads up to {STATE_VERSION}.")
        return cls.model_validate(data)

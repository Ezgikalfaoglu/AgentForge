"""Shared project state.  Owner: Berfin (core).

One ProjectState per session. Agents read from it and the orchestrator writes their validated
outputs into it. It is saved to SQLite after every step (see database.py).
"""
from __future__ import annotations

from pydantic import BaseModel, Field

from ..schemas.events import ProjectEvent
from ..schemas.models import (AgentExecution, CodeBundle, Design, ProjectSession, Requirements, Review,
                              StoryTrace, TestBundle, TestRun)


class ProjectState(BaseModel):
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
        for bundle in (self.code, self.tests):
            if bundle:
                files.update({f.path: f.content for f in bundle.files})
        return files

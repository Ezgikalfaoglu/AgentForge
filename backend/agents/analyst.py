"""Requirements Analyst agent: request -> user stories + testable acceptance criteria.  Owner: Azra.

TODO(azra, GA-01): reject or flag requests that are too large for a few Python files
(assumptions list), and keep criterion ids in the form US-n.m.
TODO(azra, GA-02): unit tests for id format, 3-7 stories, every criterion testable wording.
"""
from __future__ import annotations

from ..schemas.models import ProjectRequest, Requirements
from .base import BaseAgent, fence


class AnalystAgent(BaseAgent):
    name = "analyst"
    prompt_file = "analyst.md"
    output_model = Requirements

    def run(self, request: ProjectRequest) -> Requirements:
        out: Requirements = self.call({"request": fence(request.description), "mode": request.mode,
                                       "language": request.language})
        # Normalise criterion ids so traceability can rely on them.
        for s in out.stories:
            for i, c in enumerate(s.acceptance_criteria, start=1):
                if not c.id.startswith(f"{s.id}."):
                    c.id = f"{s.id}.{i}"
        return out

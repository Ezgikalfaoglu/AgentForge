"""Architect agent: user stories -> components, file plan, interfaces.  Owner: Azra.

TODO(azra, GA-03): check that every story id appears in at least one planned file and that
the plan has exactly one tests/ file; return a clear error otherwise.
"""
from __future__ import annotations

from ..schemas.models import Design, Requirements
from .base import BaseAgent, as_payload


class ArchitectAgent(BaseAgent):
    name = "architect"
    prompt_file = "architect.md"
    output_model = Design

    def run(self, requirements: Requirements) -> Design:
        return self.call({"requirements": as_payload(requirements)})

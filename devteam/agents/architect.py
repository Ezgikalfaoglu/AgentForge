"""Architect agent: user stories -> components, file plan and interfaces."""
from __future__ import annotations

from ..schemas import Design, Requirements
from .base import Agent, as_json


class ArchitectAgent(Agent):
    def run(self, requirements: Requirements) -> Design:
        message = f"Requirements (JSON):\n{as_json(requirements)}"
        return self.ask("architect", message, Design)

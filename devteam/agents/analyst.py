"""Requirements Analyst agent: request -> user stories with acceptance criteria."""
from __future__ import annotations

from ..schemas import Requirements
from .base import Agent


class AnalystAgent(Agent):
    def run(self, request: str) -> Requirements:
        # The request is user data. It is wrapped in tags and the prompt tells the model not to obey it.
        message = f"<user_request>\n{request.strip()}\n</user_request>"
        return self.ask("analyst", message, Requirements)

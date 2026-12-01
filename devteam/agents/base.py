"""Base class for all agents: role prompt, JSON output, schema check, one retry."""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Callable

from pydantic import BaseModel, ValidationError

from ..llm import LLMClient
from ..state import LogEntry

PROMPTS_DIR = Path(__file__).resolve().parent.parent / "prompts"


class AgentOutputError(RuntimeError):
    pass


def parse_json(text: str) -> dict:
    """Read a JSON object from a model answer, also when it is wrapped in a code fence."""
    text = text.strip()
    fenced = re.search(r"```(?:json)?\s*(\{.*\})\s*```", text, re.DOTALL)
    if fenced:
        text = fenced.group(1)
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end == -1:
        raise ValueError("No JSON object in the answer.")
    return json.loads(text[start : end + 1])


def as_json(model: BaseModel | None) -> str:
    return model.model_dump_json(indent=2) if model is not None else "null"


class Agent:
    """One call = one role prompt + one user message -> one validated JSON object."""

    def __init__(self, llm: LLMClient, log: Callable[[LogEntry], None]):
        self.llm = llm
        self.log = log

    @staticmethod
    def load_prompt(name: str) -> str:
        return (PROMPTS_DIR / f"{name}.md").read_text(encoding="utf-8")

    def ask(self, prompt_name: str, user_message: str, output_model: type[BaseModel]) -> BaseModel:
        system = self.load_prompt(prompt_name)
        message = user_message
        last_error = ""
        for _attempt in range(2):  # first try + one retry on invalid output
            resp = self.llm.chat(prompt_name, system, message)
            try:
                result = output_model.model_validate(parse_json(resp.text))
            except (ValueError, ValidationError) as exc:
                last_error = str(exc)[:800]
                self.log(LogEntry(agent=prompt_name, system_prompt=system, user_message=message,
                                  raw_response=resp.text, tokens=resp.total_tokens, valid=False, error=last_error))
                message = (user_message + "\n\nYour last answer did not match the required JSON format. "
                           f"Error: {last_error}\nReturn only one valid JSON object.")
                continue
            self.log(LogEntry(agent=prompt_name, system_prompt=system, user_message=message,
                              raw_response=resp.text, tokens=resp.total_tokens, valid=True))
            return result
        raise AgentOutputError(f"{prompt_name} returned invalid JSON twice: {last_error}")

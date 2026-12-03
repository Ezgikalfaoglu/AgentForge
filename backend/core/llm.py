"""LLM clients.  Owner: Berfin (core).

- OpenAICompatibleClient: any OpenAI-compatible API (OpenAI, Groq, OpenRouter, Ollama ...).
- OfflineLLM: deterministic answers from fixtures/offline_demo.json for the labeled offline demo.
- BudgetedLLM: counts tokens and stops the run when the session budget is used up.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

FIXTURE = Path(__file__).resolve().parent.parent / "fixtures" / "offline_demo.json"


@dataclass
class LLMResponse:
    text: str
    prompt_tokens: int = 0
    completion_tokens: int = 0


class LLMClient(Protocol):
    name: str

    def chat(self, agent: str, system: str, user: str) -> LLMResponse: ...


class BudgetExceeded(RuntimeError):
    pass


class OpenAICompatibleClient:
    def __init__(self, api_key: str, model: str, base_url: str | None = None, timeout: float = 90):
        from openai import OpenAI  # imported lazily so offline mode needs no network setup

        self._client = OpenAI(api_key=api_key, base_url=base_url, timeout=timeout)
        self.model = model
        self.name = f"openai-compatible:{model}"

    def chat(self, agent: str, system: str, user: str) -> LLMResponse:
        resp = self._client.chat.completions.create(
            model=self.model,
            temperature=0.2,
            response_format={"type": "json_object"},
            messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
        )
        usage = getattr(resp, "usage", None)
        return LLMResponse(resp.choices[0].message.content or "", getattr(usage, "prompt_tokens", 0) or 0,
                           getattr(usage, "completion_tokens", 0) or 0)


class OfflineLLM:
    """Returns fixed JSON per agent for one fixed request (a to-do REST API).

    The first code version has two real bugs, so the offline demo shows a failing test run,
    one fix round and a passing run. Used only for the clearly labeled offline demo and for tests.
    """

    name = "offline-demo"

    def __init__(self) -> None:
        self.data = json.loads(FIXTURE.read_text(encoding="utf-8"))

    def chat(self, agent: str, system: str, user: str) -> LLMResponse:
        d = self.data
        if agent == "developer":
            out = d["developer_fix"] if "FAILED TESTS" in user else d["developer"]
        elif agent in d:
            out = d[agent]
        else:
            raise ValueError(f"Offline demo has no answer for agent '{agent}'")
        text = json.dumps(out)
        return LLMResponse(text, (len(system) + len(user)) // 4, len(text) // 4)


class BudgetedLLM:
    def __init__(self, inner: LLMClient, budget_tokens: int):
        self.inner = inner
        self.name = inner.name
        self.budget = budget_tokens
        self.used = 0
        self.used_in = 0
        self.used_out = 0

    def chat(self, agent: str, system: str, user: str) -> LLMResponse:
        if self.used >= self.budget:
            raise BudgetExceeded(f"Token budget of {self.budget} used up")
        resp = self.inner.chat(agent, system, user)
        self.used_in += resp.prompt_tokens
        self.used_out += resp.completion_tokens
        self.used = self.used_in + self.used_out
        return resp


def make_llm(settings) -> LLMClient:
    if settings.mode == "offline":
        return OfflineLLM()
    if not settings.llm_api_key:
        raise RuntimeError("AGENTFORGE_MODE=live needs LLM_API_KEY in backend/.env")
    return OpenAICompatibleClient(settings.llm_api_key, settings.llm_model, settings.llm_base_url,
                                  settings.llm_timeout_seconds)

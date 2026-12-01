"""LLM clients.

- OpenAICompatibleClient: works with any OpenAI-compatible API (OpenAI, Groq, OpenRouter, Ollama ...).
- MockLLM: fixed answers for the demo request, so the app runs without an API key.
- BudgetedLLM: wraps a client, counts tokens and stops the run when the budget is used up.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from . import mock_responses
from .config import Settings


@dataclass
class LLMResponse:
    text: str
    prompt_tokens: int
    completion_tokens: int

    @property
    def total_tokens(self) -> int:
        return self.prompt_tokens + self.completion_tokens


class LLMClient(Protocol):
    name: str

    def chat(self, agent: str, system: str, user: str) -> LLMResponse: ...


class BudgetExceeded(RuntimeError):
    pass


class OpenAICompatibleClient:
    def __init__(self, api_key: str, model: str, base_url: str | None = None, temperature: float = 0.2):
        from openai import OpenAI  # imported here so the mock mode works without network setup

        self._client = OpenAI(api_key=api_key, base_url=base_url)
        self.model = model
        self.temperature = temperature
        self.name = f"openai-compatible:{model}"
        self._json_mode = True

    def chat(self, agent: str, system: str, user: str) -> LLMResponse:
        messages = [{"role": "system", "content": system}, {"role": "user", "content": user}]
        kwargs = dict(model=self.model, messages=messages, temperature=self.temperature)
        if self._json_mode:
            try:
                resp = self._client.chat.completions.create(response_format={"type": "json_object"}, **kwargs)
            except Exception as exc:  # some models do not support JSON mode
                if "response_format" not in str(exc) and "json" not in str(exc).lower():
                    raise
                self._json_mode = False
                resp = self._client.chat.completions.create(**kwargs)
        else:
            resp = self._client.chat.completions.create(**kwargs)
        usage = getattr(resp, "usage", None)
        return LLMResponse(
            text=resp.choices[0].message.content or "",
            prompt_tokens=getattr(usage, "prompt_tokens", 0) or 0,
            completion_tokens=getattr(usage, "completion_tokens", 0) or 0,
        )


class MockLLM:
    """Deterministic answers for the demo request (a to-do list REST API).

    The first Developer answer has two bugs on purpose, so the fix loop runs once in the demo.
    """

    name = "mock"

    def chat(self, agent: str, system: str, user: str) -> LLMResponse:
        text = mock_responses.answer(agent, user)
        return LLMResponse(text=text, prompt_tokens=(len(system) + len(user)) // 4, completion_tokens=len(text) // 4)


class BudgetedLLM:
    def __init__(self, inner: LLMClient, token_budget: int):
        self.inner = inner
        self.name = inner.name
        self.token_budget = token_budget
        self.tokens_used = 0

    def chat(self, agent: str, system: str, user: str) -> LLMResponse:
        if self.tokens_used >= self.token_budget:
            raise BudgetExceeded(f"Token budget of {self.token_budget} is used up.")
        resp = self.inner.chat(agent, system, user)
        self.tokens_used += resp.total_tokens
        return resp


def make_client(settings: Settings) -> LLMClient:
    if settings.provider == "openai":
        return OpenAICompatibleClient(settings.api_key, settings.model, settings.base_url)
    return MockLLM()

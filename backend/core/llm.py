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
    def __init__(self, api_key: str, model: str, base_url: str | None = None, timeout: float = 60):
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
    """Returns fixed JSON per agent. Used only for the clearly labeled offline demo and for tests."""

    name = "offline-demo"

    def __init__(self) -> None:
        self.data = json.loads(FIXTURE.read_text(encoding="utf-8"))

    def chat(self, agent: str, system: str, user: str) -> LLMResponse:
        d = self.data
        if agent == "planner":
            out = d["planner"]
        elif agent == "evidence":
            source_id = json.loads(user)["source"]["id"]
            out = {"evidence": d["evidence"].get(source_id, []), "claims": d["claims"] if source_id == "S4" else []}
        elif agent == "verification":
            out = {"results": [
                {"claim_id": "C1", "status": "supported", "rationale": "Two independent sources (S1, S2) report the same direction; S6 supports grounding."},
                {"claim_id": "C2", "status": "conflicting", "rationale": "S2 supports it, S4 reports that self-correction often fails without outside feedback."},
                {"claim_id": "C3", "status": "insufficient_evidence", "rationale": "Only S5 mentions cost, and it calls cost an open challenge.", "needs_more_search": True},
            ]}
        elif agent == "synthesis":
            out = d["synthesis"]
        else:
            out = {}
        text = json.dumps(out)
        return LLMResponse(text, (len(system) + len(user)) // 4, len(text) // 4)


class BudgetedLLM:
    def __init__(self, inner: LLMClient, budget_tokens: int):
        self.inner = inner
        self.name = inner.name
        self.budget = budget_tokens
        self.used = 0

    def chat(self, agent: str, system: str, user: str) -> LLMResponse:
        if self.used >= self.budget:
            raise BudgetExceeded(f"Token budget of {self.budget} used up")
        resp = self.inner.chat(agent, system, user)
        self.used += resp.prompt_tokens + resp.completion_tokens
        return resp


def make_llm(settings) -> LLMClient:
    if settings.mode == "offline":
        return OfflineLLM()
    if not settings.llm_api_key:
        raise RuntimeError("AGENTFORGE_MODE=live needs LLM_API_KEY in backend/.env")
    return OpenAICompatibleClient(settings.llm_api_key, settings.llm_model, settings.llm_base_url, settings.llm_timeout_seconds)

"""Settings read from the .env file (see .env.example)."""
from __future__ import annotations

import os
from dataclasses import dataclass

from dotenv import load_dotenv

load_dotenv()


@dataclass(frozen=True)
class Settings:
    provider: str  # "mock" or "openai" (any OpenAI-compatible API)
    api_key: str
    base_url: str | None
    model: str
    max_fix_rounds: int
    token_budget: int
    test_timeout_s: int


def _int(name: str, default: int) -> int:
    try:
        return int(os.getenv(name, default))
    except ValueError:
        return default


def load_settings(**overrides) -> Settings:
    provider = os.getenv("LLM_PROVIDER", "mock").strip().lower()
    api_key = os.getenv("LLM_API_KEY", "").strip()
    if provider == "openai" and not api_key:
        # Without a key the real provider cannot work; fall back so the app still opens.
        provider = "mock"
    values = dict(
        provider=provider,
        api_key=api_key,
        base_url=os.getenv("LLM_BASE_URL") or None,
        model=os.getenv("LLM_MODEL", "llama-3.3-70b-versatile"),
        max_fix_rounds=_int("MAX_FIX_ROUNDS", 3),
        token_budget=_int("TOKEN_BUDGET", 60000),
        test_timeout_s=_int("TEST_TIMEOUT_SECONDS", 60),
    )
    values.update({k: v for k, v in overrides.items() if v is not None})
    return Settings(**values)

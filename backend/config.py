"""Runtime settings, read from environment variables (backend/.env)."""
from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import BaseModel

BACKEND_DIR = Path(__file__).resolve().parent

try:  # python-dotenv is optional
    from dotenv import load_dotenv

    load_dotenv(BACKEND_DIR / ".env")
except ImportError:  # pragma: no cover
    pass


class Settings(BaseModel):
    mode: Literal["live", "offline"] = "offline"
    llm_api_key: str = ""
    llm_model: str = "gpt-4o-mini"
    llm_base_url: str | None = None
    llm_timeout_seconds: float = 90
    llm_max_output_tokens: int = 6000
    llm_reasoning_effort: str = ""
    token_budget_quick: int = 40_000
    token_budget_deep: int = 120_000
    max_fix_rounds_quick: int = 1
    max_fix_rounds_deep: int = 3
    test_timeout_seconds: int = 60
    db_path: str = str(BACKEND_DIR / "data" / "agentforge.db")

    def token_budget(self, mode: str) -> int:
        return self.token_budget_deep if mode == "deep" else self.token_budget_quick

    def max_fix_rounds(self, mode: str) -> int:
        return self.max_fix_rounds_deep if mode == "deep" else self.max_fix_rounds_quick


@lru_cache
def get_settings() -> Settings:
    env = os.environ.get
    mode = env("AGENTFORGE_MODE", "offline").lower()
    return Settings(
        mode="live" if mode == "live" else "offline",
        llm_api_key=env("LLM_API_KEY", ""),
        llm_model=env("LLM_MODEL", "gpt-4o-mini"),
        llm_base_url=env("LLM_BASE_URL") or None,
        llm_timeout_seconds=float(env("LLM_TIMEOUT_SECONDS", "90")),
        llm_max_output_tokens=int(env("LLM_MAX_OUTPUT_TOKENS", "6000")),
        llm_reasoning_effort=env("LLM_REASONING_EFFORT", "").strip().lower(),
        token_budget_quick=int(env("TOKEN_BUDGET_QUICK", "40000")),
        token_budget_deep=int(env("TOKEN_BUDGET_DEEP", "120000")),
        max_fix_rounds_quick=int(env("MAX_FIX_ROUNDS_QUICK", "1")),
        max_fix_rounds_deep=int(env("MAX_FIX_ROUNDS_DEEP", "3")),
        test_timeout_seconds=int(env("TEST_TIMEOUT_SECONDS", "60")),
        db_path=env("DB_PATH") or str(BACKEND_DIR / "data" / "agentforge.db"),
    )

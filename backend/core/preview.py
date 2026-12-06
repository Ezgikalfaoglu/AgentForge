"""Short, safe copies of agent inputs and outputs for the Agent Observatory.  Owner: Berfin (core).

Every AgentExecution keeps what the step received and what it returned (CA-08). Two things happen
to that data before it is stored:

1. Secrets are masked. Known secret values (the API key from the settings, and the value of every
   environment variable whose name says it is a key, token, secret or password) are replaced
   wherever they appear, and so is anything that looks like an API key or a bearer token. Values of
   fields named like "api_key" or "password" are replaced whole.
2. It is shortened. Long strings and long lists are cut, with a marker that says how much is
   missing, so the result is still valid JSON and stays under MAX_PREVIEW_CHARS.

The preview is for people to look at. Nothing reads it back: agents always work from the full,
unmasked ProjectState.
"""
from __future__ import annotations

import json
import os
import re
from typing import Any, Iterable

MASK = "***"
MAX_PREVIEW_CHARS = 4000
MAX_LIST_ITEMS = 20
MAX_DEPTH = 8
STRING_LIMITS = (600, 300, 150, 60, 20)  # tried in this order until the preview is small enough
MIN_SECRET_CHARS = 8                      # shorter values are too common to mask safely

_SECRET_NAME = re.compile(r"(api[_-]?key|secret|token|password|passwd|authorization|credential)", re.IGNORECASE)
_SECRET_SHAPES = re.compile(
    r"\b(?:sk|pk|rk|gsk|xai)[-_][A-Za-z0-9_\-]{16,}"      # OpenAI / Groq / Anthropic style keys
    r"|\bgh[pousr]_[A-Za-z0-9]{20,}"                        # GitHub tokens
    r"|\bAKIA[0-9A-Z]{16}\b"                                # AWS access key ids
    r"|\bBearer\s+[A-Za-z0-9._\-]{16,}",                    # Authorization headers
    re.IGNORECASE)


def known_secrets(settings=None) -> list[str]:
    """Secret values of this server: the model API key and every key/token/secret/password variable."""
    values = {getattr(settings, "llm_api_key", "") or ""}
    values.update(v for k, v in os.environ.items() if _SECRET_NAME.search(k))
    return sorted((v for v in values if len(v) >= MIN_SECRET_CHARS), key=len, reverse=True)


def mask_text(text: str, secrets: Iterable[str] = ()) -> str:
    for secret in secrets:
        text = text.replace(secret, MASK)
    return _SECRET_SHAPES.sub(MASK, text)


def _clean(value: Any, secrets: list[str], string_limit: int, depth: int = 0) -> Any:
    if isinstance(value, str):
        text = mask_text(value, secrets)
        return text if len(text) <= string_limit else f"{text[:string_limit]}… [+{len(text) - string_limit} chars]"
    if value is None or isinstance(value, (bool, int, float)):
        return value
    if depth >= MAX_DEPTH:
        return "… [nested deeper]"
    if isinstance(value, dict):
        return {mask_text(str(k), secrets): (MASK if _SECRET_NAME.search(str(k)) and isinstance(v, (str, int, float))
                                             else _clean(v, secrets, string_limit, depth + 1))
                for k, v in value.items()}
    if isinstance(value, (list, tuple, set, frozenset)):
        items = list(value)
        out = [_clean(v, secrets, string_limit, depth + 1) for v in items[:MAX_LIST_ITEMS]]
        if len(items) > MAX_LIST_ITEMS:
            out.append(f"… [+{len(items) - MAX_LIST_ITEMS} items]")
        return out
    return _clean(str(value), secrets, string_limit, depth)


def preview(value: Any, secrets: Iterable[str] = ()) -> dict | None:
    """A masked, shortened, JSON-safe copy of `value`. Always a dict (or None for no value)."""
    if value is None:
        return None
    if hasattr(value, "model_dump"):
        value = value.model_dump(mode="json")
    if not isinstance(value, dict):
        value = {"value": value}
    secrets = list(secrets)
    cleaned: dict = {}
    for limit in STRING_LIMITS:
        cleaned = _clean(value, secrets, limit)
        if len(json.dumps(cleaned, ensure_ascii=False, default=str)) <= MAX_PREVIEW_CHARS:
            return cleaned
    # Still too large (very many fields): keep the top-level names and say what was left out.
    text = json.dumps(cleaned, ensure_ascii=False, default=str)
    return {"keys": [mask_text(str(k), secrets) for k in list(value)[:MAX_LIST_ITEMS]],
            "note": f"Too large to show ({len(text)} characters after shortening)."}

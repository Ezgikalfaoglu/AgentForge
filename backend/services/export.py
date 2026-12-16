"""Project exports. Owner: Melike. ZIP packaging remains AF-07."""
from __future__ import annotations

import json
import math
import re
from typing import Any

from fastapi import HTTPException

from ..config import get_settings
from ..core.preview import known_secrets, mask_text
from ..core.state import ProjectState, in_tests_folder
from . import delivery

_PRIVATE_FIELD = re.compile(
    r"^(?:.*[_-])?(?:api[_-]?key|secret|password|passwd|authorization|credential|"
    r"token|env|environment|environ|environment_variables)$", re.IGNORECASE
)
_QUOTED_SECRET = re.compile(
    r"""(?i)(\b(?:api[_-]?key|password|passwd|secret|authorization|access[_-]?token)\s*[:=]\s*)(["'])([^"'\n]*)(\2)"""
)
_ENV_ASSIGNMENT = re.compile(
    r"(?m)^([ \t]*(?:export\s+)?[A-Z0-9_]*(?:API_KEY|PASSWORD|SECRET|TOKEN|CREDENTIAL)[A-Z0-9_]*\s*=\s*)[^\r\n]*"
)


def _safe_value(value: Any, secrets: list[str]) -> Any:
    if isinstance(value, str):
        value = mask_text(value, secrets)
        value = _QUOTED_SECRET.sub(lambda m: m[1] + m[2] + "***" + m[4], value)
        return _ENV_ASSIGNMENT.sub(lambda m: m[1] + "***", value)
    if isinstance(value, dict):
        return {
            mask_text(str(key), secrets): (
                "***" if _PRIVATE_FIELD.match(str(key)) and item is not None
                else _safe_value(item, secrets)
            )
            for key, item in value.items()
        }
    if isinstance(value, list):
        return [_safe_value(item, secrets) for item in value]
    if isinstance(value, float) and not math.isfinite(value):
        return None
    return value


def export_json(state: ProjectState) -> str:
    original = state.model_dump_json(indent=2)
    data = json.loads(original)
    safe = _safe_value(data, known_secrets(get_settings()))
    # A redacted export cannot round-trip exactly. Refuse it until the owner
    # resolves the conflict, without putting sensitive values in the response.
    if safe != data:
        raise HTTPException(409, "JSON export blocked because the project contains sensitive values.")
    return original


def export_markdown(state: ProjectState) -> str:
    secrets = known_secrets(get_settings())
    report = _safe_value(delivery.to_markdown(state), secrets)
    lines = report.splitlines()
    label = "Offline demo · fixed data" if state.session.run_label == "offline_demo" else "Live run"
    # Replace the delivery report's combined run label with the required first line.
    lines[1:3] = [label, "", f"Mode: {state.session.request.mode} · Tokens used: {state.session.tokens_used}",
                  f"Project status: {state.session.status}"]
    lines += ["", "## Files", ""]
    files = sorted(state.all_files(), key=lambda path: (in_tests_folder(path), path))
    files = [_safe_value(path, secrets) for path in files]
    lines += [f"- `{path.replace(chr(96), '')}`" for path in files] or ["No files have been generated yet."]
    return "\n".join(lines) + "\n"


def export_package(state: ProjectState) -> bytes:
    raise NotImplementedError("Project package export is not implemented yet (owner: Melike, task AF-07)")

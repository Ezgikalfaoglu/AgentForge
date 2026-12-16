"""Project exports. Owner: Melike. ZIP packaging remains AF-07."""
from __future__ import annotations

import json
import math
import re
from typing import Any

from ..config import get_settings
from ..core.preview import known_secrets, mask_text
from ..core.state import ProjectState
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


def _export_data(state: ProjectState) -> dict:
    # Work on a copy so masking never changes the saved project.
    return _safe_value(state.model_dump(mode="json"), known_secrets(get_settings()))


def export_json(state: ProjectState) -> str:
    return json.dumps(_export_data(state), ensure_ascii=False, indent=2, allow_nan=False)


def export_markdown(state: ProjectState) -> str:
    safe = ProjectState.model_validate(_export_data(state))
    report = delivery.to_markdown(safe)
    # Keep the delivery report's sections and add the session status and file inventory.
    lines = report.splitlines()
    lines.insert(3, f"*Project status: {safe.session.status}*")
    lines.insert(4, "")
    lines += ["", "## File list", ""]
    files = sorted(safe.all_files())
    lines += [f"- `{path.replace(chr(96), '')}`" for path in files] or ["No files have been generated yet."]
    return "\n".join(lines) + "\n"


def export_package(state: ProjectState) -> bytes:
    raise NotImplementedError("Project package export is not implemented yet (owner: Melike, task AF-07)")

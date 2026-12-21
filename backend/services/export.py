"""Project exports. Owner: Melike."""
from __future__ import annotations

import io
import json
import math
import re
import unicodedata
import zipfile
from typing import Any

from fastapi import HTTPException

from ..config import get_settings
from ..core.preview import known_secrets, mask_text
from ..core.state import ProjectState, in_tests_folder
from . import delivery
from .app_runner import find_api_module, run_app_source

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


_PRIVATE_KEY = re.compile(r"-----BEGIN (?:[A-Z0-9 ]+ )?PRIVATE KEY-----")
_CREDENTIAL_PROPERTY = re.compile(
    r"""(?i)["'](?:api[_-]?key|password|passwd|secret|authorization|access[_-]?token|"""
    r"""refresh[_-]?token|token|credential|client[_-]?secret)["']\s*:\s*["']([^"'\r\n]+)["']"""
)
_PRIVATE_NAMES = {".git", ".ssh", ".aws", ".npmrc", ".pypirc", ".netrc", "id_rsa", "id_ed25519",
                  "credentials.json", "secrets.json"}
_WINDOWS_NAMES = re.compile(r"^(?:con|prn|aux|nul|com[1-9]|lpt[1-9])(?:\.|$)", re.IGNORECASE)
_INVALID_PATH_CHAR = re.compile(r'[\x00-\x1f\x7f<>:"|?*\\]')


def _has_embedded_credential(value: Any) -> bool:
    if isinstance(value, str):
        return bool(_CREDENTIAL_PROPERTY.search(value))
    if isinstance(value, dict):
        return any(_has_embedded_credential(item) for item in value.values())
    if isinstance(value, list):
        return any(_has_embedded_credential(item) for item in value)
    return False


def _package_paths(state: ProjectState) -> dict[str, str]:
    # Check source entries before all_files() can collapse duplicate paths.
    paths = ([f.path for f in state.code.files if not in_tests_folder(f.path)] if state.code else [])
    if state.tests:
        paths += [f.path for f in state.tests.files if in_tests_folder(f.path)]
    seen = set()
    names = {"delivery.md", "session.json", "readme.md"}
    for path in paths:
        parts = path.split("/")
        if (not path or _INVALID_PATH_CHAR.search(path) or any(
            not part or part in (".", "..") or part.endswith((".", " "))
            or _WINDOWS_NAMES.match(part) or part.casefold() in _PRIVATE_NAMES
            or part.casefold().startswith(".env")
            or part.casefold().endswith((".pem", ".key", ".p12", ".pfx", ".db", ".sqlite", ".sqlite3"))
            for part in parts
        )):
            raise HTTPException(409, "ZIP export blocked because a project file path is unsafe or private.")
        name = unicodedata.normalize("NFC", path).casefold()
        if name in seen or name in names:
            raise HTTPException(409, "ZIP export blocked because file names conflict.")
        seen.add(name)
    all_names = seen | names
    for name in all_names:
        parts = name.split("/")
        if any("/".join(parts[:i]) in all_names for i in range(1, len(parts))):
            raise HTTPException(409, "ZIP export blocked because file and directory names conflict.")
    return state.all_files()


def _app_files(state: ProjectState) -> dict[str, str]:
    """static/index.html and run_app.py when the project has an app interface (see services/app_runner.py)."""
    if not state.app_ui or not state.code:
        return {}
    module = find_api_module({f.path: f.content for f in state.code.files if not in_tests_folder(f.path)})
    if module is None:
        return {}
    files = {f.path: f.content for f in state.app_ui.files}
    files["run_app.py"] = run_app_source(module)
    return files


def export_package(state: ProjectState) -> bytes:
    files = _package_paths(state)
    session_json = export_json(state)
    report = delivery.to_markdown(state)
    secrets = known_secrets(get_settings())
    if (_PRIVATE_KEY.search(session_json) or _safe_value(report, secrets) != report
            or _has_embedded_credential(state.model_dump(mode="json"))):
        raise HTTPException(409, "ZIP export blocked because the project contains sensitive values.")
    label = "Offline demo · fixed data" if state.session.run_label == "offline_demo" else "Live run"
    readme = (
        f"# {state.session.title}\n\n## Request\n\n{state.session.request.description}\n\n"
        f"## Run label\n\n{label}\n\n## Run tests\n\n"
        "Install pytest from the project root:\n\n```bash\npython -m pip install pytest\n```\n\n"
        "Run the tests from the project root:\n\n```bash\npython -m pytest\n```\n"
    )
    app = _app_files(state)
    clash = {p.casefold() for p in app} & {p.casefold() for p in files}
    if clash:
        raise HTTPException(409, "ZIP export blocked because file names conflict.")
    if app:
        readme += (
            "\n## Run the app\n\nThe team also wrote a web page for this API (static/index.html). "
            "It is not covered by the tests.\n\n```bash\npython -m pip install fastapi uvicorn\npython run_app.py\n```\n\n"
            "Then open http://127.0.0.1:8001/ui (API docs: http://127.0.0.1:8001/docs).\n"
        )
        files = {**files, **app}
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for path, content in files.items():
            archive.writestr(path, content.encode("utf-8"))
        for path, content in (("DELIVERY.md", report), ("session.json", session_json), ("README.md", readme)):
            archive.writestr(path, content.encode("utf-8"))
    return buffer.getvalue()

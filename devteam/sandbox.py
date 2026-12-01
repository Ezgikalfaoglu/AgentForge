"""Runs the generated code and tests in a temporary folder with a time limit.

Note: this is process-level separation (temporary folder + timeout), not a full security sandbox.
It is enough for a course demo with our own requests. Do not run untrusted requests on a shared server.
"""
from __future__ import annotations

import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path, PurePosixPath

from .schemas import TestRun

_COUNT = re.compile(r"(\d+) (passed|failed|error|errors)")
MAX_OUTPUT_CHARS = 6000


class UnsafePathError(ValueError):
    pass


def _safe_path(root: Path, rel: str) -> Path:
    rel = rel.replace("\\", "/").strip()
    pure = PurePosixPath(rel)
    if not rel or pure.is_absolute() or ".." in pure.parts or ":" in pure.parts[0]:
        raise UnsafePathError(f"Refused file path from the model: {rel!r}")
    return root.joinpath(*pure.parts)


def run_tests(files: dict[str, str], round_no: int, timeout_s: int = 60) -> TestRun:
    with tempfile.TemporaryDirectory(prefix="devteam-") as tmp:
        root = Path(tmp)
        for rel, content in files.items():
            target = _safe_path(root, rel)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(content, encoding="utf-8")
        # A root conftest puts the project root on sys.path, so tests can import the app modules.
        conftest = root / "conftest.py"
        if not conftest.exists():
            conftest.write_text("", encoding="utf-8")

        env = {k: v for k, v in os.environ.items() if not k.startswith(("LLM_", "OPENAI", "GROQ"))}
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        cmd = [sys.executable, "-m", "pytest", "-q", "-rf", "--no-header", "-p", "no:cacheprovider"]
        try:
            proc = subprocess.run(cmd, cwd=root, env=env, capture_output=True, text=True, timeout=timeout_s)
        except subprocess.TimeoutExpired:
            return TestRun(round=round_no, passed=0, failed=0, errors=1, ok=False,
                           output=f"Tests did not finish within {timeout_s} seconds.")

    output = (proc.stdout + "\n" + proc.stderr).strip()
    counts = {"passed": 0, "failed": 0, "errors": 0}
    for number, word in _COUNT.findall(output.splitlines()[-1] if output else ""):
        counts["errors" if word.startswith("error") else word] += int(number)
    ok = proc.returncode == 0 and counts["failed"] == 0 and counts["errors"] == 0 and counts["passed"] > 0
    if proc.returncode not in (0, 1) and not any(counts.values()):
        counts["errors"] = 1  # collection error, import error, syntax error ...
    if len(output) > MAX_OUTPUT_CHARS:
        output = output[-MAX_OUTPUT_CHARS:]
    return TestRun(round=round_no, ok=ok, output=output, **counts)

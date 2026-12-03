"""Runs the generated code and its tests in a temporary folder with a time limit.  Owner: Berfin.

Note: this is process-level separation (temporary folder, clean environment, timeout), not a full
security sandbox. It is enough for a course demo with our own requests. Never run requests from
strangers on a shared server.

TODO(berfin, CA-06): block network access and limit memory where the OS allows it; record the
Python and pytest versions in the TestRun.
"""
from __future__ import annotations

import os
import re
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path, PurePosixPath

from ..schemas.models import TestResult, TestRun

_COUNT = re.compile(r"(\d+) (passed|failed|error|errors)")
MAX_OUTPUT_CHARS = 6000
SECRET_PREFIXES = ("LLM_", "OPENAI", "GROQ", "ANTHROPIC", "AGENTFORGE_")


class UnsafePathError(ValueError):
    pass


def safe_path(root: Path, rel: str) -> Path:
    """Refuses absolute paths, drive letters and '..' so model output can only write inside root."""
    rel = rel.replace("\\", "/").strip()
    pure = PurePosixPath(rel)
    if not rel or pure.is_absolute() or ".." in pure.parts or ":" in pure.parts[0]:
        raise UnsafePathError(f"Refused file path from the model: {rel!r}")
    return root.joinpath(*pure.parts)


def _results(junit: Path) -> list[TestResult]:
    if not junit.exists():
        return []
    out: list[TestResult] = []
    for case in ET.parse(junit).getroot().iter("testcase"):
        outcome, message = "passed", None
        for tag in ("failure", "error", "skipped"):
            el = case.find(tag)
            if el is not None:
                outcome = {"failure": "failed", "error": "error", "skipped": "skipped"}[tag]
                message = (el.get("message") or "")[:300]
                break
        out.append(TestResult(name=case.get("name", "?"), outcome=outcome, message=message))
    return out


def run_tests(files: dict[str, str], run_id: str, round_no: int, timeout_s: int = 60) -> TestRun:
    with tempfile.TemporaryDirectory(prefix="agentforge-") as tmp:
        root = Path(tmp)
        for rel, content in files.items():
            target = safe_path(root, rel)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(content, encoding="utf-8")
        # A root conftest puts the project root on sys.path, so tests can import the app modules.
        if not (root / "conftest.py").exists():
            (root / "conftest.py").write_text("", encoding="utf-8")

        env = {k: v for k, v in os.environ.items() if not k.upper().startswith(SECRET_PREFIXES)}
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        junit = root / ".junit.xml"
        cmd = [sys.executable, "-m", "pytest", "-q", "-rf", "--no-header", "-p", "no:cacheprovider",
               f"--junitxml={junit}"]
        try:
            proc = subprocess.run(cmd, cwd=root, env=env, capture_output=True, text=True, timeout=timeout_s)
        except subprocess.TimeoutExpired:
            return TestRun(id=run_id, round=round_no, passed=0, failed=0, errors=1, ok=False,
                           output=f"Tests did not finish within {timeout_s} seconds.")
        results = _results(junit)

    output = (proc.stdout + "\n" + proc.stderr).strip()
    counts = {
        "passed": sum(r.outcome == "passed" for r in results),
        "failed": sum(r.outcome == "failed" for r in results),
        "errors": sum(r.outcome == "error" for r in results),
    }
    if not results:  # collection error, import error, syntax error ...
        for number, word in _COUNT.findall(output.splitlines()[-1] if output else ""):
            counts["errors" if word.startswith("error") else word] += int(number)
        if not any(counts.values()):
            counts["errors"] = 1
    ok = proc.returncode == 0 and counts["failed"] == 0 and counts["errors"] == 0 and counts["passed"] > 0
    return TestRun(id=run_id, round=round_no, ok=ok, results=results, output=output[-MAX_OUTPUT_CHARS:], **counts)

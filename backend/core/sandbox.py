"""Runs the generated code and its tests in a temporary folder with a time limit.  Owner: Berfin.

What protects a test run (CA-06):
- Separate folder    code and tests are written to a new temporary folder, deleted after the run.
- Safe paths         absolute paths, drive letters and ".." are refused before any file is written.
- Time limit         pytest and every process it started are killed after the limit (60 s by default).
- No secrets         the run gets a small, fixed set of environment variables (PATH, language, temp
                     folder). API keys and every other variable of the server are never passed on.
- No network         a guard loaded into every Python process of the run refuses connections and
                     name lookups that leave this computer. Loopback stays open (test clients need it).
- Honest collection  only the tests/ folder is collected, pytest ignores config files that came with
                     the generated code, and a conftest.py at the project root is replaced by an empty
                     one. Generated code cannot switch tests off or add look-alike tests.
- Bounded output     pytest output goes to a file with a size limit; only its last part is kept.
- Real results       per-test results are read from pytest's JUnit XML, never guessed from text.
- Versions           the Python and pytest versions of the run are recorded in the TestRun.

This is process-level separation, not a full security sandbox. The network guard and the file-size
limit work inside the Python process, so code written to get around them could. Memory is not
limited. It is enough for a course demo with our own requests. Never run requests from strangers
on a shared server.
"""
from __future__ import annotations

import os
import platform
import re
import signal
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from importlib import metadata
from pathlib import Path, PurePosixPath

from ..schemas.models import TestResult, TestRun

_COUNT = re.compile(r"(\d+) (passed|failed|error|errors)")
MAX_OUTPUT_CHARS = 6000
MAX_OUTPUT_FILE_BYTES = 64 * 1024 * 1024
# The only variables of the server that a test run may see. Everything else (API keys, tokens,
# database paths, AGENTFORGE_* settings) stays out because it is simply not copied.
PASSED_ENV = ("PATH", "LANG", "LC_ALL", "LC_CTYPE", "TZ", "SYSTEMROOT", "WINDIR", "COMSPEC", "PATHEXT")

GUARD = '''"""AgentForge test sandbox guard. Loaded by every Python process of a test run."""
import ipaddress
import os
import socket

_MESSAGE = "Network access is disabled in the AgentForge test sandbox."


def _is_local(host):
    if isinstance(host, bytes):
        host = host.decode("ascii", "replace")
    if host in (None, "", "localhost"):
        return True
    try:
        return ipaddress.ip_address(str(host).split("%")[0]).is_loopback
    except ValueError:
        return False


def _check(sock, address):
    if sock.family in (socket.AF_INET, socket.AF_INET6) and isinstance(address, tuple):
        if not _is_local(address[0]):
            raise PermissionError(_MESSAGE)


def _guard(name):
    original = getattr(socket.socket, name)

    def guarded(self, *args):
        if args:
            _check(self, args[-1] if name == "sendto" else args[0])
        return original(self, *args)

    guarded.__name__ = name
    setattr(socket.socket, name, guarded)


for _name in ("connect", "connect_ex", "sendto"):
    _guard(_name)

_getaddrinfo = socket.getaddrinfo


def _guarded_getaddrinfo(host, *args, **kwargs):
    if not _is_local(host):
        raise PermissionError(_MESSAGE)
    return _getaddrinfo(host, *args, **kwargs)


socket.getaddrinfo = _guarded_getaddrinfo

try:  # POSIX only: no single file (also the captured output) may grow without limit
    import resource

    _limit = int(os.environ.get("SANDBOX_MAX_FILE_BYTES", "0"))
    if _limit > 0:
        resource.setrlimit(resource.RLIMIT_FSIZE, (_limit, _limit))
except Exception:
    pass
'''


class UnsafePathError(ValueError):
    pass


def safe_path(root: Path, rel: str) -> Path:
    """Refuses absolute paths, drive letters and '..' so model output can only write inside root."""
    rel = rel.replace("\\", "/").strip()
    pure = PurePosixPath(rel)
    if not rel or pure.is_absolute() or ".." in pure.parts or ":" in pure.parts[0]:
        raise UnsafePathError(f"Refused file path from the model: {rel!r}")
    return root.joinpath(*pure.parts)


def versions() -> tuple[str, str]:
    """Python and pytest version of the interpreter that runs the tests (the same one as the server)."""
    try:
        pytest_version = metadata.version("pytest")
    except metadata.PackageNotFoundError:  # pragma: no cover - pytest is a requirement
        pytest_version = "unknown"
    return platform.python_version(), pytest_version


def sandbox_env(project: Path, guard: Path, home: Path) -> dict[str, str]:
    env = {k: os.environ[k] for k in PASSED_ENV if k in os.environ}
    env.update({
        "PYTHONPATH": os.pathsep.join([str(guard), str(project)]),  # guard first: its sitecustomize wins
        "PYTHONDONTWRITEBYTECODE": "1",
        "PYTHONIOENCODING": "utf-8",
        "PYTHONUTF8": "1",  # files opened by generated code are UTF-8 on every OS (Windows default: cp1254 etc.)
        "HOME": str(home), "USERPROFILE": str(home),
        "TMPDIR": str(home), "TEMP": str(home), "TMP": str(home),
        "SANDBOX_MAX_FILE_BYTES": str(MAX_OUTPUT_FILE_BYTES),
    })
    return env


def _kill_tree(proc: subprocess.Popen) -> None:
    """Stops pytest and everything it started."""
    try:
        if os.name == "nt":
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)], capture_output=True, check=False)
        else:
            os.killpg(proc.pid, signal.SIGKILL)
    except (ProcessLookupError, PermissionError, OSError):
        pass
    try:
        proc.kill()
    except OSError:
        pass
    try:
        proc.wait(timeout=5)
    except subprocess.TimeoutExpired:  # pragma: no cover
        pass


def _tail(path: Path) -> str:
    if not path.exists():
        return ""
    with path.open("rb") as fh:
        fh.seek(0, os.SEEK_END)
        fh.seek(max(0, fh.tell() - MAX_OUTPUT_CHARS * 4))
        return fh.read().decode("utf-8", "replace").strip()[-MAX_OUTPUT_CHARS:]


def _results(junit: Path) -> list[TestResult]:
    if not junit.exists():
        return []
    try:
        root = ET.parse(junit).getroot()
    except ET.ParseError:
        return []
    out: list[TestResult] = []
    for case in root.iter("testcase"):
        outcome, message = "passed", None
        for tag in ("failure", "error", "skipped"):
            el = case.find(tag)
            if el is not None:
                outcome = {"failure": "failed", "error": "error", "skipped": "skipped"}[tag]
                message = (el.get("message") or "")[:300]
                break
        out.append(TestResult(name=case.get("name", "?"), outcome=outcome, message=message))
    return out


def run_tests(files: dict[str, str], run_id: str, round_no: int, timeout_s: float = 60) -> TestRun:
    python_version, pytest_version = versions()
    with tempfile.TemporaryDirectory(prefix="agentforge-") as tmp:
        project, guard, home = Path(tmp, "project"), Path(tmp, "guard"), Path(tmp, "home")
        for folder in (project, guard, home):
            folder.mkdir()
        for rel, content in files.items():
            target = safe_path(project, rel)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(content, encoding="utf-8")
        # Always our own empty root conftest: generated code must not change how tests are collected.
        (project / "conftest.py").write_text("", encoding="utf-8")
        (guard / "sitecustomize.py").write_text(GUARD, encoding="utf-8")
        (guard / "pytest.ini").write_text("[pytest]\n", encoding="utf-8")

        junit, log = guard / "junit.xml", guard / "output.txt"
        cmd = [sys.executable, "-s", "-m", "pytest", "-q", "-rf", "--no-header", "-p", "no:cacheprovider",
               "-c", str(guard / "pytest.ini"), f"--rootdir={project}", f"--junitxml={junit}"]
        if (project / "tests").is_dir():
            cmd.append("tests")  # only the QA tests; look-alike test files elsewhere are not collected
        group = {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP} if os.name == "nt" else {"start_new_session": True}
        with log.open("wb") as out:
            proc = subprocess.Popen(cmd, cwd=project, env=sandbox_env(project, guard, home), stdout=out,
                                    stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, **group)
            try:
                proc.wait(timeout=timeout_s)
                timed_out = False
            except subprocess.TimeoutExpired:
                timed_out = True
            finally:
                _kill_tree(proc)  # also after a normal end: nothing the tests started may keep running
        output = _tail(log)
        results = [] if timed_out else _results(junit)

    common = {"id": run_id, "round": round_no, "python_version": python_version, "pytest_version": pytest_version}
    if timed_out:
        note = f"Tests did not finish within {timeout_s:g} seconds and were stopped."
        return TestRun(passed=0, failed=0, errors=1, ok=False, output=f"{note}\n{output}".strip(), **common)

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
    return TestRun(ok=ok, results=results, output=output, **counts, **common)

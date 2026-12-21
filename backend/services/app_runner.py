"""Runs a generated web API together with its interface, so people can use what the team built.

Used by the App tab (POST/DELETE /api/projects/{id}/app) and by the ZIP (run_app.py).

How a project's app is started:
- The final code files and static/index.html are written to a new temporary folder.
- A small wrapper module (WRAPPER_MODULE) imports the generated FastAPI app and adds one route,
  /ui, that returns the page. The page calls the API with relative paths, so from /ui every call goes
  to the API of the same server and nowhere else.
- uvicorn starts it on 127.0.0.1 on a free port, with the same protections as a test run
  (core/sandbox.py): no API keys or other server variables, the network guard (only this computer),
  a temporary home folder. The generated code must pass the static safety check first.
- An app stops after APP_LIFETIME_SECONDS, when it is started again, when it is stopped from the UI,
  and when AgentForge stops. At most MAX_RUNNING_APPS run at the same time; the oldest stops first.

This is the same process-level separation as the test sandbox, not a full security sandbox: it is for
our own demo requests on our own computer.
"""
from __future__ import annotations

import atexit
import ast
import socket
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path

from ..core.sandbox import GUARD, _kill_tree, safe_path, sandbox_env
from ..core.state import ProjectState, in_tests_folder
from .static_check import check_files

WRAPPER_MODULE = "_agentforge_app"
UI_ROUTE = "/ui"
APP_LIFETIME_SECONDS = 15 * 60
MAX_RUNNING_APPS = 3
START_TIMEOUT_SECONDS = 15.0


class AppNotAvailable(RuntimeError):
    """This project has no app that can be started (no web API, no interface, or unsafe code)."""


def find_api_module(files: dict[str, str]) -> str | None:
    """The module name of the generated FastAPI app: a root .py file with a top-level `app = FastAPI(...)`."""
    for path, content in sorted(files.items()):
        if "/" in path or not path.endswith(".py") or in_tests_folder(path):
            continue
        try:
            tree = ast.parse(content)
        except SyntaxError:
            continue
        for node in tree.body:
            if (isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "app" for t in node.targets)
                    and isinstance(node.value, ast.Call) and getattr(node.value.func, "id", None) == "FastAPI"):
                return path[:-3]
    return None


def app_ui_reason(state: ProjectState) -> str | None:
    """Why the app interface step does not run for this project; None when it should run."""
    if not state.code or not state.design:
        return "There is no code to build an interface for."
    if not state.last_run or not state.last_run.ok:
        return "The tests did not pass, so no interface was built on top of the code."
    if find_api_module({f.path: f.content for f in state.code.files}) is None:
        return "The project is not a web API (no FastAPI app), so there is nothing to show in a browser."
    return None


def wrapper_source(module: str) -> str:
    """The module uvicorn runs: the generated app plus the /ui route that returns the page."""
    return (
        f'"""Starts the generated API with its web interface. Written by AgentForge."""\n'
        "from pathlib import Path\n\n"
        "from fastapi.responses import HTMLResponse\n\n"
        f"from {module} import app\n\n"
        "_PAGE = Path(__file__).resolve().parent / 'static' / 'index.html'\n\n\n"
        f"@app.get('{UI_ROUTE}', include_in_schema=False, response_class=HTMLResponse)\n"
        "def agentforge_ui() -> str:\n"
        "    return _PAGE.read_text(encoding='utf-8')\n"
    )


def run_app_source(module: str) -> str:
    """run_app.py for the ZIP: the same wrapper, started with uvicorn on port 8001."""
    return wrapper_source(module) + (
        "\n\nif __name__ == '__main__':\n"
        "    import uvicorn\n\n"
        f"    print('Open http://127.0.0.1:8001{UI_ROUTE}  (API docs: http://127.0.0.1:8001/docs)')\n"
        "    uvicorn.run(app, host='127.0.0.1', port=8001)\n"
    )


def app_files(state: ProjectState) -> tuple[str, dict[str, str]]:
    """(module, files) to write for the app; AppNotAvailable explains when there is none."""
    if not state.app_ui or not state.app_ui.files:
        raise AppNotAvailable(app_ui_reason(state) or "This project was built before AgentForge wrote app interfaces.")
    code = {f.path: f.content for f in state.code.files if not in_tests_folder(f.path)} if state.code else {}
    module = find_api_module(code)
    if module is None:
        raise AppNotAvailable("The project is not a web API (no FastAPI app).")
    report = check_files(state.code.files)
    if not report.ok:
        raise AppNotAvailable("The app is not started because the static safety check found: " + report.summary())
    files = dict(code)
    files.update({f.path: f.content for f in state.app_ui.files})
    files[f"{WRAPPER_MODULE}.py"] = wrapper_source(module)
    return module, files


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _get(url: str, timeout: float = 2.0) -> int:
    try:
        with urllib.request.urlopen(url, timeout=timeout) as resp:
            return resp.status
    except urllib.error.HTTPError as exc:
        return exc.code
    except OSError:
        return 0


@dataclass
class RunningApp:
    session_id: str
    port: int
    proc: subprocess.Popen
    folder: tempfile.TemporaryDirectory
    log: Path
    started_at: float = field(default_factory=time.time)

    @property
    def base(self) -> str:
        return f"http://127.0.0.1:{self.port}"

    def info(self) -> dict:
        return {"status": "running", "url": self.base + UI_ROUTE, "api_docs": self.base + "/docs",
                "port": self.port, "started_at": self.started_at,
                "stops_at": self.started_at + APP_LIFETIME_SECONDS}

    def alive(self) -> bool:
        return self.proc.poll() is None

    def stop(self) -> None:
        _kill_tree(self.proc)
        try:
            self.proc.wait(timeout=5)
        except subprocess.TimeoutExpired:  # pragma: no cover - _kill_tree already sent SIGKILL
            pass
        self.folder.cleanup()


class AppRunner:
    def __init__(self) -> None:
        self._apps: dict[str, RunningApp] = {}
        self._lock = threading.Lock()

    def status(self, session_id: str) -> dict:
        with self._lock:
            self._expire()
            app = self._apps.get(session_id)
            return app.info() if app else {"status": "stopped"}

    def start(self, state: ProjectState) -> dict:
        module, files = app_files(state)
        sid = state.session.id
        self.stop(sid)
        with self._lock:
            self._expire()
            while len(self._apps) >= MAX_RUNNING_APPS:
                oldest = min(self._apps.values(), key=lambda a: a.started_at)
                self._apps.pop(oldest.session_id).stop()
        folder = tempfile.TemporaryDirectory(prefix="agentforge-app-")
        root = Path(folder.name)
        project, guard, home = root / "project", root / "guard", root / "home"
        for d in (project, guard, home):
            d.mkdir()
        for rel, content in files.items():
            target = safe_path(project, rel)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(content, encoding="utf-8")
        (guard / "sitecustomize.py").write_text(GUARD, encoding="utf-8")
        port = _free_port()
        log = guard / "app.log"
        group = {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP} if sys.platform == "win32" else {"start_new_session": True}
        with log.open("wb") as out:
            proc = subprocess.Popen(
                [sys.executable, "-m", "uvicorn", f"{WRAPPER_MODULE}:app", "--host", "127.0.0.1", "--port", str(port)],
                cwd=project, env=sandbox_env(project, guard, home), stdout=out, stderr=subprocess.STDOUT,
                stdin=subprocess.DEVNULL, **group)
        app = RunningApp(sid, port, proc, folder, log)
        deadline = time.time() + START_TIMEOUT_SECONDS
        while time.time() < deadline:
            if not app.alive():
                break
            if _get(app.base + UI_ROUTE) == 200:
                with self._lock:
                    self._apps[sid] = app
                timer = threading.Timer(APP_LIFETIME_SECONDS, self._time_up, args=(sid, app))
                timer.daemon = True
                timer.start()
                return app.info()
            time.sleep(0.2)
        tail = log.read_text(encoding="utf-8", errors="replace")[-1500:] if log.exists() else ""
        app.stop()
        raise AppNotAvailable(f"The app did not start within {START_TIMEOUT_SECONDS:g} seconds.\n{tail}".strip())

    def stop(self, session_id: str) -> bool:
        with self._lock:
            app = self._apps.pop(session_id, None)
        if app is None:
            return False
        app.stop()
        return True

    def _time_up(self, session_id: str, app: RunningApp) -> None:
        with self._lock:
            if self._apps.get(session_id) is not app:
                return
            self._apps.pop(session_id)
        app.stop()

    def stop_all(self) -> None:
        with self._lock:
            apps, self._apps = list(self._apps.values()), {}
        for app in apps:
            app.stop()

    def _expire(self) -> None:
        """Called with the lock held: drops apps that ended or ran out of time."""
        now = time.time()
        for sid, app in list(self._apps.items()):
            if not app.alive() or now - app.started_at > APP_LIFETIME_SECONDS:
                self._apps.pop(sid).stop()


runner = AppRunner()
atexit.register(runner.stop_all)

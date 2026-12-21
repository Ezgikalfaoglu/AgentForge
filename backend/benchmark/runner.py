"""Benchmark runner (CA-10).  Owner: Berfin (execution), Eda (metrics).

Runs requests from evaluation/requests.json through both systems, the team (Orchestrator) and the
single-agent baseline, with the same model, token budget, sandbox and fix-loop rules, and writes
evaluation/results/<run_id>.json. Nothing in that file is typed by hand.

Rules:
- Results come from live runs only. In offline mode the runner refuses, because the offline answers
  are a fixed demo and would look like measurements.
- Every project is one row: also a project that failed. A failed project is a result, not a gap.
- A row is not counted when the project could not be judged: the model provider was unreachable
  (network, rate limit, bad key) or the run was cancelled. Those rows are kept, marked
  counted=false, and run again when the benchmark is resumed. Two such rows in a row stop the
  benchmark, so a provider outage does not turn into dozens of empty rows.
- The file is rewritten after every project, so stopping at any point loses at most the project
  that was running. Starting the same run id again continues where it stopped; it refuses if the
  settings (model, mode, budget, ...) differ from the ones the file was started with.
- The full state of every project is saved next to the results, so further checks (the hidden
  reference tests, RK-10) can be made later without running the model again.
- The API key is never written to any of these files.
"""
from __future__ import annotations

import asyncio
import json
import os
import platform
import re
import subprocess
import time
from pathlib import Path
from typing import Callable

from ..config import Settings, get_settings
from ..core.llm import BudgetedLLM, make_llm
from ..core.orchestrator import Orchestrator, request_cancel
from ..core.state import ProjectState
from ..schemas.models import BenchmarkResult, BenchmarkRun, ProjectRequest, ProjectSession, utcnow
from . import metrics
from .baseline import SingleAgentBaseline

ROOT = Path(__file__).resolve().parents[2]
REQUESTS = ROOT / "evaluation" / "requests.json"
RESULTS_DIR = ROOT / "evaluation" / "results"
REFERENCE_TESTS = ROOT / "evaluation" / "reference_tests"

SYSTEMS: dict[str, type[Orchestrator]] = {"multi_agent": Orchestrator, "single_agent": SingleAgentBaseline}
RUNS_PER_REQUEST = 3
FILE_VERSION = 1
MAX_PROVIDER_ERRORS_IN_A_ROW = 2
RUN_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,63}$")
# Errors that say nothing about the system under test: the provider could not be used at all.
PROVIDER_ERROR_PREFIXES = ("LLMError:", "LLMStopped:", "RuntimeError: AGENTFORGE_MODE=live needs")
# Settings that must be the same for every row of one result file.
COMPARED_SETTINGS = ("live", "model", "base_url", "mode", "token_budget", "max_fix_rounds", "max_output_tokens",
                     "reasoning_effort", "llm_timeout_seconds", "test_timeout_seconds", "runs_per_request", "systems")


class BenchmarkError(RuntimeError):
    """The benchmark cannot start or continue. The message is written for the user."""


# ---- requests ------------------------------------------------------------------------------------
def load_requests() -> list[dict]:
    return json.loads(REQUESTS.read_text(encoding="utf-8"))


def request_text(request: dict, reference_dir: Path | None = None) -> str:
    """The text both systems get. When the request has a fixed interface for the hidden reference
    tests (evaluation/reference_tests/<id>/INTERFACE.md, RK-10) it is added for both alike."""
    text = request["request"].strip()
    interface = (reference_dir or REFERENCE_TESTS) / request["id"] / "INTERFACE.md"
    if interface.is_file():
        text = f"{text}\n\nRequired interface (file and function names must match exactly):\n" \
               f"{interface.read_text(encoding='utf-8').strip()}"
    return text


def _select(request_ids: list[str] | None, requests: list[dict]) -> list[dict]:
    if not request_ids:
        return requests
    by_id = {r["id"]: r for r in requests}
    unknown = [i for i in request_ids if i not in by_id]
    if unknown:
        raise BenchmarkError(f"Unknown request id(s): {', '.join(unknown)}. Known: {', '.join(by_id)}.")
    return [by_id[i] for i in dict.fromkeys(request_ids)]


# ---- result file ---------------------------------------------------------------------------------
def result_path(run_id: str, results_dir: Path | None = None) -> Path:
    if not RUN_ID.match(run_id or ""):
        raise BenchmarkError("A run id may contain letters, digits, '_', '-' and '.', at most 64 characters.")
    return (results_dir or RESULTS_DIR) / f"{run_id}.json"


def states_dir(run_id: str, results_dir: Path | None = None) -> Path:
    return result_path(run_id, results_dir).with_suffix("") / "states"


def load_results(run_id: str, results_dir: Path | None = None) -> dict | None:
    """The result file of a run as a dict, or None when there is none. For GET /benchmark/{id}/results."""
    path = result_path(run_id, results_dir)
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else None


def _write(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(data, indent=1, ensure_ascii=False, default=str), encoding="utf-8")
    os.replace(tmp, path)  # a reader never sees a half-written file


def _commit() -> str | None:
    try:
        out = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True, text=True,
                             encoding="utf-8", errors="replace", timeout=5)
        return out.stdout.strip() or None
    except Exception:  # noqa: BLE001 - the commit is only a note
        return None


def settings_record(settings: Settings, mode: str, runs: int, systems: list[str]) -> dict:
    """What a reader needs to know to trust or repeat the numbers. Never contains the API key."""
    return {
        "live": settings.mode == "live",
        "model": settings.llm_model if settings.mode == "live" else "offline-demo",
        "base_url": settings.llm_base_url if settings.mode == "live" else None,
        "mode": mode,
        "token_budget": settings.token_budget(mode),
        "max_fix_rounds": settings.max_fix_rounds(mode),
        "max_output_tokens": settings.llm_max_output_tokens,
        "reasoning_effort": settings.llm_reasoning_effort or None,
        "llm_timeout_seconds": settings.llm_timeout_seconds,
        "test_timeout_seconds": settings.test_timeout_seconds,
        "runs_per_request": runs,
        "systems": list(systems),
        "python": platform.python_version(),
        "commit": _commit(),
    }


def _key(row: dict) -> tuple[str, str, int]:
    return row["request_id"], row["system"], row["run"]


def _counts(results: list[dict], systems: list[str]) -> dict:
    out = {}
    for system in systems:
        rows = [r for r in results if r["system"] == system]
        out[system] = {"rows": len(rows), "counted": sum(r["counted"] for r in rows),
                       "completed": sum(r["status"] == "completed" for r in rows),
                       "failed": sum(r["status"] == "failed" and r["counted"] for r in rows),
                       "not_counted": sum(not r["counted"] for r in rows)}
    return out


# ---- one project ---------------------------------------------------------------------------------
def _is_provider_error(state: ProjectState) -> bool:
    return state.session.status == "failed" and (state.session.error or "").startswith(PROVIDER_ERROR_PREFIXES)


async def _run_project(run_id: str, request: dict, text: str, system: str, n: int, mode: str, settings: Settings,
                       llm_factory: Callable, job: "_Job", save_state: Callable[[ProjectState], None]) -> dict:
    session_id = f"{run_id}_{request['id']}_{system}_{n}"
    session = ProjectSession(id=session_id, title=text[:80], run_label="live" if settings.mode == "live" else "offline_demo",
                             request=ProjectRequest(description=text, mode=mode))
    state = ProjectState(session=session)
    started, started_at = time.monotonic(), utcnow()
    try:
        llm = BudgetedLLM(llm_factory(settings), settings.token_budget(mode))
        job.session_id = session_id
        if job.cancelled:  # cancelled between two projects
            request_cancel(session_id)
        orch = SYSTEMS[system](state, llm, settings)
        orch.generate_app_ui = False  # the app interface is not part of the measured comparison
        state = await orch.run()
    except Exception as exc:  # noqa: BLE001 - e.g. the client could not be created: recorded, not raised
        state.session.status, state.session.error = "failed", f"{type(exc).__name__}: {exc}"
    finally:
        job.session_id = None
    save_state(state)
    cancelled, provider = state.session.status == "cancelled", _is_provider_error(state)
    row = BenchmarkResult(run_id=run_id, request_id=request["id"], system=system,
                          metrics=metrics.measure(state)).model_dump()
    row.update(run=n, status="provider_error" if provider else state.session.status,
               counted=not (cancelled or provider), error=state.session.error, stop_reason=state.session.stop_reason,
               session_id=session_id, tokens=state.session.tokens_used, seconds=round(time.monotonic() - started, 1),
               started_at=started_at, finished_at=utcnow())
    return row


# ---- the run -------------------------------------------------------------------------------------
class _Job:
    def __init__(self) -> None:
        self.cancelled = False
        self.session_id: str | None = None


_jobs: dict[str, _Job] = {}


def cancel_benchmark(run_id: str) -> bool:
    """Stops a running benchmark: the project that is running is cancelled (CA-03) and no further one
    starts. Results so far stay in the file. False when no benchmark with this id is running."""
    job = _jobs.get(run_id)
    if job is None:
        return False
    job.cancelled = True
    if job.session_id:
        request_cancel(job.session_id)
    return True


def is_running(run_id: str) -> bool:
    return run_id in _jobs


def plan(request_ids: list[str] | None, runs: int, systems: list[str]) -> list[tuple[dict, int, str]]:
    """Request by request, run by run, both systems back to back: a benchmark that is stopped early
    still has complete, comparable pairs for the requests it reached."""
    return [(req, n, system) for req in _select(request_ids, load_requests())
            for n in range(1, runs + 1) for system in systems]


async def run_benchmark_async(run_id: str, request_ids: list[str] | None = None, mode: str = "quick", *,
                              runs: int = RUNS_PER_REQUEST, systems: list[str] | None = None,
                              settings: Settings | None = None, results_dir: Path | None = None,
                              llm_factory: Callable | None = None, allow_offline: bool = False,
                              on_progress: Callable[[dict, int, int], None] | None = None) -> dict:
    """Runs (or continues) a benchmark and returns the content of its result file."""
    settings = settings or get_settings()
    systems = list(systems or SYSTEMS)
    path = result_path(run_id, results_dir)
    if mode not in ("quick", "deep"):
        raise BenchmarkError("Mode must be 'quick' or 'deep'.")
    if runs < 1:
        raise BenchmarkError("Runs per request must be at least 1.")
    if unknown := [s for s in systems if s not in SYSTEMS]:
        raise BenchmarkError(f"Unknown system(s): {', '.join(unknown)}. Known: {', '.join(SYSTEMS)}.")
    if settings.mode != "live" and not allow_offline:
        raise BenchmarkError("Benchmark results are only produced by live runs. Set AGENTFORGE_MODE=live and "
                             "LLM_API_KEY in backend/.env, then start it again.")
    if run_id in _jobs:
        raise BenchmarkError(f"Benchmark {run_id} is already running.")
    todo = plan(request_ids, runs, systems)
    texts = {req["id"]: request_text(req) for req, _, _ in todo}
    for rid, text in texts.items():  # a request that cannot be sent is found before any token is spent
        try:
            ProjectRequest(description=text, mode=mode)
        except ValueError as exc:
            raise BenchmarkError(f"Request {rid} cannot be used: {exc}") from exc

    record = settings_record(settings, mode, runs, systems)
    data = load_results(run_id, results_dir)
    if data is None:
        run = BenchmarkRun(id=run_id, request_ids=list(texts), mode=mode, status="running")
        data = {"file_version": FILE_VERSION, "run": run.model_dump(), "settings": record, "planned": len(todo),
                "results": [], "counts": {}, "stopped_because": None, "finished_at": None}
    else:
        changed = [k for k in COMPARED_SETTINGS if data["settings"].get(k) != record[k]]
        if changed:
            was = ", ".join(f"{k}: {data['settings'].get(k)!r} -> {record[k]!r}" for k in changed)
            raise BenchmarkError(f"Benchmark {run_id} was started with other settings ({was}). Results with "
                                 "different settings must not share a file: use a new run id.")
        data["results"] = [r for r in data["results"] if r["counted"]]  # the others are run again
        data["run"]["request_ids"] = list(dict.fromkeys([*data["run"]["request_ids"], *texts]))
        data["planned"] = len({_key(r) for r in data["results"]} | {(q["id"], s, n) for q, n, s in todo})
        data["run"]["status"], data["stopped_because"], data["finished_at"] = "running", None, None

    done = {_key(r) for r in data["results"]}
    job = _jobs[run_id] = _Job()
    folder = states_dir(run_id, results_dir)

    def save_state(state: ProjectState) -> None:
        folder.mkdir(parents=True, exist_ok=True)
        (folder / f"{state.session.id}.json").write_text(state.to_json(), encoding="utf-8")

    provider_errors = 0
    try:
        data["counts"] = _counts(data["results"], systems)
        _write(path, data)
        for request, n, system in todo:
            if (request["id"], system, n) in done:
                continue
            if job.cancelled:
                break
            row = await _run_project(run_id, request, texts[request["id"]], system, n, mode, settings,
                                     llm_factory or make_llm, job, save_state)
            data["results"].append(row)
            data["counts"] = _counts(data["results"], systems)
            _write(path, data)
            if on_progress:
                on_progress(row, len(data["results"]), data["planned"])
            provider_errors = provider_errors + 1 if row["status"] == "provider_error" else 0
            if provider_errors >= MAX_PROVIDER_ERRORS_IN_A_ROW:
                data["stopped_because"] = (f"The model provider failed {provider_errors} times in a row "
                                           f"(last: {row['error']}). Fix it and start the same run id again.")
                break
        if job.cancelled:
            data["run"]["status"], data["stopped_because"] = "cancelled", "Cancelled by the user."
        elif data["stopped_because"]:
            data["run"]["status"] = "failed"
        else:
            data["run"]["status"] = "completed"
    except BaseException as exc:  # also Ctrl+C: the file must say that the run did not finish
        data["run"]["status"] = "cancelled" if isinstance(exc, (KeyboardInterrupt, asyncio.CancelledError)) else "failed"
        data["stopped_because"] = f"Stopped by {type(exc).__name__}: {exc}".rstrip(": ")
        raise
    finally:
        del _jobs[run_id]
        data["finished_at"] = utcnow()
        _write(path, data)
    return load_results(run_id, results_dir)


def run_benchmark(run_id: str, request_ids: list[str] | None = None, mode: str = "quick", **options) -> dict:
    """Blocking form for the command line (evaluation/evaluation_runner.py)."""
    return asyncio.run(run_benchmark_async(run_id, request_ids, mode, **options))


def start_benchmark(run_id: str, request_ids: list[str] | None = None, mode: str = "quick",
                    **options) -> asyncio.Task:
    """For POST /benchmark: checks everything that can be checked without the model, then runs the
    benchmark in the background. Must be called on the event loop (an `async def` route).
    Raises BenchmarkError (bad id, unknown request, offline mode, already running) before starting."""
    settings = options.get("settings") or get_settings()
    systems = list(options.get("systems") or SYSTEMS)
    result_path(run_id, options.get("results_dir"))
    if settings.mode != "live" and not options.get("allow_offline"):
        raise BenchmarkError("Benchmark results are only produced by live runs. Set AGENTFORGE_MODE=live and "
                             "LLM_API_KEY in backend/.env, then start it again.")
    if run_id in _jobs:
        raise BenchmarkError(f"Benchmark {run_id} is already running.")
    plan(request_ids, options.get("runs", RUNS_PER_REQUEST), systems)  # unknown request ids
    return asyncio.create_task(run_benchmark_async(run_id, request_ids, mode, **options))

"""HTTP + SSE API.  Owner: Nisa (backend/api).

Contract: docs/api-contracts/api.md. Routes that depend on unfinished modules answer
501 with the owner and task id, so the UI can show "not built yet" instead of failing silently.
"""
from __future__ import annotations

import asyncio
import csv
import logging
import re
from datetime import datetime, timezone
from typing import Literal
from uuid import uuid4

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import Response, StreamingResponse
from pydantic import BaseModel, Field

from ..benchmark import runner
from ..benchmark import summary as bench_summary
from ..config import get_settings
from ..core.events import bus
from ..core.llm import BudgetedLLM, OfflineRequestUnsupported, make_llm, offline_requests
from ..core.orchestrator import Orchestrator, request_cancel
from ..core.state import ProjectState
from ..core.traceability import traceability_warnings
from ..database import Database
from ..schemas.models import ProjectRequest, ProjectSession
from ..services import export, history
from ..services.app_runner import AppNotAvailable, app_ui_reason
from ..services.app_runner import runner as app_runner
from ..services.project_graph import GraphModeError, build_graph

router = APIRouter(prefix="/api")
_live: dict[str, ProjectState] = {}
_tasks: dict[str, asyncio.Task] = {}
_deleted_live: dict[str, tuple[ProjectState, asyncio.Task | None]] = {}
FINAL = ("project_completed", "project_failed", "project_cancelled")


def db() -> Database:
    return Database(get_settings().db_path)


def get_state(session_id: str) -> ProjectState:
    st = _live.get(session_id) or db().load(session_id)
    if not st:
        raise HTTPException(404, "Project session not found")
    return st


def not_ready(exc: NotImplementedError):
    raise HTTPException(501, str(exc))


@router.get("/health")
def health():
    s = get_settings()
    out = {"status": "ok", "mode": s.mode, "llm_configured": bool(s.llm_api_key) or s.mode == "offline"}
    if s.mode == "offline":
        out["offline_requests"] = offline_requests()  # the only requests the offline demo can answer (QA-01)
    return out


@router.post("/projects", status_code=202)
async def start_project(req: ProjectRequest):
    s = get_settings()
    try:  # offline mode answers only the requests it has fixtures for; refuse before anything is saved (QA-01)
        client = make_llm(s, req.description)
    except OfflineRequestUnsupported as exc:
        raise HTTPException(422, str(exc))
    session = ProjectSession(id="pj_" + uuid4().hex[:8], title=req.description[:80], request=req,
                             run_label="live" if s.mode == "live" else "offline_demo")
    state = ProjectState(session=session)
    database = db()
    database.save(state)
    llm = BudgetedLLM(client, s.token_budget(req.mode))
    def save_live(current: ProjectState):
        if _live.get(session.id) is current:
            database.save(current)

    orch = Orchestrator(state, llm, s, save=save_live)
    _live[session.id] = state
    _tasks[session.id] = asyncio.create_task(orch.run())
    return {"id": session.id, "run_label": session.run_label}


@router.get("/projects/history")
def project_history(q: str = "", status: str | None = None, favorite: bool | None = None):
    return history.search(db(), q, status, favorite)


@router.get("/projects/{session_id}")
def get_project(session_id: str):
    st = get_state(session_id)
    return {"session": st.session, "requirements": st.requirements, "design": st.design,
            "executions": st.executions, "fix_rounds": st.fix_rounds,
            "token_budget": get_settings().token_budget(st.session.request.mode),
            "counts": {"stories": len(st.requirements.stories) if st.requirements else 0,
                       "files": len(st.code.files) if st.code else 0,
                       "tests": len(st.tests.coverage) if st.tests else 0,
                       "runs": len(st.test_runs)},
            "app_ui": app_ui_info(st)}


def app_ui_info(st: ProjectState) -> dict:
    """Whether this project has an app interface, and why not when it has none."""
    if st.app_ui:
        return {"available": True, "files": [f.path for f in st.app_ui.files], "notes": st.app_ui.notes, "reason": None}
    skipped = next((e for e in reversed(st.events) if e.type == "app_ui_skipped"), None)
    if skipped:
        reason = skipped.payload.get("reason")
    elif st.session.status in ("queued", "running"):
        reason = "The app interface is written after the review."
    else:
        reason = app_ui_reason(st) or "This project was built before AgentForge wrote app interfaces."
    return {"available": False, "files": [], "notes": "", "reason": reason}


@router.get("/projects/{session_id}/events")
async def project_events(session_id: str, request: Request):
    st = get_state(session_id)

    async def stream():
        q = bus.subscribe(session_id)
        try:
            for ev in list(st.events):  # replay what already happened
                yield f"id: {ev.id}\nevent: {ev.type}\ndata: {ev.model_dump_json()}\n\n"
            if st.session.status in ("completed", "failed", "cancelled"):
                return
            while not await request.is_disconnected():
                try:
                    ev = await asyncio.wait_for(q.get(), timeout=15)
                except asyncio.TimeoutError:
                    yield ": keep-alive\n\n"
                    continue
                yield f"id: {ev.id}\nevent: {ev.type}\ndata: {ev.model_dump_json()}\n\n"
                if ev.type in FINAL:
                    return
        finally:
            bus.unsubscribe(session_id, q)

    return StreamingResponse(stream(), media_type="text/event-stream")


@router.get("/projects/{session_id}/graph")
def project_graph(session_id: str, mode: str = "build", story: str | None = None):
    """RK-08 modes: build (default, the Build Canopy tree), agents (the agent flow, FS-04),
    story (one story's chain, needs story=<id>). A wrong mode or story is a 422 with Eda's message."""
    try:
        return build_graph(get_state(session_id), mode=mode, story=story)
    except GraphModeError as exc:
        raise HTTPException(422, str(exc))


@router.get("/projects/{session_id}/code")
def project_code(session_id: str, version: int | None = None):
    st = get_state(session_id)
    if not st.code:
        raise HTTPException(409, "Code is not ready yet")
    if version is None:
        bundle = st.code
    elif 1 <= version <= len(st.code_history):
        bundle = st.code_history[version - 1]
    else:
        raise HTTPException(404, f"Code version {version} does not exist; this project has {len(st.code_history)}")
    return {"versions": len(st.code_history), "code": bundle, "tests": st.tests}


@router.get("/projects/{session_id}/tests")
def project_tests(session_id: str):
    st = get_state(session_id)
    return {"runs": st.test_runs, "fix_rounds": st.fix_rounds, "stop_reason": st.session.stop_reason}


@router.get("/projects/{session_id}/traceability")
def project_traceability(session_id: str):
    return get_state(session_id).traceability


@router.get("/projects/{session_id}/traceability/warnings")
def project_traceability_warnings(session_id: str):
    """RK-06: where the QA agent's coverage map and its test files disagree. Empty list = no problem found."""
    return traceability_warnings(get_state(session_id))


@router.get("/projects/{session_id}/review")
def project_review(session_id: str):
    st = get_state(session_id)
    if not st.review:
        raise HTTPException(409, "Review is not ready yet")
    return st.review


@router.post("/projects/{session_id}/cancel", status_code=202)
def cancel_project(session_id: str):
    st = get_state(session_id)  # 404 for an unknown id
    if not request_cancel(session_id):
        raise HTTPException(409, f"Project is already {st.session.status}; nothing to cancel")
    return {"id": session_id, "status": "cancelling"}


@router.patch("/projects/{session_id}")
async def update_project(session_id: str, body: dict):
    # Run without yielding on the same event loop as the orchestrator's saves.
    if "favorite" in body and not isinstance(body["favorite"], bool):
        raise HTTPException(422, "Favorite must be a boolean")
    database = db()
    try:
        if "title" in body:
            history.rename(database, session_id, body["title"])
        if "favorite" in body:
            history.set_favorite(database, session_id, body["favorite"])
    except NotImplementedError as exc:
        not_ready(exc)
    live = _live.get(session_id)
    if live is not None and ("title" in body or "favorite" in body):
        saved = database.load(session_id)
        if saved is None:
            raise HTTPException(404, "Project session not found")
        if "title" in body:
            live.session.title = saved.session.title
        if "favorite" in body:
            live.session.favorite = saved.session.favorite
        live.session.updated_at = saved.session.updated_at
        # Keep any progress held only in memory when persisting the update.
        database.save(live)
    return {"ok": True}


@router.delete("/projects/{session_id}")
async def delete_project(session_id: str):
    app_runner.stop(session_id)  # a deleted project's app stops too
    database = db()
    live = _live.get(session_id)
    if live is not None:
        database.save(live)
    token, expires_at = history.delete(database, session_id)
    if live is not None:
        _live.pop(session_id, None)
        _deleted_live[token] = (live, _tasks.pop(session_id, None))

    async def expire():
        from time import time

        await asyncio.sleep(max(0, expires_at - time()))
        detached = _deleted_live.pop(token, None)
        if detached and detached[1] and not detached[1].done():
            detached[1].cancel()
        database.expire_deleted()

    asyncio.create_task(expire())
    return {"ok": True, "undo_token": token, "undo_expires_at": expires_at}


@router.post("/projects/{session_id}/undo-delete")
async def undo_delete_project(session_id: str, body: dict):
    token = body.get("undo_token")
    if not isinstance(token, str) or not token or not token.isascii():
        raise HTTPException(422, "A valid undo token is required")
    database = db()
    restored = history.undo_delete(database, session_id, token)
    detached = _deleted_live.pop(token, None)
    if detached:
        live, task = detached
        _live[session_id] = live
        if task and not task.done():
            _tasks[session_id] = task
        # The detached pipeline may have progressed during the undo window.
        database.save(live)
    return {"ok": True, "id": restored.session.id}


@router.get("/projects/{session_id}/export")
def export_project(session_id: str, format: Literal["json", "markdown", "package"] = "json"):
    # Any other format is rejected by FastAPI with 422 before this function runs.
    st = get_state(session_id)
    if format in ("json", "markdown"):
        name = re.sub(r"[^A-Za-z0-9_-]", "_", session_id)[:100] or "project"
        content = export.export_json(st) if format == "json" else export.export_markdown(st)
        extension = "json" if format == "json" else "md"
        media_type = "application/json" if format == "json" else "text/markdown"
        return Response(content=content.encode("utf-8"), headers={
            "Content-Type": f"{media_type}; charset=utf-8",
            "Content-Disposition": f'attachment; filename="{name}.{extension}"',
        })
    try:
        package = export.export_package(st)
    except NotImplementedError as exc:
        not_ready(exc)
    return Response(package, media_type="application/zip",
                    headers={"Content-Disposition": f'attachment; filename="{session_id}.zip"'})


# ---- app interface: run the generated web API with its page (services/app_runner.py) -----------------
@router.get("/projects/{session_id}/app")
def app_status(session_id: str):
    st = get_state(session_id)
    return {**app_runner.status(session_id), "app_ui": app_ui_info(st)}


@router.post("/projects/{session_id}/app")
def start_app(session_id: str):
    st = get_state(session_id)
    if st.session.status != "completed":
        raise HTTPException(409, f"The project is {st.session.status}; only a completed project can be started.")
    try:
        return app_runner.start(st)
    except AppNotAvailable as exc:
        raise HTTPException(409, str(exc))


@router.delete("/projects/{session_id}/app")
def stop_app(session_id: str):
    get_state(session_id)
    return {"stopped": app_runner.stop(session_id)}


# ---- benchmark (runner: Berfin, CA-10) -----------------------------------------------------------
log = logging.getLogger(__name__)
_benchmarks: set[asyncio.Task] = set()  # keeps a reference, so a running benchmark is not garbage-collected


class BenchmarkStart(BaseModel):
    """Body of POST /benchmark. Wrong values are refused here with 422, before anything starts:
    the runner only checks mode and runs inside the background task, where an error is not seen."""
    run_id: str | None = None
    request_ids: list[str] | None = None
    mode: Literal["quick", "deep"] = "quick"
    runs: int = Field(runner.RUNS_PER_REQUEST, ge=1)


def _benchmark_done(task: asyncio.Task) -> None:
    _benchmarks.discard(task)
    if not task.cancelled() and task.exception() is not None:
        log.error("Benchmark stopped with an error: %s", task.exception())  # the result file says so too


@router.post("/benchmark", status_code=202)
async def start_benchmark(body: BenchmarkStart | None = None):  # async: the runner starts a task on this event loop
    body = body or BenchmarkStart()
    run_id = body.run_id or "bench_" + uuid4().hex[:8]
    try:
        task = runner.start_benchmark(run_id, body.request_ids, body.mode, runs=body.runs)
    except runner.BenchmarkError as exc:
        raise HTTPException(409 if "already running" in str(exc) else 422, str(exc))
    _benchmarks.add(task)
    task.add_done_callback(_benchmark_done)
    return {"id": run_id}


@router.get("/benchmark/{run_id}/results")
def benchmark_results(run_id: str):
    try:
        data = runner.load_results(run_id)
    except runner.BenchmarkError as exc:  # a run id with characters that are not allowed
        raise HTTPException(422, str(exc))
    if data is None:
        raise HTTPException(404, f"Benchmark run {run_id} not found")
    return data


@router.post("/benchmark/{run_id}/cancel", status_code=202)
def cancel_benchmark(run_id: str):
    if not runner.cancel_benchmark(run_id):
        raise HTTPException(409, f"Benchmark {run_id} is not running; nothing to cancel")
    return {"id": run_id, "status": "cancelling"}


@router.get("/benchmark/requests")
def benchmark_requests():
    return runner.load_requests()


@router.get("/benchmark")
def benchmark_runs():
    """Every benchmark result file, newest first, so the Benchmark lab knows which runs exist (FS-08).
    The benchmark itself is started from the command line (evaluation/evaluation_runner.py)."""
    rows = []
    for path in sorted(runner.RESULTS_DIR.glob("*.json")):
        try:
            data = runner.load_results(path.stem)
        except (runner.BenchmarkError, ValueError):  # not a run id, or not a result file
            continue
        if not data or "run" not in data or "results" not in data:
            continue
        run, settings = data["run"], data.get("settings", {})
        rows.append({
            "id": run["id"], "status": run["status"], "mode": run.get("mode"), "created_at": run.get("created_at"),
            "finished_at": data.get("finished_at"), "stopped_because": data.get("stopped_because"),
            "live": settings.get("live", False), "planned": data.get("planned"), "done": len(data["results"]),
            "counts": data.get("counts", {}),
            "updated_at": datetime.fromtimestamp(path.stat().st_mtime, timezone.utc).isoformat(),
        })
    return sorted(rows, key=lambda r: str(r["created_at"] or ""), reverse=True)


def _csv_value(text: str):
    if text == "":
        return None
    if text in ("True", "False"):
        return text == "True"
    try:
        return float(text)
    except ValueError:
        return text


@router.get("/benchmark/{run_id}/summary")
def benchmark_summary_table(run_id: str):
    """metric x system averages for the Benchmark lab, made by Eda's own summarize(), so the screen,
    the report and slide 10 show the same numbers.
    - source "summary": <run_id>_projects.csv written by `python -m backend.benchmark.summary <run_id>`,
      with the hidden reference tests, the human ratings and the baseline criteria mapping.
    - source "results": that command has not run yet; only the metrics in the raw result file are used,
      and the extra ones stay null (n = 0). Nothing here runs a test or calls a model: it only reads files.
    """
    try:
        data = runner.load_results(run_id)
    except runner.BenchmarkError as exc:
        raise HTTPException(422, str(exc))
    if data is None:
        raise HTTPException(404, f"Benchmark run {run_id} not found")
    if not data.get("settings", {}).get("live", True):
        raise HTTPException(422, "This result file comes from offline demo answers: it is not a measurement.")
    projects = runner.RESULTS_DIR / f"{run_id}_projects.csv"
    if projects.is_file():
        with projects.open(encoding="utf-8", newline="") as fh:
            rows = [{k: _csv_value(v) for k, v in row.items()} for row in csv.DictReader(fh)]
        source = "summary"
        stale = projects.stat().st_mtime < runner.result_path(run_id).stat().st_mtime
    else:
        rows = [{"request_id": r["request_id"], "system": r["system"], "run": r["run"], "counted": r["counted"],
                 "status": r["status"], **r.get("metrics", {})} for r in data["results"]]
        source, stale = "results", False
    return {"run_id": run_id, "source": source, "stale": stale, "table": bench_summary.summarize(rows)}

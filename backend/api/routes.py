"""HTTP + SSE API.  Owner: Nisa (backend/api).

Contract: docs/api-contracts/api.md. Routes that depend on unfinished modules answer
501 with the owner and task id, so the UI can show "not built yet" instead of failing silently.
"""
from __future__ import annotations

import asyncio
import logging
from typing import Literal
from uuid import uuid4

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import PlainTextResponse, Response, StreamingResponse
from pydantic import BaseModel, Field

from ..benchmark import runner
from ..config import get_settings
from ..core.events import bus
from ..core.llm import BudgetedLLM, make_llm
from ..core.orchestrator import Orchestrator, request_cancel
from ..core.state import ProjectState
from ..core.traceability import traceability_warnings
from ..database import Database
from ..schemas.models import ProjectRequest, ProjectSession
from ..services import export, history
from ..services.project_graph import build_graph

router = APIRouter(prefix="/api")
_live: dict[str, ProjectState] = {}
_tasks: dict[str, asyncio.Task] = {}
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
    return {"status": "ok", "mode": s.mode, "llm_configured": bool(s.llm_api_key) or s.mode == "offline"}


@router.post("/projects", status_code=202)
async def start_project(req: ProjectRequest):
    s = get_settings()
    session = ProjectSession(id="pj_" + uuid4().hex[:8], title=req.description[:80], request=req,
                             run_label="live" if s.mode == "live" else "offline_demo")
    state = ProjectState(session=session)
    database = db()
    database.save(state)
    llm = BudgetedLLM(make_llm(s), s.token_budget(req.mode))
    orch = Orchestrator(state, llm, s, save=database.save)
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
                       "runs": len(st.test_runs)}}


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
def project_graph(session_id: str):
    return build_graph(get_state(session_id))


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
def update_project(session_id: str, body: dict):
    try:
        if "title" in body:
            history.rename(db(), session_id, body["title"])
        if "favorite" in body:
            history.set_favorite(db(), session_id, bool(body["favorite"]))
    except NotImplementedError as exc:
        not_ready(exc)
    return {"ok": True}


@router.delete("/projects/{session_id}")
def delete_project(session_id: str):
    try:
        history.delete(db(), session_id)
    except NotImplementedError as exc:
        not_ready(exc)
    return {"ok": True}


@router.get("/projects/{session_id}/export")
def export_project(session_id: str, format: Literal["json", "markdown", "package"] = "json"):
    # Any other format is rejected by FastAPI with 422 before this function runs.
    st = get_state(session_id)
    if format == "json":
        return PlainTextResponse(export.export_json(st), media_type="application/json")
    if format == "markdown":
        return PlainTextResponse(export.export_markdown(st), media_type="text/markdown")
    try:
        package = export.export_package(st)
    except NotImplementedError as exc:
        not_ready(exc)
    return Response(package, media_type="application/zip",
                    headers={"Content-Disposition": f'attachment; filename="{session_id}.zip"'})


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

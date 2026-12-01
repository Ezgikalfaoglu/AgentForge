"""HTTP + SSE API.  Owner: Nisa (backend/api).

Contract: docs/api-contracts/api.md. Routes that depend on unfinished modules answer
501 with the owner and task id, so the UI can show "not implemented yet" instead of failing silently.
"""
from __future__ import annotations

import asyncio
import json
from uuid import uuid4

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import PlainTextResponse, StreamingResponse

from ..config import get_settings
from ..core.events import bus
from ..core.llm import BudgetedLLM, make_llm
from ..core.orchestrator import Orchestrator
from ..core.state import ResearchState
from ..database import Database
from ..schemas.models import ResearchRequest, ResearchSession
from ..services import export, history
from ..services.knowledge_graph import build_graph
from ..services.search import make_search

router = APIRouter(prefix="/api")
_live: dict[str, ResearchState] = {}
_tasks: dict[str, asyncio.Task] = {}


def db() -> Database:
    return Database(get_settings().db_path)


def get_state(session_id: str) -> ResearchState:
    st = _live.get(session_id) or db().load(session_id)
    if not st:
        raise HTTPException(404, "Research session not found")
    return st


def not_ready(exc: NotImplementedError):
    raise HTTPException(501, str(exc))


@router.get("/health")
def health():
    s = get_settings()
    return {"status": "ok", "mode": s.mode, "llm_configured": bool(s.llm_api_key) or s.mode == "offline"}


@router.post("/research", status_code=202)
async def start_research(req: ResearchRequest):
    s = get_settings()
    session = ResearchSession(id="rs_" + uuid4().hex[:8], title=req.question[:80], request=req,
                              run_label="live" if s.mode == "live" else "offline_demo")
    state = ResearchState(session=session)
    database = db()
    database.save(state)
    llm = BudgetedLLM(make_llm(s), s.token_budget(req.mode))
    orch = Orchestrator(state, llm, make_search(s), s, save=database.save)
    _live[session.id] = state
    _tasks[session.id] = asyncio.create_task(orch.run())
    return {"id": session.id, "run_label": session.run_label}


@router.get("/research/history")
def research_history(q: str = "", status: str | None = None, favorite: bool | None = None):
    return history.search(db(), q, status, favorite)


@router.get("/research/{session_id}")
def get_research(session_id: str):
    st = get_state(session_id)
    return {"session": st.session, "plan": st.plan, "executions": st.executions,
            "counts": {"sources": len(st.sources), "evidence": len(st.evidence), "claims": len(st.claims)}}


@router.get("/research/{session_id}/events")
async def research_events(session_id: str, request: Request):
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
                if ev.type in ("research_completed", "research_failed", "research_cancelled"):
                    return
        finally:
            bus.unsubscribe(session_id, q)

    return StreamingResponse(stream(), media_type="text/event-stream")


@router.get("/research/{session_id}/graph")
def research_graph(session_id: str):
    return build_graph(get_state(session_id))


@router.get("/research/{session_id}/sources")
def research_sources(session_id: str):
    return list(get_state(session_id).sources.values())


@router.get("/research/{session_id}/evidence")
def research_evidence(session_id: str):
    return list(get_state(session_id).evidence.values())


@router.get("/research/{session_id}/claims")
def research_claims(session_id: str):
    st = get_state(session_id)
    return {"claims": list(st.claims.values()), "verification": st.verification}


@router.get("/research/{session_id}/report")
def research_report(session_id: str):
    st = get_state(session_id)
    if not st.report:
        raise HTTPException(409, "Report is not ready yet")
    return st.report


@router.post("/research/{session_id}/cancel")
def cancel_research(session_id: str):
    raise HTTPException(501, "Cancel is not implemented yet (owner: Berfin, task CA-03)")


@router.patch("/research/{session_id}")
def update_research(session_id: str, body: dict):
    try:
        if "title" in body:
            history.rename(db(), session_id, body["title"])
        if "favorite" in body:
            history.set_favorite(db(), session_id, bool(body["favorite"]))
    except NotImplementedError as exc:
        not_ready(exc)
    return {"ok": True}


@router.delete("/research/{session_id}")
def delete_research(session_id: str):
    try:
        history.delete(db(), session_id)
    except NotImplementedError as exc:
        not_ready(exc)
    return {"ok": True}


@router.get("/research/{session_id}/export")
def export_research(session_id: str, format: str = "json"):
    st = get_state(session_id)
    if format == "json":
        return PlainTextResponse(export.export_json(st), media_type="application/json")
    if format == "markdown":
        return PlainTextResponse(export.export_markdown(st), media_type="text/markdown")
    try:
        export.export_package(st)
    except NotImplementedError as exc:
        not_ready(exc)


@router.post("/benchmark")
def start_benchmark(body: dict | None = None):
    raise HTTPException(501, "Benchmark runs are not implemented yet (owner: Berfin, task CA-10)")


@router.get("/benchmark/{run_id}/results")
def benchmark_results(run_id: str):
    raise HTTPException(501, "Benchmark results are not implemented yet (owner: Berfin + Eda, tasks CA-10, RK-09)")


@router.get("/benchmark/questions")
def benchmark_questions():
    from ..benchmark.runner import load_questions

    return load_questions()


def sse_json(data) -> str:  # helper for tests
    return json.dumps(data)

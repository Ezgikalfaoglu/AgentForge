"""FastAPI entry point.  Run from the repo root:  uvicorn backend.main:app --reload"""
from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .api.routes import router
from .config import get_settings

app = FastAPI(title="AgentForge API · AI Software Development Team", version="0.1.0")
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
                   allow_methods=["*"], allow_headers=["*"])
app.include_router(router)


@app.get("/")
def root():
    return {"name": "AgentForge", "mode": get_settings().mode, "docs": "/docs"}

"""Shared research state.  Owner: Berfin (core).

One ResearchState per session. Agents read from it and the orchestrator writes their
validated outputs into it. It is saved to SQLite after every step (see database.py).
"""
from __future__ import annotations

from pydantic import BaseModel, Field

from ..schemas.events import ResearchEvent
from ..schemas.models import (AgentExecution, Claim, Evidence, ResearchPlan, ResearchReport, ResearchSession,
                              Source, VerificationResult)


class ResearchState(BaseModel):
    session: ResearchSession
    plan: ResearchPlan | None = None
    sources: dict[str, Source] = Field(default_factory=dict)
    evidence: dict[str, Evidence] = Field(default_factory=dict)
    claims: dict[str, Claim] = Field(default_factory=dict)
    verification: list[VerificationResult] = Field(default_factory=list)
    report: ResearchReport | None = None
    executions: list[AgentExecution] = Field(default_factory=list)
    events: list[ResearchEvent] = Field(default_factory=list)
    extra_search_rounds: int = 0

    def next_id(self, prefix: str, existing: dict | list) -> str:
        return f"{prefix}{len(existing) + 1}"

    def add_source(self, src: Source) -> Source:
        """Adds a source unless one with the same DOI / arXiv id already exists. Returns the kept record."""
        for s in self.sources.values():
            if (src.doi and s.doi == src.doi) or (src.arxiv_id and s.arxiv_id == src.arxiv_id):
                s.subquestion_ids = sorted(set(s.subquestion_ids) | set(src.subquestion_ids))
                return s
        self.sources[src.id] = src
        return src

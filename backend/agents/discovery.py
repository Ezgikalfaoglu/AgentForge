"""Agent 02 · Source Discovery.  Owner: Eda.

Input:  ResearchSubquestion (+ request filters)
Output: list[Source] linked to the subquestion. No LLM call: real API results only.

TODO(eda, RK-01..RK-04): relevance ranking with documented criteria, per-API error handling,
year/source-type filters, limits per mode (quick 4 / deep 8 per branch).
"""
from __future__ import annotations

from ..schemas.models import ResearchRequest, ResearchSubquestion, Source
from ..services.search import SearchProvider
from ..services.sources import normalize


class DiscoveryAgent:
    name = "discovery"

    def __init__(self, search: SearchProvider):
        self.search = search
        self.last_attempts = 1

    def run(self, subq: ResearchSubquestion, request: ResearchRequest, limit: int, extra_query: str | None = None) -> list[Source]:
        queries = [extra_query] if extra_query else [q.text for q in subq.queries] or [subq.text]
        found: list[Source] = []
        for q in queries:
            for raw in self.search.search(q, subquestion_id=subq.id, limit=limit, year_from=request.year_from):
                found.append(normalize(raw, subq.id))
        return found[:limit]

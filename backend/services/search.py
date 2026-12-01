"""Academic search providers.  Owner: Eda.

Every provider returns raw dicts in this shape (normalized later by services/sources.py):
  {title, authors[list[str]], year, venue, source_type, doi, arxiv_id, url, abstract, origin_api}

TODO(eda, RK-01): OpenAlexSearch.search  -> GET https://api.openalex.org/works?search=...&per-page=...
                  (send mailto=OPENALEX_EMAIL, rebuild abstract from abstract_inverted_index)
TODO(eda, RK-02): ArxivSearch.search     -> GET http://export.arxiv.org/api/query?search_query=...
                  (Atom XML; respect arXiv's rate guidance, one request every ~3 s)
TODO(eda, RK-03): timeouts, retries with backoff, and a clear error when an API is down.
Never invent records. If an API fails, return what was really found and report the failure.
"""
from __future__ import annotations

import json
from typing import Protocol

from ..core.llm import FIXTURE


class SearchProvider(Protocol):
    name: str

    def search(self, query: str, *, subquestion_id: str, limit: int, year_from: int | None) -> list[dict]: ...


class FixtureSearch:
    """Offline demo only: returns the real papers stored in fixtures/offline_demo.json."""

    name = "fixture"

    def __init__(self) -> None:
        self.sources = json.loads(FIXTURE.read_text(encoding="utf-8"))["sources"]
        self.calls: list[str] = []

    def search(self, query: str, *, subquestion_id: str, limit: int, year_from: int | None) -> list[dict]:
        self.calls.append(query)
        if query.startswith("extra:"):
            return []  # the offline demo has no extra papers; the loop must stop on its own
        hits = [dict(s, origin_api="fixture") for s in self.sources if subquestion_id in s["subquestion_ids"]]
        return hits[:limit]


class OpenAlexSearch:
    name = "openalex"

    def __init__(self, email: str, timeout: float):
        self.email, self.timeout = email, timeout

    def search(self, query: str, *, subquestion_id: str, limit: int, year_from: int | None) -> list[dict]:
        raise NotImplementedError("OpenAlex search is not implemented yet (owner: Eda, task RK-01)")


class ArxivSearch:
    name = "arxiv"

    def __init__(self, timeout: float):
        self.timeout = timeout

    def search(self, query: str, *, subquestion_id: str, limit: int, year_from: int | None) -> list[dict]:
        raise NotImplementedError("arXiv search is not implemented yet (owner: Eda, task RK-02)")


class CombinedSearch:
    """Queries every provider and keeps going when one fails."""

    name = "combined"

    def __init__(self, providers: list[SearchProvider]):
        self.providers = providers
        self.errors: list[str] = []

    def search(self, query: str, *, subquestion_id: str, limit: int, year_from: int | None) -> list[dict]:
        out: list[dict] = []
        for p in self.providers:
            try:
                out += p.search(query, subquestion_id=subquestion_id, limit=limit, year_from=year_from)
            except Exception as exc:  # noqa: BLE001 - one API failing must not stop the run
                self.errors.append(f"{p.name}: {exc}")
        if not out and self.errors:
            raise RuntimeError("; ".join(self.errors))
        return out


def make_search(settings) -> SearchProvider:
    if settings.mode == "offline":
        return FixtureSearch()
    return CombinedSearch([OpenAlexSearch(settings.openalex_email, settings.http_timeout_seconds),
                           ArxivSearch(settings.http_timeout_seconds)])

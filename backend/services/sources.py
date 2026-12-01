"""Source normalization and duplicate detection.  Owner: Eda.

TODO(eda, RK-04): title-similarity duplicate check (DOI / arXiv id exact match is done in
ResearchState.add_source), venue + source_type mapping, documented relevance score.
"""
from __future__ import annotations

import re

from ..schemas.models import Source


def normalize_title(title: str) -> str:
    return re.sub(r"[^a-z0-9 ]", "", title.lower()).strip()


def normalize(raw: dict, subquestion_id: str) -> Source:
    """Turns one raw provider dict into a Source. The id is assigned later by the orchestrator."""
    return Source(
        id=raw.get("id") or "S?",
        title=raw["title"].strip(),
        authors=list(raw.get("authors") or []),
        year=raw.get("year"),
        venue=raw.get("venue"),
        source_type=raw.get("source_type") or "preprint",
        doi=(raw.get("doi") or None),
        arxiv_id=(raw.get("arxiv_id") or None),
        url=raw["url"],
        abstract=raw.get("abstract"),
        access=raw.get("access") or ("abstract" if raw.get("abstract") else "metadata"),
        origin_api=raw.get("origin_api", "fixture"),
        subquestion_ids=[subquestion_id],
    )

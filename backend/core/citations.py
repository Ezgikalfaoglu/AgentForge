"""Citation validation.  Owner: Berfin (core).

The Synthesis agent may only cite source ids that exist in the research state.
Citations are written as [S1] in report markdown.
"""
from __future__ import annotations

import re

from ..schemas.models import ResearchReport

CITE = re.compile(r"\[(S\d+)\]")


def cited_ids(markdown: str) -> list[str]:
    seen: list[str] = []
    for sid in CITE.findall(markdown):
        if sid not in seen:
            seen.append(sid)
    return seen


def validate_report(report: ResearchReport, known_source_ids: set[str]) -> ResearchReport:
    """Fills citations, references and invalid_citations. Never silently drops an invalid id."""
    refs: list[str] = []
    invalid: list[str] = []
    for section in report.sections:
        ids = cited_ids(section.body_markdown)
        section.citations = ids
        for sid in ids:
            if sid not in known_source_ids:
                if sid not in invalid:
                    invalid.append(sid)
            elif sid not in refs:
                refs.append(sid)
    report.references = refs
    report.invalid_citations = invalid
    return report

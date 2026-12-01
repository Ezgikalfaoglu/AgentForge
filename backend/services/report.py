"""Report rendering helpers.  Owner: Azra.

TODO(azra, GA-06): APA reference strings, numbered citation mode ([1] instead of [S1]) for
the Report Studio, limitations section generated from verification results.
"""
from __future__ import annotations

from ..core.state import ResearchState


def reference_line(state: ResearchState, source_id: str) -> str:
    s = state.sources[source_id]
    authors = ", ".join(s.authors[:3]) + (" et al." if len(s.authors) > 3 else "")
    where = f"arXiv:{s.arxiv_id}" if s.arxiv_id else (f"doi:{s.doi}" if s.doi else s.url)
    return f"[{s.id}] {authors} ({s.year}). {s.title}. {where}"


def to_markdown(state: ResearchState) -> str:
    if not state.report:
        return ""
    r = state.report
    label = "Offline demo (fixed data)" if state.session.run_label == "offline_demo" else "Live research"
    lines = [f"# {r.title}", "", f"_Question: {state.session.request.question}_", f"_Run: {label}_", ""]
    for sec in r.sections:
        lines += [f"## {sec.title}", "", sec.body_markdown, ""]
    lines += ["## References", ""] + [reference_line(state, sid) for sid in r.references]
    if r.invalid_citations:
        lines += ["", f"> Invalid citations removed from trust: {', '.join(r.invalid_citations)}"]
    return "\n".join(lines) + "\n"

"""Benchmark metrics.  Owner: Eda.

Each function takes a finished ResearchState and returns a float, or None when the metric
cannot be measured for that run. Never return a guessed value.

Implemented as the reference example: citation_validity.
TODO(eda, RK-09): source_relevance (documented rubric), unsupported_claim_rate, research_coverage,
evidence_traceability, completion and iteration counts. Human-judged metrics read from
evaluation/results/ratings.csv (see docs/architecture/evaluation.md).
"""
from __future__ import annotations

from ..core.state import ResearchState


def citation_validity(state: ResearchState) -> float | None:
    if not state.report:
        return None
    total = sum(len(s.citations) for s in state.report.sections)
    if total == 0:
        return None
    valid = sum(1 for s in state.report.sections for c in s.citations if c in state.sources)
    return valid / total


def execution_seconds(state: ResearchState) -> float | None:
    s = state.session
    return (s.updated_at - s.created_at).total_seconds() if s.status == "completed" else None


def tokens_used(state: ResearchState) -> float | None:
    return float(state.session.tokens_used) if state.session.tokens_used else None


def research_iterations(state: ResearchState) -> float:
    return float(state.extra_search_rounds)


def unsupported_claim_rate(state: ResearchState) -> float | None:
    raise NotImplementedError("owner: Eda, task RK-09")


def research_coverage(state: ResearchState) -> float | None:
    raise NotImplementedError("owner: Eda, task RK-09")


def evidence_traceability(state: ResearchState) -> float | None:
    raise NotImplementedError("owner: Eda, task RK-09")


ALL = {"citation_validity": citation_validity, "execution_seconds": execution_seconds,
       "tokens_used": tokens_used, "research_iterations": research_iterations}

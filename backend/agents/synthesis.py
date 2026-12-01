"""Agent 05 · Synthesis.  Owner: Azra.

Input:  plan, verified claims, evidence, source list (ids + titles)
Output: ResearchReport whose markdown cites sources as [S1]. core/citations.py validates them.

TODO(azra, GA-04..GA-07): section structure (summary, findings, disagreements, gaps,
limitations, conclusion), never use unverified claims as findings, tests.
"""
from __future__ import annotations

from ..schemas.models import Claim, Evidence, ResearchPlan, ResearchReport, Source
from .base import BaseAgent


class SynthesisAgent(BaseAgent):
    name = "synthesis"
    prompt_file = "synthesis.md"
    output_model = ResearchReport

    def run(self, plan: ResearchPlan, claims: dict[str, Claim], evidence: dict[str, Evidence],
            sources: dict[str, Source]) -> ResearchReport:
        return self.call({
            "objective": plan.objective,
            "claims": [c.model_dump() for c in claims.values()],
            "evidence": [e.model_dump(include={"id", "source_id", "text", "kind"}) for e in evidence.values()],
            "sources": [{"id": s.id, "title": s.title, "year": s.year} for s in sources.values()],
        })

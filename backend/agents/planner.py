"""Agent 01 · Research Planner.  Owner: Azra.

Input:  ResearchRequest
Output: ResearchPlan (objective, 3-5 subquestions with search queries, constraints, order)

TODO(azra, GA-01..GA-03): tune prompts/planner.md, enforce request.branches, add query
variants per API (OpenAlex keywords vs arXiv phrasing), unit tests with a fake LLM.
"""
from __future__ import annotations

from ..schemas.models import ResearchPlan, ResearchRequest
from .base import BaseAgent


class PlannerAgent(BaseAgent):
    name = "planner"
    prompt_file = "planner.md"
    output_model = ResearchPlan

    def run(self, request: ResearchRequest) -> ResearchPlan:
        plan: ResearchPlan = self.call({"question": request.question, "branches": request.branches,
                                        "source_types": request.source_types, "year_from": request.year_from})
        # Stable ids, whatever the model returned.
        for i, sq in enumerate(plan.subquestions[: request.branches], start=1):
            sq.id = f"SQ{i}"
        plan.subquestions = plan.subquestions[: request.branches]
        if not plan.order:
            plan.order = [sq.id for sq in plan.subquestions]
        return plan

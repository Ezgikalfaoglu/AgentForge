"""Agent 03 · Evidence Extraction.  Owner: Eda.

Input:  one Source (abstract fenced as untrusted text) + its subquestions
Output: evidence records for that source + candidate claims that cite evidence ids

TODO(eda, RK-05..RK-07): mark full-text vs abstract evidence, record limitations,
skip metadata-only sources cleanly, tests with a fake LLM.
"""
from __future__ import annotations

from pydantic import BaseModel, Field

from ..schemas.models import Source
from .base import BaseAgent, fence


class EvidenceDraft(BaseModel):
    id: str
    subquestion_id: str
    text: str
    limitations: str | None = None


class ClaimDraft(BaseModel):
    id: str
    text: str
    subquestion_id: str
    evidence_for: list[str] = Field(default_factory=list)
    evidence_against: list[str] = Field(default_factory=list)


class EvidenceOutput(BaseModel):
    evidence: list[EvidenceDraft] = Field(default_factory=list)
    claims: list[ClaimDraft] = Field(default_factory=list)


class EvidenceAgent(BaseAgent):
    name = "evidence"
    prompt_file = "evidence.md"
    output_model = EvidenceOutput

    def run(self, source: Source, subquestions: dict[str, str], known_evidence: list[dict]) -> EvidenceOutput:
        return self.call({
            "source": {"id": source.id, "title": source.title, "year": source.year, "access": source.access,
                       "content": fence(source.abstract)},
            "subquestions": subquestions,
            "known_evidence": known_evidence,
        })

"""Agent 04 · Verification.  Owner: Berfin.

Input:  claims + their evidence + source ids
Output: VerificationResult per claim (supported / conflicting / insufficient_evidence / unverified)

The LLM judges the evidence, then code enforces the 2-independent-sources rule, so a model
can never mark a claim supported on a single source.

TODO(berfin, CA-05..CA-07): contradiction detection rules, better needs_more_search queries,
tests for every status.
"""
from __future__ import annotations

from pydantic import BaseModel, Field

from ..schemas.models import Claim, Evidence, VerificationResult
from .base import BaseAgent

MIN_INDEPENDENT_SOURCES = 2


class VerificationOutput(BaseModel):
    results: list[VerificationResult] = Field(default_factory=list)


def enforce_rules(result: VerificationResult, claim: Claim, evidence: dict[str, Evidence]) -> VerificationResult:
    sources_for = {evidence[e].source_id for e in claim.evidence_for if e in evidence}
    sources_against = {evidence[e].source_id for e in claim.evidence_against if e in evidence}
    if result.status == "supported" and len(sources_for) < MIN_INDEPENDENT_SOURCES:
        result.status = "insufficient_evidence"
        result.needs_more_search = True
        result.rationale += f" (Downgraded: needs {MIN_INDEPENDENT_SOURCES} independent sources.)"
    if sources_for and sources_against and result.status == "supported":
        result.status = "conflicting"
    return result


class VerificationAgent(BaseAgent):
    name = "verification"
    prompt_file = "verification.md"
    output_model = VerificationOutput

    def run(self, claims: dict[str, Claim], evidence: dict[str, Evidence], round_no: int) -> list[VerificationResult]:
        payload = {"round": round_no, "claims": [c.model_dump() for c in claims.values()],
                   "evidence": [e.model_dump() for e in evidence.values()]}
        out: VerificationOutput = self.call(payload)
        results = []
        for r in out.results:
            if r.claim_id in claims:
                r.round = round_no
                results.append(enforce_rules(r, claims[r.claim_id], evidence))
        return results

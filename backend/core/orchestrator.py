"""Research orchestrator.  Owner: Berfin.

Flow:  plan -> (per subquestion, concurrently) discover -> extract -> verify
       -> bounded loop: insufficient evidence -> extra search -> extract -> verify
       -> synthesis -> citation validation -> report

Every step is an AgentExecution and publishes ResearchEvent records. No fixed timers:
the UI only moves when a real step finishes.

TODO(berfin, CA-01..CA-04): cancellation (POST /cancel), per-step timeouts, parallel extraction
limits, resume after failure.
"""
from __future__ import annotations

import asyncio
from typing import Callable

from ..agents.discovery import DiscoveryAgent
from ..agents.evidence import EvidenceAgent
from ..agents.planner import PlannerAgent
from ..agents.synthesis import SynthesisAgent
from ..agents.verification import VerificationAgent
from ..config import Settings
from ..schemas.events import ResearchEvent
from ..schemas.models import AgentExecution, Claim, Evidence, utcnow
from .citations import validate_report
from .events import bus
from .llm import BudgetedLLM
from .state import ResearchState

PER_BRANCH = {"quick": 4, "deep": 8}


class Orchestrator:
    def __init__(self, state: ResearchState, llm: BudgetedLLM, search, settings: Settings,
                 save: Callable[[ResearchState], None] | None = None):
        self.state, self.llm, self.settings = state, llm, settings
        self.save = save or (lambda s: None)
        self.planner = PlannerAgent(llm)
        self.discovery = DiscoveryAgent(search)
        self.extractor = EvidenceAgent(llm)
        self.verifier = VerificationAgent(llm)
        self.synthesizer = SynthesisAgent(llm)

    # ---- events -------------------------------------------------------------------------
    def emit(self, type_: str, agent: str | None = None, status: str = "info", entity_ids=(), **payload) -> None:
        ev = ResearchEvent(session_id=self.state.session.id, type=type_, agent=agent, status=status,
                           entity_ids=list(entity_ids), payload=payload)
        self.state.events.append(ev)
        bus.publish(ev)

    async def step(self, agent: str, task: str, fn, *args):
        x = AgentExecution(id=f"X{len(self.state.executions) + 1}", agent=agent, task=task)
        self.state.executions.append(x)
        self.emit("agent_started", agent, "running", [x.id], task=task)
        before = self.llm.used
        try:
            result = await asyncio.to_thread(fn, *args)
            x.status = "done"
            return result
        except Exception as exc:
            x.status, x.error = "failed", str(exc)
            raise
        finally:
            x.finished_at = utcnow()
            x.tokens_in = self.llm.used - before  # split in/out: TODO(berfin, CA-08)
            owner = {"planner": self.planner, "evidence": self.extractor, "verification": self.verifier,
                     "synthesis": self.synthesizer, "discovery": self.discovery}.get(agent)
            x.attempts = getattr(owner, "last_attempts", 1) or 1
            if x.attempts > 1:
                x.note = "Output was invalid on the first attempt and was retried once."
            self.emit("agent_finished", agent, "done" if x.status == "done" else "error", [x.id], task=task)

    # ---- pipeline -----------------------------------------------------------------------
    async def run(self) -> ResearchState:
        st = self.state
        st.session.status = "running"
        self.emit("research_started", "orchestrator", "running", question=st.session.request.question,
                  run_label=st.session.run_label)
        try:
            await self._plan()
            await self._discover_and_extract()
            await self._verify(round_no=1)
            await self._adaptive_loop()
            await self._synthesize()
            st.session.status = "completed"
            self.emit("research_completed", "orchestrator", "done")
        except Exception as exc:  # noqa: BLE001 - every failure is reported, never hidden
            st.session.status, st.session.error = "failed", str(exc)
            self.emit("research_failed", "orchestrator", "error", error=str(exc))
        finally:
            st.session.tokens_used = self.llm.used
            st.session.updated_at = utcnow()
            self.save(st)
        return st

    async def _plan(self) -> None:
        plan = await self.step("planner", "Split the question into subquestions", self.planner.run, self.state.session.request)
        self.state.plan = plan
        self.emit("plan_created", "planner", "done", [sq.id for sq in plan.subquestions], objective=plan.objective)
        for sq in plan.subquestions:
            self.emit("subquestion_created", "planner", "done", [sq.id], text=sq.text)
        self.save(self.state)

    async def _discover(self, sq, extra_query: str | None = None) -> list[str]:
        limit = PER_BRANCH[self.state.session.request.mode]
        found = await self.step("discovery", f"Search sources for {sq.id}", self.discovery.run, sq,
                                self.state.session.request, limit, extra_query)
        new_ids = []
        for src in found:
            src.id = f"S{len(self.state.sources) + 1}" if src.id in ("S?", "") or src.id in self.state.sources else src.id
            kept = self.state.add_source(src)
            if kept is src:
                new_ids.append(src.id)
                self.emit("source_discovered", "discovery", "done", [src.id, sq.id], title=src.title, url=src.url)
        return new_ids

    async def _extract(self, source_ids: list[str]) -> None:
        plan = self.state.plan
        subqs = {sq.id: sq.text for sq in plan.subquestions}
        for sid in source_ids:
            src = self.state.sources[sid]
            out = await self.step("evidence", f"Extract evidence from {sid}", self.extractor.run, src, subqs,
                                  [{"id": e.id, "text": e.text} for e in self.state.evidence.values()])
            for d in out.evidence:
                ev = Evidence(id=d.id if d.id not in self.state.evidence else f"E{len(self.state.evidence) + 1}",
                              source_id=sid, subquestion_id=d.subquestion_id, text=d.text, limitations=d.limitations)
                self.state.evidence[ev.id] = ev
                self.emit("evidence_extracted", "evidence", "done", [ev.id, sid], text=ev.text, kind=ev.kind)
            for c in out.claims:
                if c.id not in self.state.claims:
                    claim = Claim(**c.model_dump())
                    self.state.claims[claim.id] = claim
                    self.emit("claim_created", "evidence", "done", [claim.id, *claim.evidence_for], text=claim.text)
        self.save(self.state)

    async def _discover_and_extract(self) -> None:
        batches = await asyncio.gather(*(self._discover(sq) for sq in self.state.plan.subquestions))
        await self._extract([sid for b in batches for sid in b])

    async def _verify(self, round_no: int) -> list:
        if not self.state.claims:
            return []
        results = await self.step("verification", f"Check claims, round {round_no}", self.verifier.run,
                                  self.state.claims, self.state.evidence, round_no)
        self.state.verification += results
        for r in results:
            self.state.claims[r.claim_id].status = r.status
            self.emit("verification_completed", "verification", "done", [r.claim_id], claim_status=r.status, rationale=r.rationale, round=round_no)
            if r.status == "conflicting":
                self.emit("contradiction_detected", "verification", "warning", [r.claim_id])
            if r.status == "insufficient_evidence":
                self.emit("research_gap_detected", "verification", "warning", [r.claim_id])
        self.save(self.state)
        return results

    async def _adaptive_loop(self) -> None:
        limit = self.settings.extra_rounds(self.state.session.request.mode)
        round_no = 1
        while self.state.extra_search_rounds < limit:
            open_claims = [c for c in self.state.claims.values() if c.status == "insufficient_evidence"]
            if not open_claims:
                return
            self.state.extra_search_rounds += 1
            round_no += 1
            new_ids: list[str] = []
            for c in open_claims:
                sq = next(s for s in self.state.plan.subquestions if s.id == c.subquestion_id)
                self.emit("additional_search_started", "orchestrator", "running", [c.id, sq.id], round=round_no)
                new_ids += await self._discover(sq, extra_query=f"extra:{c.text}")
            if not new_ids:
                self.emit("research_gap_detected", "orchestrator", "warning", [c.id for c in open_claims],
                          note="Extra search found no new sources. Claims stay insufficient.")
                return
            await self._extract(new_ids)
            await self._verify(round_no)

    async def _synthesize(self) -> None:
        st = self.state
        report = await self.step("synthesis", "Write the cited report", self.synthesizer.run,
                                 st.plan, st.claims, st.evidence, st.sources)
        st.report = validate_report(report, set(st.sources))
        self.emit("report_generated", "synthesis", "done" if not st.report.invalid_citations else "warning",
                  st.report.references, invalid_citations=st.report.invalid_citations)

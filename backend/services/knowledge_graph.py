"""Builds the Research Canopy graph from the research state.  Owner: Eda.

The frontend must not invent nodes: every node and edge here comes from a stored record.

TODO(eda, RK-08): insight nodes, agent-flow graph mode, evidence-network mode.
"""
from __future__ import annotations

from ..core.state import ResearchState
from ..schemas.models import GraphEdge, GraphNode, ResearchGraph

CLAIM_EDGE = {"supported": "supports", "conflicting": "contradicts", "insufficient_evidence": "insufficient", "unverified": "pending"}


def build_graph(state: ResearchState) -> ResearchGraph:
    nodes: list[GraphNode] = [GraphNode(id="Q", kind="question", label=state.session.request.question)]
    edges: list[GraphEdge] = []

    def edge(a: str, b: str, kind: str) -> None:
        edges.append(GraphEdge(id=f"{a}->{b}", source=a, target=b, kind=kind))

    if state.plan:
        for sq in state.plan.subquestions:
            nodes.append(GraphNode(id=sq.id, kind="subquestion", label=sq.text))
            edge("Q", sq.id, "generates")
    for s in state.sources.values():
        nodes.append(GraphNode(id=s.id, kind="source", label=s.title, data={"year": s.year, "url": s.url, "access": s.access}))
        for sq in s.subquestion_ids:
            edge(sq, s.id, "retrieved")
    for e in state.evidence.values():
        nodes.append(GraphNode(id=e.id, kind="evidence", label=e.text, data={"kind": e.kind}))
        edge(e.source_id, e.id, "extracts")
    for c in state.claims.values():
        nodes.append(GraphNode(id=c.id, kind="claim", label=c.text, status=c.status))
        for e in c.evidence_for:
            edge(e, c.id, CLAIM_EDGE.get(c.status, "supports") if c.status != "conflicting" else "supports")
        for e in c.evidence_against:
            edge(e, c.id, "contradicts")
    nodes.append(GraphNode(id="REPORT", kind="report", label=state.report.title if state.report else "Report",
                           status="ready" if state.report else "pending"))
    for c in state.claims.values():
        if c.status in ("supported", "conflicting"):
            edge(c.id, "REPORT", "synthesizes" if state.report else "pending")
    return ResearchGraph(nodes=nodes, edges=edges)

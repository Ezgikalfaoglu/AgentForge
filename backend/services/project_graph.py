"""Build Canopy graph, derived only from ProjectState.  Owner: Eda.

request -> user stories (generates) -> planned files (implements) and tests (verifies)
tests -> latest test run (runs); fix rounds (fixes); reviewer -> request (reviews).
The graph never shows anything the state does not hold.

TODO(eda, RK-08): layout hints per node kind and a "story focus" mode (only one story's chain).
"""
from __future__ import annotations

from ..core.state import ProjectState
from ..core.traceability import outcomes_by_test
from ..schemas.models import GraphEdge, GraphNode, ProjectGraph


def build_graph(state: ProjectState) -> ProjectGraph:
    nodes: list[GraphNode] = [GraphNode(id="REQ", kind="request", label=state.session.request.description[:120])]
    edges: list[GraphEdge] = []

    def link(a: str, b: str, kind: str) -> None:
        edges.append(GraphEdge(id=f"{a}->{b}", source=a, target=b, kind=kind))

    trace = {t.story_id: t for t in state.traceability}
    if state.requirements:
        for s in state.requirements.stories:
            nodes.append(GraphNode(id=s.id, kind="story", label=s.story, status=trace[s.id].status if s.id in trace else None,
                                   data={"criteria": [c.model_dump() for c in s.acceptance_criteria]}))
            link("REQ", s.id, "generates")
    if state.design:
        for f in state.design.files:
            if f.path.startswith("tests/"):
                continue
            nodes.append(GraphNode(id=f.path, kind="file", label=f.path, data={"purpose": f.purpose}))
            for sid in f.stories:
                link(sid, f.path, "implements")
    outcome = outcomes_by_test(state.last_run.results if state.last_run else [])
    if state.tests:
        for cov in state.tests.coverage:
            nodes.append(GraphNode(id=cov.test, kind="test", label=cov.test, status=outcome.get(cov.test),
                                   data={"criteria": cov.criteria}))
            for sid in sorted({c.split(".")[0] for c in cov.criteria}):
                link(sid, cov.test, "verifies")
    for run in state.test_runs:
        nodes.append(GraphNode(id=run.id, kind="run", label=f"Run {run.id} · {run.passed}/{run.total} passed",
                               status="passed" if run.ok else "failing", data={"round": run.round}))
    if state.test_runs and state.tests:
        last = state.test_runs[-1].id
        for cov in state.tests.coverage:
            link(cov.test, last, "runs")
        for prev, nxt in zip(state.test_runs, state.test_runs[1:]):
            link(prev.id, nxt.id, "fixes")
    if state.review:
        nodes.append(GraphNode(id="REVIEW", kind="review", label=f"Review: {state.review.verdict}",
                               status=state.review.verdict))
        if state.test_runs:
            link(state.test_runs[-1].id, "REVIEW", "reviews")
    ids = {n.id for n in nodes}
    return ProjectGraph(nodes=nodes, edges=[e for e in edges if e.source in ids and e.target in ids])

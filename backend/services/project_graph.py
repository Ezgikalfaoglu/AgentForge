"""Build Canopy graph, derived only from ProjectState.  Owner: Eda.

request -> user stories (generates) -> planned files (implements) and tests (verifies)
tests -> latest test run (runs); fix rounds (fixes); reviewer -> request (reviews).
The graph never shows anything the state does not hold.

Modes (RK-08), chosen with GET /projects/{id}/graph?mode=...:
  build   (default) the whole build tree above, as Build Canopy (FS-04) draws it.
  story   only one story's chain: request -> the story -> its files and tests -> runs -> review.
          Needs story=<story id>; an unknown story id raises GraphModeError.
  agents  the agent flow: request -> every agent call in the order it ran (state.executions).
          Edges: "runs" into a test run, "fixes" into a fix round, "reviews" into the review,
          "generates" for every other hand-over.
Every node gets data["layer"], a layout hint (0 = request, then left to right). Edges are kept only
when both ends exist, and each node and edge id appears once.
"""
from __future__ import annotations

from ..core.state import ProjectState
from ..core.traceability import outcomes_by_test
from ..schemas.models import GraphEdge, GraphNode, ProjectGraph


MODES = ("build", "story", "agents")
LAYER = {"request": 0, "story": 1, "file": 2, "test": 3, "run": 4, "review": 5}


class GraphModeError(ValueError):
    """Unknown mode, or story mode without a known story id. The message is written for the user."""


def build_graph(state: ProjectState, mode: str = "build", story: str | None = None) -> ProjectGraph:
    if mode == "build":
        return _build_tree(state)
    if mode == "story":
        return _story_focus(state, story)
    if mode == "agents":
        return _agent_flow(state)
    raise GraphModeError(f"Unknown graph mode {mode!r}. Use one of: {', '.join(MODES)}.")


def _finish(nodes: list[GraphNode], edges: list[GraphEdge]) -> ProjectGraph:
    """One node per id, one edge per id, only edges between existing nodes, layout hint on every node."""
    unique: dict[str, GraphNode] = {}
    for n in nodes:
        if n.id not in unique:
            n.data.setdefault("layer", LAYER.get(n.kind, 0))
            unique[n.id] = n
    kept: dict[str, GraphEdge] = {}
    for e in edges:
        if e.source in unique and e.target in unique and e.id not in kept:
            kept[e.id] = e
    return ProjectGraph(nodes=list(unique.values()), edges=list(kept.values()))


def _build_tree(state: ProjectState) -> ProjectGraph:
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
    return _finish(nodes, edges)


def _story_focus(state: ProjectState, story: str | None) -> ProjectGraph:
    known = [s.id for s in state.requirements.stories] if state.requirements else []
    if not story or story not in known:
        listed = ", ".join(known) if known else "none yet"
        raise GraphModeError(f"Story mode needs a known story id (story=...). Stories in this project: {listed}.")
    full = _build_tree(state)
    by_id = {n.id: n for n in full.nodes}
    keep = {"REQ", story}
    keep |= {e.target for e in full.edges if e.source == story and e.kind in ("implements", "verifies")}
    tests = {i for i in keep if by_id[i].kind == "test"}
    if tests:  # the runs and the review are part of the chain only when one of its tests ran
        keep |= {n.id for n in full.nodes if n.kind in ("run", "review")}
    nodes = [n for n in full.nodes if n.id in keep]
    edges = [e for e in full.edges if e.source in keep and e.target in keep]
    return _finish(nodes, edges)


def _agent_flow(state: ProjectState) -> ProjectGraph:
    nodes: list[GraphNode] = [GraphNode(id="REQ", kind="request", label=state.session.request.description[:120])]
    edges: list[GraphEdge] = []
    prev, seen_developer = "REQ", False
    for i, x in enumerate(state.executions, start=1):
        nodes.append(GraphNode(id=x.id, kind="agent", label=f"{x.agent}: {x.task}", status=x.status, data={
            "layer": i, "agent": x.agent, "task": x.task, "tokens_in": x.tokens_in, "tokens_out": x.tokens_out,
            "attempts": x.attempts, "error": x.error}))
        if x.agent == "reviewer":
            kind = "reviews"
        elif x.agent == "developer" and seen_developer:
            kind = "fixes"
        elif x.agent == "qa" and x.task.lower().startswith("run tests"):
            kind = "runs"
        else:
            kind = "generates"
        seen_developer = seen_developer or x.agent == "developer"
        edges.append(GraphEdge(id=f"{prev}->{x.id}", source=prev, target=x.id, kind=kind))
        prev = x.id
    return _finish(nodes, edges)

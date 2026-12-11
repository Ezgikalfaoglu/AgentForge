"""Build Canopy graph modes.

Owner: Eda
Task: RK-08 (all three modes come only from state records; every edge connects existing nodes)
"""
import pytest

from backend.core.orchestrator import Orchestrator
from backend.core.traceability import build_traceability
from backend.schemas import models
from backend.schemas.models import Design, Requirements
from backend.services.project_graph import LAYER, MODES, GraphModeError, build_graph


@pytest.fixture
async def finished(state, llm, settings):
    """A full offline project: stories, files, tests, two test runs, a fix round and a review."""
    return await Orchestrator(state, llm, settings).run()


@pytest.fixture
def small(state):
    """Two stories; US-2 has a file but no test."""
    state.requirements = Requirements(summary="s", assumptions=[], stories=[
        {"id": "US-1", "story": "add", "acceptance_criteria": [{"id": "US-1.1", "text": "a"}]},
        {"id": "US-2", "story": "list", "acceptance_criteria": [{"id": "US-2.1", "text": "b"}]},
    ])
    state.design = Design(components=["API"], interfaces=["add", "list"], files=[
        {"path": "app.py", "purpose": "API", "stories": ["US-1", "US-2"]},
        {"path": "store.py", "purpose": "storage", "stories": ["US-2"]},
        {"path": "tests/test_app.py", "purpose": "tests", "stories": ["US-1"]},
    ])
    state.tests = models.TestBundle(files=[{"path": "tests/test_app.py", "content": "def test_add():\n    pass\n"}],
                                    coverage=[{"test": "test_add", "criteria": ["US-1.1"]}])
    state.test_runs = [models.TestRun(id="R1", round=0, passed=1, failed=0, errors=0, ok=True,
                                      results=[models.TestResult(name="test_add", outcome="passed")])]
    state.traceability = build_traceability(state)
    return state


def check_integrity(graph):
    ids = [n.id for n in graph.nodes]
    assert len(ids) == len(set(ids)), "a node id appears twice"
    assert len({e.id for e in graph.edges}) == len(graph.edges), "an edge id appears twice"
    for e in graph.edges:
        assert e.source in ids and e.target in ids, f"edge {e.id} points to a missing node"
    for n in graph.nodes:
        assert isinstance(n.data.get("layer"), int)


# ---- every mode: only state records, no loose edges ------------------------------------------------
async def test_every_mode_is_consistent_on_a_full_project(finished):
    story = finished.requirements.stories[0].id
    for mode in MODES:
        check_integrity(build_graph(finished, mode, story=story))


def test_every_mode_works_on_an_empty_project(state):
    check_integrity(build_graph(state))
    check_integrity(build_graph(state, "agents"))
    with pytest.raises(GraphModeError, match="none yet"):
        build_graph(state, "story", story="US-1")


def test_unknown_mode_is_refused(state):
    with pytest.raises(GraphModeError, match="Unknown graph mode"):
        build_graph(state, "galaxy")


# ---- build mode -------------------------------------------------------------------------------------------
def test_build_mode_is_the_default(small):
    assert build_graph(small) == build_graph(small, "build")


def test_build_mode_contents(small):
    g = build_graph(small)
    kinds = {n.id: n.kind for n in g.nodes}
    assert kinds == {"REQ": "request", "US-1": "story", "US-2": "story", "app.py": "file", "store.py": "file",
                     "test_add": "test", "R1": "run"}
    assert "tests/test_app.py" not in kinds  # test files are shown as tests, not as planned files
    assert {(e.source, e.target, e.kind) for e in g.edges} == {
        ("REQ", "US-1", "generates"), ("REQ", "US-2", "generates"), ("US-1", "app.py", "implements"),
        ("US-2", "app.py", "implements"), ("US-2", "store.py", "implements"), ("US-1", "test_add", "verifies"),
        ("test_add", "R1", "runs")}


def test_layout_hints_follow_the_kind(small):
    g = build_graph(small)
    assert {n.kind: n.data["layer"] for n in g.nodes} == {k: LAYER[k] for k in ("request", "story", "file", "test", "run")}


def test_coverage_for_a_missing_story_adds_no_loose_edge(small):
    small.tests.coverage.append(models.TestCoverage(test="test_add", criteria=["US-9.1"]))
    check_integrity(build_graph(small))


# ---- story mode -----------------------------------------------------------------------------------------------
def test_story_mode_shows_only_that_chain(small):
    g = build_graph(small, "story", story="US-1")
    assert {n.id for n in g.nodes} == {"REQ", "US-1", "app.py", "test_add", "R1"}
    assert "US-2" not in {e.source for e in g.edges}


def test_story_without_tests_shows_no_runs(small):
    g = build_graph(small, "story", story="US-2")
    assert {n.id for n in g.nodes} == {"REQ", "US-2", "app.py", "store.py"}


@pytest.mark.parametrize("story", [None, "", "US-9"])
def test_story_mode_needs_a_known_story(small, story):
    with pytest.raises(GraphModeError, match="US-1, US-2"):
        build_graph(small, "story", story=story)


async def test_story_mode_on_a_full_project_keeps_fix_rounds_and_review(finished):
    tested = next(s.id for s in finished.requirements.stories
                  if any(c.criterion_id and c.tests for t in finished.traceability if t.story_id == s.id
                         for c in t.criteria))
    g = build_graph(finished, "story", story=tested)
    kinds = {e.kind for e in g.edges}
    assert {"generates", "verifies", "runs", "fixes", "reviews"} <= kinds
    other = [s.id for s in finished.requirements.stories if s.id != tested]
    assert not set(other) & {n.id for n in g.nodes}


# ---- agent flow mode ------------------------------------------------------------------------------------------
async def test_agent_flow_follows_the_executions(finished):
    g = build_graph(finished, "agents")
    agents = [n for n in g.nodes if n.kind == "agent"]
    assert [n.id for n in agents] == [x.id for x in finished.executions]
    assert [n.data["agent"] for n in agents] == [x.agent for x in finished.executions]
    assert len(g.edges) == len(finished.executions)  # REQ -> first, then one edge per hand-over


async def test_agent_flow_edge_kinds(finished):
    g = build_graph(finished, "agents")
    by_target = {e.target: e.kind for e in g.edges}
    for x in finished.executions:
        kind = by_target[x.id]
        if x.agent == "reviewer":
            assert kind == "reviews"
        elif x.task.lower().startswith("run tests"):
            assert kind == "runs"
        elif x.task.lower().startswith("fix round"):
            assert kind == "fixes"
        else:
            assert kind == "generates"


async def test_agent_flow_shows_real_token_counts(finished):
    g = build_graph(finished, "agents")
    tokens = {n.id: (n.data["tokens_in"], n.data["tokens_out"]) for n in g.nodes if n.kind == "agent"}
    assert tokens == {x.id: (x.tokens_in, x.tokens_out) for x in finished.executions}


def test_agent_flow_without_calls_is_only_the_request(state):
    g = build_graph(state, "agents")
    assert [n.id for n in g.nodes] == ["REQ"] and g.edges == []

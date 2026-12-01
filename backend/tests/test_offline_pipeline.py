"""End-to-end run of the labeled offline demo. No network, no API key."""
from backend.core.orchestrator import Orchestrator
from backend.services.knowledge_graph import build_graph


async def run(state, llm, search, settings):
    return await Orchestrator(state, llm, search, settings).run()


async def test_pipeline_completes(state, llm, search, settings):
    st = await run(state, llm, search, settings)
    assert st.session.status == "completed", st.session.error
    assert st.session.run_label == "offline_demo"
    assert [sq.id for sq in st.plan.subquestions] == ["SQ1", "SQ2", "SQ3"]
    assert len(st.sources) == 6  # S5 found by two subquestions is kept once


async def test_claim_statuses_and_rules(state, llm, search, settings):
    st = await run(state, llm, search, settings)
    assert {c.id: c.status for c in st.claims.values()} == {
        "C1": "supported", "C2": "conflicting", "C3": "insufficient_evidence"}


async def test_adaptive_loop_is_bounded(state, llm, search, settings):
    st = await run(state, llm, search, settings)
    types = [e.type for e in st.events]
    assert "additional_search_started" in types
    assert st.extra_search_rounds <= settings.extra_rounds("deep")
    assert types[-1] == "research_completed"


async def test_citations_are_valid(state, llm, search, settings):
    st = await run(state, llm, search, settings)
    assert st.report and not st.report.invalid_citations
    assert set(st.report.references) <= set(st.sources)


async def test_graph_is_derived_from_state(state, llm, search, settings):
    st = await run(state, llm, search, settings)
    g = build_graph(st)
    ids = {n.id for n in g.nodes}
    assert all(e.source in ids and e.target in ids for e in g.edges)
    assert any(e.kind == "contradicts" for e in g.edges)

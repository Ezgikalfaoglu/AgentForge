"""End-to-end run of the labeled offline demo: real generated code, real pytest runs, no API key."""
from backend.core.orchestrator import Orchestrator
from backend.services.delivery import to_markdown
from backend.services.project_graph import build_graph


async def run(state, llm, settings):
    return await Orchestrator(state, llm, settings).run()


async def test_pipeline_completes_after_one_fix_round(state, llm, settings):
    st = await run(state, llm, settings)
    assert st.session.status == "completed", st.session.error
    assert st.session.run_label == "offline_demo"
    assert [r.ok for r in st.test_runs] == [False, True]  # first code has two real bugs
    assert st.fix_rounds == 1 and len(st.code_history) == 2
    assert st.review.verdict == "approve"


async def test_first_run_fails_the_expected_tests(state, llm, settings):
    st = await run(state, llm, settings)
    failing = {r.name for r in st.test_runs[0].results if r.outcome != "passed"}
    assert failing == {"test_delete_unknown_id_returns_404", "test_empty_title_is_rejected"}


async def test_traceability_is_complete(state, llm, settings):
    st = await run(state, llm, settings)
    statuses = {c.criterion_id: c.status for t in st.traceability for c in t.criteria}
    assert len(statuses) == 7 and set(statuses.values()) == {"passed"}


async def test_fix_loop_is_bounded(state, llm, settings):
    settings.max_fix_rounds_quick = 0
    st = await run(state, llm, settings)
    assert st.fix_rounds == 0 and not st.last_run.ok
    assert st.session.stop_reason and st.events[-1].type == "project_completed"


async def test_graph_and_report_come_from_state(state, llm, settings):
    st = await run(state, llm, settings)
    g = build_graph(st)
    ids = {n.id for n in g.nodes}
    assert all(e.source in ids and e.target in ids for e in g.edges)
    assert {"story", "file", "test", "run", "review"} <= {n.kind for n in g.nodes}
    md = to_markdown(st)
    assert "Offline demo" in md and "| R2 | 1 | 6 | 0 | 0 |" in md

"""Web UI: type a request, watch the agents work, see the outputs and download the result.

Run:  streamlit run app.py
"""
from __future__ import annotations

from pathlib import Path

import streamlit as st

from devteam.config import load_settings
from devteam.orchestrator import Event, Orchestrator

st.set_page_config(page_title="AI Software Development Team", page_icon="🤖", layout="wide")

AGENTS = {
    "analyst": "Requirements Analyst",
    "architect": "Architect",
    "developer": "Developer",
    "qa": "QA & Review",
    "orchestrator": "Orchestrator",
}
DEMO_REQUEST = "Build a to-do list REST API with add, list and delete, plus unit tests."
SAMPLES = [DEMO_REQUEST] + [
    line.strip() for line in Path("examples/requests.txt").read_text(encoding="utf-8").splitlines()
    if line.strip() and not line.startswith("#") and line.strip() != DEMO_REQUEST
] if Path("examples/requests.txt").exists() else [DEMO_REQUEST]

settings = load_settings()

# ---------------- sidebar ----------------
with st.sidebar:
    st.header("Settings")
    st.caption(f"LLM: **{settings.provider}**" + ("" if settings.provider == "mock" else f" · `{settings.model}`"))
    if settings.provider == "mock":
        st.info("Mock mode: fixed answers for the demo request. Set LLM_PROVIDER=openai and LLM_API_KEY in .env for a real model.")
    max_rounds = st.slider("Max fix rounds", 0, 5, settings.max_fix_rounds)
    sample = st.selectbox("Sample requests", SAMPLES)

# ---------------- main ----------------
st.title("🤖 AI Software Development Team")
st.write("Describe a feature in plain language. The agents plan it, design it, code it, test it and review it.")

request = st.text_area("Your request", value=sample, height=90)
run_clicked = st.button("Run the team", type="primary", disabled=not request.strip())

if run_clicked:
    st.subheader("Agent timeline")
    boxes: dict[str, st.delta_generator.DeltaGenerator] = {}

    def on_event(e: Event) -> None:
        label = AGENTS.get(e.agent, e.agent)
        if e.agent not in boxes:
            boxes[e.agent] = st.status(f"{label}: {e.message}", state="running", expanded=False)
        box = boxes[e.agent]
        if e.status == "running":
            box.update(label=f"{label}: {e.message}", state="running")
        elif e.status == "done":
            box.update(label=f"{label}: {e.message}", state="complete")
        elif e.status == "failed":
            box.update(label=f"{label}: {e.message}", state="error")
        box.write(f"{'⚠️' if e.status == 'failed' else '•'} {e.message}")

    orchestrator = Orchestrator(load_settings(max_fix_rounds=max_rounds), on_event=on_event)
    state = orchestrator.run(request)
    state.save()
    st.session_state["state"] = state

state = st.session_state.get("state")
if state is not None:
    st.divider()
    cols = st.columns(4)
    cols[0].metric("Status", state.status)
    cols[1].metric("Tests", f"{state.last_run.passed}/{state.last_run.total}" if state.last_run else "-")
    cols[2].metric("Fix rounds", state.fix_rounds)
    cols[3].metric("Tokens", f"{state.tokens_used:,}")
    if state.stop_reason:
        st.warning(state.stop_reason)

    tabs = st.tabs(["User stories", "Design", "Code", "Tests", "Review", "Under the hood", "Download"])
    with tabs[0]:
        if state.requirements:
            st.write(state.requirements.summary)
            for s in state.requirements.stories:
                with st.expander(f"{s.id} · {s.story}"):
                    for c in s.acceptance_criteria:
                        st.write(f"- {c}")
    with tabs[1]:
        if state.design:
            st.write("**Components**")
            st.write("\n".join(f"- {c}" for c in state.design.components))
            st.write("**Files**")
            st.table([{"File": f.path, "Purpose": f.purpose} for f in state.design.files])
            st.write("**Interfaces**")
            st.write("\n".join(f"- `{i}`" for i in state.design.interfaces))
    with tabs[2]:
        if state.code:
            for f in state.code.files:
                st.caption(f.path)
                st.code(f.content, language="python")
    with tabs[3]:
        if state.tests:
            for f in state.tests.files:
                st.caption(f.path)
                st.code(f.content, language="python")
        for r in state.test_runs:
            icon = "✅" if r.ok else "❌"
            with st.expander(f"{icon} Round {r.round}: {r.passed} passed, {r.failed} failed, {r.errors} errors"):
                st.code(r.output)
    with tabs[4]:
        if state.review:
            st.write(f"Verdict: **{state.review.verdict}**")
            st.write("\n".join(f"- {c}" for c in state.review.comments))
    with tabs[5]:
        st.caption(f"{len(state.log)} LLM calls · {state.tokens_used:,} tokens · {state.seconds} s · LLM: {state.llm}")
        for i, entry in enumerate(state.log, start=1):
            flag = "" if entry.valid else " · invalid JSON, retried"
            with st.expander(f"{i}. {entry.agent} · {entry.tokens} tokens{flag}"):
                st.write("**System prompt**")
                st.code(entry.system_prompt, language="markdown")
                st.write("**User message**")
                st.code(entry.user_message[:4000])
                st.write("**Raw answer (JSON)**")
                st.code(entry.raw_response[:6000], language="json")
    with tabs[6]:
        st.download_button("Download code, tests and report (.zip)", state.to_zip(),
                           file_name="agentforge-result.zip", mime="application/zip")
        st.markdown(state.report_markdown())

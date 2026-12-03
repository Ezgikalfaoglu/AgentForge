"""Delivery report: what the team built, as Markdown.  Owner: Azra.

Every number in the report comes from the state (test runs, traceability, executions).
Nothing is estimated.

TODO(azra, GA-05): a short "how to run this code" section generated from the design
(entry file, install line, pytest command) and a known-limitations section from the review.
"""
from __future__ import annotations

from ..core.state import ProjectState

ICON = {"passed": "✓ Passed", "failing": "✕ Failing", "untested": "? Untested", "not_run": "○ Not run"}


def to_markdown(state: ProjectState) -> str:
    s = state.session
    label = "Offline demo · fixed data" if s.run_label == "offline_demo" else "Live run"
    lines = [f"# {s.title}", "", f"*{label} · mode: {s.request.mode} · tokens used: {s.tokens_used}*", "",
             "## Request", "", s.request.description, ""]
    if state.requirements:
        lines += ["## Requirements", "", state.requirements.summary, ""]
        for a in state.requirements.assumptions:
            lines.append(f"- Assumption: {a}")
        lines.append("")
        for st in state.requirements.stories:
            lines.append(f"**{st.id}** {st.story}")
            lines += [f"- {c.id}: {c.text}" for c in st.acceptance_criteria]
            lines.append("")
    if state.design:
        lines += ["## Design", "", "| File | Purpose | Stories |", "| --- | --- | --- |"]
        lines += [f"| `{f.path}` | {f.purpose} | {', '.join(f.stories)} |" for f in state.design.files]
        lines += ["", "Interfaces:", ""] + [f"- `{i}`" for i in state.design.interfaces] + [""]
    if state.test_runs:
        lines += ["## Test runs", "", "| Run | Round | Passed | Failed | Errors |", "| --- | --- | --- | --- | --- |"]
        lines += [f"| {r.id} | {r.round} | {r.passed} | {r.failed} | {r.errors} |" for r in state.test_runs]
        lines.append("")
    if state.traceability:
        lines += ["## Traceability", "", "| Criterion | Tests | Status |", "| --- | --- | --- |"]
        for t in state.traceability:
            for c in t.criteria:
                lines.append(f"| {c.criterion_id} {c.text} | {', '.join(c.tests) or '-'} | {ICON[c.status]} |")
        lines.append("")
    if state.review:
        lines += ["## Review", "", f"Verdict: **{state.review.verdict}**", ""] + [f"- {c}" for c in state.review.comments]
        lines += [f"- Security: {n}" for n in state.review.security_notes] + [""]
    if s.stop_reason:
        lines += ["## Stopped", "", s.stop_reason, ""]
    return "\n".join(lines)

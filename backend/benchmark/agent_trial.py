"""Live trial of the Developer and QA agents (RK-01, RK-04).  Owner: Eda.

    python -m backend.benchmark.agent_trial --yes

Runs five benchmark requests once, in quick mode, with the live model from backend/.env, and measures:

RK-01 (Developer)  the code imports in the sandbox: every code file is imported by a small test,
                   without the QA tests. Goal: no import error in at least 4 of 5 requests.
                   Also the first-run pass rate and what the output checks (RK-02) and the static
                   safety check (RK-05) reported.
RK-04 (QA)         every acceptance criterion is linked to at least one existing test (status other
                   than "untested" after RK-03 dropped made-up names). Goal: 5 of 5 requests.
Extra              hidden reference tests (RK-10) passed, tokens used, fix rounds.

Or, without any model call, from the saved team runs of a live benchmark:

    python -m backend.benchmark.agent_trial --from-benchmark bench_quick

measures the same things on every counted multi_agent run, for the first code version (before any fix
round) and the last one, and replays today's safe repairs (services/code_repair.py) on the first
versions, so the effect of the tuning is shown on real answers. Writes
evaluation/results/agent_trial_<run_id>.md.

Writes evaluation/results/agent_trial.md (a note for the report, safe to commit) and keeps the full
project states in evaluation/results/agent_trial/<time>/ (ignored by git).

The Groq key and budget are shared: run this only when no benchmark is running (ask in the group),
and only once unless a prompt changed. The script refuses offline mode: offline answers are fixed
and would measure nothing.
"""
from __future__ import annotations

import argparse
import asyncio
import sys
import tempfile
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

from ..config import Settings, get_settings
from ..core.llm import BudgetedLLM, make_llm
from ..core.orchestrator import Orchestrator
from ..core.sandbox import run_tests
from ..core.state import ProjectState, in_tests_folder
from ..schemas.models import ProjectRequest, ProjectSession
from . import metrics
from .runner import RESULTS_DIR, load_requests, request_text

DEFAULT_REQUESTS = ("R1", "R2", "R3", "R4", "R6")  # REST API, function, class, demo API, text processing


@dataclass
class TrialRow:
    request_id: str
    status: str
    error: str | None = None
    imports_ok: bool | None = None
    import_output: str = ""
    first_run_pass_rate: float | None = None
    final_pass_rate: float | None = None
    fix_rounds: int = 0
    criteria_total: int = 0
    criteria_with_test: int = 0
    untested: list[str] = field(default_factory=list)
    reference_pass_rate: float | None = None
    tokens_used: int = 0
    developer_notes: list[str] = field(default_factory=list)
    qa_notes: list[str] = field(default_factory=list)

    @property
    def all_criteria_tested(self) -> bool:
        return self.criteria_total > 0 and self.criteria_with_test == self.criteria_total


def import_check(state: ProjectState) -> tuple[bool | None, str]:
    """Imports every code module in the sandbox, without the QA tests. None when there is no code."""
    if not state.code:
        return None, "no code"
    files = {f.path: f.content for f in state.code.files if not in_tests_folder(f.path)}
    modules = sorted(p[:-3].replace("/", ".") for p in files if p.endswith(".py") and not p.endswith("__init__.py"))
    if not modules:
        return None, "no Python module"
    lines = ["import importlib", "", "import pytest", "", f"MODULES = {modules!r}", "", "",
             "@pytest.mark.parametrize('name', MODULES)", "def test_module_imports(name):",
             "    importlib.import_module(name)", ""]
    files["tests/test_import_check.py"] = "\n".join(lines)
    run = run_tests(files, "import_check", 0, 60)
    failed = [r.name for r in run.results if r.outcome != "passed"]
    return run.ok, ("all modules import" if run.ok else f"failed: {', '.join(failed) or 'collection'}\n"
                    + run.output[-800:])


def _notes(text: str | None, prefixes: tuple[str, ...]) -> list[str]:
    return [part.strip() for part in (text or "").split("\n\n") if part.strip().startswith(prefixes)]


def measure(request_id: str, state: ProjectState) -> TrialRow:
    row = TrialRow(request_id=request_id, status=state.session.status, error=state.session.error,
                   fix_rounds=state.fix_rounds, tokens_used=state.session.tokens_used)
    row.imports_ok, row.import_output = import_check(state)
    row.first_run_pass_rate = metrics.first_run_pass_rate(state)
    row.final_pass_rate = metrics.final_pass_rate(state)
    criteria = [c for s in state.traceability for c in s.criteria]
    row.criteria_total = len(criteria)
    row.criteria_with_test = sum(c.status != "untested" for c in criteria)
    row.untested = [c.criterion_id for c in criteria if c.status == "untested"]
    row.reference_pass_rate = metrics.reference_pass_rate(metrics.run_reference_tests(state, request_id))
    row.developer_notes = _notes(state.code.notes if state.code else None, ("Repairs", "Output check", "Static safety check"))
    row.qa_notes = _notes(state.tests.notes if state.tests else None, ("Repairs", "Coverage check"))
    return row


async def run_trial(request_ids: list[str], settings: Settings, *, llm_factory: Callable | None = None,
                    states_dir: Path | None = None) -> list[TrialRow]:
    requests = {r["id"]: r for r in load_requests()}
    unknown = [r for r in request_ids if r not in requests]
    if unknown:
        raise ValueError(f"Unknown request id(s): {', '.join(unknown)}")
    rows = []
    with tempfile.TemporaryDirectory() as tmp:  # trial projects stay out of the Projects library
        run_settings = settings.model_copy(update={"db_path": str(Path(tmp) / "trial.db")})
        for rid in request_ids:
            text = request_text(requests[rid])
            state = ProjectState(session=ProjectSession(
                id=f"trial_{rid}", title=f"Agent trial {rid}", request=ProjectRequest(description=text, mode="quick"),
                run_label="live" if settings.mode == "live" else "offline_demo"))
            llm = BudgetedLLM((llm_factory or make_llm)(run_settings), run_settings.token_budget("quick"))
            state = await Orchestrator(state, llm, run_settings).run()
            if states_dir:
                states_dir.mkdir(parents=True, exist_ok=True)
                (states_dir / f"{rid}.json").write_text(state.to_json(), encoding="utf-8")
            rows.append(measure(rid, state))
            print(f"{rid}: {rows[-1].status}, imports {'ok' if rows[-1].imports_ok else 'FAILED'}, "
                  f"criteria with a test {rows[-1].criteria_with_test}/{rows[-1].criteria_total}", flush=True)
    return rows


def _pct(v: float | None) -> str:
    return "–" if v is None else f"{v:.0%}"


def report(rows: list[TrialRow], settings: Settings, started: datetime) -> str:
    imports = sum(r.imports_ok is True for r in rows)
    covered = sum(r.all_criteria_tested for r in rows)
    lines = [
        "# Live trial of the Developer and QA agents (RK-01, RK-04)", "",
        f"- Date: {started:%Y-%m-%d %H:%M} UTC",
        f"- Model: `{settings.llm_model}` at `{settings.llm_base_url or 'default endpoint'}`",
        f"- Mode: quick (token budget {settings.token_budget('quick')}, at most "
        f"{settings.max_fix_rounds('quick')} fix round), one run per request",
        f"- Requests: {', '.join(r.request_id for r in rows)} from `evaluation/requests.json`, with their INTERFACE.md",
        "- Command: `python -m backend.benchmark.agent_trial --yes`", "",
        "## Result", "",
        f"- **RK-01** code imports without error: **{imports} of {len(rows)}** (goal: at least 4 of 5) "
        f"→ {'met' if imports >= 4 and len(rows) >= 5 else 'not met'}",
        f"- **RK-04** every criterion linked to at least one test: **{covered} of {len(rows)}** (goal: 5 of 5) "
        f"→ {'met' if covered == len(rows) and len(rows) >= 5 else 'not met'}", "",
        "| Request | Status | Imports | First run passed | Final passed | Fix rounds | Criteria with a test "
        "| Reference tests passed | Tokens |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for r in rows:
        lines.append(f"| {r.request_id} | {r.status} | {'yes' if r.imports_ok else 'no' if r.imports_ok is False else '–'} "
                     f"| {_pct(r.first_run_pass_rate)} | {_pct(r.final_pass_rate)} | {r.fix_rounds} "
                     f"| {r.criteria_with_test}/{r.criteria_total} | {_pct(r.reference_pass_rate)} | {r.tokens_used} |")
    details = [r for r in rows if r.error or r.untested or r.developer_notes or r.qa_notes or r.imports_ok is False]
    if details:
        lines += ["", "## Details", ""]
        for r in details:
            lines.append(f"**{r.request_id}**")
            if r.error:
                lines.append(f"- Error: {r.error}")
            if r.imports_ok is False:
                lines.append(f"- Import check: {r.import_output.splitlines()[0]}")
            if r.untested:
                lines.append(f"- Criteria without a test: {', '.join(r.untested)}")
            lines += [f"- {n}" for n in r.developer_notes + r.qa_notes]
            lines.append("")
    lines += ["", "These numbers come from one live run per request. They describe this trial only, not the "
              "benchmark (see `evaluation/results/summary.csv` for that).", ""]
    return "\n".join(lines)


def from_benchmark(run_id: str, results_dir: Path | None = None) -> str:
    """RK-01 / RK-04 measured on the saved live team runs of a benchmark. No model call."""
    import json

    from ..schemas.models import CodeBundle
    from ..services.code_repair import repair_files
    from .runner import load_results, states_dir

    data = load_results(run_id, results_dir)
    if data is None:
        raise ValueError(f"no result file for {run_id}")
    if not data.get("settings", {}).get("live"):
        raise ValueError(f"{run_id} is not a live run")
    folder = states_dir(run_id, results_dir)
    rows = []
    for r in data["results"]:
        if r["system"] != "multi_agent" or not r["counted"]:
            continue
        state = ProjectState.from_json((folder / f"{r['session_id']}.json").read_text(encoding="utf-8"))
        last = measure(r["request_id"], state)
        first_ok = repaired_ok = None
        if state.code_history:
            first = state.model_copy(update={"code": state.code_history[0]})
            first_ok, _ = import_check(first)
            fixed, _ = repair_files(state.code_history[0].files, fix_imports=True)
            repaired_ok, _ = import_check(state.model_copy(update={"code": CodeBundle(files=fixed)}))
        qa_fixed = None
        if state.tests:
            from ..services.code_repair import broken_files
            before = bool(broken_files(state.tests.files))
            after = bool(broken_files(repair_files(state.tests.files, fix_imports=False)[0]))
            qa_fixed = (before, after)
        rows.append((r, last, first_ok, repaired_ok, qa_fixed))

    s = data["settings"]
    ran = [x for x in rows if x[1].status == "completed"]
    n = len(ran)
    first_ok = sum(x[2] is True for x in ran)
    last_ok = sum(x[1].imports_ok is True for x in ran)
    rep_ok = sum(x[3] is True for x in ran)
    covered = sum(x[1].all_criteria_tested for x in ran)
    qa_broken = [f"{x[0]['request_id']}-{x[0]['run']}" for x in ran if x[4] and x[4][0]]
    qa_still = [f"{x[0]['request_id']}-{x[0]['run']}" for x in ran if x[4] and x[4][1]]
    pct = lambda a, b: f"{a}/{b} ({a / b:.0%})" if b else "–"  # noqa: E731
    lines = [
        f"# Developer and QA agents on the live benchmark `{run_id}` (RK-01, RK-04)", "",
        f"- Source: `evaluation/results/{run_id}.json` and its saved states, team runs only",
        f"- Model `{s.get('model')}`, mode {s.get('mode')}, {s.get('runs_per_request')} runs per request, "
        f"code commit `{s.get('commit')}`",
        f"- Counted team runs: {len(rows)}; runs where the Developer ran: {n} "
        f"({len(rows) - n} stopped earlier, in the Analyst or Architect step)",
        f"- Command: `python -m backend.benchmark.agent_trial --from-benchmark {run_id}` (no model call)", "",
        "## RK-01 Developer: the code imports without error (goal: at least 4 of 5)", "",
        f"- First code version (before any fix round): **{pct(first_ok, n)}**",
        f"- Last code version (after at most one fix round): **{pct(last_ok, n)}**",
        f"- First versions after the new safe repairs, replayed on the same answers: **{pct(rep_ok, n)}**",
        "", "## RK-04 QA: every acceptance criterion linked to at least one existing test (goal: all)", "",
        f"- **{pct(covered, n)}** of the runs where QA ran",
        f"- Test files that were not valid Python: {', '.join(qa_broken) or 'none'}; "
        f"still not valid after the new repair: {', '.join(qa_still) or 'none'}", "",
        "## Per run", "",
        "| Run | First version imports | After repair | Last version imports | Criteria with a test "
        "| First run passed | Final passed | Reference tests |",
        "|---|---|---|---|---|---|---|---|",
    ]
    yn = lambda v: "yes" if v else "no" if v is False else "–"  # noqa: E731
    for r, last, f_ok, rep, _ in rows:
        lines.append(f"| {r['request_id']}-{r['run']} ({last.status}) | {yn(f_ok)} | {yn(rep)} | {yn(last.imports_ok)} "
                     f"| {last.criteria_with_test}/{last.criteria_total} | {_pct(last.first_run_pass_rate)} "
                     f"| {_pct(last.final_pass_rate)} | {_pct(last.reference_pass_rate)} |")
    lines += ["", "The benchmark numbers come from the agents at the commit above. The repairs and prompt rules "
              "added after it are measured here only by replaying them on the same saved answers; a new live "
              "run is needed to measure them end to end.", ""]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Live trial of the Developer and QA agents (RK-01, RK-04).")
    p.add_argument("--requests", default=",".join(DEFAULT_REQUESTS), help="comma-separated request ids")
    p.add_argument("--yes", action="store_true", help="confirm that no benchmark is running on the shared key")
    p.add_argument("--from-benchmark", metavar="RUN_ID", help="measure saved live team runs instead (no model call)")
    a = p.parse_args(argv)
    if a.from_benchmark:
        try:
            text = from_benchmark(a.from_benchmark)
        except ValueError as exc:
            print(f"Not built: {exc}", file=sys.stderr)
            return 2
        out = RESULTS_DIR / f"agent_trial_{a.from_benchmark}.md"
        out.write_text(text, encoding="utf-8")
        print(f"Wrote {out}")
        return 0
    settings = get_settings()
    if settings.mode != "live" or not settings.llm_api_key:
        print("Not started: set AGENTFORGE_MODE=live and LLM_API_KEY in backend/.env first. "
              "Offline answers are fixed and would measure nothing.", file=sys.stderr)
        return 2
    if not a.yes:
        print("This uses the shared Groq key. Make sure no benchmark is running (ask in the group), "
              "then run again with --yes.", file=sys.stderr)
        return 2
    started = datetime.now(timezone.utc)
    ids = [r.strip() for r in a.requests.split(",") if r.strip()]
    try:
        rows = asyncio.run(run_trial(ids, settings, states_dir=RESULTS_DIR / "agent_trial" / f"{started:%Y%m%d_%H%M}"))
    except ValueError as exc:
        print(f"Not started: {exc}", file=sys.stderr)
        return 2
    out = RESULTS_DIR / "agent_trial.md"
    out.write_text(report(rows, settings, started), encoding="utf-8")
    print(f"\nWrote {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

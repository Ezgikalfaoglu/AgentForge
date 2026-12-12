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
    row.developer_notes = _notes(state.code.notes if state.code else None, ("Output check", "Static safety check"))
    row.qa_notes = _notes(state.tests.notes if state.tests else None, ("Coverage check",))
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


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Live trial of the Developer and QA agents (RK-01, RK-04).")
    p.add_argument("--requests", default=",".join(DEFAULT_REQUESTS), help="comma-separated request ids")
    p.add_argument("--yes", action="store_true", help="confirm that no benchmark is running on the shared key")
    a = p.parse_args(argv)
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

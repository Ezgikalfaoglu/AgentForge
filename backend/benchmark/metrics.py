"""Benchmark metrics.  Owner: Eda.

Each function takes a finished ProjectState and returns a float, or None when the metric cannot be
measured for that run. Nothing is estimated. Human-judged metrics (code quality rubric) are read
from evaluation/results/ratings.csv, never generated.

Every formula is written down in docs/architecture/evaluation.md (section "Metric formulas").

Baseline criteria rule (RK-09): the single agent writes no user stories and no coverage map, so
`measure()` gives None for its criteria metrics: the model never claimed a link we could check.
A person can make that link instead, in evaluation/results/baseline_coverage.csv: one row per
acceptance criterion of a request, with the baseline tests that check it. `baseline_criteria()`
then computes coverage and criteria passed from that file and the real test results. Test names
that do not exist in the baseline's test files are ignored, the same rule as RK-03 for the team.
No file row, no number.

Human ratings (RK-09): evaluation/results/ratings.csv, read by `load_ratings()`; each score must be
a whole number from 1 to 5. `code_quality_rating()` is the mean of all scores of one project, or
None when nobody rated it.

Hidden reference tests (RK-10): evaluation/reference_tests/<request id>/test_*.py, written by the
team before the benchmark and never shown to either system. `run_reference_tests()` runs them in the
same sandbox against the code a project delivered, without the project's own tests.
`reference_pass_rate()` is passed / all reference tests. The summary command
(`python -m backend.benchmark.summary <run_id>`) builds evaluation/results/summary.csv from it.
"""
from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path

from ..core.state import ProjectState
from ..schemas.models import TestRun

REFERENCE_DIR = Path(__file__).resolve().parents[2] / "evaluation" / "reference_tests"


def final_pass_rate(state: ProjectState) -> float | None:
    run = state.last_run
    return run.pass_rate if run and run.total else None


def first_run_pass_rate(state: ProjectState) -> float | None:
    run = state.test_runs[0] if state.test_runs else None
    return run.pass_rate if run and run.total else None


def criteria_coverage(state: ProjectState) -> float | None:
    """Share of acceptance criteria that at least one test claims to check."""
    crits = [c for t in state.traceability for c in t.criteria]
    return sum(c.status != "untested" for c in crits) / len(crits) if crits else None


def criteria_passed(state: ProjectState) -> float | None:
    crits = [c for t in state.traceability for c in t.criteria]
    return sum(c.status == "passed" for c in crits) / len(crits) if crits else None


def fix_rounds(state: ProjectState) -> float:
    return float(state.fix_rounds)


def tokens_used(state: ProjectState) -> float | None:
    return float(state.session.tokens_used) if state.session.tokens_used else None


def execution_seconds(state: ProjectState) -> float | None:
    s = state.session
    return (s.updated_at - s.created_at).total_seconds() if s.status in ("completed", "failed") else None


def review_approved(state: ProjectState) -> float | None:
    return None if not state.review else float(state.review.verdict == "approve")


ALL = {f.__name__: f for f in (final_pass_rate, first_run_pass_rate, criteria_coverage, criteria_passed,
                               fix_rounds, tokens_used, execution_seconds, review_approved)}


def measure(state: ProjectState) -> dict[str, float | None]:
    return {name: fn(state) for name, fn in ALL.items()}


# ---- baseline criteria (human mapping) -------------------------------------------------------------
BASELINE_COVERAGE_COLUMNS = ("run_id", "request_id", "run", "criterion_id", "tests")


def load_baseline_coverage(path: Path) -> dict[tuple[str, str, int], dict[str, list[str]]]:
    """(run_id, request_id, run) -> {criterion_id: [test names]}. Missing file -> empty dict.
    `tests` holds test names separated by ";" and may be empty (the criterion has no test)."""
    if not path.is_file():
        return {}
    out: dict[tuple[str, str, int], dict[str, list[str]]] = {}
    with path.open(encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh)
        missing = [c for c in BASELINE_COVERAGE_COLUMNS if c not in (reader.fieldnames or [])]
        if missing:
            raise ValueError(f"{path.name}: missing column(s) {', '.join(missing)}")
        for line, row in enumerate(reader, start=2):
            try:
                key = (row["run_id"].strip(), row["request_id"].strip(), int(row["run"]))
            except ValueError:
                raise ValueError(f"{path.name} line {line}: run must be a whole number") from None
            crit = row["criterion_id"].strip()
            if not crit:
                raise ValueError(f"{path.name} line {line}: criterion_id is empty")
            tests = [t.strip() for t in (row["tests"] or "").split(";") if t.strip()]
            out.setdefault(key, {}).setdefault(crit, []).extend(tests)
    return out


def baseline_criteria(state: ProjectState, mapping: dict[str, list[str]] | None) -> dict[str, float | None]:
    """criteria_coverage and criteria_passed for a baseline project from a human mapping.
    A criterion counts as covered when at least one mapped test really exists in the test files,
    and as passed when all of its existing mapped tests passed in the last run."""
    if not mapping:
        return {"criteria_coverage": None, "criteria_passed": None}
    from ..agents.qa import bare_test_name, find_test_names
    from ..core.traceability import outcomes_by_test

    existing: set[str] = set()
    for f in (state.tests.files if state.tests else []):
        try:
            existing |= find_test_names(f.content)
        except SyntaxError:
            pass
    outcome = outcomes_by_test(state.last_run.results if state.last_run else [])
    covered = passed = 0
    for tests in mapping.values():
        real = [n for n in (bare_test_name(t) for t in tests) if n in existing]
        if real:
            covered += 1
            if state.last_run and all(outcome.get(n) == "passed" for n in real):
                passed += 1
    total = len(mapping)
    return {"criteria_coverage": covered / total,
            "criteria_passed": passed / total if state.last_run else None}


# ---- human ratings -----------------------------------------------------------------------------------
RATING_COLUMNS = ("run_id", "request_id", "system", "run", "rater", "correctness", "readability", "safety")
RATING_SCORES = ("correctness", "readability", "safety")


@dataclass(frozen=True)
class Rating:
    run_id: str
    request_id: str
    system: str
    run: int
    rater: str
    scores: tuple[int, int, int]  # correctness, readability, safety


def load_ratings(path: Path) -> list[Rating]:
    """Reads ratings.csv. A bad row stops with the line number: a typo must not become a result."""
    if not path.is_file():
        return []
    ratings: list[Rating] = []
    with path.open(encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh)
        missing = [c for c in RATING_COLUMNS if c not in (reader.fieldnames or [])]
        if missing:
            raise ValueError(f"{path.name}: missing column(s) {', '.join(missing)}")
        for line, row in enumerate(reader, start=2):
            if row["system"].strip() not in ("single_agent", "multi_agent"):
                raise ValueError(f"{path.name} line {line}: system must be single_agent or multi_agent")
            try:
                run = int(row["run"])
                scores = tuple(int(row[c]) for c in RATING_SCORES)
            except (TypeError, ValueError):
                raise ValueError(f"{path.name} line {line}: run and scores must be whole numbers") from None
            if not all(1 <= s <= 5 for s in scores):
                raise ValueError(f"{path.name} line {line}: scores must be from 1 to 5")
            if not row["rater"].strip():
                raise ValueError(f"{path.name} line {line}: rater is empty")
            ratings.append(Rating(row["run_id"].strip(), row["request_id"].strip(), row["system"].strip(), run,
                                  row["rater"].strip(), scores))  # type: ignore[arg-type]
    return ratings


def code_quality_rating(ratings: list[Rating], run_id: str, request_id: str, system: str,
                        run: int) -> float | None:
    """Mean of every score (all raters, all three criteria) for one project; None when not rated."""
    scores = [s for r in ratings if (r.run_id, r.request_id, r.system, r.run) == (run_id, request_id, system, run)
              for s in r.scores]
    return sum(scores) / len(scores) if scores else None


# ---- hidden reference tests (RK-10) ----------------------------------------------------------------
def reference_tests(request_id: str, reference_dir: Path | None = None) -> dict[str, str]:
    """The reference test files of one request, as sandbox paths (tests/...). Empty when there are none.
    Only test_*.py files are used: INTERFACE.md and the sample solution never reach the sandbox."""
    folder = (reference_dir or REFERENCE_DIR) / request_id
    if not folder.is_dir():
        return {}
    return {f"tests/{p.name}": p.read_text(encoding="utf-8") for p in sorted(folder.glob("test_*.py"))}


def run_reference_tests(state: ProjectState, request_id: str, reference_dir: Path | None = None,
                        timeout_s: float = 60) -> TestRun | None:
    """Runs the hidden reference tests against the last code of a project. None when the request has
    no reference tests or the project delivered no code: then there is nothing to measure."""
    from ..core.sandbox import run_tests
    from ..core.state import in_tests_folder

    tests = reference_tests(request_id, reference_dir)
    if not tests or not state.code:
        return None
    files = {f.path: f.content for f in state.code.files if not in_tests_folder(f.path)}
    files.update(tests)  # the project's own tests are left out on purpose
    return run_tests(files, f"ref_{request_id}", 0, timeout_s)


def reference_pass_rate(run: TestRun | None) -> float | None:
    """passed / all reference tests. A run in which nothing could run (import error) counts as 0."""
    return run.pass_rate if run is not None and run.total else None

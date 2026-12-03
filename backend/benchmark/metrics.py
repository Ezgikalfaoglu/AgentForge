"""Benchmark metrics.  Owner: Eda.

Each function takes a finished ProjectState and returns a float, or None when the metric cannot be
measured for that run. Nothing is estimated. Human-judged metrics (code quality rubric) are read
from evaluation/results/ratings.csv, never generated.

TODO(eda, RK-09): criteria_coverage for the baseline (it has no coverage map: map tests to criteria
with the rubric in docs/architecture/evaluation.md), and unit tests with hand-made states.
TODO(eda, RK-10): hidden reference tests per request (evaluation/reference_tests/) so both systems
are also judged by tests they did not write.
"""
from __future__ import annotations

from ..core.state import ProjectState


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

"""Rules of the bounded fix loop.  Owner: Berfin (core).

The loop: run the tests; while they fail, give the failing tests to the Developer, take the new
code, run the tests again. These rules decide when it stops. They live in one place because the
single-agent baseline (benchmark/baseline.py) must follow exactly the same rules as the team.

The loop stops when:
  1. all tests pass (not a "stop reason": the run is simply ok), or
  2. the round limit is reached: 1 fix round in Quick mode, 3 in Deep mode (settings), or
  3. there is no progress: NO_PROGRESS_ROUNDS fix rounds in a row ended with exactly the same
     failing tests. Another round with the same input would most likely fail the same way and
     only cost tokens.
The token budget can also end a project, but that is handled by the orchestrator (the project
fails with reason "budget"), not here.

The Developer never gets the chance to change the tests: see ProjectState.all_files().
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from ..schemas.models import TestRun

NO_PROGRESS_ROUNDS = 2
NO_RESULTS = "<no test could run>"  # collection error, import error, syntax error, timeout ...


@dataclass(frozen=True)
class Stop:
    code: Literal["round_limit", "no_progress"]
    message: str


def failing_tests(run: TestRun) -> frozenset[str]:
    """Names of the tests that failed or errored. A failed run without per-test results (the code
    could not even be imported) counts as one special entry, so two such runs compare as equal."""
    names = frozenset(r.name for r in run.results if r.outcome in ("failed", "error"))
    return names or frozenset({NO_RESULTS})


def next_stop(runs: list[TestRun], fix_rounds: int, limit: int) -> Stop | None:
    """Call this when the last run failed. Returns why the loop must stop, or None for "do one more
    fix round". `runs` holds every test run so far (first run first), `fix_rounds` the rounds done."""
    limit = max(limit, 0)
    if fix_rounds >= limit:
        if limit == 0:
            return Stop("round_limit", "Tests fail and no fix round is allowed.")
        return Stop("round_limit", f"Tests still fail after {fix_rounds} fix round(s), the limit for this mode.")
    if fix_rounds >= NO_PROGRESS_ROUNDS:
        recent = [failing_tests(r) for r in runs[-NO_PROGRESS_ROUNDS:]]
        if all(f == recent[0] for f in recent):
            count = "the code still cannot be tested" if NO_RESULTS in recent[0] else \
                f"the same {len(recent[0])} test(s) failed"
            return Stop("no_progress", f"Stopped early after fix round {fix_rounds}: {count} in "
                                       f"{NO_PROGRESS_ROUNDS} fix rounds in a row.")
    return None

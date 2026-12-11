"""Requirement traceability: story -> acceptance criterion -> files -> tests -> last result.
Owner: Eda.

Statuses are computed from real test results only:
  passed   every test mapped to the criterion passed in the last run
  failing  at least one mapped test failed or errored in the last run
  untested no test claims to check this criterion
  not_run  tests exist but no test run has happened yet

Test results are matched by the bare test name pytest reports: a parametrized test such as
test_x[1], test_x[2] counts as test_x, and it passes only when every case passed.

Warnings (RK-06), from `traceability_warnings(state)`:
  unknown_criterion   a coverage entry names a criterion id that is not in the requirements
  test_not_in_coverage a test function exists in the test files but no coverage entry names it
  unparsable_test_file a test file could not be parsed, so its tests could not be listed
They are returned by GET /projects/{id}/traceability/warnings.
"""
from __future__ import annotations

from ..schemas.models import CriterionTrace, StoryTrace, TestResult, TraceStatus
from .state import ProjectState

_RANK = {"error": 3, "failed": 2, "skipped": 1, "passed": 0}


def outcomes_by_test(results: list[TestResult]) -> dict[str, str]:
    """Bare test name -> worst outcome of its cases (error > failed > skipped > passed)."""
    out: dict[str, str] = {}
    for r in results:
        name = r.name.split("::")[-1].split("[", 1)[0]
        if name not in out or _RANK.get(r.outcome, 3) > _RANK.get(out[name], 3):
            out[name] = r.outcome
    return out


def _combine(statuses: list[TraceStatus]) -> TraceStatus:
    if not statuses:
        return "not_run"
    if "failing" in statuses:
        return "failing"
    if "untested" in statuses:
        return "untested"
    if "not_run" in statuses:
        return "not_run"
    return "passed"


def build_traceability(state: ProjectState) -> list[StoryTrace]:
    req = state.requirements
    if not req:
        return []
    tests_for: dict[str, list[str]] = {}
    for cov in (state.tests.coverage if state.tests else []):
        for cid in cov.criteria:
            tests_for.setdefault(cid, []).append(cov.test)
    files_for: dict[str, list[str]] = {}
    for f in (state.design.files if state.design else []):
        for sid in f.stories:
            files_for.setdefault(sid, []).append(f.path)
    outcome = outcomes_by_test(state.last_run.results if state.last_run else [])

    stories: list[StoryTrace] = []
    for s in req.stories:
        crits: list[CriterionTrace] = []
        for c in s.acceptance_criteria:
            tests = tests_for.get(c.id, [])
            if not tests:
                status: TraceStatus = "untested"
            elif not state.last_run:
                status = "not_run"
            elif any(outcome.get(t) in ("failed", "error") or t not in outcome for t in tests):
                status = "failing"
            else:
                status = "passed"
            crits.append(CriterionTrace(criterion_id=c.id, story_id=s.id, text=c.text, tests=tests,
                                        files=files_for.get(s.id, []), status=status))
        stories.append(StoryTrace(story_id=s.id, story=s.story, criteria=crits,
                                  status=_combine([c.status for c in crits])))
    return stories


def traceability_warnings(state: ProjectState) -> list[dict]:
    """Problems in the link between tests and criteria. Each warning: kind, message and the ids."""
    from ..agents.qa import bare_test_name, find_test_names  # late import: agents import core

    warnings: list[dict] = []
    if not state.tests:
        return warnings
    known = {c.id for s in (state.requirements.stories if state.requirements else []) for c in s.acceptance_criteria}
    covered: set[str] = set()
    for cov in state.tests.coverage:
        name = bare_test_name(cov.test)
        covered.add(name)
        if not state.requirements:
            continue
        for cid in cov.criteria:
            if cid not in known:
                warnings.append({"kind": "unknown_criterion", "test": name, "criterion_id": cid,
                                 "message": f"{name} says it checks {cid}, but the requirements have no such criterion."})
    for f in state.tests.files:
        try:
            names = find_test_names(f.content)
        except SyntaxError:
            warnings.append({"kind": "unparsable_test_file", "file": f.path,
                             "message": f"{f.path} could not be parsed, so its tests could not be listed."})
            continue
        for name in sorted(names - covered):
            warnings.append({"kind": "test_not_in_coverage", "test": name, "file": f.path,
                             "message": f"{name} in {f.path} is not linked to any acceptance criterion."})
    return warnings

"""Requirement traceability: story -> acceptance criterion -> files -> tests -> last result.
Owner: Eda.

Statuses are computed from real test results only:
  passed   every test mapped to the criterion passed in the last run
  failing  at least one mapped test failed or errored in the last run
  untested no test claims to check this criterion
  not_run  tests exist but no test run has happened yet

TODO(eda, RK-06): warn about tests that map to unknown criterion ids, and about tests that exist
in the code but are missing from the coverage list.
"""
from __future__ import annotations

from ..schemas.models import CriterionTrace, StoryTrace, TraceStatus
from .state import ProjectState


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
    outcome = {r.name: r.outcome for r in (state.last_run.results if state.last_run else [])}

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

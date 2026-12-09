"""Requirement traceability: statuses and warnings, on small hand-made states.

Owner: Eda
Task: RK-06 (warnings for unknown criterion ids and for tests missing from the coverage map)
"""
import pytest

from backend.core.orchestrator import Orchestrator
from backend.core.traceability import build_traceability, outcomes_by_test, traceability_warnings
from backend.schemas import models
from backend.schemas.models import Design, Requirements

TESTS = "def test_add():\n    pass\n\ndef test_find():\n    pass\n\ndef test_extra():\n    pass\n"


@pytest.fixture
def filled(state):
    state.requirements = Requirements(summary="s", assumptions=[], stories=[
        {"id": "US-1", "story": "add", "acceptance_criteria": [{"id": "US-1.1", "text": "add works"}]},
        {"id": "US-2", "story": "find", "acceptance_criteria": [{"id": "US-2.1", "text": "find works"},
                                                                 {"id": "US-2.2", "text": "404 for unknown"}]},
    ])
    state.design = Design(components=["API"], interfaces=["add", "find"], files=[
        {"path": "app.py", "purpose": "API", "stories": ["US-1", "US-2"]}])
    state.tests = models.TestBundle(files=[{"path": "tests/test_app.py", "content": TESTS}], coverage=[
        {"test": "test_add", "criteria": ["US-1.1"]},
        {"test": "test_find", "criteria": ["US-2.1"]},
    ])
    return state


def run(*results, rid="R1"):
    rs = [models.TestResult(name=n, outcome=o) for n, o in results]
    return models.TestRun(id=rid, round=0, passed=sum(o == "passed" for _, o in results),
                          failed=sum(o == "failed" for _, o in results), errors=0,
                          ok=all(o == "passed" for _, o in results), results=rs)


def statuses(state):
    return {c.criterion_id: c.status for s in build_traceability(state) for c in s.criteria}


# ---- statuses ----------------------------------------------------------------------------------
def test_statuses_before_any_run(filled):
    assert statuses(filled) == {"US-1.1": "not_run", "US-2.1": "not_run", "US-2.2": "untested"}


def test_statuses_after_a_run(filled):
    filled.test_runs.append(run(("test_add", "passed"), ("test_find", "failed"), ("test_extra", "passed")))
    assert statuses(filled) == {"US-1.1": "passed", "US-2.1": "failing", "US-2.2": "untested"}
    stories = {s.story_id: s.status for s in build_traceability(filled)}
    assert stories == {"US-1": "passed", "US-2": "failing"}


def test_files_come_from_the_design(filled):
    trace = {c.criterion_id: c for s in build_traceability(filled) for c in s.criteria}
    assert trace["US-2.1"].files == ["app.py"]


def test_parametrized_test_passes_only_when_every_case_passes(filled):
    filled.test_runs.append(run(("test_add[1]", "passed"), ("test_add[2]", "passed"), ("test_find[a]", "passed"),
                                ("test_find[b]", "failed")))
    assert statuses(filled)["US-1.1"] == "passed"
    assert statuses(filled)["US-2.1"] == "failing"


def test_a_test_missing_from_the_run_counts_as_failing(filled):
    filled.test_runs.append(run(("test_add", "passed")))
    assert statuses(filled)["US-2.1"] == "failing"


def test_outcomes_by_test_keeps_the_worst_case():
    rs = [models.TestResult(name=n, outcome=o) for n, o in
          [("test_a[1]", "passed"), ("test_a[2]", "error"), ("test_b", "skipped"), ("test_b", "passed")]]
    assert outcomes_by_test(rs) == {"test_a": "error", "test_b": "skipped"}


# ---- warnings ----------------------------------------------------------------------------------
def test_no_warnings_without_tests(state):
    assert traceability_warnings(state) == []


def test_test_missing_from_coverage_is_warned(filled):
    warnings = traceability_warnings(filled)
    assert [(w["kind"], w["test"]) for w in warnings] == [("test_not_in_coverage", "test_extra")]
    assert "tests/test_app.py" in warnings[0]["message"]


def test_unknown_criterion_id_is_warned(filled):
    filled.tests.coverage.append(models.TestCoverage(test="test_extra", criteria=["US-9.9", "US-1.1"]))
    warnings = traceability_warnings(filled)
    assert [(w["kind"], w["test"], w["criterion_id"]) for w in warnings] == [
        ("unknown_criterion", "test_extra", "US-9.9")]


def test_unknown_criterion_does_not_reach_the_map(filled):
    filled.tests.coverage.append(models.TestCoverage(test="test_extra", criteria=["US-9.9"]))
    assert "US-9.9" not in statuses(filled)


def test_unparsable_test_file_is_warned(filled):
    filled.tests.files.append(models.SourceFile(path="tests/test_broken.py", content="def test_x(:\n"))
    kinds = [w["kind"] for w in traceability_warnings(filled)]
    assert "unparsable_test_file" in kinds


def test_pytest_style_names_in_coverage_count_as_covered(filled):
    filled.tests.coverage.append(models.TestCoverage(test="tests/test_app.py::test_extra", criteria=["US-2.2"]))
    assert traceability_warnings(filled) == []


async def test_offline_demo_has_no_warnings(state, llm, settings):
    st = await Orchestrator(state, llm, settings).run()
    assert traceability_warnings(st) == []

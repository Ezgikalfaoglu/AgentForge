"""Benchmark metrics, each checked against a value worked out by hand.

Owner: Eda
Task: RK-09 (a metric that cannot be measured is None, never an estimate)
"""
from datetime import timedelta

import pytest

from backend.benchmark import metrics
from backend.core.traceability import build_traceability
from backend.schemas import models
from backend.schemas.models import Requirements

TESTS = "def test_a():\n    pass\n\ndef test_b():\n    pass\n\ndef test_c():\n    pass\n"


def run(rid, rnd, **outcomes):
    results = [models.TestResult(name=n, outcome=o) for n, o in outcomes.items()]
    return models.TestRun(id=rid, round=rnd, passed=sum(o == "passed" for o in outcomes.values()),
                          failed=sum(o == "failed" for o in outcomes.values()),
                          errors=sum(o == "error" for o in outcomes.values()),
                          ok=all(o == "passed" for o in outcomes.values()), results=results)


@pytest.fixture
def team(state):
    """A finished team project: 3 criteria, first run 1 of 4 passed, after one fix round 3 of 4 passed."""
    state.requirements = Requirements(summary="s", assumptions=[], stories=[
        {"id": "US-1", "story": "a", "acceptance_criteria": [{"id": "US-1.1", "text": "x"}, {"id": "US-1.2", "text": "y"}]},
        {"id": "US-2", "story": "b", "acceptance_criteria": [{"id": "US-2.1", "text": "z"}]},
    ])
    state.tests = models.TestBundle(files=[{"path": "tests/test_app.py", "content": TESTS}], coverage=[
        {"test": "test_a", "criteria": ["US-1.1"]}, {"test": "test_b", "criteria": ["US-1.2"]}])
    state.test_runs = [run("R1", 0, test_a="passed", test_b="failed", test_c="failed", test_d="error"),
                       run("R2", 1, test_a="passed", test_b="passed", test_c="passed", test_d="failed")]
    state.fix_rounds = 1
    state.traceability = build_traceability(state)
    state.review = models.Review(verdict="approve", comments=["ok"])
    state.session.tokens_used = 12_345
    state.session.status = "completed"
    state.session.updated_at = state.session.created_at + timedelta(seconds=42.5)
    return state


# ---- each metric against a hand-worked value ------------------------------------------------------
def test_pass_rates(team):
    assert metrics.first_run_pass_rate(team) == pytest.approx(1 / 4)
    assert metrics.final_pass_rate(team) == pytest.approx(3 / 4)


def test_criteria_metrics(team):
    # US-1.1 passed, US-1.2 passed, US-2.1 has no test
    assert metrics.criteria_coverage(team) == pytest.approx(2 / 3)
    assert metrics.criteria_passed(team) == pytest.approx(2 / 3)


def test_criteria_passed_counts_a_failing_criterion_as_not_passed(team):
    team.test_runs[-1] = run("R2", 1, test_a="passed", test_b="failed", test_c="passed")
    team.traceability = build_traceability(team)
    assert metrics.criteria_coverage(team) == pytest.approx(2 / 3)
    assert metrics.criteria_passed(team) == pytest.approx(1 / 3)


def test_counting_metrics(team):
    assert metrics.fix_rounds(team) == 1.0
    assert metrics.tokens_used(team) == 12_345.0
    assert metrics.execution_seconds(team) == pytest.approx(42.5)
    assert metrics.review_approved(team) == 1.0


def test_review_changes_requested_is_zero(team):
    team.review = models.Review(verdict="changes_requested", comments=["no"])
    assert metrics.review_approved(team) == 0.0


def test_measure_returns_every_metric(team):
    assert set(metrics.measure(team)) == set(metrics.ALL)


def test_a_run_where_nothing_could_run_counts_as_zero_not_none(team):
    team.test_runs = [models.TestRun(id="R1", round=0, passed=0, failed=0, errors=1, ok=False)]
    assert metrics.final_pass_rate(team) == 0.0


# ---- not measurable -> None ----------------------------------------------------------------------
def test_empty_project_is_none_not_zero(state):
    state.session.status = "running"
    measured = metrics.measure(state)
    assert measured["final_pass_rate"] is None and measured["first_run_pass_rate"] is None
    assert measured["criteria_coverage"] is None and measured["criteria_passed"] is None
    assert measured["tokens_used"] is None and measured["execution_seconds"] is None
    assert measured["review_approved"] is None
    assert measured["fix_rounds"] == 0.0


def test_unfinished_project_has_no_execution_time(team):
    team.session.status = "cancelled"
    assert metrics.execution_seconds(team) is None


# ---- baseline criteria from a human mapping --------------------------------------------------------
@pytest.fixture
def baseline(state):
    """A baseline project: no requirements, no coverage map, real tests and a real last run."""
    state.tests = models.TestBundle(files=[{"path": "tests/test_app.py", "content": TESTS}])
    state.test_runs = [run("R1", 0, test_a="passed", test_b="failed", test_c="passed")]
    return state


def test_baseline_without_mapping_is_none(baseline):
    assert metrics.baseline_criteria(baseline, None) == {"criteria_coverage": None, "criteria_passed": None}
    assert metrics.criteria_coverage(baseline) is None


def test_baseline_with_mapping(baseline):
    mapping = {"R4.1": ["test_a"], "R4.2": ["test_a", "test_b"], "R4.3": [], "R4.4": ["test_made_up"]}
    # covered: R4.1, R4.2 (2 of 4); passed: R4.1 only (R4.2 has failing test_b)
    assert metrics.baseline_criteria(baseline, mapping) == {"criteria_coverage": 0.5, "criteria_passed": 0.25}


def test_baseline_mapping_accepts_pytest_style_names(baseline):
    mapping = {"R4.1": ["tests/test_app.py::test_c"]}
    assert metrics.baseline_criteria(baseline, mapping) == {"criteria_coverage": 1.0, "criteria_passed": 1.0}


def test_load_baseline_coverage(tmp_path):
    path = tmp_path / "baseline_coverage.csv"
    path.write_text("run_id,request_id,run,criterion_id,tests\n"
                    "b1,R4,1,R4.1,test_a; test_b\n"
                    "b1,R4,1,R4.2,\n"
                    "b1,R4,2,R4.1,test_c\n", encoding="utf-8")
    data = metrics.load_baseline_coverage(path)
    assert data[("b1", "R4", 1)] == {"R4.1": ["test_a", "test_b"], "R4.2": []}
    assert data[("b1", "R4", 2)] == {"R4.1": ["test_c"]}


def test_missing_mapping_file_is_empty(tmp_path):
    assert metrics.load_baseline_coverage(tmp_path / "nope.csv") == {}


def test_bad_mapping_row_stops_with_line_number(tmp_path):
    path = tmp_path / "baseline_coverage.csv"
    path.write_text("run_id,request_id,run,criterion_id,tests\nb1,R4,one,R4.1,test_a\n", encoding="utf-8")
    with pytest.raises(ValueError, match="line 2"):
        metrics.load_baseline_coverage(path)


# ---- human ratings ---------------------------------------------------------------------------------------
HEADER = "run_id,request_id,system,run,rater,correctness,readability,safety\n"


def test_ratings_mean_over_raters_and_criteria(tmp_path):
    path = tmp_path / "ratings.csv"
    path.write_text(HEADER + "b1,R4,multi_agent,1,azra,4,4,5\n"
                             "b1,R4,multi_agent,1,melike,3,4,4\n"
                             "b1,R4,single_agent,1,azra,2,3,3\n", encoding="utf-8")
    ratings = metrics.load_ratings(path)
    assert metrics.code_quality_rating(ratings, "b1", "R4", "multi_agent", 1) == pytest.approx(24 / 6)
    assert metrics.code_quality_rating(ratings, "b1", "R4", "single_agent", 1) == pytest.approx(8 / 3)


def test_unrated_project_is_none(tmp_path):
    assert metrics.code_quality_rating([], "b1", "R4", "multi_agent", 1) is None
    assert metrics.load_ratings(tmp_path / "ratings.csv") == []


@pytest.mark.parametrize("row, problem", [
    ("b1,R4,multi_agent,1,azra,6,4,5", "from 1 to 5"),
    ("b1,R4,multi_agent,1,azra,0,4,5", "from 1 to 5"),
    ("b1,R4,multi_agent,1,azra,4.5,4,5", "whole numbers"),
    ("b1,R4,multi_agent,1,azra,,4,5", "whole numbers"),
    ("b1,R4,team,1,azra,4,4,5", "single_agent or multi_agent"),
    ("b1,R4,multi_agent,1,,4,4,5", "rater is empty"),
])
def test_bad_rating_row_stops_with_line_number(tmp_path, row, problem):
    path = tmp_path / "ratings.csv"
    path.write_text(HEADER + row + "\n", encoding="utf-8")
    with pytest.raises(ValueError, match=f"line 2: .*{problem}"):
        metrics.load_ratings(path)


def test_missing_column_is_reported(tmp_path):
    path = tmp_path / "ratings.csv"
    path.write_text("run_id,request_id,system,run,rater,correctness\n", encoding="utf-8")
    with pytest.raises(ValueError, match="missing column"):
        metrics.load_ratings(path)

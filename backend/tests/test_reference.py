"""Hidden reference tests and the summary table.

Owner: Eda
Task: RK-10 (summary.csv can be rebuilt from the raw results with one command)
"""
import csv
import json
from pathlib import Path

import pytest

from backend.benchmark import metrics, summary
from backend.benchmark.runner import REFERENCE_TESTS, load_requests, request_text
from backend.core.sandbox import run_tests
from backend.core.state import ProjectState
from backend.schemas import models
from backend.schemas.models import CodeBundle, ProjectRequest, ProjectSession

REQUEST_IDS = [r["id"] for r in load_requests()]
R6 = REFERENCE_TESTS / "R6"
GOOD_R6 = (R6 / "solution" / "word_frequency.py").read_text(encoding="utf-8")
BAD_R6 = "def top_words(text, n):\n    return []\n"


# ---- the reference tests themselves ------------------------------------------------------------------
@pytest.mark.parametrize("request_id", REQUEST_IDS)
def test_every_request_has_an_interface_and_reference_tests(request_id):
    folder = REFERENCE_TESTS / request_id
    assert (folder / "INTERFACE.md").is_file()
    assert metrics.reference_tests(request_id)


@pytest.mark.parametrize("request_id", REQUEST_IDS)
def test_reference_tests_pass_against_the_sample_solution(request_id):
    """The tests can be passed: a hand-written solution that follows INTERFACE.md passes all of them."""
    folder = REFERENCE_TESTS / request_id
    files = {p.name: p.read_text(encoding="utf-8") for p in (folder / "solution").glob("*.py")}
    files.update(metrics.reference_tests(request_id))
    run = run_tests(files, f"check_{request_id}", 0, 60)
    assert run.ok and run.total >= 8, run.output[-1500:]


@pytest.mark.parametrize("request_id", REQUEST_IDS)
def test_the_interface_is_added_to_the_request_for_both_systems(request_id):
    request = next(r for r in load_requests() if r["id"] == request_id)
    text = request_text(request)
    assert text.startswith(request["request"]) and "Required interface" in text


def test_only_test_files_reach_the_sandbox():
    paths = metrics.reference_tests("R6")
    assert list(paths) == ["tests/test_reference_r6.py"]


def test_unknown_request_has_no_reference_tests(tmp_path):
    assert metrics.reference_tests("R99") == {}
    assert metrics.reference_tests("R6", tmp_path) == {}


# ---- running them against a project --------------------------------------------------------------------
def project(code: str | None, own_test: str = "def test_own():\n    assert True\n") -> ProjectState:
    st = ProjectState(session=ProjectSession(id="p", title="t", request=ProjectRequest(description="x" * 20)))
    if code is not None:
        st.code = CodeBundle(files=[{"path": "word_frequency.py", "content": code}])
        st.tests = models.TestBundle(files=[{"path": "tests/test_own.py", "content": own_test}])
    return st


def test_good_code_passes_the_reference_tests():
    run = metrics.run_reference_tests(project(GOOD_R6), "R6")
    assert run.ok and metrics.reference_pass_rate(run) == 1.0


def test_wrong_code_fails_even_when_its_own_tests_pass():
    run = metrics.run_reference_tests(project(BAD_R6), "R6")
    assert not run.ok and metrics.reference_pass_rate(run) < 0.5


def test_own_tests_are_not_run_with_the_reference_tests():
    run = metrics.run_reference_tests(project(GOOD_R6, "def test_own():\n    assert False\n"), "R6")
    assert run.ok and all(not r.name.startswith("test_own") for r in run.results)


def test_no_code_or_no_reference_tests_is_none():
    assert metrics.run_reference_tests(project(None), "R6") is None
    assert metrics.run_reference_tests(project(GOOD_R6), "R99") is None
    assert metrics.reference_pass_rate(None) is None


# ---- the summary command ---------------------------------------------------------------------------------------
def write_benchmark(tmp_path: Path, live: bool = True) -> None:
    """A small result file as the runner writes it, plus the saved project states."""
    cases = [  # (system, run, code, counted, final_pass_rate)
        ("multi_agent", 1, GOOD_R6, True, 1.0),
        ("multi_agent", 2, BAD_R6, True, 0.5),
        ("single_agent", 1, BAD_R6, True, 1.0),
        ("single_agent", 2, None, True, None),
        ("single_agent", 3, GOOD_R6, False, None),  # provider error: not counted
    ]
    states = tmp_path / "b1" / "states"
    states.mkdir(parents=True)
    rows = []
    for system, n, code, counted, rate in cases:
        sid = f"b1_R6_{system}_{n}"
        st = project(code)
        st.session.id = sid
        (states / f"{sid}.json").write_text(st.to_json(), encoding="utf-8")
        measured = {name: None for name in metrics.ALL}
        measured.update(final_pass_rate=rate, fix_rounds=float(n - 1))
        rows.append({"run_id": "b1", "request_id": "R6", "system": system, "metrics": measured, "run": n,
                     "status": "completed" if counted else "provider_error", "counted": counted,
                     "session_id": sid})
    (tmp_path / "b1.json").write_text(json.dumps({"settings": {"live": live}, "results": rows}), encoding="utf-8")


def read_csv(path: Path) -> list[dict]:
    with path.open(encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def cell(table, metric, system, column):
    return next(r for r in table if r["metric"] == metric and r["system"] == system)[column]


def test_summary_from_raw_results(tmp_path):
    write_benchmark(tmp_path)
    projects, summary_csv = summary.build("b1", results_dir=tmp_path)
    table = read_csv(summary_csv)
    # final pass rate: team (1.0 + 0.5) / 2 over the one request; baseline has one value, one project without
    assert cell(table, "final_pass_rate", "multi_agent", "mean") == "0.75"
    assert (cell(table, "final_pass_rate", "multi_agent", "n"), cell(table, "final_pass_rate", "multi_agent", "projects")) == ("1", "2")
    assert cell(table, "final_pass_rate", "single_agent", "projects") == "1"
    assert cell(table, "final_pass_rate", "single_agent", "missing") == "1"
    # reference tests: team 1.0 and low; baseline: wrong code and a project without code (counts as 0).
    # All projects belong to R6, so min, mean and max are the request mean: not the best or the worst single run
    team_ref = next(r for r in table if r["metric"] == "reference_pass_rate" and r["system"] == "multi_agent")
    assert team_ref["min"] == team_ref["mean"] == team_ref["max"] and 0.5 < float(team_ref["mean"]) < 1.0
    single_ref = next(r for r in table if r["metric"] == "reference_pass_rate" and r["system"] == "single_agent")
    assert (single_ref["n"], single_ref["projects"]) == ("1", "2")
    assert single_ref["min"] == single_ref["max"] and 0.0 < float(single_ref["min"]) < 0.5
    # nobody rated anything: no number at all
    assert cell(table, "code_quality_rating", "multi_agent", "mean") == ""
    rows = read_csv(projects)
    assert len(rows) == 5 and {r["counted"] for r in rows} == {"True", "False"}


def test_rows_that_are_not_counted_are_left_out(tmp_path):
    write_benchmark(tmp_path)
    rows = summary.project_rows("b1", results_dir=tmp_path)
    not_counted = next(r for r in rows if not r["counted"])
    assert not_counted["reference_pass_rate"] is None
    table = summary.summarize(rows)
    assert cell(table, "fix_rounds", "single_agent", "projects") == 2  # the provider error row is left out


def test_every_request_weighs_the_same():
    """The report's method: first the mean of the runs of each request, then the mean and range over the requests.
    R1 has three runs and R2 one, so R2 is not outweighed; min and max are request means, not single runs."""
    def row(request_id, value, counted=True):
        return {"request_id": request_id, "system": "multi_agent", "counted": counted, "final_pass_rate": value}
    rows = [row("R1", 1.0), row("R1", 1.0), row("R1", 0.4), row("R2", 0.0), row("R2", 0.5, counted=False),
            row("R3", None)]
    cell_ = next(c for c in summary.summarize(rows) if c["metric"] == "final_pass_rate" and c["system"] == "multi_agent")
    assert (cell_["n"], cell_["projects"], cell_["missing"]) == (2, 4, 1)
    assert (cell_["mean"], cell_["min"], cell_["max"]) == (0.4, 0.0, 0.8)  # (0.8 + 0.0) / 2, not 2.4 / 4


def test_summary_is_the_same_when_built_again(tmp_path):
    write_benchmark(tmp_path)
    _, first = summary.build("b1", results_dir=tmp_path)
    before = first.read_text(encoding="utf-8")
    assert list((tmp_path / "b1" / "reference").glob("*.json"))  # reference runs are kept
    _, second = summary.build("b1", results_dir=tmp_path)
    assert second.read_text(encoding="utf-8") == before


def test_human_files_are_used_when_present(tmp_path):
    write_benchmark(tmp_path)
    (tmp_path / "ratings.csv").write_text(
        "run_id,request_id,system,run,rater,correctness,readability,safety\n"
        "b1,R6,multi_agent,1,azra,5,4,3\n", encoding="utf-8")
    (tmp_path / "baseline_coverage.csv").write_text(
        "run_id,request_id,run,criterion_id,tests\nb1,R6,1,R6.1,test_own\nb1,R6,1,R6.2,\n", encoding="utf-8")
    rows = summary.project_rows("b1", results_dir=tmp_path)
    team1 = next(r for r in rows if r["system"] == "multi_agent" and r["run"] == 1)
    base1 = next(r for r in rows if r["system"] == "single_agent" and r["run"] == 1)
    assert team1["code_quality_rating"] == pytest.approx(4.0)
    assert base1["criteria_coverage"] == 0.5


def test_offline_results_are_refused(tmp_path):
    write_benchmark(tmp_path, live=False)
    with pytest.raises(summary.SummaryError, match="offline"):
        summary.build("b1", results_dir=tmp_path)


def test_missing_result_file_is_a_clear_error(tmp_path):
    with pytest.raises(summary.SummaryError, match="Run the benchmark first"):
        summary.build("nothing", results_dir=tmp_path)

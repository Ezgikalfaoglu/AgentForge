import asyncio
import json
import time
import zipfile
from io import BytesIO

from fastapi.testclient import TestClient

from backend.config import get_settings


def test_health_and_offline_run(monkeypatch, tmp_path):
    monkeypatch.setenv("AGENTFORGE_MODE", "offline")
    monkeypatch.setenv("DB_PATH", str(tmp_path / "api.db"))
    get_settings.cache_clear()
    from backend.main import app

    with TestClient(app) as client:
        assert client.get("/api/health").json()["mode"] == "offline"
        sid = client.post("/api/projects", json={"description": "Build a to-do list REST API with add, list and delete."}).json()["id"]
        for _ in range(150):
            if client.get(f"/api/projects/{sid}").json()["session"]["status"] in ("completed", "failed"):
                break
            time.sleep(0.1)
        assert client.get(f"/api/projects/{sid}").json()["session"]["status"] == "completed"
        assert client.get(f"/api/projects/{sid}/review").json()["verdict"] == "approve"
        assert len(client.get(f"/api/projects/{sid}/tests").json()["runs"]) == 2
        assert client.get(f"/api/projects/{sid}/graph").json()["nodes"]
        assert client.get(f"/api/projects/{sid}/traceability").json()
        deleted = client.delete(f"/api/projects/{sid}")
        assert deleted.status_code == 200
        assert all(row["id"] != sid for row in client.get("/api/projects/history").json())
        restored = client.post(f"/api/projects/{sid}/undo-delete", json={"undo_token": deleted.json()["undo_token"]})
        assert restored.status_code == 200
        assert client.get(f"/api/projects/{sid}").status_code == 200
    get_settings.cache_clear()


# ---- Route contract tests (FS-09) -------------------------------------------------------------------
import pytest


@pytest.fixture(scope="module")
def api(tmp_path_factory):
    """One finished offline project, shared by the route tests below so it only runs once."""
    mp = pytest.MonkeyPatch()
    mp.setenv("AGENTFORGE_MODE", "offline")
    mp.setenv("DB_PATH", str(tmp_path_factory.mktemp("api") / "api.db"))
    get_settings.cache_clear()
    from backend.main import app

    with TestClient(app) as client:
        sid = client.post("/api/projects", json={"description": "Build a to-do list REST API with add, list and delete."}).json()["id"]
        for _ in range(150):
            if client.get(f"/api/projects/{sid}").json()["session"]["status"] in ("completed", "failed"):
                break
            time.sleep(0.1)
        yield client, sid
    mp.undo()
    get_settings.cache_clear()


def test_code_latest_and_each_version(api):
    client, sid = api
    latest = client.get(f"/api/projects/{sid}/code")
    assert latest.status_code == 200
    versions = latest.json()["versions"]
    assert versions >= 1
    for v in range(1, versions + 1):
        assert client.get(f"/api/projects/{sid}/code?version={v}").status_code == 200


@pytest.mark.parametrize("bad", [0, -1, 99])
def test_code_unknown_version_is_404(api, bad):
    client, sid = api
    r = client.get(f"/api/projects/{sid}/code?version={bad}")
    assert r.status_code == 404
    assert "does not exist" in r.json()["detail"]


def test_unknown_project_is_404(api):
    client, _ = api
    r = client.get("/api/projects/pj_missing/code")
    assert r.status_code == 404
    assert r.json()["detail"] == "Project session not found"


@pytest.mark.parametrize("fmt", ["json", "markdown"])
def test_export_text_formats(api, fmt):
    client, sid = api
    r = client.get(f"/api/projects/{sid}/export?format={fmt}")
    assert r.status_code == 200
    assert r.text


def test_export_unknown_format_is_422(api):
    client, sid = api
    assert client.get(f"/api/projects/{sid}/export?format=pdf").status_code == 422


def test_export_package_is_a_valid_zip(api):
    client, sid = api
    r = client.get(f"/api/projects/{sid}/export?format=package")
    assert r.status_code == 200
    assert r.headers["content-type"] == "application/zip"
    with zipfile.ZipFile(BytesIO(r.content)) as archive:
        assert archive.testzip() is None
        assert {"DELIVERY.md", "session.json", "README.md"} <= set(archive.namelist())


# ---- Remaining routes: success, 409, 404, 501 (FS-09) ----------------------------------------------
SHORT = "too short"
TODO = "Build a to-do list REST API with add, list and delete."


def _empty_project(sid: str) -> str:
    """Saves a project that never ran: no code, no review yet. Used for the 409 answers."""
    from backend.core.state import ProjectState
    from backend.database import Database
    from backend.schemas.models import ProjectRequest, ProjectSession

    state = ProjectState(session=ProjectSession(id=sid, title="empty", request=ProjectRequest(description=TODO)))
    Database(get_settings().db_path).save(state)
    return sid


@pytest.mark.parametrize("description", [SHORT, "x" * 1501])
def test_start_project_rejects_bad_length(api, description):
    client, _ = api
    assert client.post("/api/projects", json={"description": description}).status_code == 422


def test_history_lists_the_project(api):
    client, sid = api
    r = client.get("/api/projects/history")
    assert r.status_code == 200
    assert sid in [row["id"] for row in r.json()]


def test_project_summary_has_contract_fields(api):
    client, sid = api
    body = client.get(f"/api/projects/{sid}").json()
    assert set(body) >= {"session", "requirements", "design", "executions", "fix_rounds", "token_budget", "counts"}
    assert set(body["counts"]) == {"stories", "files", "tests", "runs"}
    assert body["token_budget"] == get_settings().token_budget(body["session"]["request"]["mode"])
    assert body["session"]["status"] == "completed"


def test_events_replay_from_start_to_end(api):
    client, sid = api
    r = client.get(f"/api/projects/{sid}/events")
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("text/event-stream")
    assert r.text.index("event: project_started") < r.text.index("event: project_completed")


def test_graph_edges_only_link_existing_nodes(api):
    client, sid = api
    graph = client.get(f"/api/projects/{sid}/graph").json()
    ids = {n["id"] for n in graph["nodes"]}
    assert ids
    for e in graph["edges"]:
        assert e["source"] in ids and e["target"] in ids


def test_tests_traceability_and_review(api):
    client, sid = api
    tests = client.get(f"/api/projects/{sid}/tests").json()
    assert set(tests) == {"runs", "fix_rounds", "stop_reason"} and tests["runs"]
    trace = client.get(f"/api/projects/{sid}/traceability")
    assert trace.status_code == 200 and trace.json()
    assert client.get(f"/api/projects/{sid}/review").json()["verdict"] in ("approve", "changes_requested")


def test_traceability_warnings_empty_for_a_consistent_project(api):
    client, sid = api
    r = client.get(f"/api/projects/{sid}/traceability/warnings")
    assert r.status_code == 200 and r.json() == []


def test_traceability_warnings_report_agent_mistakes(api):
    """A copy of the finished project where the QA agent 'forgot' one coverage entry and named a missing criterion."""
    from backend.database import Database

    client, sid = api
    database = Database(get_settings().db_path)
    state = database.load(sid)
    dropped = state.tests.coverage.pop(0).test
    state.tests.coverage[0].criteria.append("US-99.1")
    state.session.id = "pj_warn"
    database.save(state)

    warnings = client.get("/api/projects/pj_warn/traceability/warnings").json()
    kinds = {w["kind"] for w in warnings}
    assert kinds == {"test_not_in_coverage", "unknown_criterion"}
    assert any(w["kind"] == "test_not_in_coverage" and w["test"] == dropped for w in warnings)
    assert any(w["kind"] == "unknown_criterion" and w["criterion_id"] == "US-99.1" for w in warnings)
    assert all(w["message"] for w in warnings)


def test_traceability_warnings_empty_before_tests_exist(api):
    client, _ = api
    sid = _empty_project("pj_empty_warn")
    assert client.get(f"/api/projects/{sid}/traceability/warnings").json() == []


@pytest.mark.parametrize("path", ["code", "review"])
def test_not_ready_yet_is_409(api, path):
    client, _ = api
    sid = _empty_project("pj_empty409")
    r = client.get(f"/api/projects/{sid}/{path}")
    assert r.status_code == 409
    assert "not ready" in r.json()["detail"]


@pytest.mark.parametrize("path", ["", "/graph", "/code", "/tests", "/traceability", "/traceability/warnings", "/review", "/export", "/events"])
def test_unknown_project_is_404_everywhere(api, path):
    client, _ = api
    assert client.get(f"/api/projects/pj_missing{path}").status_code == 404


def test_cancel_unknown_project_is_404(api):
    client, _ = api
    assert client.post("/api/projects/pj_missing/cancel").status_code == 404


def test_cancel_finished_project_is_409(api):
    client, sid = api
    r = client.post(f"/api/projects/{sid}/cancel")
    assert r.status_code == 409
    assert "already completed" in r.json()["detail"]


def test_project_patch_updates_details_and_history(api):
    client, sid = api
    original = client.get(f"/api/projects/{sid}").json()["session"]
    try:
        response = client.patch(f"/api/projects/{sid}", json={"title": "New title", "favorite": True})
        assert response.status_code == 200
        session = client.get(f"/api/projects/{sid}").json()["session"]
        assert (session["title"], session["favorite"]) == ("New title", True)
        row = next(row for row in client.get("/api/projects/history").json() if row["id"] == sid)
        assert (row["title"], bool(row["favorite"])) == ("New title", True)
    finally:
        client.patch(f"/api/projects/{sid}", json={"title": original["title"], "favorite": original["favorite"]})


def test_benchmark_requests_are_listed(api):
    client, _ = api
    r = client.get("/api/benchmark/requests")
    assert r.status_code == 200
    assert [x["id"] for x in r.json()][:2] == ["R1", "R2"]


# ---- Benchmark routes (runner: Berfin, CA-10) ---------------------------------------------------------
from backend.benchmark import runner  # noqa: E402


def test_benchmark_is_refused_in_offline_mode(api):
    client, _ = api
    r = client.post("/api/benchmark", json={"request_ids": ["R1"], "runs": 1})
    assert r.status_code == 422
    assert "live runs" in r.json()["detail"]


@pytest.mark.parametrize("body", [{"mode": "fast"}, {"runs": 0}, {"runs": "abc"}, {"request_ids": "R1"}])
def test_benchmark_bad_body_is_422_before_anything_starts(api, body):
    client, _ = api
    assert client.post("/api/benchmark", json=body).status_code == 422


def test_benchmark_start_passes_the_body_to_the_runner(api, monkeypatch):
    client, _ = api
    seen = {}

    def fake_start(run_id, request_ids, mode, runs):
        seen.update(run_id=run_id, request_ids=request_ids, mode=mode, runs=runs)
        return asyncio.get_running_loop().create_task(asyncio.sleep(0))

    monkeypatch.setattr(runner, "start_benchmark", fake_start)
    r = client.post("/api/benchmark", json={"request_ids": ["R1", "R2"], "mode": "deep", "runs": 2})
    assert r.status_code == 202
    assert r.json()["id"].startswith("bench_")
    assert seen == {"run_id": r.json()["id"], "request_ids": ["R1", "R2"], "mode": "deep", "runs": 2}

    r = client.post("/api/benchmark", json={"run_id": "my_run"})
    assert r.json() == {"id": "my_run"} and seen["mode"] == "quick" and seen["runs"] == runner.RUNS_PER_REQUEST


def test_benchmark_already_running_is_409(api, monkeypatch):
    client, _ = api

    def busy(*args, **kwargs):
        raise runner.BenchmarkError("Benchmark b1 is already running.")

    monkeypatch.setattr(runner, "start_benchmark", busy)
    assert client.post("/api/benchmark", json={"run_id": "b1"}).status_code == 409


def test_benchmark_results(api, monkeypatch, tmp_path):
    client, _ = api
    monkeypatch.setattr(runner, "RESULTS_DIR", tmp_path)
    assert client.get("/api/benchmark/nothing_here/results").status_code == 404
    assert client.get("/api/benchmark/" + "x" * 65 + "/results").status_code == 422

    data = {"run": {"id": "b1", "status": "running"}, "planned": 2, "results": [], "finished_at": None}
    (tmp_path / "b1.json").write_text(json.dumps(data), encoding="utf-8")
    r = client.get("/api/benchmark/b1/results")
    assert r.status_code == 200
    assert r.json() == data


def test_benchmark_cancel_when_not_running_is_409(api):
    client, _ = api
    r = client.post("/api/benchmark/not_running/cancel")
    assert r.status_code == 409
    assert "not running" in r.json()["detail"]


# ---- FS-08: benchmark run list and summary table ------------------------------------------------
def _result_file(folder, run_id="bench_t", live=True, status="completed"):
    """A small result file in the runner's format (made-up values, only for these tests)."""
    import json

    rows = []
    for system, rate in (("multi_agent", 1.0), ("single_agent", 0.5)):
        for n in (1, 2):
            rows.append({"run_id": run_id, "request_id": "R1", "system": system, "run": n, "status": "completed",
                         "counted": True, "metrics": {"final_pass_rate": rate, "tokens_used": 1000.0 * n}})
    rows.append({"run_id": run_id, "request_id": "R1", "system": "single_agent", "run": 3, "status": "provider_error",
                 "counted": False, "metrics": {"final_pass_rate": 0.0}})
    data = {"run": {"id": run_id, "request_ids": ["R1"], "mode": "quick", "status": status,
                    "created_at": "2026-12-12T10:00:00+00:00"},
            "settings": {"live": live, "model": "m"}, "planned": 6, "results": rows,
            "counts": {}, "stopped_because": None, "finished_at": None}
    (folder / f"{run_id}.json").write_text(json.dumps(data), encoding="utf-8")


def _mean(table, metric, system):
    return next(r for r in table if r["metric"] == metric and r["system"] == system)


def test_benchmark_runs_are_listed_newest_first(api, monkeypatch, tmp_path):
    client, _ = api
    monkeypatch.setattr(runner, "RESULTS_DIR", tmp_path)
    assert client.get("/api/benchmark").json() == []
    _result_file(tmp_path, "bench_t", status="running")
    (tmp_path / "notes.json").write_text("[]", encoding="utf-8")  # not a result file: skipped
    runs = client.get("/api/benchmark").json()
    assert [r["id"] for r in runs] == ["bench_t"]
    assert runs[0]["status"] == "running" and runs[0]["done"] == 5 and runs[0]["planned"] == 6 and runs[0]["live"]
    assert runs[0]["updated_at"]


def test_benchmark_summary_from_the_raw_results(api, monkeypatch, tmp_path):
    client, _ = api
    monkeypatch.setattr(runner, "RESULTS_DIR", tmp_path)
    _result_file(tmp_path)
    body = client.get("/api/benchmark/bench_t/summary").json()
    assert body["source"] == "results" and body["stale"] is False
    team, single = _mean(body["table"], "final_pass_rate", "multi_agent"), _mean(body["table"], "final_pass_rate", "single_agent")
    assert (team["mean"], team["n"], team["projects"]) == (1.0, 1, 2)  # one request, two counted projects
    assert (single["mean"], single["n"], single["projects"]) == (0.5, 1, 2)  # the provider error row is not counted
    ref = _mean(body["table"], "reference_pass_rate", "multi_agent")
    assert ref["n"] == 0 and ref["mean"] is None  # needs the summary command: never guessed


def test_benchmark_summary_uses_the_summary_command_output(api, monkeypatch, tmp_path):
    import os

    client, _ = api
    monkeypatch.setattr(runner, "RESULTS_DIR", tmp_path)
    _result_file(tmp_path)
    csv_file = tmp_path / "bench_t_projects.csv"
    csv_file.write_text("run_id,request_id,system,run,counted,status,final_pass_rate,reference_pass_rate\n"
                        "bench_t,R1,multi_agent,1,True,completed,1.0,0.8\n"
                        "bench_t,R1,single_agent,1,True,completed,0.5,\n"
                        "bench_t,R1,single_agent,2,False,provider_error,0.0,0.0\n", encoding="utf-8")
    os.utime(csv_file, (os.path.getmtime(tmp_path / "bench_t.json") + 10,) * 2)
    body = client.get("/api/benchmark/bench_t/summary").json()
    assert body["source"] == "summary" and body["stale"] is False
    assert _mean(body["table"], "reference_pass_rate", "multi_agent")["mean"] == 0.8
    single_ref = _mean(body["table"], "reference_pass_rate", "single_agent")
    assert single_ref["n"] == 0 and single_ref["projects"] == 0 and single_ref["missing"] == 1  # empty cell = not measured; uncounted row left out

    os.utime(csv_file, (os.path.getmtime(tmp_path / "bench_t.json") - 10,) * 2)
    assert client.get("/api/benchmark/bench_t/summary").json()["stale"] is True  # results changed after the summary


def test_benchmark_summary_refuses_offline_files_and_unknown_runs(api, monkeypatch, tmp_path):
    client, _ = api
    monkeypatch.setattr(runner, "RESULTS_DIR", tmp_path)
    _result_file(tmp_path, "bench_off", live=False)
    assert client.get("/api/benchmark/bench_off/summary").status_code == 422
    assert client.get("/api/benchmark/nothing/summary").status_code == 404
    assert client.get("/api/benchmark/" + "x" * 65 + "/summary").status_code == 422


# ---- FS-04: graph modes from RK-08 ----------------------------------------------------------------
def test_graph_agent_flow_lists_every_agent_call_in_order(api):
    client, sid = api
    g = client.get(f"/api/projects/{sid}/graph", params={"mode": "agents"}).json()
    agents = [n for n in g["nodes"] if n["kind"] == "agent"]
    calls = client.get(f"/api/projects/{sid}").json()["executions"]
    assert [n["id"] for n in agents] == [c["id"] for c in calls]
    assert g["nodes"][0]["kind"] == "request"
    assert {e["kind"] for e in g["edges"]} >= {"generates", "runs", "reviews"}


def test_graph_default_mode_is_still_the_build_tree(api):
    client, sid = api
    plain = client.get(f"/api/projects/{sid}/graph").json()
    build = client.get(f"/api/projects/{sid}/graph", params={"mode": "build"}).json()
    assert plain == build and not any(n["kind"] == "agent" for n in plain["nodes"])


def test_graph_story_mode_keeps_one_chain(api):
    client, sid = api
    story = next(n["id"] for n in client.get(f"/api/projects/{sid}/graph").json()["nodes"] if n["kind"] == "story")
    g = client.get(f"/api/projects/{sid}/graph", params={"mode": "story", "story": story}).json()
    assert [n["id"] for n in g["nodes"] if n["kind"] == "story"] == [story]


@pytest.mark.parametrize("params", [{"mode": "nope"}, {"mode": "story"}, {"mode": "story", "story": "US-99"}])
def test_graph_wrong_mode_or_story_is_422(api, params):
    client, sid = api
    r = client.get(f"/api/projects/{sid}/graph", params=params)
    assert r.status_code == 422 and r.json()["detail"]

import time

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
        assert client.delete(f"/api/projects/{sid}").status_code == 501  # owner: Melike, AF-04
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


def test_export_package_not_built_yet_is_501(api):
    # Update when Melike finishes AF-07: then expect 200 and a ZIP file.
    client, sid = api
    r = client.get(f"/api/projects/{sid}/export?format=package")
    assert r.status_code == 501
    assert "AF-07" in r.json()["detail"]

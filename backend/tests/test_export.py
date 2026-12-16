import json
import io
import re
import subprocess
import sys
import zipfile

import pytest
from fastapi import FastAPI
from fastapi import HTTPException
from fastapi.testclient import TestClient

from backend.api import routes
from backend.core.state import ProjectState
from backend.core.orchestrator import Orchestrator
from backend.core.sandbox import GUARD, sandbox_env
from backend.database import Database
from backend.schemas.events import ProjectEvent
from backend.schemas.models import ProjectRequest, ProjectSession, SourceFile
from backend.services import delivery
from backend.services.export import export_json, export_markdown, export_package


@pytest.fixture
def export_state():
    return ProjectState(
        session=ProjectSession(id="pj_export", title="Çalışma API", status="completed", favorite=True,
                               run_label="offline_demo", request=ProjectRequest(description="Türkçe bir API oluştur.")),
        requirements={"summary": "Gereksinimler", "stories": [{"id": "US-1", "story": "Kayıt ekle",
                      "acceptance_criteria": [{"id": "US-1.1", "text": "Kayıt saklanır"}]}]},
        design={"components": ["API"], "files": [{"path": "app.py", "purpose": "API"}], "interfaces": []},
        code={"files": [{"path": "app.py", "content": "# Türkçe kod\nvalue = 42\n"}]},
        tests={"files": [{"path": "tests/test_app.py", "content": "def test_value():\n    assert 42\n"}]},
        test_runs=[{"id": "R1", "round": 0, "passed": 1, "failed": 0, "errors": 0, "ok": True}],
        traceability=[{"story_id": "US-1", "story": "Kayıt ekle", "status": "passed", "criteria": [
            {"criterion_id": "US-1.1", "story_id": "US-1", "text": "Kayıt saklanır", "status": "passed"}]}],
        review={"verdict": "approve", "comments": ["İnceleme tamamlandı"]},
    )


def test_markdown_uses_delivery_sections_and_metadata(export_state):
    report = export_markdown(export_state)
    for text in ("# Çalışma API", "Türkçe bir API oluştur.", "Offline demo", "completed", "## Request",
                 "## Requirements", "## Design", "## Test runs", "## Traceability", "## Review",
                 "## How to Run", "## Known Limitations", "## Files", "app.py", "tests/test_app.py"):
        assert text in report
    assert report.splitlines()[1] == "Offline demo · fixed data"
    assert report.index("`app.py`", report.index("## Files")) < report.index("`tests/test_app.py`", report.index("## Files"))
    assert report.rstrip().endswith("`tests/test_app.py`")
    assert report.encode("utf-8").decode("utf-8") == report
    export_state.session.run_label = "live"
    assert export_markdown(export_state).splitlines()[1] == "Live run"


def test_json_round_trip_preserves_project_data(export_state):
    text = export_json(export_state)
    assert "Çalışma" in text and "\\u00c7" not in text
    assert json.loads(text)["session"]["favorite"] is True
    assert ProjectState.model_validate_json(text) == export_state
    assert text == export_state.model_dump_json(indent=2)
    assert json.loads(text)["code"]["files"][0]["content"] == "# Türkçe kod\nvalue = 42\n"


def test_markdown_masks_secrets_and_json_refuses_sensitive_state(export_state, monkeypatch):
    secret = "private-test-value-123456"
    monkeypatch.setenv("TEST_API_KEY", secret)
    export_state.events.append(ProjectEvent(session_id="pj_export", type="project_started", payload={
        "environment": {"HOME": "/private/home"}, "password": "unrecognized-password",
        "message": f"key {secret}", "token": "unrecognized-token",
    }))
    export_state.code.files[0].content += f'API_KEY="{secret}"\nPASSWORD=plain-secret\n'
    original = export_state.model_dump_json()
    content = export_markdown(export_state)
    for sensitive in (secret, "/private/home", "unrecognized-password", "unrecognized-token", "plain-secret"):
        assert sensitive not in content
    with pytest.raises(HTTPException) as blocked:
        export_json(export_state)
    assert blocked.value.status_code == 409
    assert secret not in str(blocked.value.detail)
    assert export_state.model_dump_json() == original


def test_sensitive_json_is_blocked_by_api(export_state, tmp_path, monkeypatch):
    export_state.events.append(ProjectEvent(session_id="pj_export", type="project_started",
                                            payload={"password": "synthetic-password"}))
    db = Database(str(tmp_path / "export.db"))
    db.save(export_state)
    monkeypatch.setattr(routes, "db", lambda: db)
    monkeypatch.setattr(routes, "_live", {})
    app = FastAPI()
    app.include_router(routes.router)
    with TestClient(app) as client:
        response = client.get("/api/projects/pj_export/export", params={"format": "json"})
    assert response.status_code == 409
    assert "synthetic-password" not in response.text


@pytest.mark.parametrize(("fmt", "mime", "ext"), [("markdown", "text/markdown", "md"), ("json", "application/json", "json")])
def test_export_http_content_and_missing_id(export_state, tmp_path, monkeypatch, fmt, mime, ext):
    db = Database(str(tmp_path / "export.db"))
    db.save(export_state)
    monkeypatch.setattr(routes, "db", lambda: db)
    monkeypatch.setattr(routes, "_live", {})
    app = FastAPI()
    app.include_router(routes.router)
    with TestClient(app) as client:
        response = client.get("/api/projects/pj_export/export", params={"format": fmt})
        assert response.status_code == 200
        assert response.headers["content-type"] == f"{mime}; charset=utf-8"
        assert "Çalışma API" in response.content.decode("utf-8")
        assert client.get("/api/projects/missing/export", params={"format": fmt}).status_code == 404


def test_package_contents_and_unicode(export_state):
    with zipfile.ZipFile(io.BytesIO(export_package(export_state))) as archive:
        assert archive.testzip() is None
        assert set(archive.namelist()) == set(export_state.all_files()) | {"DELIVERY.md", "session.json", "README.md"}
        for path, content in export_state.all_files().items():
            assert archive.read(path).decode("utf-8") == content
        assert archive.read("DELIVERY.md").decode("utf-8") == delivery.to_markdown(export_state)
        session = archive.read("session.json").decode("utf-8")
        assert session == export_json(export_state)
        assert ProjectState.model_validate_json(session) == export_state
        readme = archive.read("README.md").decode("utf-8")
        for text in (export_state.session.request.description, "Offline demo · fixed data",
                     "python -m pip install pytest", "python -m pytest"):
            assert text in readme
        assert all(not path.startswith("/") and ".." not in path.split("/") for path in archive.namelist())


@pytest.mark.parametrize("paths", [
    ["../outside.py"], ["/absolute.py"], ["C:\\outside.py"], ["src/../outside.py"],
    ["src\\file.py"], ["src//file.py"], [".env"], ["config/.env.production"],
    ["keys/private.pem"], ["data/state.db"], ["CON.py"], ["README.md"], ["readme.MD"],
    ["a.py", "A.py"], ["a.py", "a.py"], ["folder", "folder/file.py"],
    ["café.py", "cafe\u0301.py"],
])
def test_package_rejects_unsafe_or_conflicting_paths(export_state, paths):
    export_state.code.files = [SourceFile(path=path, content="example") for path in paths]
    with pytest.raises(HTTPException) as blocked:
        export_package(export_state)
    assert blocked.value.status_code == 409


def test_package_refuses_sensitive_contents(export_state, monkeypatch):
    monkeypatch.setenv("TEST_API_KEY", "synthetic-private-value-12345")
    export_state.code.files[0].content = "synthetic-private-value-12345"
    with pytest.raises(HTTPException) as blocked:
        export_package(export_state)
    assert blocked.value.status_code == 409
    export_state.code.files[0].content = "-----BEGIN PRIVATE KEY-----\nsynthetic\n-----END PRIVATE KEY-----"
    with pytest.raises(HTTPException) as blocked:
        export_package(export_state)
    assert blocked.value.status_code == 409
    export_state.code.files[0].content = '{"password": "synthetic-private-value"}'
    with pytest.raises(HTTPException) as blocked:
        export_package(export_state)
    assert blocked.value.status_code == 409
    export_state.code.files[0].content = "example"
    export_state.session.request.description = 'Use {"password": "synthetic-private-value"} for testing.'
    with pytest.raises(HTTPException) as blocked:
        export_package(export_state)
    assert blocked.value.status_code == 409


def test_package_http_download(export_state, tmp_path, monkeypatch):
    db = Database(str(tmp_path / "export.db"))
    db.save(export_state)
    monkeypatch.setattr(routes, "db", lambda: db)
    monkeypatch.setattr(routes, "_live", {})
    app = FastAPI()
    app.include_router(routes.router)
    with TestClient(app) as client:
        response = client.get("/api/projects/pj_export/export", params={"format": "package"})
    assert response.status_code == 200
    assert response.headers["content-type"] == "application/zip"
    assert response.headers["content-disposition"] == 'attachment; filename="pj_export.zip"'
    assert zipfile.is_zipfile(io.BytesIO(response.content))


async def test_offline_package_runs_with_recorded_results(state, llm, settings, tmp_path):
    result = await Orchestrator(state, llm, settings).run()
    assert result.session.status == "completed" and result.last_run is not None
    project, guard, home = (tmp_path / name for name in ("project", "guard", "home"))
    for folder in (project, guard, home):
        folder.mkdir()
    (guard / "sitecustomize.py").write_text(GUARD, encoding="utf-8")
    with zipfile.ZipFile(io.BytesIO(export_package(result))) as archive:
        archive.extractall(project)
    env = sandbox_env(project, guard, home)
    env["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] = "1"
    run = subprocess.run([sys.executable, "-m", "pytest", "-q"], cwd=project, env=env,
                         capture_output=True, text=True, timeout=60)
    output = run.stdout + run.stderr
    passed = re.search(r"(\d+) passed", output)
    failed = re.search(r"(\d+) failed", output)
    assert run.returncode == 0, output
    assert (int(passed.group(1)) if passed else 0) == result.last_run.passed
    assert (int(failed.group(1)) if failed else 0) == result.last_run.failed
    assert result.last_run.ok
    assert ProjectState.model_validate_json((project / "session.json").read_text(encoding="utf-8")) == result

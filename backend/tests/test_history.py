from fastapi import FastAPI
from fastapi.testclient import TestClient
import pytest

from backend.api import routes
from backend.core.state import ProjectState
from backend.database import Database
from backend.schemas.models import ProjectRequest, ProjectSession
from backend.services.history import rename, search, set_favorite


@pytest.fixture
def project_db(tmp_path):
    db = Database(str(tmp_path / "history.db"))
    projects = [
        ProjectSession(
            id="pj_title",
            title="Library Export Dashboard",
            request=ProjectRequest(description="Plan a concise user interface for saved work."),
            status="completed",
            favorite=True,
        ),
        ProjectSession(
            id="pj_description",
            title="Prompt Workbench",
            request=ProjectRequest(description="Build a LIBRARY for browsing saved projects."),
            status="failed",
            favorite=True,
        ),
        ProjectSession(
            id="pj_other",
            title="Terminal Helper",
            request=ProjectRequest(description="Create a small command-line tool."),
            status="running",
            favorite=False,
        ),
    ]
    for session in projects:
        db.save(ProjectState(session=session))
    return db


@pytest.fixture
def history_client(project_db, monkeypatch):
    monkeypatch.setattr(routes, "db", lambda: project_db)
    app = FastAPI()
    app.include_router(routes.router)
    return TestClient(app)


@pytest.mark.parametrize(
    ("term", "expected"),
    [
        ("lIbRaRy ExPoRt", "pj_title"),
        ("LiBrArY for browsing", "pj_description"),
    ],
)
def test_search_matches_title_and_description_case_insensitively(project_db, term, expected):
    rows = search(project_db, text=term)

    assert [row["id"] for row in rows] == [expected]


def test_search_filters_by_status(project_db):
    rows = search(project_db, status="failed")

    assert [row["id"] for row in rows] == ["pj_description"]


def test_search_filters_favorites_in_both_directions(project_db):
    assert {row["id"] for row in search(project_db, favorite=True)} == {"pj_title", "pj_description"}
    assert [row["id"] for row in search(project_db, favorite=False)] == ["pj_other"]


def test_search_combines_text_status_and_favorite_as_and_filters(project_db):
    rows = search(project_db, text="library", status="completed", favorite=True)

    assert [row["id"] for row in rows] == ["pj_title"]


def test_search_empty_whitespace_no_match_and_unknown_status(project_db):
    all_rows = search(project_db)
    assert len(all_rows) == 3
    assert {row["id"] for row in search(project_db, text="  \t  ")} == {row["id"] for row in all_rows}
    assert search(project_db, text="no project has this phrase") == []
    assert search(project_db, status="archived") == []


def test_history_api_passes_combined_filters_to_search(history_client):
    response = history_client.get(
        "/api/projects/history",
        params={"q": "LIBRARY", "status": "completed", "favorite": "true"},
    )

    assert response.status_code == 200
    assert [row["id"] for row in response.json()] == ["pj_title"]


def test_history_api_rejects_malformed_favorite_filter(history_client):
    response = history_client.get("/api/projects/history", params={"favorite": "sometimes"})

    assert response.status_code == 422


def test_rename_and_favorite_persist_without_losing_metadata(project_db):
    before = project_db.load("pj_title")
    rename(project_db, "pj_title", "  New title  ")
    set_favorite(project_db, "pj_title", False)
    after = Database(project_db.path).load("pj_title")
    assert after.session.title == "New title"
    assert after.session.favorite is False
    assert after.session.updated_at >= before.session.updated_at
    assert after.model_dump(exclude={"session"}) == before.model_dump(exclude={"session"})
    assert after.session.model_dump(exclude={"title", "favorite", "updated_at"}) == before.session.model_dump(
        exclude={"title", "favorite", "updated_at"}
    )
    set_favorite(project_db, "pj_title", True)
    assert Database(project_db.path).load("pj_title").session.favorite is True


@pytest.mark.parametrize("title", ["", "   ", "\t\n", None, 42, [], {}])
def test_patch_rejects_invalid_titles_without_modifying_project(history_client, project_db, title):
    before = project_db.load("pj_title")
    response = history_client.patch("/api/projects/pj_title", json={"title": title, "favorite": False})
    assert response.status_code == 422
    assert project_db.load("pj_title") == before


@pytest.mark.parametrize("body", [{"title": "New title"}, {"favorite": True}])
def test_patch_missing_project_is_404(history_client, body):
    assert history_client.patch("/api/projects/missing", json=body).status_code == 404


def test_patch_updates_list_and_saved_state(history_client, project_db):
    response = history_client.patch("/api/projects/pj_other", json={"title": "Renamed", "favorite": True})
    assert response.status_code == 200
    assert response.json() == {"ok": True}
    rows = history_client.get("/api/projects/history", params={"q": "Renamed", "favorite": "true"}).json()
    assert [row["id"] for row in rows] == ["pj_other"]
    assert Database(project_db.path).load("pj_other").session.favorite is True
    assert history_client.patch("/api/projects/pj_other", json={"favorite": False}).status_code == 200
    assert Database(project_db.path).load("pj_other").session.favorite is False


def test_patch_syncs_live_state_and_survives_later_save(history_client, project_db, monkeypatch):
    live = project_db.load("pj_other")
    live.fix_rounds = 2  # Progress not yet saved by the orchestrator.
    monkeypatch.setitem(routes._live, "pj_other", live)
    response = history_client.patch("/api/projects/pj_other", json={"title": "Live name", "favorite": True})
    assert response.status_code == 200
    assert (live.session.title, live.session.favorite) == ("Live name", True)
    assert history_client.get("/api/projects/pj_other").json()["session"]["title"] == "Live name"
    saved = project_db.load("pj_other")
    assert saved.fix_rounds == 2
    live.fix_rounds = 3
    project_db.save(live)  # A subsequent orchestrator save.
    saved = Database(project_db.path).load("pj_other")
    assert (saved.session.title, saved.session.favorite, saved.fix_rounds) == ("Live name", True, 3)
    assert any(row["id"] == "pj_other" for row in search(project_db, text="Live name", favorite=True))


@pytest.mark.parametrize("favorite", ["false", 0, 1, None, [], {}])
def test_patch_rejects_non_boolean_favorite_without_partial_update(history_client, project_db, favorite):
    before = project_db.load("pj_title")
    response = history_client.patch("/api/projects/pj_title", json={"title": "New title", "favorite": favorite})
    assert response.status_code == 422
    assert project_db.load("pj_title") == before

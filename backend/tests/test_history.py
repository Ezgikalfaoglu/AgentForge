from fastapi import FastAPI
from fastapi.testclient import TestClient
import pytest

from backend.api import routes
from backend.core.state import ProjectState
from backend.database import Database
from backend.schemas.models import ProjectRequest, ProjectSession
from backend.services.history import search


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

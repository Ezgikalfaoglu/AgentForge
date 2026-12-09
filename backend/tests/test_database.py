from datetime import timedelta

from backend.core.state import ProjectState
from backend.database import Database
from backend.schemas.models import ProjectRequest, ProjectSession, utcnow


def make_state(
    *,
    session_id: str = "pj_first",
    title: str = "First project",
    description: str = "Build a small project with tests.",
    status: str = "queued",
    run_label: str = "offline_demo",
    favorite: bool = False,
    created_at=None,
    updated_at=None,
) -> ProjectState:
    now = utcnow()
    session = ProjectSession(
        id=session_id,
        title=title,
        request=ProjectRequest(description=description),
        status=status,
        run_label=run_label,
        favorite=favorite,
        created_at=created_at or now,
        updated_at=updated_at or now,
    )
    return ProjectState(session=session)


def test_save_and_load_round_trip(tmp_path):
    db = Database(str(tmp_path / "nested" / "projects.db"))
    state = make_state(favorite=True, status="completed")

    db.save(state)

    loaded = db.load(state.session.id)
    assert loaded == state


def test_load_missing_project_returns_none(tmp_path):
    db = Database(str(tmp_path / "projects.db"))

    assert db.load("pj_missing") is None


def test_list_returns_project_metadata(tmp_path):
    db = Database(str(tmp_path / "projects.db"))
    state = make_state(
        title="Metadata project",
        description="A project whose list metadata is checked.",
        status="completed",
        run_label="live",
        favorite=True,
    )
    db.save(state)

    rows = db.list()

    assert len(rows) == 1
    assert rows[0] == {
        "id": state.session.id,
        "title": state.session.title,
        "description": state.session.request.description,
        "status": state.session.status,
        "run_label": state.session.run_label,
        "favorite": 1,
        "created_at": state.session.created_at.isoformat(),
        "updated_at": state.session.updated_at.isoformat(),
    }


def test_save_same_id_updates_existing_project(tmp_path):
    db = Database(str(tmp_path / "projects.db"))
    original = make_state(title="Original title", description="Original project description.")
    replacement = make_state(
        title="Updated title",
        description="Updated project description.",
        status="completed",
        run_label="live",
        favorite=True,
        created_at=original.session.created_at,
        updated_at=original.session.updated_at + timedelta(seconds=1),
    )

    db.save(original)
    db.save(replacement)

    assert db.load(original.session.id) == replacement
    rows = db.list()
    assert len(rows) == 1
    assert rows[0]["title"] == "Updated title"
    assert rows[0]["description"] == "Updated project description."
    assert rows[0]["status"] == "completed"
    assert rows[0]["run_label"] == "live"
    assert rows[0]["favorite"] == 1

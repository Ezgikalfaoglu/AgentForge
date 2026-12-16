"""Project library operations. Owner: Melike.

Search, rename and favorite are backed by SQLite. Delete remains an AF-04 task.
"""
from __future__ import annotations

from fastapi import HTTPException

from ..database import Database, ProjectNotFound, UndoExpired
from ..schemas.models import utcnow


def search(db: Database, text: str = "", status: str | None = None, favorite: bool | None = None) -> list[dict]:
    rows = db.list()
    needle = text.strip().casefold()
    if needle:
        rows = [
            row
            for row in rows
            if needle in row["title"].casefold() or needle in row["description"].casefold()
        ]
    if status:
        rows = [r for r in rows if r["status"] == status]
    if favorite is not None:
        rows = [r for r in rows if bool(r["favorite"]) == favorite]
    return rows


def rename(db: Database, session_id: str, title: str) -> None:
    if not isinstance(title, str) or not title.strip():
        raise HTTPException(422, "Project title must be a non-empty string")
    state = db.load(session_id)
    if state is None:
        raise HTTPException(404, "Project session not found")
    state.session.title = title.strip()
    state.session.updated_at = utcnow()
    db.save(state)


def set_favorite(db: Database, session_id: str, favorite: bool) -> None:
    if not isinstance(favorite, bool):
        raise HTTPException(422, "Favorite must be a boolean")
    state = db.load(session_id)
    if state is None:
        raise HTTPException(404, "Project session not found")
    state.session.favorite = favorite
    state.session.updated_at = utcnow()
    db.save(state)


def delete(db: Database, session_id: str) -> tuple[str, float]:
    try:
        return db.delete(session_id)
    except ProjectNotFound:
        raise HTTPException(404, "Project session not found") from None


def undo_delete(db: Database, session_id: str, token: str):
    try:
        return db.restore(session_id, token)
    except ProjectNotFound:
        raise HTTPException(404, "Project or undo token not found") from None
    except UndoExpired:
        raise HTTPException(410, "The undo period has expired") from None

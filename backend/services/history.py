"""Project library operations.  Owner: Melike.

TODO(melike, AF-02..AF-04): implement each function on top of database.Database and cover
it with tests. The API already routes to these functions and returns 501 until they exist.
"""
from __future__ import annotations

from ..database import Database


def search(db: Database, text: str = "", status: str | None = None, favorite: bool | None = None) -> list[dict]:
    rows = db.list()
    if text:
        t = text.lower()
        rows = [r for r in rows if t in r["title"].lower() or t in r["description"].lower()]
    if status:
        rows = [r for r in rows if r["status"] == status]
    if favorite is not None:
        rows = [r for r in rows if bool(r["favorite"]) == favorite]
    return rows


def rename(db: Database, session_id: str, title: str) -> None:
    raise NotImplementedError("Rename is not implemented yet (owner: Melike, task AF-03)")


def set_favorite(db: Database, session_id: str, favorite: bool) -> None:
    raise NotImplementedError("Favorite is not implemented yet (owner: Melike, task AF-03)")


def delete(db: Database, session_id: str) -> None:
    raise NotImplementedError("Delete is not implemented yet (owner: Melike, task AF-04)")

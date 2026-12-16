"""Project library operations. Owner: Melike.

AF-02 search is implemented here. Rename and favorite (AF-03) and delete (AF-04)
remain separate follow-up tasks.
"""
from __future__ import annotations

from ..database import Database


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
    raise NotImplementedError("Rename is not implemented yet (owner: Melike, task AF-03)")


def set_favorite(db: Database, session_id: str, favorite: bool) -> None:
    raise NotImplementedError("Favorite is not implemented yet (owner: Melike, task AF-03)")


def delete(db: Database, session_id: str) -> None:
    raise NotImplementedError("Delete is not implemented yet (owner: Melike, task AF-04)")

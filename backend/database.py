"""SQLite persistence for project sessions.  Owner: Melike.

One row per session; the full ProjectState is stored as JSON so a session can be reopened.

TODO(melike, AF-01..AF-04): search by text, filter by status / favorite, rename, delete,
favorite toggle, created/updated sorting, tests with a temporary database file.
"""
from __future__ import annotations

import sqlite3
import secrets
import time
from pathlib import Path

from .core.state import ProjectState

SCHEMA = """
CREATE TABLE IF NOT EXISTS sessions (
  id TEXT PRIMARY KEY,
  title TEXT NOT NULL,
  description TEXT NOT NULL,
  status TEXT NOT NULL,
  run_label TEXT NOT NULL,
  favorite INTEGER NOT NULL DEFAULT 0,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  state_json TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS deleted_sessions (
  id TEXT PRIMARY KEY,
  token TEXT NOT NULL,
  expires_at REAL NOT NULL,
  state_json TEXT
);
"""

UNDO_SECONDS = 5


class ProjectNotFound(Exception):
    pass


class UndoExpired(Exception):
    pass


class Database:
    def __init__(self, path: str):
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.path = path
        with self._conn() as c:
            c.executescript(SCHEMA)
        self.expire_deleted()

    def _conn(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.path)
        conn.row_factory = sqlite3.Row
        return conn

    def _write(self, c: sqlite3.Connection, state: ProjectState) -> None:
        s = state.session
        c.execute(
            "INSERT INTO sessions VALUES (?,?,?,?,?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET "
            "title=excluded.title, description=excluded.description, status=excluded.status, "
            "run_label=excluded.run_label, favorite=excluded.favorite, "
            "updated_at=excluded.updated_at, state_json=excluded.state_json",
            (s.id, s.title, s.request.description, s.status, s.run_label, int(s.favorite),
             s.created_at.isoformat(), s.updated_at.isoformat(), state.model_dump_json()),
        )

    def save(self, state: ProjectState) -> None:
        with self._conn() as c:
            c.execute("BEGIN IMMEDIATE")
            # A detached worker may still try to save after deletion.
            if c.execute("SELECT 1 FROM deleted_sessions WHERE id=?", (state.session.id,)).fetchone():
                return
            self._write(c, state)

    def delete(self, session_id: str) -> tuple[str, float]:
        token = secrets.token_urlsafe(24)
        with self._conn() as c:
            c.execute("BEGIN IMMEDIATE")
            row = c.execute("SELECT state_json FROM sessions WHERE id=?", (session_id,)).fetchone()
            if row is None:
                raise ProjectNotFound(session_id)
            expires_at = time.time() + UNDO_SECONDS
            c.execute("INSERT INTO deleted_sessions VALUES (?,?,?,?)", (session_id, token, expires_at, row[0]))
            c.execute("DELETE FROM sessions WHERE id=?", (session_id,))
        return token, expires_at

    def restore(self, session_id: str, token: str) -> ProjectState:
        expired = False
        with self._conn() as c:
            c.execute("BEGIN IMMEDIATE")
            row = c.execute("SELECT * FROM deleted_sessions WHERE id=?", (session_id,)).fetchone()
            if row is None or not secrets.compare_digest(row["token"], token):
                raise ProjectNotFound(session_id)
            if time.time() >= row["expires_at"] or row["state_json"] is None:
                c.execute("UPDATE deleted_sessions SET state_json=NULL WHERE id=?", (session_id,))
                expired = True
            else:
                state = ProjectState.model_validate_json(row["state_json"])
                c.execute("DELETE FROM deleted_sessions WHERE id=?", (session_id,))
                self._write(c, state)
        if expired:
            raise UndoExpired(session_id)
        return state

    def expire_deleted(self) -> None:
        with self._conn() as c:
            # Retain the ID to prevent late saves from recreating a deleted project.
            c.execute("UPDATE deleted_sessions SET state_json=NULL WHERE expires_at<=?", (time.time(),))

    def load(self, session_id: str) -> ProjectState | None:
        with self._conn() as c:
            row = c.execute("SELECT state_json FROM sessions WHERE id=?", (session_id,)).fetchone()
        return ProjectState.model_validate_json(row["state_json"]) if row else None

    def list(self) -> list[dict]:
        with self._conn() as c:
            rows = c.execute("SELECT id,title,description,status,run_label,favorite,created_at,updated_at "
                             "FROM sessions ORDER BY updated_at DESC").fetchall()
        return [dict(r) for r in rows]

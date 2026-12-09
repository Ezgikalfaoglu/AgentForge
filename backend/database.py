"""SQLite persistence for project sessions.  Owner: Melike.

One row per session; the full ProjectState is stored as JSON so a session can be reopened.

TODO(melike, AF-01..AF-04): search by text, filter by status / favorite, rename, delete,
favorite toggle, created/updated sorting, tests with a temporary database file.
"""
from __future__ import annotations

import sqlite3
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
"""


class Database:
    def __init__(self, path: str):
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.path = path
        with self._conn() as c:
            c.executescript(SCHEMA)

    def _conn(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.path)
        conn.row_factory = sqlite3.Row
        return conn

    def save(self, state: ProjectState) -> None:
        s = state.session
        with self._conn() as c:
            c.execute(
                "INSERT INTO sessions VALUES (?,?,?,?,?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET "
                "title=excluded.title, description=excluded.description, status=excluded.status, "
                "run_label=excluded.run_label, favorite=excluded.favorite, "
                "updated_at=excluded.updated_at, state_json=excluded.state_json",
                (s.id, s.title, s.request.description, s.status, s.run_label, int(s.favorite),
                 s.created_at.isoformat(), s.updated_at.isoformat(), state.model_dump_json()),
            )

    def load(self, session_id: str) -> ProjectState | None:
        with self._conn() as c:
            row = c.execute("SELECT state_json FROM sessions WHERE id=?", (session_id,)).fetchone()
        return ProjectState.model_validate_json(row["state_json"]) if row else None

    def list(self) -> list[dict]:
        with self._conn() as c:
            rows = c.execute("SELECT id,title,description,status,run_label,favorite,created_at,updated_at "
                             "FROM sessions ORDER BY updated_at DESC").fetchall()
        return [dict(r) for r in rows]

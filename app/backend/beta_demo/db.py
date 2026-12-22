"""SQLite holds only the application's own state (users, runs, quotations, audit).
Reference data stays in the files and is read through the repository."""
from __future__ import annotations

import json
import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS app_user (
    id TEXT PRIMARY KEY, name TEXT NOT NULL, role TEXT NOT NULL, can_approve INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS audit_event (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts TEXT NOT NULL, user_id TEXT, role TEXT,
    action TEXT NOT NULL, entity TEXT, entity_id TEXT, detail TEXT
);
CREATE TABLE IF NOT EXISTS upload_batch (
    id TEXT PRIMARY KEY, created_at TEXT NOT NULL, user_id TEXT NOT NULL,
    total_bytes INTEGER NOT NULL, selection TEXT
);
CREATE TABLE IF NOT EXISTS uploaded_file (
    id TEXT PRIMARY KEY, batch_id TEXT NOT NULL REFERENCES upload_batch(id), seq INTEGER NOT NULL,
    name TEXT NOT NULL, ext TEXT, size INTEGER NOT NULL, sha256 TEXT, stored_path TEXT, dxf_path TEXT,
    status TEXT NOT NULL, progress INTEGER NOT NULL, message TEXT, source_class TEXT,
    drawing_no TEXT, level TEXT, legend_layer TEXT, legend TEXT, result TEXT, meta TEXT
);
CREATE TABLE IF NOT EXISTS selection_schedule (
    id TEXT PRIMARY KEY, created_at TEXT NOT NULL, user_id TEXT NOT NULL, source TEXT NOT NULL, name TEXT NOT NULL,
    doc TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS selection_run (
    id TEXT PRIMARY KEY, created_at TEXT NOT NULL, user_id TEXT NOT NULL, mode TEXT NOT NULL,
    inputs TEXT NOT NULL, result TEXT NOT NULL
);
"""


class Database:
    def __init__(self, path: Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self.conn = sqlite3.connect(self.path, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys = ON")
        self.conn.executescript(SCHEMA)

    def execute(self, sql: str, params: tuple | dict = ()):
        with self._lock:
            cur = self.conn.execute(sql, params)
            self.conn.commit()
            return cur

    def query(self, sql: str, params: tuple | dict = ()) -> list[dict]:
        with self._lock:
            return [dict(r) for r in self.conn.execute(sql, params).fetchall()]

    def sync_users(self, users: list[dict]):
        with self._lock:
            self.conn.execute("DELETE FROM app_user")
            self.conn.executemany("INSERT INTO app_user (id, name, role, can_approve) VALUES (:id, :name, :role, :can_approve)",
                                  [dict(u, can_approve=int(u["can_approve"])) for u in users])
            self.conn.commit()

    def user(self, user_id: str | None) -> dict | None:
        if not user_id:
            return None
        rows = self.query("SELECT * FROM app_user WHERE id = ?", (user_id,))
        if not rows:
            return None
        u = rows[0]
        u["can_approve"] = bool(u["can_approve"])
        return u

    def users(self) -> list[dict]:
        return [dict(u, can_approve=bool(u["can_approve"])) for u in self.query("SELECT * FROM app_user ORDER BY can_approve, rowid")]

    def audit(self, user: dict | None, action: str, entity: str = "", entity_id: str = "", detail: dict | None = None):
        self.execute(
            "INSERT INTO audit_event (ts, user_id, role, action, entity, entity_id, detail) VALUES (?,?,?,?,?,?,?)",
            (datetime.now(timezone.utc).isoformat(timespec="seconds"), user and user["id"], user and user["role"],
             action, entity, entity_id, json.dumps(detail or {}, default=str)),
        )

    def audit_events(self, limit: int = 200) -> list[dict]:
        rows = self.query("SELECT * FROM audit_event ORDER BY id DESC LIMIT ?", (limit,))
        for r in rows:
            r["detail"] = json.loads(r["detail"] or "{}")
        return rows

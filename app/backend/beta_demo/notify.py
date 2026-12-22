"""Notifications: a quotation or a partner reply waiting for someone's decision, and the decision coming back.

A notification goes to a role (everyone who holds it) or to one user. The platform admin holds every role, so it
sees them all. Opening one marks it read; each carries the screen to open (`link`, a page id of the app)."""
from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException

from .users import PLATFORM_ADMIN_ROLE

SCHEMA = """
CREATE TABLE IF NOT EXISTS notification (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at TEXT NOT NULL,
    to_role TEXT, to_user TEXT,
    from_user TEXT, from_name TEXT, from_role TEXT,
    kind TEXT NOT NULL, ref TEXT, title TEXT NOT NULL, body TEXT, link TEXT,
    read_at TEXT
);
"""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class Notifier:
    def __init__(self, db):
        self.db = db
        with db._lock:
            db.conn.executescript(SCHEMA)
            db.conn.commit()

    def send(self, frm: dict | None, kind: str, ref: str, title: str, body: str = "", link: str = "",
             to_role: str | None = None, to_user: str | None = None) -> None:
        self.db.execute(
            "INSERT INTO notification (created_at, to_role, to_user, from_user, from_name, from_role, kind, ref, title, body, link) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            (_now(), to_role, to_user, frm and frm["id"], frm and frm["name"], frm and frm["role"], kind, ref, title, body, link))

    def _mine(self, user: dict) -> tuple[str, tuple]:
        if user["role"] == PLATFORM_ADMIN_ROLE:
            return "1=1", ()
        return "(to_role = ? OR to_user = ?)", (user["role"], user["id"])

    def list(self, user: dict, limit: int = 30) -> dict:
        where, args = self._mine(user)
        rows = self.db.query(f"SELECT * FROM notification WHERE {where} ORDER BY id DESC LIMIT ?", (*args, limit))
        unread = self.db.query(f"SELECT COUNT(*) AS n FROM notification WHERE {where} AND read_at IS NULL", args)[0]["n"]
        return dict(unread=unread, rows=rows)

    def read(self, user: dict, nid: int) -> dict:
        where, args = self._mine(user)
        if not self.db.query(f"SELECT id FROM notification WHERE id = ? AND {where}", (nid, *args)):
            raise HTTPException(404, "No such notification for you.")
        self.db.execute("UPDATE notification SET read_at = COALESCE(read_at, ?) WHERE id = ?", (_now(), nid))
        return self.list(user)

    def read_all(self, user: dict) -> dict:
        where, args = self._mine(user)
        self.db.execute(f"UPDATE notification SET read_at = ? WHERE read_at IS NULL AND {where}", (_now(), *args))
        return self.list(user)

    def reset(self) -> None:
        self.db.execute("DELETE FROM notification")


def router(notifier: Notifier, current_user) -> APIRouter:
    r = APIRouter(prefix="/api/notifications")

    @r.get("")
    def mine(user: dict = Depends(current_user)):
        return notifier.list(user)

    @r.post("/{nid}/read")
    def read(nid: int, user: dict = Depends(current_user)):
        return notifier.read(user, nid)

    @r.post("/read-all")
    def read_all(user: dict = Depends(current_user)):
        return notifier.read_all(user)

    return r

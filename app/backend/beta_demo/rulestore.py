"""Versioned, audited rule tables edited in the app (F1 floor groups, F2 related-item ratios, F5 costing rules).
Version 0 is the default the service derives from the data files; every save is a new version, never an update."""
from __future__ import annotations

import json
from datetime import datetime, timezone

SCHEMA = """
CREATE TABLE IF NOT EXISTS rule_version (
    kind TEXT NOT NULL, scope TEXT NOT NULL, version INTEGER NOT NULL, data TEXT NOT NULL,
    by_id TEXT, by_name TEXT, by_role TEXT, at TEXT NOT NULL, comment TEXT,
    PRIMARY KEY (kind, scope, version)
);
"""


class RuleStore:
    def __init__(self, db):
        self.db = db
        with db._lock:
            db.conn.executescript(SCHEMA)

    def latest(self, kind: str, scope: str) -> dict | None:
        rows = self.db.query("SELECT * FROM rule_version WHERE kind=? AND scope=? ORDER BY version DESC LIMIT 1",
                             (kind, scope))
        return self._row(rows[0]) if rows else None

    def get(self, kind: str, scope: str, version: int) -> dict | None:
        rows = self.db.query("SELECT * FROM rule_version WHERE kind=? AND scope=? AND version=?", (kind, scope, version))
        return self._row(rows[0]) if rows else None

    def versions(self, kind: str, scope: str) -> list[dict]:
        return [self._row(r) for r in self.db.query(
            "SELECT * FROM rule_version WHERE kind=? AND scope=? ORDER BY version DESC", (kind, scope))]

    def save(self, kind: str, scope: str, data, user: dict, comment: str = "") -> dict:
        with self.db._lock:
            last = self.latest(kind, scope)
            version = (last["version"] if last else 0) + 1
            at = datetime.now(timezone.utc).isoformat(timespec="seconds")
            self.db.execute("INSERT INTO rule_version VALUES (?,?,?,?,?,?,?,?,?)",
                            (kind, scope, version, json.dumps(data), user["id"], user["name"], user["role"], at, comment))
            return self.get(kind, scope, version)

    @staticmethod
    def _row(r: dict) -> dict:
        return dict(version=r["version"], data=json.loads(r["data"]), by=r["by_name"], by_id=r["by_id"],
                    role=r["by_role"], at=r["at"], comment=r["comment"] or "")

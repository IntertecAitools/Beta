"""UC5 through PRISM: the approved bank queries (written for SQLite) rewritten for Trino and run read-only against the
silver Iceberg tables (iceberg.beta_silver), step 11 of the integration flow.

The rewrite is mechanical and covers only the constructs the bank uses; tools/uc5_trino_parity.py runs every bank
question on both engines and compares the rows. Parameters are server-made values (dates, a month, a sales-rep id
from uc5_user_salesrep.csv) and are checked before they are written into the SQL as literals.
"""
from __future__ import annotations

import re
from datetime import date, datetime
from decimal import Decimal

from .prism import Trino

SCHEMA = "iceberg.beta_silver"
DATE_PARAMS = {"today", "year_start", "quarter_start", "quarter_end"}
_SAFE = re.compile(r"^[A-Za-z0-9_\-]*$")


def _literal(name: str, value) -> str:
    if value is None:
        return "NULL"
    v = str(value)
    if name in DATE_PARAMS:
        date.fromisoformat(v)                      # refuses anything that is not a date
        return f"DATE '{v}'"
    if not _SAFE.match(v):
        raise ValueError(f"unsafe parameter {name}={v!r}")
    return f"'{v}'"


def to_trino(sql: str, params: dict) -> str:
    s = re.sub(r":(\w+)\b", lambda m: _literal(m.group(1), params[m.group(1)]) if m.group(1) in params else m.group(0), sql)
    s = re.sub(r"julianday\(([^()]+)\)\s*-\s*julianday\(([^()]+)\)",
               r"date_diff('day', CAST(\2 AS DATE), CAST(\1 AS DATE))", s)
    s = re.sub(r"\bdate\(([^(),]+),\s*'([+-]?\d+) days'\)",
               lambda m: f"date_add('day', {int(m.group(2))}, CAST({m.group(1)} AS DATE))", s)
    s = re.sub(r"SUM\((\w+\.\w+ = '[^']*')\)", r"SUM(CASE WHEN \1 THEN 1 ELSE 0 END)", s)
    s = re.sub(r"group_concat\(([^,()]+),\s*('[^']*')\)", r"array_join(array_agg(\1), \2)", s)
    s = re.sub(r"substr\(([\w.]+), 1, 7\)", r"substr(CAST(\1 AS VARCHAR), 1, 7)", s)
    s = re.sub(r"(\w+\.meets_acoustic_limit) = 0\b", r"\1 = false", s)
    s = re.sub(r"GROUP BY month, s\.scope", "GROUP BY 1, 2", s)
    s = re.sub(r"\b(FROM|JOIN)\s+((?:erp|ptl|dsg|sel)_\w+)\b", rf"\1 {SCHEMA}.\2", s)
    return s


def _value(v, typ: str):
    if v is None:
        return None
    t = typ.lower()
    if t.startswith("decimal") or t in ("double", "real"):
        return float(Decimal(str(v)))
    if t in ("bigint", "integer", "smallint", "tinyint"):
        return int(v)
    if t.startswith("timestamp"):
        return datetime.fromisoformat(str(v)).strftime("%Y-%m-%dT%H:%M") if v else v
    return v


class Uc5Trino:
    """Runs one rewritten bank query on Trino. Read-only: only a single SELECT is ever sent."""

    def __init__(self, trino: Trino | None = None):
        self.t = trino or Trino(user="beta-uc5")

    def run(self, sql: str, params: dict) -> tuple[str, list[str], list[tuple]]:
        q = to_trino(sql, params)
        bare = re.sub(r"'[^']*'", "''", q)              # string literals may hold a ';' (QB15's separator)
        if not bare.lstrip().upper().startswith("SELECT") or ";" in bare:
            raise ValueError("only one SELECT statement is sent to the data platform")
        cols, types, rows = self.t.typed(q)
        return q, cols, [tuple(_value(v, ty) for v, ty in zip(r, types)) for r in rows]

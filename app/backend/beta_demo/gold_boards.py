"""Beta dashboards D1 to D6, built from the PRISM gold views on Trino for the app's PRISM page.

The definitions (gold_boards.json) are the ones the PRISM portal draws in its Studio; the same six are published in
Superset. Only the server runs their queries: each is checked to be one read-only SELECT on iceberg.beta_gold.
"""
from __future__ import annotations

import json
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

BOARDS: list[dict] = json.loads((Path(__file__).with_name("gold_boards.json")).read_text(encoding="utf-8"))["boards"]
KEEP_SECONDS = 600
CACHE: dict[str, tuple[float, dict]] = {}
_LOCK = threading.Lock()

_WRITE = re.compile(r"\b(insert|update|delete|merge|drop|create|alter|truncate|grant|revoke|call|execute|set|reset|use)\b", re.I)
_TABLE = re.compile(r"\b(?:from|join)\s+([\w.\"]+)", re.I)


def spec(key: str) -> dict | None:
    return next((b for b in BOARDS if b["key"] == key), None)


def check(sql: str) -> str:
    """The query itself, if it is one SELECT that reads only the gold views; ValueError otherwise."""
    s = sql.strip()
    if ";" in s or not re.match(r"(?is)^select\b", s) or _WRITE.search(s):
        raise ValueError("not a single read-only SELECT")
    for name in _TABLE.findall(s):
        if name.startswith("(") or name.lower() in ("unnest",):
            continue
        if not name.lower().startswith("iceberg.beta_gold."):
            raise ValueError(f"reads {name}, not a gold view")
    return s


def _rows(trino, sql: str) -> list[dict]:
    from .uc5_trino import _value
    cols, types, rows = trino.typed(check(sql))
    return [{c: _value(v, ty) for c, ty, v in zip(cols, types, r)} for r in rows]


def build(board: dict, trino) -> dict:
    """Every figure of one board, read from Trino now. Two queries at a time: the local Trino is small."""
    queries = [board["tilesSql"], *[c["sql"] for c in board["charts"]], board["table"]["sql"]]
    with ThreadPoolExecutor(max_workers=2) as pool:
        tiles_rows, *chart_rows, table_rows = list(pool.map(lambda q: _rows(trino, q), queries))
    first = tiles_rows[0] if tiles_rows else {}
    tiles = [dict(label=t["label"], fmt=t["fmt"], footnote=t["footnote"], icon=t["icon"], value=first.get(t["col"])) for t in board["tiles"]]
    charts = []
    for c, rows in zip(board["charts"], chart_rows):
        series = c.get("series") or [{"col": "value", "label": c["title"]}]
        charts.append(dict(id=c["id"], title=c["title"], description=c["description"], kind=c["kind"], fmt=c["fmt"],
                           labels=[r.get("label") for r in rows],
                           series=[dict(label=s["label"], values=[r.get(s["col"]) for r in rows]) for s in series]))
    t = board["table"]
    table = dict(title=t["title"], description=t["description"], columns=[dict(label=c["label"], fmt=c["fmt"]) for c in t["columns"]],
                 rows=[[r.get(c["col"]) for c in t["columns"]] for r in table_rows])
    return dict(key=board["key"], title=board["title"], summary=board["summary"], views=board["views"], tiles=tiles,
                charts=charts, table=table, queried_at=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"))


def cached(key: str, trino) -> dict:
    """A board read in the last ten minutes, else read now."""
    board = spec(key)
    if board is None:
        raise KeyError(key)
    hit = CACHE.get(key)
    if hit and time.time() - hit[0] < KEEP_SECONDS:
        return hit[1]
    out = build(board, trino)
    with _LOCK:
        CACHE[key] = (time.time(), out)
    return out


def listing() -> list[dict]:
    return [dict(key=b["key"], title=b["title"], summary=b["summary"], views=b["views"], charts=len(b["charts"])) for b in BOARDS]


def refresh(trino) -> None:
    """Read every board again, one after another, and keep the result."""
    for b in BOARDS:
        out = build(b, trino)
        with _LOCK:
            CACHE[b["key"]] = (time.time(), out)


_warming = threading.Event()


def keep_warm(trino, every: float = 480) -> None:
    """Once per process: read all six boards in the background now and again every `every` seconds, so the page
    always opens on figures under ten minutes old without waiting for Trino."""
    if _warming.is_set():
        return
    _warming.set()

    def run():
        while True:
            try:
                if trino.up():
                    refresh(trino)
            except Exception:  # noqa: BLE001 - best effort; a page opened meanwhile reads Trino itself
                pass
            time.sleep(every)
    threading.Thread(target=run, daemon=True, name="gold-boards").start()

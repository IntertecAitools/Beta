"""PRISM IDP integration: a read-only Trino client over its REST API (standard library only) and the status of the
platform's layers for the app's PRISM page. Trino is at BETA_TRINO_URL (default http://127.0.0.1:8085)."""
from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request

from fastapi import APIRouter, Depends, HTTPException

TRINO_URL = os.environ.get("BETA_TRINO_URL", "http://127.0.0.1:8085")
# Dataset bookkeeping flags, not business data: left out of the previews.
HIDDEN_COLUMNS = {"is_synthetic", "is_sample_pack"}

SERVICES = [
    ("NiFi", "Ingest: picks up files and source data and lands them in object storage (bronze)", "https://localhost:8443/nifi"),
    ("Ozone", "Object storage (S3), bucket warehouse", "http://127.0.0.1:9878"),
    ("Spark", "Processing: types and cleans bronze into silver", "http://127.0.0.1:8080"),
    ("Iceberg", "Table format of silver and gold, file metastore in Ozone", None),
    ("Trino", "SQL engine: serves silver and the gold KPI views", f"{TRINO_URL}/ui/"),
    ("Superset", "Dashboards D1 to D6 on the gold views", "http://127.0.0.1:8088"),
]


class Trino:
    def __init__(self, url: str = TRINO_URL, user: str = "beta-app"):
        self.url, self.user = url.rstrip("/"), user

    def query(self, sql: str, timeout: float = 120) -> list[list]:
        req = urllib.request.Request(self.url + "/v1/statement", data=sql.encode(), method="POST",
                                     headers={"X-Trino-User": self.user})
        d = json.load(urllib.request.urlopen(req, timeout=timeout))
        rows: list[list] = []
        while True:
            if "error" in d:
                raise RuntimeError(d["error"].get("message", "Trino error"))
            rows += d.get("data", [])
            if "nextUri" not in d:
                return rows
            time.sleep(0.03)
            d = json.load(urllib.request.urlopen(d["nextUri"], timeout=timeout))

    def columns(self, sql: str) -> tuple[list[str], list[list]]:
        req = urllib.request.Request(self.url + "/v1/statement", data=sql.encode(), method="POST",
                                     headers={"X-Trino-User": self.user})
        d = json.load(urllib.request.urlopen(req, timeout=60))
        cols, rows = None, []
        while True:
            if "error" in d:
                raise RuntimeError(d["error"].get("message", "Trino error"))
            cols = cols or [c["name"] for c in d.get("columns", [])] or None
            rows += d.get("data", [])
            if "nextUri" not in d:
                return cols or [], rows
            time.sleep(0.03)
            d = json.load(urllib.request.urlopen(d["nextUri"], timeout=60))

    def typed(self, sql: str, timeout: float = 60) -> tuple[list[str], list[str], list[list]]:
        """Column names, Trino types and rows of one query."""
        req = urllib.request.Request(self.url + "/v1/statement", data=sql.encode(), method="POST",
                                     headers={"X-Trino-User": self.user})
        d = json.load(urllib.request.urlopen(req, timeout=timeout))
        cols: list[dict] = []
        rows: list[list] = []
        while True:
            if "error" in d:
                raise RuntimeError(d["error"].get("message", "Trino error"))
            cols = cols or d.get("columns", [])
            rows += d.get("data", [])
            if "nextUri" not in d:
                return [c["name"] for c in cols], [c["type"] for c in cols], rows
            time.sleep(0.03)
            d = json.load(urllib.request.urlopen(d["nextUri"], timeout=timeout))

    def up(self) -> bool:
        try:
            info = json.load(urllib.request.urlopen(self.url + "/v1/info", timeout=3))
            return not info.get("starting", True)
        except (urllib.error.URLError, OSError, ValueError):
            return False


def preview(cols: list[str], rows: list[list]) -> dict:
    """Rows as shown: the dataset's bookkeeping flags left out, project names in their display form."""
    from .repository import PACK_DISPLAY, display_project_name
    keep = [i for i, c in enumerate(cols) if c not in HIDDEN_COLUMNS]
    pn, pt = (cols.index(c) if c in cols else None for c in ("project_name", "project_type"))
    maps = {cols.index(c): m for c, m in PACK_DISPLAY.items() if c in cols and pn is not None}
    out = []
    for r in rows:
        r = list(r)
        if pn is not None:
            r[pn] = display_project_name(r[pn], r[pt] if pt is not None else None)
        for i, m in maps.items():
            r[i] = m.get(r[i], r[i])
        out.append([r[i] for i in keep])
    return dict(columns=[cols[i] for i in keep], rows=out)


def router(current_user, trino: Trino | None = None, state_dir=None) -> APIRouter:
    r = APIRouter(prefix="/api/prism")
    t = trino or Trino()
    if trino is None and os.environ.get("BETA_UC5_ENGINE") == "prism":
        from . import gold_boards
        gold_boards.keep_warm(t)

    @r.get("/status")
    def status():
        up = t.up()
        layers = dict(bronze=[], silver=[], gold=[])
        if up:
            try:
                for schema, key in (("beta_bronze", "bronze"), ("beta_silver", "silver")):
                    for (name,) in t.query(f"SHOW TABLES FROM {'hive' if key == 'bronze' else 'iceberg'}.{schema}"):
                        layers[key].append(name)
                layers["gold"] = [n for (n,) in t.query("SHOW TABLES FROM iceberg.beta_gold")]
            except RuntimeError:
                pass
        return dict(trino_up=up, trino_url=TRINO_URL, services=[dict(name=n, role=d, url=u) for n, d, u in SERVICES],
                    counts={k: len(v) for k, v in layers.items()}, layers=layers)

    @r.get("/dashboards")
    def dashboards():
        """D1 to D6 from the PRISM gold views (Trino) when it answers; else the same rules over the dataset files."""
        from .prism_kpis import dashboards as from_files, gold_dashboards
        if t.up():
            try:
                return dict(source="Gold views, live through Trino", live=True, dashboards=gold_dashboards(t))
            except (RuntimeError, OSError):
                pass
        return dict(source="Dataset files, computed with the gold-view rules", live=False, dashboards=from_files())

    @r.get("/boards")
    def boards():
        """D1 to D6: titles only. The server keeps the boards read in the background (gold_boards.keep_warm)."""
        from . import gold_boards
        return dict(boards=gold_boards.listing())

    @r.get("/boards/{key}")
    def board(key: str):
        """One dashboard, every figure read from the gold views on Trino (kept for ten minutes)."""
        from . import gold_boards
        if gold_boards.spec(key) is None:
            raise HTTPException(404, f"No dashboard {key}")
        try:
            return gold_boards.cached(key, t)
        except (RuntimeError, OSError) as e:
            raise HTTPException(503, f"Trino did not answer: {e}") from e

    @r.get("/load-report")
    def load_report():
        from pathlib import Path
        p = Path(state_dir or ".") / "prism_load.json"
        return json.loads(p.read_text(encoding="utf-8")) if p.exists() else dict(tables=[], gold_views=[], gold_errors=[])

    @r.get("/tables/{layer}/{name}")
    def table(layer: str, name: str, limit: int = 20, user: dict = Depends(current_user)):
        cat = {"bronze": "hive.beta_bronze", "silver": "iceberg.beta_silver", "gold": "iceberg.beta_gold"}.get(layer)
        if cat is None or not name.replace("_", "").isalnum():
            raise HTTPException(404, "Unknown layer or table")
        try:
            n = t.query(f"SELECT count(*) FROM {cat}.{name}")[0][0]
            cols, rows = t.columns(f"SELECT * FROM {cat}.{name} LIMIT {max(1, min(limit, 200))}")
        except (RuntimeError, OSError) as e:
            raise HTTPException(502, f"The data platform did not answer: {e}")
        return dict(layer=layer, table=f"{cat}.{name}", rows_total=n, **preview(cols, rows))
    return r

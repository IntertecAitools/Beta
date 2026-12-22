"""Build dashboards D1 to D6 in the local Superset (127.0.0.1:8088) on the PRISM gold views (iceberg.beta_gold),
as the dataset's README asks: the gold views become datasets, each view a table chart, grouped as the comments in
sql/prism_gold_views.sql say. Re-running replaces the dashboards and charts it made (prefix "D1 " to "D6 ").

The admin password is read from the beta-superset container's environment at run time; it is never printed or stored.
Usage: python -I tools/superset_dashboards.py   (after tools/prism_load.py)
"""
from __future__ import annotations

import http.cookiejar
import json
import os
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request

BASE = "http://127.0.0.1:8088"
DB_NAME = "Trino"
SCHEMA = "beta_gold"
DASHBOARDS = [
    ("d1-executive", "D1 Executive: AI impact and quotations", ["ai_impact", "quote_kpis_monthly"]),
    ("d2-design", "D2 Design accuracy and selection compliance", ["design_accuracy", "selection_compliance"]),
    ("d3-sales", "D3 Sales pipeline", ["quote_kpis_monthly", "quote_pipeline_open"]),
    ("d4-partners", "D4 Partner requests", ["partner_request_kpis_monthly"]),
    ("d5-finance", "D5 Receivables, stock and ERP assistant", ["ar_ageing", "stock_cover", "assistant_usage_daily"]),
    ("d6-platform", "D6 Platform health", ["platform_health"]),
]
HIDDEN = {"is_synthetic", "is_sample_pack", "scenario"}
# The key figure of each gold view, drawn as a bar chart: (x axis column, summed measure).
BARS = {
    "ai_impact": ("use_case", "hours_saved"),
    "quote_kpis_monthly": ("month", "value_quoted_aed"),
    "quote_pipeline_open": ("status", "total_value_aed"),
    "partner_request_kpis_monthly": ("month", "requests"),
    "ar_ageing": ("bucket", "open_amount_aed"),
    "stock_cover": ("warehouse_id", "qty_available"),
    "assistant_usage_daily": ("role", "questions"),
    "platform_health": ("job_name", "runs"),
    "design_accuracy": ("level_type", "ai_detectors"),
    "selection_compliance": ("level", "lines_over_limit"),
}


def metric(col: str) -> dict:
    return {"expressionType": "SIMPLE", "column": {"column_name": col}, "aggregate": "SUM", "label": f"SUM({col})"}


def table_chart(ds_id: int, cols: list[str]) -> tuple[dict, dict]:
    params = dict(datasource=f"{ds_id}__table", viz_type="table", query_mode="raw", all_columns=cols, row_limit=1000,
                  server_page_length=20, include_search=True, order_desc=True)
    query = dict(columns=cols, metrics=[], orderby=[], row_limit=1000, filters=[], extras={"having": "", "where": ""})
    return params, dict(datasource={"id": ds_id, "type": "table"}, force=False, queries=[query], form_data=params,
                        result_format="json", result_type="full")


def bar_chart(ds_id: int, x: str, y: str) -> tuple[dict, dict]:
    m = metric(y)
    params = dict(datasource=f"{ds_id}__table", viz_type="echarts_timeseries_bar", x_axis=x, metrics=[m], groupby=[],
                  row_limit=1000, orientation="vertical", x_axis_sort_asc=True, show_legend=False, rich_tooltip=True,
                  y_axis_format="SMART_NUMBER", truncate_metric=True, show_value=True)
    query = dict(columns=[{"columnType": "BASE_AXIS", "sqlExpression": x, "label": x, "expressionType": "SQL"}],
                 metrics=[m], orderby=[[m, False]], row_limit=1000, filters=[], extras={"having": "", "where": ""},
                 series_columns=[])
    return params, dict(datasource={"id": ds_id, "type": "table"}, force=False, queries=[query], form_data=params,
                        result_format="json", result_type="full")


class Superset:
    def __init__(self):
        self.jar = http.cookiejar.CookieJar()
        self.op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(self.jar))
        self.token = self.csrf = None

    def call(self, method: str, path: str, body=None, ok=(200, 201)):
        h = {"Content-Type": "application/json", "Referer": BASE}
        if self.token:
            h["Authorization"] = f"Bearer {self.token}"
        if self.csrf:
            h["X-CSRFToken"] = self.csrf
        req = urllib.request.Request(BASE + path, data=None if body is None else json.dumps(body).encode(),
                                     method=method, headers=h)
        try:
            with self.op.open(req, timeout=120) as r:
                txt = r.read().decode()
                return json.loads(txt) if txt else {}
        except urllib.error.HTTPError as e:
            raise RuntimeError(f"{method} {path}: {e.code} {e.read().decode()[:300]}") from None

    def login(self):
        user = os.environ.get("SUPERSET_USER", "admin")
        pw = subprocess.run(["docker", "exec", __import__("os").environ.get("BETA_STACK_PREFIX", "beta") + "-superset", "printenv", "SUPERSET_ADMIN_PASSWORD"],
                            capture_output=True, text=True, check=True).stdout.strip()
        self.token = self.call("POST", "/api/v1/security/login",
                               dict(username=user, password=pw, provider="db", refresh=True))["access_token"]
        del pw
        self.csrf = self.call("GET", "/api/v1/security/csrf_token/")["result"]

    def find(self, kind: str, col: str, value: str) -> list[dict]:
        q = urllib.parse.quote(f"(filters:!((col:{col},opr:eq,value:'{value}')),page_size:100)")
        return self.call("GET", f"/api/v1/{kind}/?q={q}")["result"]


def position(title: str, charts: list[tuple[int, str]]) -> dict:
    pos = {"DASHBOARD_VERSION_KEY": "v2", "ROOT_ID": {"type": "ROOT", "id": "ROOT_ID", "children": ["GRID_ID"]},
           "GRID_ID": {"type": "GRID", "id": "GRID_ID", "children": [], "parents": ["ROOT_ID"]},
           "HEADER_ID": {"id": "HEADER_ID", "type": "HEADER", "meta": {"text": title}}}
    for i, (cid, name) in enumerate(charts):
        row, ch = f"ROW-{i}", f"CHART-{cid}"
        pos["GRID_ID"]["children"].append(row)
        pos[row] = {"type": "ROW", "id": row, "children": [ch], "parents": ["ROOT_ID", "GRID_ID"],
                    "meta": {"background": "BACKGROUND_TRANSPARENT"}}
        pos[ch] = {"type": "CHART", "id": ch, "children": [], "parents": ["ROOT_ID", "GRID_ID", row],
                   "meta": {"width": 12, "height": 60, "chartId": cid, "sliceName": name}}
    return pos


def main() -> int:
    s = Superset()
    s.login()
    db = s.find("database", "database_name", DB_NAME)
    if not db:
        print(f"Superset has no database named {DB_NAME}")
        return 1
    db_id = db[0]["id"]
    # Remove what an earlier run made.
    for slug, title, _ in DASHBOARDS:
        for d in s.find("dashboard", "slug", slug):
            s.call("DELETE", f"/api/v1/dashboard/{d['id']}")
    for c in s.call("GET", "/api/v1/chart/?q=" + urllib.parse.quote("(filters:!((col:slice_name,opr:sw,value:'Gold: ')),page_size:100)"))["result"]:
        s.call("DELETE", f"/api/v1/chart/{c['id']}")
    datasets = {}
    for view in sorted({v for _, _, vs in DASHBOARDS for v in vs}):
        found = [d for d in s.find("dataset", "table_name", view) if d.get("schema") == SCHEMA]
        ds_id = found[0]["id"] if found else s.call("POST", "/api/v1/dataset/", dict(database=db_id, schema=SCHEMA, table_name=view))["id"]
        s.call("PUT", f"/api/v1/dataset/{ds_id}/refresh")
        cols = [c["column_name"] for c in s.call("GET", f"/api/v1/dataset/{ds_id}")["result"]["columns"]]
        datasets[view] = (ds_id, [c for c in cols if c not in HIDDEN])
    checked = []
    for slug, title, views in DASHBOARDS:
        dash = s.call("POST", "/api/v1/dashboard/", dict(dashboard_title=title, slug=slug, published=True))["id"]
        charts = []
        for v in views:
            ds_id, cols = datasets[v]
            x, y = BARS[v]
            for kind, (params, qc) in (("chart", bar_chart(ds_id, x, y)), ("table", table_chart(ds_id, cols))):
                name = f"Gold: {v} {kind} ({title.split()[0]})"
                cid = s.call("POST", "/api/v1/chart/", dict(slice_name=name, viz_type=params["viz_type"], datasource_id=ds_id,
                                                           datasource_type="table", params=json.dumps(params),
                                                           query_context=json.dumps(qc), dashboards=[dash]))["id"]
                rows = s.call("POST", "/api/v1/chart/data", qc)["result"][0]["rowcount"]
                charts.append((cid, name))
                checked.append((name, rows))
        # Superset rebuilds the layout and the chart links from json_metadata.positions, so the layout goes in both.
        pos = position(title, charts)
        s.call("PUT", f"/api/v1/dashboard/{dash}", dict(position_json=json.dumps(pos),
                                                        json_metadata=json.dumps({"positions": pos, "color_scheme": "",
                                                                                  "refresh_frequency": 0})))
        linked = s.call("GET", f"/api/v1/dashboard/{dash}/charts")["result"]
        if len(linked) != len(charts):
            raise RuntimeError(f"{title}: {len(linked)} of {len(charts)} charts linked")
        print(f"{title}: {len(charts)} charts  {BASE}/superset/dashboard/{slug}/")
    empty = [n for n, r in checked if not r]
    print(f"checked: {len(checked)} charts ran through Trino; " + (f"EMPTY: {empty}" if empty else "every chart returned rows"))
    return 1 if empty else 0


if __name__ == "__main__":
    sys.exit(main())

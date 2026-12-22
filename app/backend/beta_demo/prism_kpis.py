"""The PRISM gold KPIs (sql/prism_gold_views.sql) computed with pandas from the same dataset files, for the PRISM
page's dashboards when Trino is not reachable. Same rules as the views; rolled up to one row per month, bucket,
use case, role or job. Reference date for ageing: 2026-12-07, as in the views."""
from __future__ import annotations

from pathlib import Path

import pandas as pd

DS = Path(__file__).resolve().parents[3] / "docs" / "beta" / "Beta_PRISM_Demo_Dataset_1" / "data"
REF = pd.Timestamp("2026-12-07")


def _csv(folder: str, name: str) -> pd.DataFrame:
    return pd.read_csv(DS / folder / f"{name}.csv")


def _b(s: pd.Series) -> pd.Series:
    return s.astype(str).str.lower().eq("true")


def _rows(df: pd.DataFrame) -> dict:
    df = df.copy()
    for c in df.columns:
        if pd.api.types.is_float_dtype(df[c]):
            df[c] = df[c].round(2)
    return dict(columns=list(df.columns), rows=df.astype(object).where(df.notna(), None).values.tolist())


def dashboards() -> list[dict]:
    q = _csv("adam_erp", "erp_quotation_header")
    q["month"] = pd.to_datetime(q.quote_date).dt.strftime("%Y-%m")
    qk = q.groupby("month").apply(lambda g: pd.Series(dict(
        quotes_prepared=len(g), quotes_sent=int(g.sent_date.notna().sum()), value_quoted_aed=g.total_value_aed.sum(),
        won=int((g.status == "Won").sum()), lost_or_expired=int(g.status.isin(["Lost", "Expired"]).sum()),
        value_won_aed=g.loc[g.status == "Won", "total_value_aed"].sum(),
        win_rate=(g.status == "Won").sum() / max(g.status.isin(["Won", "Lost", "Expired"]).sum(), 1),
        avg_margin_pct=g.margin_pct.mean())),
        include_groups=False).reset_index()
    op = q[q.status.isin(["Draft", "Pending approval", "Sent"])]
    pipe = op.groupby("status").agg(quotes=("quote_id", "count"), value_aed=("total_value_aed", "sum")).reset_index()

    r = _csv("adam_erp", "erp_invoice")
    r = r[r.status == "Open"].copy()
    d = (REF - pd.to_datetime(r.due_date)).dt.days
    r["bucket"] = pd.cut(d, [-10**6, 0, 30, 60, 90, 10**6], labels=["0 Not due", "1-30", "31-60", "61-90", "90+"])
    ar = r.groupby("bucket", observed=False).agg(open_amount_aed=("amount_aed", "sum"), invoices=("invoice_id", "count")).reset_index()
    ar["bucket"] = ar.bucket.astype(str)

    s = _csv("adam_erp", "erp_stock_on_hand")
    s["qty_available"] = s.qty_on_hand - s.qty_reserved
    s["below_reorder"] = s.qty_available < s.reorder_level
    st = s.groupby("warehouse_id").agg(items=("item_code", "count"), below_reorder=("below_reorder", "sum"),
                                       qty_available=("qty_available", "sum")).reset_index()

    p = _csv("partner_portal", "ptl_request")
    p["month"] = pd.to_datetime(p.received_at).dt.strftime("%Y-%m")
    pk = p.groupby("month").agg(requests=("request_id", "count"),
                                incomplete_on_arrival=("fields_missing_count", lambda x: int((x > 0).sum())),
                                won=("status", lambda x: int((x == "Won").sum()))).reset_index()

    a = _csv("erp_assistant", "ast_query_log")
    au = a.groupby("role").agg(questions=("role", "size"),
                               blocked_by_role=("blocked_by_access_rule", lambda x: int(_b(x).sum()))).reset_index()

    o = _csv("platform_ops", "ops_ai_run")
    o["ai_min"] = o.duration_seconds / 60
    o["acc"] = o.outcome.astype(str).str.match(r"^(Accepted|Complete)")
    ai = o.groupby("use_case").agg(runs=("use_case", "size"), median_ai_minutes=("ai_min", "median"),
                                   median_manual_minutes=("manual_baseline_minutes", "median"),
                                   accepted_without_edit_rate=("acc", "mean")).reset_index()
    ai["hours_saved"] = o.groupby("use_case").apply(lambda g: (g.manual_baseline_minutes - g.ai_min).sum() / 60,
                                                   include_groups=False).values

    pr = _csv("platform_ops", "ops_pipeline_run")
    ph = pr.groupby(["job_name", "layer"]).agg(runs=("job_name", "size"),
                                               success_rate=("status", lambda x: (x == "Succeeded").mean()),
                                               avg_duration_s=("duration_seconds", "mean"),
                                               last_run=("started_at", "max")).reset_index()
    return _spec([_rows(ai), _rows(qk), _rows(pipe), _rows(pk), _rows(ar), _rows(st), _rows(au), _rows(ph)])


SPEC = [
    ("D1", "D1 Executive: AI impact", "ai_impact", ("use_case", "hours_saved")),
    ("D2", "D3 Sales: quotations by month", "quote_kpis_monthly", ("month", "value_quoted_aed")),
    ("D3", "D3 Sales: open pipeline", "quote_pipeline_open", ("status", "value_aed")),
    ("D4", "D4 Partner requests by month", "partner_request_kpis_monthly", ("month", "requests")),
    ("D5", "D5 Receivables ageing", "ar_ageing", ("bucket", "open_amount_aed")),
    ("D5b", "D5 Stock cover by warehouse", "stock_cover", ("warehouse_id", "below_reorder")),
    ("D5c", "D5 ERP assistant usage by role", "assistant_usage_daily", ("role", "questions")),
    ("D6", "D6 Platform health", "platform_health", ("job_name", "success_rate")),
]
G = "iceberg.beta_gold"
# The same roll-ups, read from the PRISM gold views through Trino (column names and order as above).
GOLD_SQL = [
    f"SELECT use_case, runs, round(median_ai_minutes, 2) AS median_ai_minutes, median_manual_minutes, "
    f"round(accepted_without_edit_rate, 2) AS accepted_without_edit_rate, round(hours_saved, 2) AS hours_saved "
    f"FROM {G}.ai_impact ORDER BY use_case",
    f"SELECT format_datetime(month, 'yyyy-MM') AS month, sum(quotes_prepared) AS quotes_prepared, sum(quotes_sent) AS quotes_sent, "
    f"sum(value_quoted_aed) AS value_quoted_aed, sum(won) AS won, sum(lost_or_expired) AS lost_or_expired, "
    f"sum(value_won_aed) AS value_won_aed, round(CAST(sum(won) AS DOUBLE) / nullif(sum(won) + sum(lost_or_expired), 0), 2) AS win_rate, "
    f"round(sum(avg_margin_pct * quotes_prepared) / sum(quotes_prepared), 2) AS avg_margin_pct "
    f"FROM {G}.quote_kpis_monthly GROUP BY 1 ORDER BY 1",
    f"SELECT status, count(*) AS quotes, sum(total_value_aed) AS value_aed FROM {G}.quote_pipeline_open GROUP BY 1 ORDER BY 1",
    f"SELECT format_datetime(month, 'yyyy-MM') AS month, sum(requests) AS requests, sum(incomplete_on_arrival) AS incomplete_on_arrival, "
    f"sum(won) AS won FROM {G}.partner_request_kpis_monthly GROUP BY 1 ORDER BY 1",
    f"SELECT bucket, sum(open_amount_aed) AS open_amount_aed, sum(invoices) AS invoices FROM {G}.ar_ageing GROUP BY 1 ORDER BY 1",
    f"SELECT warehouse_id, count(*) AS items, count_if(below_reorder) AS below_reorder, sum(qty_available) AS qty_available "
    f"FROM {G}.stock_cover GROUP BY 1 ORDER BY 1",
    f"SELECT role, sum(questions) AS questions, sum(blocked_by_role) AS blocked_by_role FROM {G}.assistant_usage_daily GROUP BY 1 ORDER BY 1",
    f"SELECT job_name, layer, runs, success_rate, round(avg_duration_s, 2) AS avg_duration_s, "
    f"format_datetime(last_run, 'yyyy-MM-dd''T''HH:mm') AS last_run FROM {G}.platform_health ORDER BY job_name, layer",
]


def _spec(tables: list[dict]) -> list[dict]:
    return [dict(id=i, title=t, views=[v], tables=[tb], chart=c) for (i, t, v, c), tb in zip(SPEC, tables)]


def gold_dashboards(trino) -> list[dict]:
    from .uc5_trino import _value
    tables = []
    for sql in GOLD_SQL:
        cols, types, rows = trino.typed(sql)
        tables.append(dict(columns=cols, rows=[[_value(v, ty) for v, ty in zip(r, types)] for r in rows]))
    return _spec(tables)


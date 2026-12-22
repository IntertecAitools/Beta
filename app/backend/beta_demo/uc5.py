"""UC5: ERP assistant, constrained to the approved question bank (ast_question_bank.csv, 20 questions).

Each question maps to one approved, parameterised, read-only SQL query, written by Intertec from the bank's `logic`
column (a description in words, not finished SQL). The queries run on an in-memory SQLite copy of the synthetic ERP
tables, loaded through the repository and opened with PRAGMA query_only, so nothing can be written. The query text
shown on screen is the query that ran. This is not Trino and not PRISM IDP.

Role rules (ast_user: can_see_margin, can_see_all_customers) are applied BEFORE a query runs; every refusal is logged.
Free text is matched to the closest bank question and must be confirmed; anything else is refused: free-text questions
need a language model, which is not built. No external model or service is called.
"""
from __future__ import annotations

import importlib.util
import json
import re
import os
import sqlite3
import statistics
import threading
import time
from datetime import date, datetime, timezone
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from . import config
from .db import Database
from .repository import DataRepository

SCHEMA = """
CREATE TABLE IF NOT EXISTS uc5_ask (
    id INTEGER PRIMARY KEY AUTOINCREMENT, at TEXT, app_user TEXT, app_role TEXT, ast_user TEXT, ast_role TEXT,
    question_id TEXT, asked_text TEXT, rows INTEGER, ms REAL);
CREATE TABLE IF NOT EXISTS uc5_refusal (
    id INTEGER PRIMARY KEY AUTOINCREMENT, at TEXT, app_user TEXT, ast_user TEXT, ast_role TEXT, question_id TEXT,
    asked_text TEXT, rule TEXT);
CREATE TABLE IF NOT EXISTS uc5_feedback (
    id INTEGER PRIMARY KEY AUTOINCREMENT, ask_id INTEGER, at TEXT, app_user TEXT, vote TEXT, comment TEXT);
"""
RUN_TABLES = ("uc5_feedback", "uc5_refusal", "uc5_ask")

AS_OF = date(2026, 11, 30)          # INT-30: erp_stock_on_hand snapshot_date; the generator's ERP history ends here
# OQ-UC5-1: the dataset README ("reference date for ageing 7 December 2026") and sql/prism_gold_views.sql
# (DATE '2026-12-07' in ar_ageing and quote_pipeline_open) give another date. Not switched silently: every
# date-dependent answer is also run at ALT_AS_OF and both are shown where they differ.
ALT_AS_OF = date(2026, 12, 7)
ALT_SOURCE = ("dataset README: \"reference date for ageing 7 December 2026\"; sql/prism_gold_views.sql: DATE '2026-12-07' "
              "in ar_ageing and quote_pipeline_open (OQ-UC5-1)")
DATE_PARAMS = ("today", "year_start", "quarter_start", "quarter_end", "month")
# Why an answer is empty: a diagnostic query on the same data (read only) and the sentence it fills.
EMPTY_WHY = {
    "QB01": ("SELECT COUNT(*) FROM erp_quotation_header WHERE status = 'Pending approval' AND total_value_aed > 100000",
             "Filter, not data: {n} quotations above AED 100,000 are pending approval, none of them for this user's own "
             "customers (own-customer scope, INT-31). A user who can see all customers gets {n} rows."),
    "QB11": ("SELECT MIN(eta_date) FROM erp_purchase_order WHERE status = 'In transit'",
             "Data: the earliest ETA of a purchase order still in transit is {n}, so none is late on {today}."),
    "QB19": ("SELECT MIN(sent_date) FROM erp_quotation_header WHERE status = 'Sent'",
             "Data: the oldest quotation still 'Sent' was sent on {n}, less than 76 days before {today}, so none expires in the "
             "next 14 days (90-day validity, INT-43). The bank's own logic (sent_date < today - 76) and the dataset's "
             "quote_pipeline_open view give the same empty result."),
}
SYNTHETIC = "Synthetic ERP data (simulated extract); answers come only from the approved question bank"
BENCH_LABEL = "Reference computed by Intertec, not Beta's expected answers (BRD Q6 open)"
OUTSIDE = "Outside the approved question bank; free-text questions need a language model, which is not built."
HISTORY_LABEL = ("Simulated history (ast_query_log, scenario pov_simulated): generated usage, not measured accuracy "
                 "or speed of this app")

# Tables loaded into the read-only SQLite copy: SQL name -> repository table.
SQL_TABLES = {
    "erp_quotation_header": "quotation_header", "erp_quotation_line": "quotation_line", "erp_sales_order": "sales_order",
    "erp_invoice": "invoice", "erp_purchase_order": "purchase_order", "erp_stock_on_hand": "stock_on_hand",
    "erp_customer": "customer", "erp_project": "project", "erp_item_master": "item_master",
    "ptl_request": "ptl_request", "ptl_request_missing_field": "ptl_request_missing_field",
    "dsg_drawing": "drawing", "sel_selection_line": "selection_line",
}

OWN_Q = " AND {a}customer_id IN (SELECT customer_id FROM erp_customer WHERE salesrep_id = :me)"


def _quarter_before(d: date) -> tuple[str, str]:
    q = (d.month - 1) // 3          # current quarter index 0..3
    y, q = (d.year, q - 1) if q else (d.year - 1, 3)
    start = date(y, 3 * q + 1, 1)
    end = date(y + (3 * q + 3) // 12, (3 * q + 3) % 12 + 1, 1)
    return start.isoformat(), date.fromordinal(end.toordinal() - 1).isoformat()


# id -> (sql, own-customer alias or None, tables, filters text, interpretations, derived-table note, chart)
QUERIES: dict[str, dict] = {
    "QB01": dict(sql="""SELECT q.quote_id, q.revision, q.project_id, q.customer_id, q.scope, q.total_value_aed, q.approval_role
FROM erp_quotation_header q
WHERE q.status = 'Pending approval' AND q.total_value_aed > 100000{own}
ORDER BY q.total_value_aed DESC, q.quote_id""", own="q.", ints=[]),
    "QB02": dict(sql="""SELECT q.project_id, p.project_name, COUNT(*) AS quotations, ROUND(SUM(q.total_value_aed), 2) AS sent_value_aed
FROM erp_quotation_header q LEFT JOIN erp_project p ON p.project_id = q.project_id
WHERE q.status = 'Sent' AND q.salesrep_id = :me
GROUP BY q.project_id, p.project_name
ORDER BY sent_value_aed DESC, q.project_id""", own=None, ints=["INT-31"]),
    "QB03": dict(sql="""SELECT q.quote_id, q.revision, q.project_id, q.customer_id, q.scope, q.total_value_aed, q.decision_date, q.lost_reason
FROM erp_quotation_header q
WHERE q.status = 'Lost' AND q.decision_date BETWEEN :quarter_start AND :quarter_end{own}
ORDER BY q.decision_date, q.quote_id""", own="q.", ints=["INT-30", "INT-32"]),
    "QB04": dict(sql="""SELECT q.scope AS division, SUM(q.status = 'Won') AS won, SUM(q.status = 'Lost') AS lost,
       ROUND(100.0 * SUM(q.status = 'Won') / (SUM(q.status = 'Won') + SUM(q.status = 'Lost')), 1) AS win_rate_pct
FROM erp_quotation_header q
WHERE q.status IN ('Won', 'Lost') AND q.decision_date BETWEEN :year_start AND :today
GROUP BY q.scope
ORDER BY q.scope""", own=None, ints=["INT-30", "INT-33", "INT-34"],
                 derived="gold.quote_kpis_monthly is defined in the dataset's sql/prism_gold_views.sql (Trino) but not supplied as a "
                         "table, so it is computed here from erp_quotation_header. This query differs from that view: the view "
                         "counts Expired as a loss and groups by quote month; this one counts Won against Lost by decision date "
                         "(INT-34). Open question OQ-UC5-2."),
    "QB05": dict(sql="""SELECT s.customer_id, c.customer_name, COUNT(*) AS orders, ROUND(SUM(s.order_value_aed), 2) AS order_value_aed
FROM erp_sales_order s JOIN erp_customer c ON c.customer_id = s.customer_id
WHERE s.order_date BETWEEN :year_start AND :today
GROUP BY s.customer_id, c.customer_name
ORDER BY order_value_aed DESC, s.customer_id
LIMIT 10""", own=None, ints=["INT-30", "INT-34"]),
    "QB06": dict(sql="""SELECT i.invoice_id, i.customer_id, c.customer_name, i.invoice_date, i.due_date, i.amount_aed,
       CAST(julianday(:today) - julianday(i.due_date) AS INTEGER) AS days_overdue
FROM erp_invoice i JOIN erp_customer c ON c.customer_id = i.customer_id
WHERE i.status = 'Open' AND i.due_date < date(:today, '-90 days')
ORDER BY days_overdue DESC, i.invoice_id""", own=None, ints=["INT-30"]),
    "QB07": dict(sql="""SELECT bucket, COUNT(*) AS invoices, ROUND(SUM(amount_aed), 2) AS receivables_aed FROM (
  SELECT i.amount_aed, CASE
    WHEN julianday(:today) - julianday(i.due_date) <= 0 THEN '0 not yet due'
    WHEN julianday(:today) - julianday(i.due_date) <= 30 THEN '1 1-30 days'
    WHEN julianday(:today) - julianday(i.due_date) <= 60 THEN '2 31-60 days'
    WHEN julianday(:today) - julianday(i.due_date) <= 90 THEN '3 61-90 days'
    ELSE '4 over 90 days' END AS bucket
  FROM erp_invoice i WHERE i.status = 'Open')
GROUP BY bucket
ORDER BY bucket""", own=None, ints=["INT-30", "INT-35"],
                 derived="gold.ar_ageing is defined in the dataset's sql/prism_gold_views.sql (Trino) but not supplied as a table, "
                         "so the same buckets are computed here from erp_invoice (open invoices). The view's reference date is "
                         "2026-12-07; this answer uses 2026-11-30 and shows 2026-12-07 alongside (OQ-UC5-1)."),
    "QB08": dict(sql="""SELECT COUNT(*) AS won_quotations, ROUND(SUM(q.total_value_aed), 2) AS value_aed, ROUND(SUM(q.total_cost_aed), 2) AS cost_aed,
       ROUND(SUM(q.total_value_aed) - SUM(q.total_cost_aed), 2) AS margin_aed,
       ROUND(100.0 * (SUM(q.total_value_aed) - SUM(q.total_cost_aed)) / SUM(q.total_value_aed), 2) AS margin_pct
FROM erp_quotation_header q
WHERE q.scope = 'Lighting control' AND q.status = 'Won'""", own=None, ints=["INT-36"]),
    "QB09": dict(sql="""SELECT s.warehouse_id, s.warehouse_name, s.qty_on_hand, s.qty_reserved, s.qty_on_hand - s.qty_reserved AS available
FROM erp_stock_on_hand s
WHERE s.item_code = 'LC-PD360-8M'
ORDER BY s.warehouse_id""", own=None, ints=[]),
    "QB10": dict(sql="""SELECT s.item_code, i.description, s.warehouse_id, s.qty_on_hand, s.qty_reserved,
       s.qty_on_hand - s.qty_reserved AS available, s.reorder_level
FROM erp_stock_on_hand s LEFT JOIN erp_item_master i ON i.item_code = s.item_code
WHERE s.qty_on_hand - s.qty_reserved < s.reorder_level
ORDER BY s.item_code, s.warehouse_id""", own=None, ints=[]),
    "QB11": dict(sql="""SELECT p.po_id, p.supplier, p.item_code, p.qty, p.order_date, p.eta_date,
       CAST(julianday(:today) - julianday(p.eta_date) AS INTEGER) AS days_late
FROM erp_purchase_order p
WHERE p.status = 'In transit' AND p.eta_date < :today
ORDER BY days_late DESC, p.po_id""", own=None, ints=["INT-30"]),
    "QB12": dict(sql="""SELECT COUNT(*) AS received_orders, ROUND(AVG(julianday(p.received_date) - julianday(p.order_date)), 1) AS avg_lead_time_days
FROM erp_purchase_order p
WHERE p.supplier = 'Schneider' AND p.received_date IS NOT NULL""", own=None, ints=["INT-37"]),
    "QB13": dict(sql="""SELECT h.quote_id, h.revision, h.project_id, h.quote_date, l.qty, l.unit_price_aed
FROM erp_quotation_line l JOIN erp_quotation_header h ON h.quote_id = l.quote_id
WHERE l.item_code = 'LC-PD360-8M' AND h.scope = 'Lighting control' AND h.quote_date <= :today{own}
ORDER BY h.quote_date DESC, h.quote_id DESC, l.line_no
LIMIT 5""", own="h.", ints=["INT-30", "INT-38"]),
    "QB14": dict(sql="""SELECT q.quote_id, q.revision, q.project_id, p.project_name, q.customer_id, q.scope, q.status, q.quote_date, q.total_value_aed
FROM erp_quotation_header q JOIN erp_project p ON p.project_id = q.project_id
WHERE p.project_name LIKE 'Saffron Heights%'{own}
ORDER BY q.quote_date, q.quote_id""", own="q.", ints=["INT-39"]),
    "QB15": dict(sql="""SELECT r.request_id, r.partner_id, r.received_at, r.scope, r.fields_missing_count, r.completeness_pct, r.handled_by,
       (SELECT group_concat(m.missing_field, '; ') FROM ptl_request_missing_field m WHERE m.request_id = r.request_id) AS missing_fields
FROM ptl_request r
WHERE r.status = 'Info requested'
ORDER BY r.received_at""", own=None, ints=[]),
    "QB16": dict(sql="""SELECT COUNT(*) AS requests, ROUND(AVG(r.first_response_hours), 1) AS avg_first_reply_hours
FROM ptl_request r
WHERE substr(r.received_at, 1, 7) = :month""", own=None, ints=["INT-30", "INT-40"]),
    "QB17": dict(sql="""SELECT d.status, COUNT(*) AS drawings
FROM dsg_drawing d
WHERE substr(d.received_date, 1, 7) = :month
GROUP BY d.status
ORDER BY d.status""", own=None, ints=["INT-30", "INT-41"]),
    "QB18": dict(sql="""SELECT s.selection_line_id, s.source, s.project_ref, s.level, s.location, s.beta_model, s.specified_size, s.nc, s.acoustic_limit
FROM sel_selection_line s
WHERE s.meets_acoustic_limit = 0
ORDER BY s.selection_line_id""", own=None, ints=["INT-42"]),
    "QB19": dict(sql="""SELECT q.quote_id, q.revision, q.project_id, q.customer_id, q.sent_date, date(q.sent_date, '+90 days') AS expires_on, q.total_value_aed
FROM erp_quotation_header q
WHERE q.status = 'Sent' AND q.sent_date >= date(:today, '-90 days') AND q.sent_date < date(:today, '-76 days'){own}
ORDER BY q.sent_date, q.quote_id""", own="q.", ints=["INT-30", "INT-43"]),
    "QB20": dict(sql="""SELECT substr(s.order_date, 1, 7) AS month, s.scope, COUNT(*) AS orders, ROUND(SUM(s.order_value_aed), 2) AS order_value_aed
FROM erp_sales_order s
WHERE s.scope IN ('HVAC air outlets', 'Lighting control'){own}
GROUP BY month, s.scope
ORDER BY month, s.scope""", own="s.", ints=["INT-44"], chart=dict(x="month", series="scope", y="order_value_aed")),
}

STOP = set("a an the and or of to in on by for is are was were what which how many much our we me my do did all "
           "show from with per this that than more it its".split())


def _words(t: str) -> set[str]:
    return {w for w in re.findall(r"[a-z0-9]+", t.lower()) if w not in STOP}


def _where(sql: str) -> str:
    m = re.search(r"\bWHERE\b(.*?)(\bGROUP BY\b|\bORDER BY\b|\bLIMIT\b|$)", sql, re.S)
    return " ".join(m.group(1).split()) if m else ""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class AskIn(BaseModel):
    ast_user_id: str
    question_id: str | None = None
    text: str | None = None


class FeedbackIn(BaseModel):
    vote: str
    comment: str = ""


class Uc5Service:
    def __init__(self, repo: DataRepository, db: Database):
        self.repo, self.db = repo, db
        with db._lock:
            db.conn.executescript(SCHEMA)
        self.bank = {q["question_id"]: q for q in repo.rows("ast_question_bank")}
        self.users = {u["user_id"]: u for u in repo.rows("ast_user")}
        self.rules = {r["question_id"]: r for r in repo.rows("uc5_access_rules")}
        self.reps = {r["user_id"]: r for r in repo.rows("uc5_user_salesrep")}
        self.ints = {r["id"]: r for r in repo.rows("interpretations") if r["area"].startswith("UC5")}
        missing = sorted(set(self.bank) - set(QUERIES))
        if missing:
            raise RuntimeError(f"Bank questions without an approved query: {missing}")
        self._lock = threading.Lock()
        self.conn = self._load()
        # Step 11 of the integration flow: answer through PRISM (Trino on iceberg.beta_silver), read-only.
        # BETA_UC5_ENGINE=prism turns it on (run.py does); the files stay the fallback when Trino does not answer.
        self.engine = os.environ.get("BETA_UC5_ENGINE", "files").strip().lower()
        self.prism = None
        if self.engine == "prism":
            from .uc5_trino import Uc5Trino
            self.prism = Uc5Trino()

    def _load(self) -> sqlite3.Connection:
        conn = sqlite3.connect(":memory:", check_same_thread=False)
        for sql_name, table in SQL_TABLES.items():
            self.repo.table(table).to_sql(sql_name, conn, index=False)
        conn.execute("PRAGMA query_only = ON")          # read-only from here on
        return conn

    def params(self, user: dict, as_of: date | None = None) -> dict:
        d = as_of or AS_OF
        qs, qe = _quarter_before(d)
        rep = self.reps.get(user["user_id"])
        return dict(today=d.isoformat(), year_start=date(d.year, 1, 1).isoformat(), quarter_start=qs,
                    quarter_end=qe, month=d.isoformat()[:7], me=rep["salesrep_id"] if rep else None)

    # ---------------------------------------------------------------- bank and matching
    def bank_view(self) -> dict:
        out = []
        for qid, q in self.bank.items():
            d = QUERIES[qid]
            r = self.rules[qid]
            out.append(dict(q, needs=r["needs"] or None, customer_scoped=r["customer_scoped"], rule_basis=r["basis"],
                            derived=d.get("derived"), interpretations=[self.ints[i] for i in d["ints"]],
                            chart=d.get("chart")))
        return dict(questions=out, as_of=AS_OF.isoformat(), alt_as_of=ALT_AS_OF.isoformat(), alt_source=ALT_SOURCE,
                    label=SYNTHETIC, bench_label=BENCH_LABEL,
                    users=list(self.users.values()), user_salesrep=list(self.reps.values()))

    def match(self, text: str) -> dict:
        t = _words(text)
        scored = []
        for qid, q in self.bank.items():
            b = _words(q["question"])
            s = len(t & b) / len(t | b) if t | b else 0.0
            scored.append((round(s, 3), qid))
        scored.sort(key=lambda x: (-x[0], x[1]))
        best = scored[0]
        ok = best[0] >= 0.5 and (len(scored) == 1 or best[0] > scored[1][0])
        return dict(text=text, match=best[1] if ok else None, score=best[0],
                    candidates=[dict(question_id=qid, question=self.bank[qid]["question"], score=s) for s, qid in scored[:3]],
                    message=None if ok else OUTSIDE,
                    note="Word overlap with the 20 bank questions (Jaccard on content words, at least 0.5 and a clear "
                         "winner). Confirm the match before it runs. No language model is used.")

    # ---------------------------------------------------------------- asking
    def check_rules(self, user: dict, qid: str) -> str | None:
        need = self.rules[qid]["needs"]
        if need and user.get(need) != "True":
            return f"{need} is False for role {user['role']} (ast_user.csv); rule: {self.rules[qid]['basis']}"
        return None

    def run(self, user: dict, qid: str, as_of: date | None = None) -> dict:
        d = QUERIES[qid]
        restricted = user["can_see_all_customers"] != "True"
        own = d["own"] is not None and restricted
        sql = d["sql"].replace("{own}", OWN_Q.format(a=d["own"]) if own else "")
        p = self.params(user, as_of)
        used = {k: v for k, v in p.items() if f":{k}" in sql}
        t0 = time.perf_counter()
        source, ran_sql = "files", sql
        if self.prism is not None:
            try:
                ran_sql, cols, raw = self.prism.run(sql, used)
                rows = [dict(zip(cols, r)) for r in raw]
                source = "prism"
            except (RuntimeError, OSError, ValueError):
                source = "files (the data platform did not answer)"
        if not source.startswith("prism"):
            with self._lock:
                cur = self.conn.execute(sql, used)
                cols = [c[0] for c in cur.description]
                rows = [dict(zip(cols, r)) for r in cur.fetchall()]
        ms = round((time.perf_counter() - t0) * 1000, 2)
        tables = sorted({t for t in SQL_TABLES if re.search(rf"\b{t}\b", sql)})
        filters = []
        if own:
            filters.append(f"own customers only: erp_customer.salesrep_id = {used.get('me')!r} "
                           f"(user {user['user_id']}, can_see_all_customers False)")
        if d["own"] is not None and restricted and used.get("me") is None:
            filters.append("this user has no linked sales rep (uc5_user_salesrep.csv), so no customer rows are shown")
        return dict(question_id=qid, question=self.bank[qid]["question"], columns=cols, rows=rows, row_count=len(rows),
                    sql=sql, params=used, tables=tables, filters=filters, as_of=(as_of or AS_OF).isoformat(),
                    where=_where(sql), uses_date=any(k in used for k in DATE_PARAMS),
                    interpretations=[self.ints[i] for i in d["ints"]], derived=d.get("derived"), chart=d.get("chart"),
                    query_ms=ms, label=SYNTHETIC, source=source, prism_sql=ran_sql if source == "prism" else None,
                    read_only=("Data platform: Trino, iceberg.beta_silver, one SELECT per question" if source == "prism"
                               else "SQLite in memory, PRAGMA query_only = ON"))

    def ask(self, app_user: dict, body: AskIn) -> dict:
        t0 = time.perf_counter()
        user = self.users.get(body.ast_user_id)
        if user is None:
            raise HTTPException(422, f"Unknown assistant user {body.ast_user_id!r} (ast_user.csv).")
        text = (body.text or "").strip()
        qid = body.question_id
        if qid is None:
            if not text:
                raise HTTPException(422, "Pick a bank question or type a question.")
            m = self.match(text)
            return dict(status="confirm" if m["match"] else "outside_bank", match=m,
                        message=m["message"] or "Confirm the matched bank question to run it.")
        if qid not in self.bank:
            raise HTTPException(422, f"{qid!r} is not in the approved question bank.")
        rule = self.check_rules(user, qid)
        if rule:
            self.db.execute("INSERT INTO uc5_refusal (at, app_user, ast_user, ast_role, question_id, asked_text, rule) "
                            "VALUES (?,?,?,?,?,?,?)", (_now(), app_user["id"], user["user_id"], user["role"], qid, text, rule))
            self.db.audit(app_user, "uc5_refused", "uc5_question", qid,
                          dict(ast_user=user["user_id"], role=user["role"], rule=rule))
            return dict(status="refused", question_id=qid, question=self.bank[qid]["question"], rule=rule,
                        user=user, message=f"Refused before the query ran: {rule}")
        ans = self.run(user, qid)
        ans["total_ms"] = round((time.perf_counter() - t0) * 1000, 2)
        ans.update(self.explain(user, qid, ans))
        cur = self.db.execute("INSERT INTO uc5_ask (at, app_user, app_role, ast_user, ast_role, question_id, asked_text, rows, ms) "
                              "VALUES (?,?,?,?,?,?,?,?,?)", (_now(), app_user["id"], app_user["role"], user["user_id"],
                                                            user["role"], qid, text, ans["row_count"], ans["total_ms"]))
        self.db.audit(app_user, "uc5_answered", "uc5_question", qid,
                      dict(ast_user=user["user_id"], role=user["role"], rows=ans["row_count"]))
        return dict(ans, status="answered", ask_id=cur.lastrowid, user=user)

    def explain(self, user: dict, qid: str, ans: dict) -> dict:
        """The 7 Dec answer where it differs (OQ-UC5-1), and why an answer is empty."""
        out: dict = dict(alt=None, alt_note=None, empty=None)
        if ans["uses_date"]:
            alt = self.run(user, qid, ALT_AS_OF)
            if alt["rows"] != ans["rows"]:
                out["alt"] = {k: alt[k] for k in ("as_of", "columns", "rows", "row_count", "params")}
                out["alt_note"] = f"Differs on {ALT_AS_OF.isoformat()} ({ALT_SOURCE})."
            else:
                out["alt_note"] = f"Same answer on {ALT_AS_OF.isoformat()} ({ALT_SOURCE})."
        if ans["row_count"] == 0:
            why = EMPTY_WHY.get(qid)
            reason = None
            if why:
                with self._lock:
                    n = self.conn.execute(why[0]).fetchone()[0]
                reason = why[1].format(n=n, today=ans["as_of"])
            out["empty"] = dict(message=f"No rows at this date ({ans['as_of']}).", where=ans["where"], params=ans["params"],
                                filters=ans["filters"], reason=reason)
        return out

    def feedback(self, app_user: dict, ask_id: int, body: FeedbackIn) -> dict:
        if body.vote not in ("up", "down"):
            raise HTTPException(422, "Vote must be 'up' or 'down'.")
        if not self.db.query("SELECT id FROM uc5_ask WHERE id = ?", (ask_id,)):
            raise HTTPException(404, f"No answer {ask_id}.")
        self.db.execute("INSERT INTO uc5_feedback (ask_id, at, app_user, vote, comment) VALUES (?,?,?,?,?)",
                        (ask_id, _now(), app_user["id"], body.vote, body.comment))
        self.db.audit(app_user, "uc5_feedback", "uc5_answer", str(ask_id), dict(vote=body.vote, comment=body.comment))
        return dict(ask_id=ask_id, vote=body.vote, counts=self.db.query(
            "SELECT vote, COUNT(*) AS n FROM uc5_feedback GROUP BY vote ORDER BY vote"))

    def log(self) -> dict:
        return dict(asked=self.db.query("SELECT * FROM uc5_ask ORDER BY id DESC LIMIT 200"),
                    refusals=self.db.query("SELECT * FROM uc5_refusal ORDER BY id DESC LIMIT 200"),
                    feedback=self.db.query("SELECT * FROM uc5_feedback ORDER BY id DESC LIMIT 200"),
                    label="This app's own log (not the simulated history)")

    # ---------------------------------------------------------------- benchmark (FR-5-04)
    def bench_user(self, qid: str) -> dict:
        role = self.bank[qid]["primary_role"]
        return next(u for u in self.users.values() if u["role"] == role)

    def benchmark(self, app_user: dict | None = None) -> dict:
        ref_mod = load_reference()
        data_dir = str(config.DOCS_DIR / "Beta_PRISM_Demo_Dataset_1" / "data")
        reference = ref_mod.reference_answers(data_dir)
        reference_alt = ref_mod.reference_answers(data_dir, as_of=ALT_AS_OF)
        results, times = [], []
        for qid in self.bank:
            u = self.bench_user(qid)
            refused = self.check_rules(u, qid)
            t0 = time.perf_counter()
            a = None if refused else self.run(u, qid)
            times.append((time.perf_counter() - t0) * 1000)
            ref = reference[qid]
            same, why = ref_mod.compare(a["rows"] if a else None, ref["rows"], ordered=ref["ordered"])
            b = None if refused else self.run(u, qid, ALT_AS_OF)
            same_alt, why_alt = ref_mod.compare(b["rows"] if b else None, reference_alt[qid]["rows"],
                                                ordered=reference_alt[qid]["ordered"])
            results.append(dict(question_id=qid, question=self.bank[qid]["question"], asked_as=f"{u['user_id']} ({u['role']})",
                                passed=same and not refused, detail=refused or why, rows=a["row_count"] if a else 0,
                                reference_rows=len(ref["rows"]), ms=round(times[-1], 2),
                                alt_passed=same_alt and not refused, alt_detail=refused or why_alt,
                                alt_rows=b["row_count"] if b else 0, alt_differs=bool(b) and b["rows"] != a["rows"]))
        out = dict(results=results, passed=sum(r["passed"] for r in results), total=len(results),
                   alt_as_of=ALT_AS_OF.isoformat(), alt_passed=sum(r["alt_passed"] for r in results), alt_source=ALT_SOURCE,
                   alt_differs=[r["question_id"] for r in results if r["alt_differs"]],
                   median_ms=round(statistics.median(times), 2), worst_ms=round(max(times), 2),
                   brd_target="median answer under 5 seconds", label=BENCH_LABEL, as_of=AS_OF.isoformat(),
                   reference="tools/uc5_reference.py: plain Python over the raw CSVs, imports nothing from the app",
                   empty=[r["question_id"] for r in results if r["reference_rows"] == 0],
                   empty_note="Empty at the as-of date in both the app and the reference: they agree trivially, which tests "
                              "the filters but not the arithmetic.",
                   ran_at=_now())
        if app_user:
            self.db.audit(app_user, "uc5_benchmark", "uc5", "benchmark",
                          dict(passed=out["passed"], total=out["total"], median_ms=out["median_ms"]))
        return out

    def history(self) -> dict:
        rows = self.repo.rows("ast_query_log")
        by_q: dict[str, dict] = {}
        for r in rows:
            b = by_q.setdefault(r["question_id"], dict(question_id=r["question_id"], asked=0, answered=0, blocked=0))
            b["asked"] += 1
            b["answered"] += r["answered"] == "True"
            b["blocked"] += r["blocked_by_access_rule"] == "True"
        lat = [int(r["latency_ms"]) for r in rows]
        fb: dict[str, int] = {}
        for r in rows:
            fb[r["feedback"]] = fb.get(r["feedback"], 0) + 1
        return dict(label=HISTORY_LABEL, rows=len(rows), first=min(r["asked_at"] for r in rows),
                    last=max(r["asked_at"] for r in rows), scenarios=sorted({r["scenario"] for r in rows}),
                    by_question=[by_q[k] for k in sorted(by_q)], simulated_latency_ms=dict(
                        median=statistics.median(lat), worst=max(lat)), simulated_feedback=fb,
                    sample=rows[:50])

    def reset(self):
        with self.db._lock:
            for t in RUN_TABLES:
                self.db.conn.execute(f"DELETE FROM {t}")
            self.db.conn.commit()


def load_reference():
    path = config.REPO_ROOT / "tools" / "uc5_reference.py"
    spec = importlib.util.spec_from_file_location("uc5_reference", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def router(service: Uc5Service, current_user) -> APIRouter:
    r = APIRouter(prefix="/api/uc5")

    @r.get("/bank")
    def bank():
        return service.bank_view()

    @r.get("/match")
    def match(text: str):
        return service.match(text)

    @r.post("/ask")
    def ask(body: AskIn, user: dict = Depends(current_user)):
        return service.ask(user, body)

    @r.post("/answers/{ask_id}/feedback")
    def feedback(ask_id: int, body: FeedbackIn, user: dict = Depends(current_user)):
        return service.feedback(user, ask_id, body)

    @r.get("/log")
    def log():
        return service.log()

    @r.post("/benchmark")
    def benchmark(user: dict = Depends(current_user)):
        return service.benchmark(user)

    @r.get("/history")
    def history():
        return service.history()

    return r

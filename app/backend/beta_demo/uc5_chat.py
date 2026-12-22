"""UC5 ERP assistant, chat mode: questions in plain English answered by Claude on Amazon Bedrock from Beta's data,
every fact with a citation.

The model never touches data itself. It calls three tools and the server runs them:
  run_approved_question  one of the 20 approved bank questions (role rules and own-customer filter of Uc5Service)
  query_data             one read-only SELECT on PRISM (Trino, iceberg.beta_silver / beta_gold), checked here first:
                         tables named in full, role rules applied by rewriting the SQL (own customers only for
                         roles without can_see_all_customers; no cost or margin columns without can_see_margin),
                         at most 200 rows
  search_documents       Beta's requirements document, the dataset README, data dictionary and gold-view SQL
Each tool result is a numbered source (S1, S2, ...). The answer must cite them; the server then checks that every
figure in the answer appears in a cited source and reports any that do not.
"""
from __future__ import annotations

import json
import math
import re
import time
import zipfile
from collections import Counter
from datetime import datetime
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from .bedrock import Bedrock, BedrockError, settings
from .prism import Trino
from .uc5_trino import _value

DOCS = Path(__file__).resolve().parents[3] / "docs" / "beta"
DS = DOCS / "Beta_PRISM_Demo_Dataset_1"
MAX_ROWS = 200
MAX_TURNS = 8
SILVER, GOLD = "iceberg.beta_silver", "iceberg.beta_gold"

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS uc5_chat (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    at TEXT NOT NULL, app_user TEXT, ast_user TEXT, ast_role TEXT,
    question TEXT NOT NULL, answer TEXT, sources TEXT, model TEXT, ms REAL, unsupported TEXT, error TEXT
);
"""

# Rows that belong to a customer, and how to keep only the user's own (sales rep) customers.
_MINE = "SELECT customer_id FROM iceberg.beta_silver.erp_customer WHERE salesrep_id = {me}"
OWN_FILTER = {
    "erp_customer": "salesrep_id = {me}",
    "erp_quotation_header": "customer_id IN (" + _MINE + ")",
    "erp_sales_order": "customer_id IN (" + _MINE + ")",
    "erp_invoice": "customer_id IN (" + _MINE + ")",
    "erp_project": "mep_customer_id IN (" + _MINE + ")",
    "erp_quotation_line": "quote_id IN (SELECT quote_id FROM iceberg.beta_silver.erp_quotation_header WHERE customer_id IN ("
                          + _MINE + "))",
}
MONEY_SECRET = re.compile(r"\b\w*(cost|margin)\w*\b", re.I)
KEYWORDS = {"where", "join", "left", "right", "inner", "full", "cross", "on", "group", "order", "limit", "union",
            "having", "using", "natural", "offset", "fetch", "window", "except", "intersect"}


class ChatRefused(ValueError):
    """The SQL breaks a rule; the message goes back to the model so it can try again."""


def _bare(sql: str) -> str:
    return re.sub(r"'(?:[^']|'')*'", "''", sql)


def silver_schema() -> dict[str, list[tuple[str, str]]]:
    out, cur = {}, None
    for line in (DS / "sql" / "prism_silver_ddl.sql").read_text(encoding="utf-8").splitlines():
        m = re.match(r"CREATE TABLE IF NOT EXISTS iceberg\.beta_silver\.(\w+)", line)
        if m:
            cur = out.setdefault(m.group(1), [])
        elif cur is not None and re.match(r"^\s+\w+\s+\w", line):
            name, typ = line.strip().rstrip(",").split(None, 1)
            cur.append((name, typ))
        elif line.startswith(")"):
            cur = None
    return out


def gold_views() -> dict[str, str]:
    text = (DS / "sql" / "prism_gold_views.sql").read_text(encoding="utf-8")
    parts = re.split(r"(?=CREATE OR REPLACE VIEW iceberg\.beta_gold\.)", text)
    return {re.match(r"CREATE OR REPLACE VIEW iceberg\.beta_gold\.(\w+)", p).group(1): p.split(";")[0].strip()
            for p in parts if p.startswith("CREATE OR REPLACE VIEW")}


def check_sql(sql: str, user: dict, me: str | None, silver: set[str], gold: dict[str, str]) -> str:
    """Returns the SQL to send, with role rules applied, or raises ChatRefused."""
    q = sql.strip().rstrip(";").strip()
    bare = _bare(q)
    if ";" in bare or not re.match(r"(?is)^\s*(SELECT|WITH)\b", bare):
        raise ChatRefused("Only one SELECT statement (optionally starting WITH) is allowed.")
    if re.search(r"(?i)\b(insert|update|delete|merge|create|drop|alter|grant|revoke|call|execute|prepare|set|reset"
                 r"|use|show|describe|explain|analyze|refresh|truncate|comment)\b", bare):
        raise ChatRefused("Only reading is allowed: no statements that change, describe or configure anything.")
    # every table reference must be iceberg.beta_silver.<table> or iceberg.beta_gold.<view>
    for cat, sch, name in re.findall(r"\b(\w+)\.(\w+)\.(\w+)\b", bare):
        ok = cat.lower() == "iceberg" and ((sch.lower() == "beta_silver" and name in silver)
                                           or (sch.lower() == "beta_gold" and name in gold))
        if not ok:
            raise ChatRefused(f"{cat}.{sch}.{name} is not an allowed table. Use iceberg.beta_silver.<table> or "
                              f"iceberg.beta_gold.<view> from the schema list.")
    if re.search(r"(?i)(?<![\w.])(beta_silver|beta_gold|beta_bronze|beta_staging|information_schema|system)\.\w+", bare):
        raise ChatRefused("Name every table in full: iceberg.beta_silver.<table> or iceberg.beta_gold.<view>.")
    restricted = user.get("can_see_all_customers") != "True"
    see_margin = user.get("can_see_margin") == "True"
    if not see_margin:
        if MONEY_SECRET.search(bare):
            raise ChatRefused(f"Role {user['role']} cannot see cost or margin (ast_user.can_see_margin = False).")
        if re.search(r"(?i)(select|,)\s*(distinct\s+)?(\w+\.)?\*", bare):
            raise ChatRefused(f"Role {user['role']} cannot see cost or margin, so name the columns instead of *.")
    used_gold = {n for n in re.findall(r"(?i)\biceberg\.beta_gold\.(\w+)", bare)}
    if used_gold and restricted:
        raise ChatRefused(f"Role {user['role']} sees its own customers only; the gold views cover all customers. "
                          f"Use iceberg.beta_silver tables.")
    if not see_margin and any(MONEY_SECRET.search(gold[v]) for v in used_gold):
        raise ChatRefused(f"Role {user['role']} cannot see cost or margin, which gold views {sorted(used_gold)} use.")
    if restricted:
        me_lit = "'" + me + "'" if me and re.fullmatch(r"[A-Za-z0-9_\-]+", me) else "NULL"
        refs = re.compile(r"(?i)\b(FROM|JOIN)\s+iceberg\.beta_silver\.(" + "|".join(OWN_FILTER) +
                          r")\b(\s+(?:AS\s+)?(\w+))?")
        every = re.findall(r"(?i)\biceberg\.beta_silver\.(" + "|".join(OWN_FILTER) + r")\b", bare)
        if len(refs.findall(bare)) != len(every):
            raise ChatRefused("Write each customer table after FROM or JOIN (no comma joins).")

        def sub(m: re.Match) -> str:
            t, alias = m.group(2).lower(), m.group(4)
            f = f"(SELECT * FROM {SILVER}.{t} WHERE {OWN_FILTER[t].format(me=me_lit)})"
            if alias and alias.lower() not in KEYWORDS:
                return f"{m.group(1)} {f} {alias}"
            return f"{m.group(1)} {f} {t}" + (m.group(3) or "")
        q = _replace_outside_literals(q, refs, sub)
    m = re.search(r"(?i)\blimit\s+(\d+)\s*$", _bare(q))
    if m:
        if int(m.group(1)) > MAX_ROWS:
            q = q[:m.start(1)] + str(MAX_ROWS)
    else:
        q += f"\nLIMIT {MAX_ROWS}"
    return q


def _replace_outside_literals(q: str, rx: re.Pattern, fn) -> str:
    out, i = [], 0
    for lit in re.finditer(r"'(?:[^']|'')*'", q):
        out.append(rx.sub(fn, q[i:lit.start()]))
        out.append(lit.group(0))
        i = lit.end()
    out.append(rx.sub(fn, q[i:]))
    return "".join(out)


# ---------- documents ----------

def _tokens(t: str) -> list[str]:
    return [w for w in re.findall(r"[a-z0-9]+", t.lower()) if len(w) > 1]


def _docx_sections(path: Path) -> list[tuple[str, str]]:
    x = zipfile.ZipFile(path).read("word/document.xml").decode("utf-8")
    sections, head, buf = [], "Introduction", []
    for p in re.findall(r"<w:p[ >].*?</w:p>", x, re.S):
        style = re.search(r'<w:pStyle w:val="([^"]+)"', p)
        t = "".join(re.findall(r"<w:t[^>]*>([^<]*)</w:t>", p)).strip()
        if not t:
            continue
        if style and style.group(1).lower().startswith("heading"):
            if buf:
                sections.append((head, "\n".join(buf)))
            head, buf = t, []
        else:
            buf.append(t)
    if buf:
        sections.append((head, "\n".join(buf)))
    return sections


def _windows(text: str, size: int = 1400) -> list[str]:
    paras, out, cur = text.split("\n"), [], ""
    for p in paras:
        if cur and len(cur) + len(p) > size:
            out.append(cur)
            cur = ""
        cur = (cur + "\n" + p).strip()
    if cur:
        out.append(cur)
    return out


def build_corpus() -> list[dict]:
    chunks = []
    brd = next(DOCS.glob("*Business_Requirements*.docx"), None)
    if brd:
        for head, body in _docx_sections(brd):
            for i, w in enumerate(_windows(body)):
                chunks.append(dict(doc="Business requirements (Beta Industrial AI demo platform)",
                                   file=brd.name, section=head + (f" (part {i + 1})" if i else ""), text=w))
    readme = DS / "README.md"
    if readme.exists():
        head, buf = "Dataset README", []
        for line in readme.read_text(encoding="utf-8").splitlines() + ["# end"]:
            if line.startswith("#"):
                if buf:
                    chunks.append(dict(doc="Dataset README", file="Beta dataset/README.md", section=head,
                                       text="\n".join(buf).strip()))
                head, buf = line.lstrip("# ").strip(), []
            else:
                buf.append(line)
    dd = DS / "data" / "_data_dictionary.csv"
    if dd.exists():
        import csv
        by: dict[str, list[str]] = {}
        with open(dd, newline="", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                by.setdefault(r["table"], []).append(f"{r['column']} ({r['trino_type']}): {r['description']}")
        for t, cols in by.items():
            chunks.append(dict(doc="Dataset data dictionary", file="Beta dataset/data/_data_dictionary.csv",
                               section=t, text=f"Table {t}\n" + "\n".join(cols)))
    for v, sql in gold_views().items():
        chunks.append(dict(doc="Gold view definitions", file="Beta dataset/sql/gold_views.sql",
                           section=f"iceberg.beta_gold.{v}", text=sql))
    return [c for c in chunks if c["text"]]


class DocIndex:
    """BM25 over the chunks: no embedding model needed, and the same question always finds the same passages."""

    def __init__(self, chunks: list[dict]):
        self.chunks = chunks
        self.tf = [Counter(_tokens(c["section"] + " " + c["text"])) for c in chunks]
        self.len = [sum(t.values()) for t in self.tf]
        self.avg = sum(self.len) / max(1, len(self.len))
        df = Counter(w for t in self.tf for w in t)
        n = len(chunks)
        self.idf = {w: math.log(1 + (n - d + 0.5) / (d + 0.5)) for w, d in df.items()}

    def search(self, query: str, k: int = 4) -> list[dict]:
        q = set(_tokens(query))
        scored = []
        for i, tf in enumerate(self.tf):
            s = sum(self.idf.get(w, 0) * tf[w] * 2.2 / (tf[w] + 1.2 * (0.25 + 0.75 * self.len[i] / self.avg))
                    for w in q if w in tf)
            if s > 0:
                scored.append((s, i))
        return [dict(self.chunks[i], score=round(s, 2)) for s, i in sorted(scored, reverse=True)[:k]]


# ---------- figures check ----------

_NUM = re.compile(r"(?<![\w.])-?\d[\d,]*(?:\.\d+)?(?![\w])")


def _numbers(text: str) -> list[str]:
    text = re.sub(r"\[S\d+(?:\s*,\s*S\d+)*\]", " ", text)
    return [n for n in _NUM.findall(text) if len(n.replace(",", "").replace("-", "").replace(".", "")) >= 2]


def unsupported_figures(answer: str, sources: list[dict], question: str = "") -> list[str]:
    """Figures in the answer that are not in a cited source, a column total of a cited source, or the question."""
    pool = {float(n.replace(",", "")) for n in _NUM.findall(question)}
    for s in sources:
        for col in zip(*(s.get("rows") or [])):
            nums = [v for v in col if isinstance(v, (int, float)) and not isinstance(v, bool)]
            if nums and len(nums) == len(col):
                pool.add(round(sum(nums), 2))
        blob = json.dumps(s.get("rows") or s.get("text") or "", default=str) + " " + json.dumps(s.get("columns") or [])
        for n in _NUM.findall(blob):
            try:
                pool.add(float(n.replace(",", "")))
            except ValueError:
                pass
        if s.get("row_count") is not None:
            pool.add(float(s["row_count"]))
    bad = []
    for n in _numbers(answer):
        try:
            v = float(n.replace(",", ""))
        except ValueError:
            continue
        dec = len(n.split(".")[1]) if "." in n else 0
        if not any(abs(p - v) <= max(0.5 * 10 ** -dec, abs(v) * 0.005) for p in pool):
            bad.append(n)
    return bad


# ---------- service ----------

class ChatIn(BaseModel):
    ast_user_id: str
    question: str
    history: list[dict] = []


TOOLS = [
    {"name": "run_approved_question",
     "description": "Run one of Beta's approved UC5 bank questions (fast, already checked). Prefer it when a bank "
                    "question matches the user's question.",
     "inputSchema": {"json": {"type": "object", "properties": {"question_id": {"type": "string",
                    "description": "QB01 to QB20"}}, "required": ["question_id"]}}},
    {"name": "query_data",
     "description": "Run one read-only Trino SELECT on Beta's data. Name tables in full "
                    "(iceberg.beta_silver.<table>, iceberg.beta_gold.<view>) and give every table an alias. Compute "
                    "totals, counts and averages in SQL. At most 200 rows come back.",
     "inputSchema": {"json": {"type": "object", "properties": {
         "sql": {"type": "string"}, "purpose": {"type": "string", "description": "one line: what this query finds"}},
         "required": ["sql", "purpose"]}}},
    {"name": "app_records",
     "description": "Read the platform's own records: drawings uploaded and counted (take-offs: devices per floor "
                    "and building totals), the floor schedule and priced items made from them, and the quotations "
                    "made from take-offs with their partner request, status and selling value. Use it for questions "
                    "about uploaded drawings, device counts, take-off quotations or a partner request's quotation.",
     "inputSchema": {"json": {"type": "object", "properties": {"what": {"type": "string",
                    "enum": ["takeoff_counts", "takeoff_items", "takeoff_quotes"],
                    "description": "takeoff_counts: devices per floor; takeoff_items: priced items with spare; "
                                   "takeoff_quotes: quotations made from take-offs"}}, "required": ["what"]}}},
    {"name": "search_documents",
     "description": "Search Beta's business requirements document, the dataset README, the data dictionary and the "
                    "gold-view definitions. Use it for definitions, scope, rules and how a figure is computed.",
     "inputSchema": {"json": {"type": "object", "properties": {"query": {"type": "string"}},
                              "required": ["query"]}}},
]


class Uc5Chat:
    def __init__(self, uc5, db, trino=None, bedrock: Bedrock | None = None):
        self.uc5, self.db = uc5, db
        self.takeoff = None              # set by the app: uploaded drawings, take-off schedules and their quotations
        with db._lock:
            db.conn.executescript(SCHEMA_SQL)
        self.trino = trino or Trino(user="beta-uc5-chat")
        self._bedrock = bedrock
        self.silver = silver_schema()
        self.gold = gold_views()
        self.index = DocIndex(build_corpus())

    @property
    def bedrock(self) -> Bedrock:
        return self._bedrock or Bedrock()

    def status(self) -> dict:
        s = settings() if self._bedrock is None else self._bedrock.s
        return dict(configured=bool(s), model=(s or {}).get("BEDROCK_MODEL_ID"), region=(s or {}).get("AWS_REGION"),
                    documents=len({c["file"] for c in self.index.chunks}), passages=len(self.index.chunks),
                    tables=len(self.silver), views=len(self.gold))

    def system_prompt(self, user: dict) -> str:
        see_margin = user["can_see_margin"] == "True"
        restricted = user["can_see_all_customers"] != "True"
        lines = []
        for t, cols in self.silver.items():
            shown = [f"{c} {ty}" for c, ty in cols if see_margin or not MONEY_SECRET.search(c)]
            lines.append(f"iceberg.beta_silver.{t}({', '.join(shown)})")
        if not restricted:
            for v, sql in self.gold.items():
                if see_margin or not MONEY_SECRET.search(sql):
                    lines.append(f"iceberg.beta_gold.{v} (view; ask search_documents for its definition)")
        bank = "\n".join(f"{q}: {self.uc5.bank[q]['question']}" for q in sorted(self.uc5.bank))
        rules = [f"The person asking has the role {user['role']} (assistant user {user['user_id']})."]
        if restricted:
            rules.append("They see their own customers only; the server filters customer rows automatically.")
        if not see_margin:
            rules.append("They may not see cost or margin. Do not query or reveal them.")
        return f"""You are Beta Industrial's ERP assistant. You answer questions about Beta's data and documents.

{' '.join(rules)}
The data's reference date is {self.uc5.params(user)['today']} ("today" for ageing and overdue questions).

How to answer:
1. Use the tools to find the facts. Never answer from memory or general knowledge.
2. Each tool result is a numbered source: S1, S2 and so on. Put the source in square brackets right after every fact
   it supports, for example: "3 invoices are overdue by more than 90 days [S1]."
3. Get totals, counts and averages from SQL, not by adding up rows yourself. Copy figures exactly as the source has them.
4. If the sources do not contain the answer, say: "I could not find this in the available data." and name what you
   searched. Never guess.
5. Keep answers short: a direct answer first, then at most a small table or a few bullets. Amounts are in AED.
6. If a query is refused, read the reason and try a corrected query. Never try to get round the role rules.

Uploaded drawings, their device counts per floor, the items priced from them and the quotations made from them
(including a partner request's quotation) are in app_records, not in Trino.

Approved bank questions (run_approved_question):
{bank}

Tables and columns (Trino SQL; name tables in full and alias them):
{chr(10).join(lines)}
"""

    # ----- tools -----
    def _tool(self, user: dict, name: str, args: dict, sources: list[dict]) -> dict:
        sid = f"S{len(sources) + 1}"
        if name == "run_approved_question":
            qid = str(args.get("question_id", "")).upper()
            if qid not in self.uc5.bank:
                return {"error": f"{qid} is not an approved question (QB01 to QB20)."}
            rule = self.uc5.check_rules(user, qid)
            if rule:
                return {"refused": rule}
            a = self.uc5.run(user, qid)
            rows = [[r[c] for c in a["columns"]] for r in a["rows"]]
            src = dict(id=sid, kind="data", title=f"{qid}: {a['question']}", sql=a.get("prism_sql") or a["sql"],
                       engine="Data platform (Trino)" if a["source"] == "prism" else "Dataset files",
                       tables=a["tables"], filters=a["filters"], columns=a["columns"], rows=rows,
                       row_count=a["row_count"])
        elif name == "query_data":
            try:
                q = check_sql(str(args.get("sql", "")), user, self.uc5.params(user)["me"], set(self.silver), self.gold)
            except ChatRefused as e:
                return {"refused": str(e)}
            try:
                cols, types, raw = self.trino.typed(q)
            except (RuntimeError, OSError) as e:
                return {"error": f"Trino did not run the query: {str(e)[:300]}"}
            rows = [[_value(v, t) for v, t in zip(r, types)] for r in raw]
            tables = sorted(set(re.findall(r"iceberg\.beta_(?:silver|gold)\.(\w+)", q)))
            filters = ["own customers only (role rule)"] if user["can_see_all_customers"] != "True" and \
                any(t in OWN_FILTER for t in tables) else []
            src = dict(id=sid, kind="data", title=str(args.get("purpose") or "Query on Beta data")[:160], sql=q,
                       engine="Data platform (Trino)", tables=tables, filters=filters, columns=cols, rows=rows,
                       row_count=len(rows))
        elif name == "app_records":
            if self.takeoff is None:
                return {"error": "The platform's take-off records are not available."}
            what = str(args.get("what", ""))
            s = self.takeoff.summary()
            if what == "takeoff_counts":
                cols = ["takeoff", "drawing_no", "level", "symbol", "count"]
                rows = [[t["batch_id"], f["drawing_no"], f["level"], sym, n]
                        for t in s["takeoffs"] for f in t["floors"] for sym, n in sorted(f["counts"].items()) if n]
            elif what == "takeoff_items":
                cols = ["takeoff", "drawings", "item_code", "qty_with_spare", "from_symbols"]
                rows = [[t["batch_id"], ", ".join(t["drawings"]), l["item_code"], l["qty"], "; ".join(l["symbols"])]
                        for t in s["takeoffs"] for l in t["priced_items"]]
                rows += [[t["batch_id"], ", ".join(t["drawings"]), None, None, f"not priced (no item): {x}"]
                         for t in s["takeoffs"] for x in t["not_priced"]]
            elif what == "takeoff_quotes":
                cols = ["quote_no", "version", "status", "partner_request", "takeoff", "total_selling_value_aed", "label"]
                rows = [[q["quote_no"], q["version"], q["status"], q["partner_request_id"], q["batch_id"],
                         q["total_selling_value"], q["label"]] for q in s["takeoff_quotes"]]
            else:
                return {"error": "what must be takeoff_counts, takeoff_items or takeoff_quotes"}
            src = dict(id=sid, kind="data", title=f"Platform records: {what.replace('_', ' ')}", sql=None,
                       engine="Platform records", tables=[what], filters=[], columns=cols, rows=rows,
                       row_count=len(rows))
        elif name == "search_documents":
            hits = self.index.search(str(args.get("query", "")))
            if not hits:
                return {"result": "No passage matches these words. Try other words."}
            out = []
            for h in hits:
                sid = f"S{len(sources) + 1}"
                s = dict(id=sid, kind="document", title=h["doc"], file=h["file"], section=h["section"], text=h["text"])
                sources.append(s)
                out.append({"source": sid, "document": h["doc"], "section": h["section"], "text": h["text"]})
            return {"passages": out}
        else:
            return {"error": f"unknown tool {name}"}
        sources.append(src)
        shown = src["rows"][:60]
        return {"source": sid, "columns": src["columns"], "rows": shown, "row_count": src["row_count"],
                "note": (f"first 60 of {src['row_count']} rows" if src["row_count"] > 60 else "all rows")
                + ("; filters: " + "; ".join(src["filters"]) if src["filters"] else "")}

    def ask(self, app_user: dict, body: ChatIn) -> dict:
        t0 = time.perf_counter()
        user = self.uc5.users.get(body.ast_user_id)
        if user is None:
            raise HTTPException(422, f"Unknown assistant user {body.ast_user_id!r}.")
        question = body.question.strip()
        if not question:
            raise HTTPException(422, "Type a question.")
        msgs = []
        for h in body.history[-6:]:
            if h.get("role") in ("user", "assistant") and str(h.get("text", "")).strip():
                msgs.append({"role": h["role"], "content": [{"text": str(h["text"])[:4000]}]})
        while msgs and msgs[0]["role"] != "user":
            msgs.pop(0)
        msgs.append({"role": "user", "content": [{"text": question}]})
        sources: list[dict] = []
        steps: list[dict] = []
        system = self.system_prompt(user)
        answer, error, br = "", None, self.bedrock
        try:
            for _ in range(MAX_TURNS):
                r = br.converse(msgs, system, TOOLS)
                content = r["output"]["message"]["content"]
                msgs.append({"role": "assistant", "content": content})
                uses = [c["toolUse"] for c in content if "toolUse" in c]
                if not uses:
                    answer = "\n".join(c["text"] for c in content if "text" in c).strip()
                    break
                results = []
                for u in uses:
                    res = self._tool(user, u["name"], u.get("input") or {}, sources)
                    steps.append(dict(tool=u["name"], input=u.get("input"),
                                      outcome="refused" if "refused" in res else "error" if "error" in res else "ok",
                                      detail=res.get("refused") or res.get("error")))
                    results.append({"toolResult": {"toolUseId": u["toolUseId"],
                                                   "content": [{"json": json.loads(json.dumps(res, default=str))}]}})
                msgs.append({"role": "user", "content": results})
            else:
                answer = "I could not finish this question within the allowed number of steps. Try a narrower question."
        except BedrockError as e:
            error = str(e)
            answer = "The assistant model did not answer. Try again in a moment."
        cited = sorted(set(re.findall(r"S(\d+)", " ".join(re.findall(r"\[(S\d+(?:\s*,\s*S\d+)*)\]", answer)))),
                       key=int)
        cited_sources = [s for s in sources if s["id"][1:] in cited]
        bad = unsupported_figures(answer, cited_sources, question) if answer and not error else []
        ms = round((time.perf_counter() - t0) * 1000)
        model = br.model
        cur = self.db.execute(
            "INSERT INTO uc5_chat (at, app_user, ast_user, ast_role, question, answer, sources, model, ms, unsupported, error) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            (datetime.now().strftime("%Y-%m-%dT%H:%M:%S"), app_user["id"], user["user_id"], user["role"], question,
             answer, json.dumps([dict(id=s["id"], kind=s["kind"], title=s["title"], sql=s.get("sql")) for s in sources]),
             model, ms, json.dumps(bad), error))
        self.db.audit(app_user, "uc5_chat", "uc5_chat", str(cur.lastrowid),
                      dict(ast_user=user["user_id"], role=user["role"], sources=len(sources), model=model))
        return dict(id=cur.lastrowid, answer=answer, sources=sources, cited=[f"S{c}" for c in cited], steps=steps,
                    checked=dict(figures=len(_numbers(answer)), unsupported=bad), model=model, ms=ms,
                    user=dict(user_id=user["user_id"], role=user["role"]), failed=bool(error))

    def log(self, limit: int = 50) -> list[dict]:
        return self.db.query("SELECT id, at, ast_user, ast_role, question, model, ms, unsupported FROM uc5_chat "
                             "ORDER BY id DESC LIMIT ?", (limit,))


def router(chat: Uc5Chat, current_user) -> APIRouter:
    r = APIRouter(prefix="/api/uc5/chat")

    @r.get("/status")
    def status():
        return chat.status()

    @r.post("")
    def ask(body: ChatIn, user: dict = Depends(current_user)):
        return chat.ask(user, body)

    @r.get("/log")
    def log():
        return chat.log()

    return r

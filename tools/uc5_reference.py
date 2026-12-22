"""Independent reference answers for the UC5 question bank (FR-5-04 benchmark). Standard library only.

Reads the raw CSVs of the demo dataset with plain Python and imports nothing from the app. It does not use SQL: each
question is computed from its `logic` column with the same interpretations, which it restates here (INT-30 to INT-44
in the app's interpretations.csv). The bank has NO expected answers, so this is a reference computed by Intertec,
not Beta's expected answers (BRD Q6 open). Agreement shows the app's SQL does what these interpretations say; it does
not show the interpretations are what Beta means.

Each question is asked as the first ast_user of its primary role. The only user-specific case is Sales: Sales user 1
(U001) is linked to sales rep SR01 by the demo rule (ast_user has no sales-rep column), and has no all-customer
access, so customer rows are limited to customers whose salesrep_id is SR01.

    python -I tools/uc5_reference.py [data_dir]     prints the reference row counts
"""
from __future__ import annotations

import csv
import sys
from datetime import date, timedelta
from pathlib import Path

AS_OF = date(2026, 11, 30)                  # INT-30: erp_stock_on_hand snapshot date
ALT_AS_OF = date(2026, 12, 7)               # OQ-UC5-1: dataset README reference date for ageing
SALES_REP = "SR01"                           # INT-31 demo rule for U001


def _quarter_before(d: date) -> tuple[date, date]:
    """The calendar quarter before the one containing d (written separately from the app's version)."""
    first_month = ((d.month - 1) // 3) * 3 + 1
    this_start = date(d.year, first_month, 1)
    end = this_start - timedelta(days=1)
    return date(end.year, ((end.month - 1) // 3) * 3 + 1, 1), end


def _rows(data: Path, rel: str) -> list[dict]:
    with open(data / rel, newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def _d(s: str) -> date:
    return date.fromisoformat(s[:10])


def _f(s: str) -> float:
    return float(s)


def reference_answers(data_dir: str, as_of: date = AS_OF) -> dict[str, dict]:
    AS_OF = as_of                                                   # noqa: N806 (shadows the default on purpose)
    YEAR_START = date(as_of.year, 1, 1)                             # noqa: N806
    LQ_START, LQ_END = _quarter_before(as_of)                       # noqa: N806
    MONTH = as_of.isoformat()[:7]                                   # noqa: N806
    data = Path(data_dir)
    qh = _rows(data, "adam_erp/erp_quotation_header.csv")
    ql = _rows(data, "adam_erp/erp_quotation_line.csv")
    so = _rows(data, "adam_erp/erp_sales_order.csv")
    inv = _rows(data, "adam_erp/erp_invoice.csv")
    po = _rows(data, "adam_erp/erp_purchase_order.csv")
    st = _rows(data, "adam_erp/erp_stock_on_hand.csv")
    cust = {c["customer_id"]: c for c in _rows(data, "adam_erp/erp_customer.csv")}
    proj = {p["project_id"]: p for p in _rows(data, "adam_erp/erp_project.csv")}
    items = {i["item_code"]: i for i in _rows(data, "adam_erp/erp_item_master.csv")}
    req = _rows(data, "partner_portal/ptl_request.csv")
    miss = _rows(data, "partner_portal/ptl_request_missing_field.csv")
    dwg = _rows(data, "design_1a/dsg_drawing.csv")
    sel = _rows(data, "selection_1b/sel_selection_line.csv")
    own = {c for c, v in cust.items() if v["salesrep_id"] == SALES_REP}
    out: dict[str, dict] = {}

    def put(qid, rows, ordered=False):
        out[qid] = dict(rows=rows, ordered=ordered)

    # QB01 (Sales, own customers)
    put("QB01", [dict(quote_id=q["quote_id"], revision=int(q["revision"]), project_id=q["project_id"], customer_id=q["customer_id"],
                      scope=q["scope"], total_value_aed=_f(q["total_value_aed"]), approval_role=q["approval_role"])
                 for q in qh if q["status"] == "Pending approval" and _f(q["total_value_aed"]) > 100000 and q["customer_id"] in own])
    # QB02 (Sales: quotations whose salesrep_id is the user's rep)
    agg: dict[str, list] = {}
    for q in qh:
        if q["status"] == "Sent" and q["salesrep_id"] == SALES_REP:
            a = agg.setdefault(q["project_id"], [0, 0.0])
            a[0] += 1
            a[1] += _f(q["total_value_aed"])
    put("QB02", [dict(project_id=k, project_name=proj.get(k, {}).get("project_name"), quotations=v[0], sent_value_aed=round(v[1], 2))
                 for k, v in agg.items()])
    # QB03 (Sales, own customers): lost in Q3 2026
    put("QB03", [dict(quote_id=q["quote_id"], revision=int(q["revision"]), project_id=q["project_id"], customer_id=q["customer_id"],
                      scope=q["scope"], total_value_aed=_f(q["total_value_aed"]), decision_date=q["decision_date"],
                      lost_reason=q["lost_reason"] or None)
                 for q in qh if q["status"] == "Lost" and q["decision_date"] and LQ_START <= _d(q["decision_date"]) <= LQ_END
                 and q["customer_id"] in own])
    # QB04 (Management): win rate by scope, decided this year up to the as-of date, expired left out
    wl: dict[str, list] = {}
    for q in qh:
        if q["status"] in ("Won", "Lost") and q["decision_date"] and YEAR_START <= _d(q["decision_date"]) <= AS_OF:
            x = wl.setdefault(q["scope"], [0, 0])
            x[0 if q["status"] == "Won" else 1] += 1
    put("QB04", [dict(division=k, won=w, lost=l, win_rate_pct=round(100 * w / (w + l), 1)) for k, (w, l) in wl.items()])
    # QB05 (Management): top 10 customers by order value this year
    tot: dict[str, list] = {}
    for s in so:
        if YEAR_START <= _d(s["order_date"]) <= AS_OF:
            x = tot.setdefault(s["customer_id"], [0, 0.0])
            x[0] += 1
            x[1] += _f(s["order_value_aed"])
    top = sorted(tot.items(), key=lambda kv: (-round(kv[1][1], 2), kv[0]))[:10]
    put("QB05", [dict(customer_id=k, customer_name=cust[k]["customer_name"], orders=v[0], order_value_aed=round(v[1], 2))
                 for k, v in top], ordered=True)
    # QB06 (Finance): open invoices due more than 90 days before the as-of date
    put("QB06", [dict(invoice_id=i["invoice_id"], customer_id=i["customer_id"], customer_name=cust[i["customer_id"]]["customer_name"],
                      invoice_date=i["invoice_date"], due_date=i["due_date"], amount_aed=_f(i["amount_aed"]),
                      days_overdue=(AS_OF - _d(i["due_date"])).days)
                 for i in inv if i["status"] == "Open" and _d(i["due_date"]) < AS_OF - timedelta(days=90)])
    # QB07 (Finance): open receivables by ageing bucket
    buckets: dict[str, list] = {}
    for i in inv:
        if i["status"] != "Open":
            continue
        d = (AS_OF - _d(i["due_date"])).days
        b = ("0 not yet due" if d <= 0 else "1 1-30 days" if d <= 30 else "2 31-60 days" if d <= 60
             else "3 61-90 days" if d <= 90 else "4 over 90 days")
        x = buckets.setdefault(b, [0, 0.0])
        x[0] += 1
        x[1] += _f(i["amount_aed"])
    put("QB07", [dict(bucket=k, invoices=v[0], receivables_aed=round(v[1], 2)) for k, v in sorted(buckets.items())], ordered=True)
    # QB08 (Finance): margin on won lighting-control quotations
    won = [q for q in qh if q["scope"] == "Lighting control" and q["status"] == "Won"]
    v, c = sum(_f(q["total_value_aed"]) for q in won), sum(_f(q["total_cost_aed"]) for q in won)
    put("QB08", [dict(won_quotations=len(won), value_aed=round(v, 2), cost_aed=round(c, 2), margin_aed=round(v - c, 2),
                      margin_pct=round(100 * (v - c) / v, 2))])
    # QB09 (Store)
    put("QB09", [dict(warehouse_id=s["warehouse_id"], warehouse_name=s["warehouse_name"], qty_on_hand=int(s["qty_on_hand"]),
                      qty_reserved=int(s["qty_reserved"]), available=int(s["qty_on_hand"]) - int(s["qty_reserved"]))
                 for s in st if s["item_code"] == "LC-PD360-8M"])
    # QB10 (Store)
    put("QB10", [dict(item_code=s["item_code"], description=items.get(s["item_code"], {}).get("description"),
                      warehouse_id=s["warehouse_id"], qty_on_hand=int(s["qty_on_hand"]), qty_reserved=int(s["qty_reserved"]),
                      available=int(s["qty_on_hand"]) - int(s["qty_reserved"]), reorder_level=int(s["reorder_level"]))
                 for s in st if int(s["qty_on_hand"]) - int(s["qty_reserved"]) < int(s["reorder_level"])])
    # QB11 (Procurement)
    put("QB11", [dict(po_id=p["po_id"], supplier=p["supplier"], item_code=p["item_code"], qty=int(p["qty"]), order_date=p["order_date"],
                      eta_date=p["eta_date"], days_late=(AS_OF - _d(p["eta_date"])).days)
                 for p in po if p["status"] == "In transit" and _d(p["eta_date"]) < AS_OF])
    # QB12 (Procurement)
    lt = [(_d(p["received_date"]) - _d(p["order_date"])).days for p in po if p["supplier"] == "Schneider" and p["received_date"]]
    put("QB12", [dict(received_orders=len(lt), avg_lead_time_days=round(sum(lt) / len(lt), 1) if lt else None)])
    # QB13 (Estimation): five latest lighting-control lines with LC-PD360-8M
    hdr = {q["quote_id"]: q for q in qh}
    lines = [(hdr[l["quote_id"]], l) for l in ql if l["item_code"] == "LC-PD360-8M" and l["quote_id"] in hdr
             and hdr[l["quote_id"]]["scope"] == "Lighting control" and _d(hdr[l["quote_id"]]["quote_date"]) <= AS_OF]
    lines.sort(key=lambda hl: (hl[0]["quote_date"], hl[0]["quote_id"], -int(hl[1]["line_no"])), reverse=True)
    put("QB13", [dict(quote_id=h["quote_id"], revision=int(h["revision"]), project_id=h["project_id"], quote_date=h["quote_date"],
                      qty=int(l["qty"]), unit_price_aed=_f(l["unit_price_aed"])) for h, l in lines[:5]], ordered=True)
    # QB14 (Estimation)
    put("QB14", [dict(quote_id=q["quote_id"], revision=int(q["revision"]), project_id=q["project_id"],
                      project_name=proj[q["project_id"]]["project_name"], customer_id=q["customer_id"], scope=q["scope"],
                      status=q["status"], quote_date=q["quote_date"], total_value_aed=_f(q["total_value_aed"]))
                 for q in qh if proj.get(q["project_id"], {}).get("project_name", "").startswith("Saffron Heights")])
    # QB15 (Partner desk)
    mf: dict[str, list] = {}
    for m in miss:
        mf.setdefault(m["request_id"], []).append(m["missing_field"])
    put("QB15", [dict(request_id=r["request_id"], partner_id=r["partner_id"], received_at=r["received_at"], scope=r["scope"],
                      fields_missing_count=int(r["fields_missing_count"]), completeness_pct=_f(r["completeness_pct"]),
                      handled_by=r["handled_by"], missing_fields="; ".join(mf.get(r["request_id"], [])) or None)
                 for r in req if r["status"] == "Info requested"])
    # QB16 (Partner desk)
    m = [r for r in req if r["received_at"][:7] == MONTH]
    hrs = [_f(r["first_response_hours"]) for r in m if r["first_response_hours"]]
    put("QB16", [dict(requests=len(m), avg_first_reply_hours=round(sum(hrs) / len(hrs), 1) if hrs else None)])
    # QB17 (Management)
    cnt: dict[str, int] = {}
    for d in dwg:
        if d["received_date"][:7] == MONTH:
            cnt[d["status"]] = cnt.get(d["status"], 0) + 1
    put("QB17", [dict(status=k, drawings=v) for k, v in sorted(cnt.items())])
    # QB18 (Design)
    put("QB18", [dict(selection_line_id=s["selection_line_id"], source=s["source"], project_ref=s["project_ref"], level=s["level"],
                      location=s["location"], beta_model=s["beta_model"], specified_size=s["specified_size"],
                      nc=_f(s["nc"]) if s["nc"] else None, acoustic_limit=s["acoustic_limit"])
                 for s in sel if s["meets_acoustic_limit"] == "False"])
    # QB19 (Sales, own customers): sent between as-of - 90 and as-of - 76 days
    put("QB19", [dict(quote_id=q["quote_id"], revision=int(q["revision"]), project_id=q["project_id"], customer_id=q["customer_id"],
                      sent_date=q["sent_date"], expires_on=(_d(q["sent_date"]) + timedelta(days=90)).isoformat(),
                      total_value_aed=_f(q["total_value_aed"]))
                 for q in qh if q["status"] == "Sent" and q["sent_date"]
                 and AS_OF - timedelta(days=90) <= _d(q["sent_date"]) < AS_OF - timedelta(days=76) and q["customer_id"] in own])
    # QB20 (Management): order intake by month and scope, HVAC and lighting control
    mi: dict[tuple, list] = {}
    for s in so:
        if s["scope"] in ("HVAC air outlets", "Lighting control"):
            x = mi.setdefault((s["order_date"][:7], s["scope"]), [0, 0.0])
            x[0] += 1
            x[1] += _f(s["order_value_aed"])
    put("QB20", [dict(month=k[0], scope=k[1], orders=v[0], order_value_aed=round(v[1], 2)) for k, v in sorted(mi.items())], ordered=True)
    return out


def _norm(v):
    if isinstance(v, bool):
        return int(v)
    if isinstance(v, (int, float)):
        return round(float(v), 2)
    return v


def compare(got: list[dict] | None, ref: list[dict], ordered: bool = False, tol: float = 0.011) -> tuple[bool, str]:
    """Same rows (and order when ordered), numbers within tol. Returns (same, reason)."""
    if got is None:
        return False, "no answer (refused)"
    if len(got) != len(ref):
        return False, f"{len(got)} rows, reference {len(ref)}"
    keys = list(ref[0].keys()) if ref else []
    for r in got:
        if keys and set(keys) - set(r):
            return False, f"columns missing: {sorted(set(keys) - set(r))}"

    def key(r):
        return tuple(str(_norm(r[k])) for k in keys)
    g, f = ([dict(r) for r in got], [dict(r) for r in ref])
    if not ordered:
        g.sort(key=key)
        f.sort(key=key)
    for i, (a, b) in enumerate(zip(g, f)):
        for k in keys:
            x, y = _norm(a[k]), _norm(b[k])
            if isinstance(x, float) and isinstance(y, float):
                if abs(x - y) > tol:
                    return False, f"row {i + 1} {k}: {x} vs reference {y}"
            elif x != y:
                return False, f"row {i + 1} {k}: {x!r} vs reference {y!r}"
    return True, f"{len(ref)} rows equal"


if __name__ == "__main__":
    d = sys.argv[1] if len(sys.argv) > 1 else str(Path(__file__).resolve().parent.parent / "docs/beta/Beta_PRISM_Demo_Dataset_1/data")
    alt = reference_answers(d, ALT_AS_OF)
    for qid, a in reference_answers(d).items():
        print(qid, len(a["rows"]), "rows on", AS_OF, "|", len(alt[qid]["rows"]), "rows on", ALT_AS_OF,
              "(same)" if a["rows"] == alt[qid]["rows"] else "(differs)")

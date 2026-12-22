"""Quotation documents (FR-3-07): customer and internal, Excel and PDF.

The customer files carry only what a customer may see: items, quantities, printed unit prices, amounts,
the T&C allowance, a visible rounding adjustment, totals and VAT. Never cost, supplier terms, customs,
margin, approval route or status (tests search every xlsx part and every PDF stream). Every number is
written as a value, never a formula.
"""
from __future__ import annotations

import io
from decimal import Decimal

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from .pricing import customer_lines, rounded_lines

BOLD = Font(bold=True)
FLAG = PatternFill("solid", fgColor="FDECEA")
CUSTOMER_NOTE = ("Demonstration document, not a Beta Industrial offer. Quantities are partly demo defaults "
                 "(source unverified); prices follow the demo's draft commercial inputs; currency AED to be confirmed.")
INTERNAL_NOTE = ("INTERNAL. Totals are a regression of the demo's arithmetic; quantities partly demo defaults, "
                 "source unverified; commercial inputs draft. Not Beta-certified.")


def _f(x) -> float:
    return float(Decimal(x))


def _fmt(x) -> str:
    return f"{Decimal(x):,.2f}"


def _pdf_doc(buf, title):
    return SimpleDocTemplate(buf, pagesize=landscape(A4), leftMargin=12 * mm, rightMargin=12 * mm,
                             topMargin=12 * mm, bottomMargin=12 * mm, title=title, author="Beta Industrial demo",
                             creator="Beta Industrial demo", producer="Beta Industrial demo", subject="Quotation",
                             invariant=1)


def _table(data, widths=None, bold_rows=()):
    t = Table(data, colWidths=widths, repeatRows=1)
    style = [("FONT", (0, 0), (-1, 0), "Helvetica-Bold", 8), ("FONT", (0, 1), (-1, -1), "Helvetica", 8),
             ("GRID", (0, 0), (-1, -1), 0.25, colors.grey), ("BACKGROUND", (0, 0), (-1, 0), colors.whitesmoke),
             ("VALIGN", (0, 0), (-1, -1), "TOP")]
    for r in bold_rows:
        style.append(("FONT", (0, r), (-1, r), "Helvetica-Bold", 8))
    t.setStyle(TableStyle(style))
    return t


# ---------------------------------------------------------------- customer

def _customer_rows(quote):
    c = customer_lines(quote)
    rows = [[l["line_no"], l["item_code"], l["description"], l["brand"], int(l["qty"]) if l["qty"] == int(l["qty"])
             else _f(l["qty"]), l["unit_price"], l["amount"]] for l in c["lines"]]
    tail = [("T&C allowance", c["tc_allowance"]), (c["rounding_label"], c["rounding_adjustment"]),
            (f"Total ({c['currency']})", c["total"])]
    if c["vat_enabled"]:
        tail += [("VAT", c["vat"]), (f"Grand total ({c['currency']})", c["grand_total"])]
    return c, rows, tail


def _customer_header(h):
    return [("Quotation", h.get("quote_no", "")), ("Revision", h.get("revision", "")), ("Date", h.get("date", "")),
            ("Project", h.get("project", "")), ("Customer", h.get("customer", "")),
            ("Validity (days)", h.get("validity_days", "")), ("Payment terms (days)", h.get("payment_terms_days", "")),
            ("Currency", h.get("currency", "AED"))]


def customer_xlsx(quote, header) -> bytes:
    c, rows, tail = _customer_rows(quote)
    wb = Workbook()
    ws = wb.active
    ws.title = "Quotation"
    r = 1
    for k, v in _customer_header(header):
        ws.cell(r, 1, k).font = BOLD
        ws.cell(r, 2, v)
        r += 1
    r += 1
    for i, h in enumerate(["No", "Item", "Description", "Brand", "Qty", "Unit price", "Amount"], start=1):
        ws.cell(r, i, h).font = BOLD
    for row in rows:
        r += 1
        for i, v in enumerate(row, start=1):
            ws.cell(r, i, _f(v) if isinstance(v, Decimal) else v)
    for label, v in tail:
        r += 1
        ws.cell(r, 3, label).font = BOLD
        ws.cell(r, 7, _f(v)).font = BOLD
    ws.cell(r + 2, 1, CUSTOMER_NOTE)
    ws.column_dimensions["C"].width = 55
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def customer_pdf(quote, header) -> bytes:
    c, rows, tail = _customer_rows(quote)
    buf = io.BytesIO()
    st = getSampleStyleSheet()
    doc = _pdf_doc(buf, f"Quotation {header.get('quote_no', '')}")
    head = _table([[k, str(v)] for k, v in _customer_header(header)], widths=[45 * mm, 120 * mm])
    data = [["No", "Item", "Description", "Brand", "Qty", "Unit price", "Amount"]]
    data += [[str(x[0]), x[1], Paragraph(x[2], st["BodyText"]), x[3], str(x[4]), _fmt(x[5]), _fmt(x[6])] for x in rows]
    data += [["", "", label, "", "", "", _fmt(v)] for label, v in tail]
    body = _table(data, widths=[10 * mm, 32 * mm, 110 * mm, 25 * mm, 18 * mm, 28 * mm, 32 * mm],
                  bold_rows=range(len(data) - len(tail), len(data)))
    doc.build([Paragraph(f"Quotation {header.get('quote_no', '')}", st["Title"]), head, Spacer(1, 6 * mm), body,
               Spacer(1, 4 * mm), Paragraph(CUSTOMER_NOTE, st["BodyText"])])
    return buf.getvalue()


# ---------------------------------------------------------------- internal

INTERNAL_COLS = ["line_no", "item_code", "description", "origin", "qty", "unit_rate", "supplier_discount_pct",
                 "customs_pct", "landed_unit_cost", "line_cost", "margin_pct", "special_price",
                 "special_price_reason", "customer_discount_pct", "unit_price", "line_value (stored)", "below_cost"]


def _internal_rows(quote):
    stored = rounded_lines(quote["lines"], "line_value")
    out = []
    for l, v in zip(quote["lines"], stored):
        row = []
        for k in INTERNAL_COLS:
            if k == "line_value (stored)":
                row.append(v)
            elif k in ("landed_unit_cost", "line_cost", "unit_price"):
                row.append(Decimal(l[k]).quantize(Decimal("0.0001")))
            else:
                row.append(l[k])
        out.append(row)
    return out


def internal_xlsx(quote, header, route=None, quantity_sources=None, events=None) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "Costing"
    ws["A1"] = f"Internal costing - {header.get('quote_no', '')} rev {header.get('revision', '')} ({header.get('status', '')})"
    ws["A1"].font = Font(bold=True, size=12)
    ws["A2"] = INTERNAL_NOTE
    for i, h in enumerate(INTERNAL_COLS, start=1):
        ws.cell(4, i, h).font = BOLD
    for r, row in enumerate(_internal_rows(quote), start=5):
        for i, v in enumerate(row, start=1):
            ws.cell(r, i, _f(v) if isinstance(v, Decimal) else v)
            if row[-1] is True:
                ws.cell(r, i).fill = FLAG
    tt = wb.create_sheet("Totals")
    tt.cell(1, 1, "Total").font = BOLD
    tt.cell(1, 2, "Value").font = BOLD
    for r, (k, v) in enumerate(quote["totals"].items(), start=2):
        tt.cell(r, 1, k)
        tt.cell(r, 2, _f(v) if isinstance(v, Decimal) else v)
    n = len(quote["totals"]) + 3
    tt.cell(n, 1, "Overall margin = 1 - total cost / (total selling value - T&C) (costing_fields.csv)")
    for w in quote["warnings"]:
        n += 1
        tt.cell(n, 1, w).fill = FLAG
    if quantity_sources:
        qs = wb.create_sheet("Quantity sources")
        for i, h in enumerate(["item_code", "qty", "class", "label", "source"], start=1):
            qs.cell(1, i, h).font = BOLD
        for r, q in enumerate(quantity_sources, start=2):
            for i, k in enumerate(["item_code", "qty", "class", "label", "source"], start=1):
                qs.cell(r, i, q.get(k))
    ap = wb.create_sheet("Approval")
    if route:
        ap.cell(1, 1, "Fired rules").font = BOLD
        ap.cell(1, 2, ", ".join(route["fired"]))
        ap.cell(2, 1, "Deciding value-band approver").font = BOLD
        ap.cell(2, 2, f"{route['approver']} ({route['decided_by']})")
        for i, h in enumerate(["step", "role", "rule", "target hours", "status", "by", "at", "comment"], start=1):
            ap.cell(4, i, h).font = BOLD
        for r, s in enumerate(route["route"], start=5):
            for i, k in enumerate(["step", "approver", "rule_id", "target_hours", "status", "by", "at", "comment"], start=1):
                ap.cell(r, i, s.get(k))
    else:
        ap.cell(1, 1, "Not submitted for approval yet.")
    if events:
        ev = wb.create_sheet("Audit")
        keys = ["ts", "version", "user_id", "role", "action", "from_status", "to_status", "comment"]
        for i, h in enumerate(keys, start=1):
            ev.cell(1, i, h).font = BOLD
        for r, e in enumerate(events, start=2):
            for i, k in enumerate(keys, start=1):
                ev.cell(r, i, e.get(k))
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def internal_pdf(quote, header, route=None, events=None) -> bytes:
    buf = io.BytesIO()
    st = getSampleStyleSheet()
    doc = _pdf_doc(buf, f"Internal costing {header.get('quote_no', '')}")
    cols = ["No", "Item", "Qty", "Landed unit cost", "Line cost", "Unit price", "Line value", "Margin", "Flag"]
    data = [cols]
    for l, v in zip(quote["lines"], rounded_lines(quote["lines"], "line_value")):
        data.append([str(l["line_no"]), l["item_code"], str(l["qty"]), _fmt(l["landed_unit_cost"]),
                     _fmt(l["line_cost"]), _fmt(l["unit_price"]), _fmt(v),
                     "" if l["line_margin_pct"] is None else f"{l['line_margin_pct'] * 100:.2f}%",
                     ("BELOW COST " if l["below_cost"] else "") + (f"special price: {l['special_price_reason']}"
                                                                    if l["special_price"] is not None else "")])
    t = quote["totals"]
    summary = [["Total cost", _fmt(t["total_cost"])], ["Price", _fmt(t["price"])],
               ["T&C allowance", _fmt(t["tc_allowance"])], ["Total selling value", _fmt(t["total_selling_value"])],
               ["VAT", _fmt(t["vat"])], ["Grand total", _fmt(t["grand_total"])],
               ["Overall margin (excl. T&C)", f"{t['margin_pct'] * 100:.2f}%"]]
    story = [Paragraph(f"Internal costing {header.get('quote_no', '')} rev {header.get('revision', '')} "
                       f"({header.get('status', '')})", st["Title"]), Paragraph(INTERNAL_NOTE, st["BodyText"]),
             _table(data), Spacer(1, 4 * mm), _table(summary, widths=[60 * mm, 40 * mm])]
    for w in quote["warnings"]:
        story.append(Paragraph(w, st["BodyText"]))
    if route:
        story += [Spacer(1, 4 * mm), Paragraph(f"Approval: fired {', '.join(route['fired'])}; deciding approver "
                                               f"{route['approver']} ({route['decided_by']})", st["BodyText"]),
                  _table([["Step", "Role", "Rule", "Status", "By", "At", "Comment"]] +
                         [[str(s.get("step")), s["approver"], s["rule_id"], s.get("status", ""), s.get("by") or "",
                           s.get("at") or "", s.get("comment") or ""] for s in route["route"]])]
    if events:
        story += [Spacer(1, 4 * mm), _table([["Time", "Version", "User", "Role", "Action", "From", "To", "Comment"]] +
                                            [[e["ts"], str(e["version"]), e["user_id"], e["role"], e["action"],
                                              e.get("from_status") or "", e.get("to_status") or "",
                                              Paragraph(e.get("comment") or "", st["BodyText"])] for e in events])]
    doc.build(story)
    return buf.getvalue()

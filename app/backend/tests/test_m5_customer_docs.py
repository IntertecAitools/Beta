"""M5: customer rounding (decision V5) and the customer quotation files never leak internal figures."""
import io
import zipfile
from decimal import Decimal

import pytest

D = Decimal
FORBIDDEN_WORDS = ["cost", "discount", "customs", "margin", "approv", "landed", "supplier", "markup",
                   "special price reason", "net rate", "below cost", "ap-0"]


@pytest.fixture(scope="module")
def doc(repo):
    from beta_demo import pricing
    from beta_demo.quantities import sp01_quantities
    items, settings = pricing.load_items(repo), pricing.load_settings(repo)
    q = pricing.price_quote({l["item_code"]: l["qty"] for l in sp01_quantities(repo)}, items, settings)
    return q, pricing.customer_lines(q)


def test_customer_total_equals_full_precision_total_with_visible_adjustment(doc):
    q, c = doc
    assert c["total"] == D("348423.53") == q["totals"]["total_selling_value"]
    for l in c["lines"]:
        assert l["amount"] == l["qty"] * l["unit_price"]                  # qty x printed unit price, exactly
        assert l["unit_price"] == l["unit_price"].quantize(D("0.01"))
    printed = sum(l["amount"] for l in c["lines"]) + c["tc_allowance"]
    assert printed + c["rounding_adjustment"] == c["total"]
    assert c["rounding_adjustment"] != 0 and "Rounding adjustment" == c["rounding_label"]


def test_both_rounding_totals_recorded(repo, doc):
    """Decision V5: record the full-precision total, the rounded-unit-price total, and the difference.
    The earlier POC's 348,422.10 holds for its LCP/cable split 57/55; with this build's 52/58 (decision F1)
    the rounded-unit-price total is 348,422.12, difference 1.41 (independent hand calculation, M5 report)."""
    from beta_demo import pricing
    from beta_demo.quantities import sp01_quantities
    q, c = doc
    rounded = pricing.price_quote({l["item_code"]: l["qty"] for l in sp01_quantities(repo)},
                                  pricing.load_items(repo), pricing.load_settings(repo), round_unit_prices=True)
    full_total = q["totals"]["total_selling_value"]
    rounded_total = rounded["totals"]["total_selling_value"]
    assert full_total == D("348423.53")
    assert rounded_total == D("348422.12")
    assert full_total - rounded_total == D("1.41") == c["rounding_adjustment"]
    assert rounded["totals"]["total_cost"] == D("262160.00")        # cost unaffected


def test_rounding_adjustment_is_not_cost_or_margin(doc):
    q, c = doc
    assert q["totals"]["total_cost"] == D("262160.00") and q["totals"]["margin_pct"] == D("0.1500")
    assert "rounding" not in " ".join(q["totals"].keys())


# ---------------------------------------------------------------- leak tests

def xlsx_text(data: bytes) -> str:
    """Text and attribute values of every part of the xlsx package (element and attribute *names* such as
    <pageMargins> are file structure, not content, and are left out). Non-XML parts are searched raw."""
    import xml.etree.ElementTree as ET
    out = []
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        for n in z.namelist():
            raw = z.read(n)
            try:
                root = ET.fromstring(raw)
            except ET.ParseError:
                out.append(raw.decode("utf-8", "replace"))
                continue
            for el in root.iter():
                out += [el.text or "", el.tail or ""] + list(el.attrib.values())
    return "\n".join(out)


def pdf_text(data: bytes) -> str:
    """The raw file plus every stream object fully decoded (ReportLab uses ASCII85 + Flate), plus the
    extracted page text. A stream that cannot be decoded fails the test rather than being skipped."""
    from pypdf import PdfReader
    from pypdf.generic import IndirectObject, StreamObject
    reader = PdfReader(io.BytesIO(data))
    parts = [data.decode("latin-1")]
    for num in range(1, len(reader.xref_objStm) + reader.trailer["/Size"]):
        try:
            obj = reader.get_object(IndirectObject(num, 0, reader))
        except Exception:
            continue
        if isinstance(obj, StreamObject):
            parts.append(obj.get_data().decode("latin-1"))
    parts += [p.extract_text() for p in reader.pages]
    parts.append(str(reader.metadata))
    text = "\n".join(parts)
    assert "Tj" in text or "TJ" in text, "no decoded content stream found"
    return text


def leaks(text: str, q) -> list[str]:
    low = text.lower()
    found = [w for w in FORBIDDEN_WORDS if w in low]
    # internal numbers: unit costs, line costs, total cost, margin fraction
    nums = {f"{l['landed_unit_cost']:.2f}" for l in q["lines"]} | {f"{l['line_cost']:,.2f}" for l in q["lines"]}
    nums |= {"262,160", "262160", "0.15", "15%", "15.0%"}
    found += [n for n in nums if n in text]
    return found


def test_customer_xlsx_and_pdf_do_not_leak(doc):
    from beta_demo.quote_docs import customer_pdf, customer_xlsx
    q, _ = doc
    header = dict(quote_no="Q-BI-0001", revision=1, project="SP-01 sample tower", customer="Demo customer",
                  date="2026-12-18", validity_days=30, payment_terms_days=90, currency="AED", status="Approved")
    x = customer_xlsx(q, header)
    p = customer_pdf(q, header)
    assert leaks(xlsx_text(x), q) == []
    assert leaks(pdf_text(p), q) == []
    assert "348,423.53" in pdf_text(p) or "348423.53" in pdf_text(p)
    assert "Rounding adjustment" in xlsx_text(x)


def test_internal_files_do_contain_cost_and_margin(doc):
    from beta_demo.quote_docs import internal_xlsx
    q, _ = doc
    text = xlsx_text(internal_xlsx(q, dict(quote_no="Q-BI-0001", revision=1, status="Draft"), route=None))
    assert "cost" in text.lower() and "margin" in text.lower()


def test_customer_and_internal_xlsx_have_plain_numbers(doc):
    from openpyxl import load_workbook
    from beta_demo.quote_docs import customer_xlsx, internal_xlsx
    q, _ = doc
    h = dict(quote_no="Q", revision=1, project="P", customer="C", date="d", validity_days=30,
             payment_terms_days=90, currency="AED", status="Draft")
    for data in (customer_xlsx(q, h), internal_xlsx(q, h, route=None)):
        wb = load_workbook(io.BytesIO(data))
        for ws in wb.worksheets:
            for row in ws.iter_rows():
                for c in row:
                    assert c.data_type != "f", f"{ws.title}!{c.coordinate}"
    wb = load_workbook(io.BytesIO(customer_xlsx(q, h)))
    vals = [c.value for r in wb.active.iter_rows() for c in r]
    assert 348423.53 in vals


def test_leak_scan_detects_internal_figures(doc):
    """Control: the same scan on the internal files must find cost and margin, so a clean customer result
    means the figures are absent, not that the decoder failed."""
    from beta_demo.quote_docs import internal_pdf, internal_xlsx
    q, _ = doc
    h = dict(quote_no="Q", revision=1, status="Draft")
    assert {"cost", "margin"} <= set(leaks(pdf_text(internal_pdf(q, h)), q))
    assert {"cost", "margin"} <= set(leaks(xlsx_text(internal_xlsx(q, h)), q))
    assert "134,662.50" in pdf_text(internal_pdf(q, h))          # PD line cost 513 x 262.50


# ---------------------------------------------------------------- close-out 3: negative rounding adjustment

def test_negative_rounding_adjustment_at_10pct(repo):
    """At 10% the printed 2-dp unit prices add up to MORE than the full-precision total:
    331,290.84 printed vs 331,288.89, so the adjustment is -1.95 (independent hand calculation)."""
    from beta_demo import pricing
    from beta_demo.quantities import sp01_quantities
    q = pricing.price_quote({l["item_code"]: l["qty"] for l in sp01_quantities(repo)}, pricing.load_items(repo),
                            pricing.load_settings(repo), margin=D("0.10"))
    c = pricing.customer_lines(q)
    printed = sum(l["amount"] for l in c["lines"]) + c["tc_allowance"]
    assert q["totals"]["total_selling_value"] == c["total"] == D("331288.89")
    assert printed == D("331290.84")
    assert c["rounding_adjustment"] == D("-1.95")
    assert printed + c["rounding_adjustment"] == c["total"]
    assert q["totals"]["total_cost"] == D("262160.00")


def test_negative_rounding_adjustment_prints_in_customer_xlsx_and_pdf(client):
    from openpyxl import load_workbook
    from pypdf import PdfReader
    from conftest import as_user
    est, gm = as_user(client, "Estimator"), as_user(client, "GM Sales")
    base = client.get("/api/uc3/sp01").json()
    lines = [dict(item_code=l["item_code"], qty=l["qty"]) for l in base["input_lines"]]
    q = client.post("/api/uc3/quotes", headers=est, json={"lines": lines, "margin_pct": "0.10"}).json()
    assert q["view"]["totals"]["total_selling_value"] == "331288.89"
    assert client.post(f"/api/uc3/quotes/{q['id']}/submit", headers=est).status_code == 200
    assert client.post(f"/api/uc3/quotes/{q['id']}/decision", headers=gm,
                       json={"decision": "approve", "comment": "ok"}).json()["status"] == "Approved"

    # Excel: the adjustment is the number -1.95; lines + T&C + adjustment = printed total 331,288.89
    wb = load_workbook(io.BytesIO(client.get(f"/api/uc3/quotes/{q['id']}/customer.xlsx", headers=est).content))
    ws = wb.active
    tail = {ws.cell(r, 3).value: ws.cell(r, 7).value for r in range(1, ws.max_row + 1)
            if ws.cell(r, 3).value in ("T&C allowance", "Rounding adjustment", "Total (AED)")}
    assert tail["Rounding adjustment"] == -1.95 and isinstance(tail["Rounding adjustment"], float)
    assert tail["Total (AED)"] == 331288.89
    amounts = [ws.cell(r, 7).value for r in range(1, ws.max_row + 1) if isinstance(ws.cell(r, 1).value, int)]
    assert len(amounts) == 7
    assert round(sum(D(str(a)) for a in amounts) + D(str(tail["T&C allowance"])), 2) == D("331290.84")
    assert round(sum(D(str(a)) for a in amounts) + D(str(tail["T&C allowance"])) + D("-1.95"), 2) == D("331288.89")

    # PDF: the adjustment line reads -1.95 (minus sign kept); the total reads 331,288.89
    text = "\n".join(p.extract_text() for p in PdfReader(io.BytesIO(
        client.get(f"/api/uc3/quotes/{q['id']}/customer.pdf", headers=est).content)).pages)
    adj = [l for l in text.splitlines() if "Rounding adjustment" in l]
    assert adj and adj[0].split()[-1] == "-1.95", adj
    tot = [l for l in text.splitlines() if "Total (AED)" in l]
    assert tot and tot[0].split()[-1] == "331,288.89", tot
    assert "331,290.84" not in text

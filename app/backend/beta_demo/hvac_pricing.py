"""FR-3-09 (Should): price HVAC outlet selections from UC1B schedule mode with the manufactured item list.

Ported from uc3_data@f3415b4/hvac_pricing.py (DECISIONS.md P-08). Changes: rows come from a UC1B schedule
(Beta model and final size per line); pricing through this app's pricing.price_quote (manufactured items cost
their standard cost, margin on price, no T&C allowance). Matching is exact and never guessed: a schedule line
matches a manufactured item when its Beta model equals the item's model_code and its size equals the item's
size, and the item is sold per each (EA). Everything else is listed with its reason. Every manufactured price in
erp_item_master.csv is synthetic, so every price here is labelled SYNTHETIC.
"""
from __future__ import annotations

from decimal import Decimal

from .pricing import price_quote

PRICE_LABEL = "SYNTHETIC price (manufactured item list prices are synthetic; Beta's prices outstanding)"


def _index(items: dict) -> dict:
    out = {}
    for it in items.values():
        if it.get("division") == "Manufacture":
            out.setdefault((str(it.get("model_code") or "").strip(), str(it.get("size") or "").strip()), []).append(it)
    return out


def price_outlet_rows(rows: list[dict], items: dict, settings: dict, provenance: str) -> dict:
    """rows: [{"level", "ref", "model", "size", "qty", "verified"}]."""
    idx = _index(items)
    models = {m for (m, _) in idx}
    qty: dict[str, Decimal] = {}
    matched_rows, unmatched = 0, []
    for r in rows:
        model, size = str(r.get("model") or "").strip(), str(r.get("size") or "").strip()
        hits = idx.get((model, size), [])
        if len(hits) == 1 and str(hits[0].get("uom")).upper() == "EA":
            code = hits[0]["item_code"]
            qty[code] = qty.get(code, Decimal(0)) + Decimal(str(r.get("qty") or 1))
            matched_rows += 1
            continue
        if not model:
            reason = "no Beta model on this line"
        elif hits and str(hits[0].get("uom")).upper() != "EA":
            reason = f"item {hits[0]['item_code']} is sold {hits[0].get('size')} ({hits[0].get('uom')}): quantity conversion not defined"
        elif len(hits) > 1:
            reason = f"{len(hits)} manufactured items match: not chosen"
        elif model in models:
            sizes = sorted({s for (m, s) in idx if m == model})
            reason = (f"model {model} is sold {', '.join(sizes)}: quantity conversion not defined"
                      if sizes and all(s.startswith("per ") for s in sizes)
                      else f"no manufactured item {model} {size} (sizes: {', '.join(sizes)})")
        else:
            reason = f"'{model}' is not a manufactured item model code"
        unmatched.append(dict(level=r.get("level"), ref=r.get("ref"), model=model, size=size, qty=r.get("qty"),
                              reason=reason))
    matched = [dict(item_code=c, qty=q, price_source=items[c].get("price_source")) for c, q in qty.items()]
    quote = price_quote(qty, items, settings, tc_allowance=Decimal(0)) if qty else None
    return dict(matched=matched, matched_lines=matched_rows, unmatched=unmatched, quote=quote, price_label=PRICE_LABEL,
                data_class=f"{provenance} quantities; SYNTHETIC prices")


def rows_from_schedule(doc: dict) -> list[dict]:
    """Lines of a UC1B schedule (view) as pricing rows: the final size, flagged when it is unverified."""
    out = []
    for L in doc.get("lines", []):
        out.append(dict(level=L.get("level"), ref=L.get("ref"), model=L.get("beta_model"),
                        size=L.get("final_size") or L.get("specified_size"), qty=L.get("qty") or 1,
                        verified=bool(L.get("final_size_verified"))))
    return out

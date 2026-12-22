"""FR-3-09: price HVAC outlet-schedule lines (uc2.outlet_schedule) from the manufactured item list.

Mapping uses only repository data: a schedule row matches a manufactured item of data/erp_item_master.csv when the
row's Beta model equals the item's ``model_code`` and its size equals the item's ``size`` exactly, and the item is
sold per each (EA). Rows are summed per item code, then priced by the existing engine (pricing.price_quote, unchanged:
manufactured items cost their std cost, margin on price). Nothing else is matched:
* a catalogue name that is not an item model code (for example the stand-in "Grilles and registers|0 deg|Supply" or
  the combined "4WSAD-4WRAD") is flagged;
* a different spelling (EAL-2 / EAL2) is flagged, not normalised;
* items priced per metre or per m2 are flagged: the quantity conversion is not defined by Beta.
Every manufactured item's price_source is "synthetic", so every price is labelled SYNTHETIC. No T&C allowance is
added here (that is a quotation-level decision).
"""
from __future__ import annotations

from decimal import Decimal

from pricing import price_quote
from rules import load_items, load_rules

PRICE_LABEL = "SYNTHETIC price (manufactured item list prices are synthetic; Beta's prices outstanding)"


def _index(items: dict) -> dict:
    out = {}
    for code, it in items.items():
        if it.get("division") == "Manufacture":
            out.setdefault((str(it.get("model_code") or "").strip(), str(it.get("size") or "").strip()), []).append(it)
    return out


def price_outlet_schedule(schedule: dict, items: dict | None = None, rules: list | None = None) -> dict:
    items = load_items() if items is None else items
    rules = load_rules() if rules is None else rules
    idx = _index(items)
    models = {m for (m, _) in idx}
    qty: dict[str, Decimal] = {}
    unmatched = []
    for r in schedule.get("rows", []):
        model, size = str(r["model"]).strip(), str(r["size"]).strip()
        hits = idx.get((model, size), [])
        if len(hits) == 1 and str(hits[0].get("uom")).upper() == "EA":
            code = hits[0]["item_code"]
            qty[code] = qty.get(code, Decimal(0)) + Decimal(int(r["qty"]))
            continue
        if hits and str(hits[0].get("uom")).upper() != "EA":
            reason = f"item {hits[0]['item_code']} is sold per {hits[0].get('size')} ({hits[0].get('uom')}): " \
                     "quantity conversion not defined"
        elif len(hits) > 1:
            reason = f"{len(hits)} manufactured items match: not chosen"
        elif model in models:
            per = [it for (m, s), its in idx.items() if m == model for it in its]
            unit = {str(i.get("size")) for i in per}
            reason = (f"model {model} is sold per {', '.join(sorted(unit))}: quantity conversion not defined"
                      if unit and all(u.startswith("per ") for u in unit)
                      else f"no manufactured item {model} {size} (sizes: {', '.join(sorted(unit))})")
        else:
            reason = f"'{model}' is not a manufactured item model code"
        unmatched.append({"level": r.get("level"), "apartment_type": r.get("apartment_type"), "model": model,
                          "size": size, "qty": r["qty"], "reason": reason})
    matched = [{"item_code": c, "qty": q, "price_source": items[c].get("price_source")} for c, q in qty.items()]
    quote = price_quote(qty, items, rules, tc_allowance=Decimal(0)) if qty else None
    return {"matched": matched, "unmatched": unmatched, "quote": quote, "price_label": PRICE_LABEL,
            "data_class": f"{schedule.get('provenance', 'UNVERIFIED')} quantities; SYNTHETIC prices"}

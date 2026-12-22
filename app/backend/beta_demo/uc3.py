"""UC3 costing API (M5). Quotation workflow and approval are added in M6 (uc3_quotes.py)."""
from __future__ import annotations

from decimal import Decimal
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from . import pricing
from .quantities import QuantityMismatch, sensitivity_note, sp01_quantities
from .repository import DataRepository
from .whatif import what_if

REGRESSION_LABEL = ("348,423.53 at 15% and 331,288.89 at 10% are a regression of the demo's arithmetic; quantities "
                    "partly demo defaults, source unverified; commercial inputs draft.")
NOT_BUILT = ["FR-3-03 related items from Beta's ratios: not built; Beta's ratios are not in any file. Push buttons, "
             "frames, LCP and cable use demo default quantities, source unverified.",
             "FR-3-08 ERP write-back: out of scope (simulated approval only)."]


def jsonable(x: Any) -> Any:
    if isinstance(x, Decimal):
        return str(x)
    if isinstance(x, dict):
        return {k: jsonable(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [jsonable(v) for v in x]
    return x


class Uc3Service:
    def __init__(self, repo: DataRepository):
        self.repo = repo
        self.items_override: dict | None = None     # tests replace the item master to simulate a price change

    def items(self) -> dict:
        return self.items_override if self.items_override is not None else pricing.load_items(self.repo)

    def settings(self) -> dict:
        return pricing.load_settings(self.repo)

    def sp01(self) -> dict:
        lines = sp01_quantities(self.repo)
        q = pricing.price_quote([dict(item_code=l["item_code"], qty=l["qty"]) for l in lines], self.items(),
                                self.settings())
        return dict(input_lines=lines, sensitivity_note=sensitivity_note(self.repo), regression_label=REGRESSION_LABEL,
                    not_built=NOT_BUILT, **self.view(q))

    def price(self, lines, margin=None, tc_allowance=None, vat_enabled=None, markup=None) -> dict:
        return pricing.price_quote(lines, self.items(), self.settings(), margin=margin, tc_allowance=tc_allowance,
                                   vat_enabled=vat_enabled, markup=markup)

    def view(self, q: dict) -> dict:
        stored = pricing.rounded_lines(q["lines"], "line_value") if q["lines"] else []
        lines = [dict(l, stored_line_value=v) for l, v in zip(q["lines"], stored)]
        return jsonable(dict(lines=lines, totals=q["totals"], warnings=q["warnings"],
                             below_cost_lines=q["below_cost_lines"], zero_qty_lines=q["zero_qty_lines"],
                             customer_preview=pricing.customer_lines(q)))

    def customers(self) -> list[dict]:
        return [dict(customer_id=r["customer_id"], customer_name=r["customer_name"], country=r["country"],
                     credit_limit_aed=r["credit_limit_aed"], payment_terms_days=r["payment_terms_days"],
                     **{"class": "synthetic"}) for r in self.repo.rows("customer")]


class PriceIn(BaseModel):
    lines: list[dict]
    margin_pct: str | float | None = None
    markup_pct: str | float | None = None
    pricing_basis: str | None = None           # "margin" or "markup": which value prices the quote
    tc_allowance: str | float | None = None
    vat_enabled: bool | None = None


class WhatIfIn(PriceIn):
    scenario_margin_pct: str | float | None = None
    supplier_discount_pct: str | float | None = None
    swaps: dict[str, str] | None = None
    markup_pct: str | float | None = None


def _422(e: pricing.PricingInputError):
    raise HTTPException(422, dict(message="Invalid pricing input", errors=e.errors))


def router(service: Uc3Service, current_user) -> APIRouter:
    r = APIRouter(prefix="/api/uc3")

    @r.get("/sp01")
    def sp01():
        try:
            return service.sp01()
        except QuantityMismatch as e:
            raise HTTPException(409, str(e))

    @r.get("/settings")
    def settings():
        return dict(settings=jsonable(service.settings()), rows=service.repo.rows("costing_settings"),
                    not_built=NOT_BUILT)

    @r.get("/customers")
    def customers():
        return service.customers()

    @r.get("/items")
    def items():
        return [dict(item_code=c, description=i["description"], brand=i["brand"], origin=i["origin"],
                     price_source=i["price_source"]) for c, i in service.items().items() if i["active"] == "True"]

    @r.post("/price")
    def price(body: PriceIn, user: dict = Depends(current_user)):
        try:
            return service.view(service.price(body.lines, body.margin_pct, body.tc_allowance, body.vat_enabled,
                                              markup=pricing.applied_markup(body.pricing_basis, body.markup_pct)))
        except pricing.PricingInputError as e:
            _422(e)

    @r.post("/whatif")
    def whatif(body: WhatIfIn, user: dict = Depends(current_user)):
        kw = {}
        if body.margin_pct is not None:
            kw["margin"] = body.margin_pct
        if body.tc_allowance is not None:
            kw["tc_allowance"] = body.tc_allowance
        try:
            w = what_if(body.lines, service.items(), service.settings(), margin=body.scenario_margin_pct,
                        supplier_discount=body.supplier_discount_pct, swaps=body.swaps, markup=body.markup_pct, **kw)
        except pricing.PricingInputError as e:
            _422(e)
        return dict(base=service.view(w["base"]), scenario=service.view(w["scenario"]), delta=jsonable(w["delta"]),
                    label="What-if only: nothing is saved. Markup, if used, is a scenario (price = cost x (1 + markup)).")
    return r

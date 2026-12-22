"""PDF drawings read by Claude on Amazon Bedrock (InvokeModel, the PDF sent as a document: scanned or CAD-exported).

The model returns the title block (drawing number, level), the legend and a count per legend code. Its counts are
never used as they come: the file waits as "needs_review" until a person checks and confirms them (Drawing take-off).
Settings are the same as the ERP assistant's (.env: AWS_REGION, keys, BEDROCK_MODEL_ID); nothing is logged or shown.
"""
from __future__ import annotations

import base64
import json
import re
import urllib.parse
from pathlib import Path

from .bedrock import Bedrock, BedrockError, signed_request

PROMPT = """This PDF is one MEP drawing (for example a lighting and lighting-control layout).
Return ONLY a JSON object, no other text:
{"drawing_no": string or null, "level": string or null,
 "legend": [{"code": string, "description": string}],
 "counts": [{"code": string, "count": integer, "note": string}]}
Rules:
- drawing_no and level exactly as written in the title block; null if not shown.
- legend: every row of the drawing's legend or symbol table, code as printed.
- counts: for each legend code, how many of that symbol appear on the plan. Do not count the legend itself.
- Use only codes that are in the legend. If a count is uncertain, give your best count and say why in note."""

LEGEND_PROMPT = """The first attachment is an MEP drawing (PDF). The second is a sharp picture of its legend table alone.
Return ONLY a JSON object, no other text:
{"drawing_no": string or null, "level": string or null,
 "legend": [{"code": string, "description": string}]}
Rules:
- drawing_no and level exactly as written in the drawing's title block; null if not shown.
- legend: read from the legend picture, one entry per table row, top to bottom, in order, skipping the header row.
  The legend picture has %d ruled rows including any header row. Copy each code exactly, letter by letter."""

MAX_PDF_BYTES = 30 * 1024 * 1024


class PdfVision:
    def __init__(self, bedrock: Bedrock | None = None):
        self.bedrock = bedrock or Bedrock()

    def available(self) -> bool:
        return bool(self.bedrock.s)

    def _call(self, content: list) -> str:
        body = {"anthropic_version": "bedrock-2023-05-31", "max_tokens": 4000,
                "messages": [{"role": "user", "content": content}]}
        s = self.bedrock.s
        path_ = f"/model/{urllib.parse.quote(s['BEDROCK_MODEL_ID'], safe='')}/invoke"
        host = f"bedrock-runtime.{s['AWS_REGION']}.amazonaws.com"
        out = self.bedrock.transport(signed_request(s, "POST", host, path_, json.dumps(body).encode()))
        return "".join(c.get("text", "") for c in out.get("content", []) if c.get("type") == "text")

    def read_legend(self, path: Path, legend_png: bytes, rows: int) -> dict:
        """Only the words: title block and legend rows in order. Counting is done from the drawing's geometry."""
        data = Path(path).read_bytes()
        if len(data) > MAX_PDF_BYTES:
            raise BedrockError("The PDF is larger than the AI reader accepts (30 MB).")
        return parse(self._call([
            {"type": "document", "source": {"type": "base64", "media_type": "application/pdf",
                                             "data": base64.b64encode(data).decode()}},
            {"type": "image", "source": {"type": "base64", "media_type": "image/png",
                                          "data": base64.b64encode(legend_png).decode()}},
            {"type": "text", "text": LEGEND_PROMPT % rows}]))

    def read(self, path: Path) -> dict:
        data = Path(path).read_bytes()
        if len(data) > MAX_PDF_BYTES:
            raise BedrockError("The PDF is larger than the AI reader accepts (30 MB).")
        body = {"anthropic_version": "bedrock-2023-05-31", "max_tokens": 4000,
                "messages": [{"role": "user", "content": [
                    {"type": "document", "source": {"type": "base64", "media_type": "application/pdf",
                                                     "data": base64.b64encode(data).decode()}},
                    {"type": "text", "text": PROMPT}]}]}
        s = self.bedrock.s
        path_ = f"/model/{urllib.parse.quote(s['BEDROCK_MODEL_ID'], safe='')}/invoke"
        host = f"bedrock-runtime.{s['AWS_REGION']}.amazonaws.com"
        out = self.bedrock.transport(signed_request(s, "POST", host, path_, json.dumps(body).encode()))
        text = "".join(c.get("text", "") for c in out.get("content", []) if c.get("type") == "text")
        return parse(text)


def parse(text: str) -> dict:
    m = re.search(r"\{.*\}", text, re.S)
    if not m:
        raise BedrockError("The AI reader did not return a result for this drawing.")
    d = json.loads(m.group(0))
    legend = [dict(code=str(x.get("code", "")).strip(), description=str(x.get("description", "")).strip())
              for x in d.get("legend") or [] if str(x.get("code", "")).strip()]
    codes = {x["code"] for x in legend}
    counts = []
    for x in d.get("counts") or []:
        code = str(x.get("code", "")).strip()
        if code in codes:
            try:
                n = max(0, int(x.get("count") or 0))
            except (TypeError, ValueError):
                n = 0
            counts.append(dict(code=code, count=n, note=str(x.get("note") or "").strip()))
    return dict(drawing_no=(d.get("drawing_no") or None), level=(d.get("level") or None), legend=legend, counts=counts)

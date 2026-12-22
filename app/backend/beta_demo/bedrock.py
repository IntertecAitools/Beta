"""Amazon Bedrock client (Converse API), standard library only: AWS Signature V4 signing and urllib.

Settings come from the environment (run.py loads the untracked .env): AWS_REGION, AWS_ACCESS_KEY_ID,
AWS_SECRET_ACCESS_KEY, optional AWS_SESSION_TOKEN, BEDROCK_MODEL_ID. Keys are never returned, logged or shown.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import hmac
import json
import os
import urllib.error
import urllib.parse
import urllib.request


def settings() -> dict | None:
    s = {k: os.environ.get(k, "").strip() for k in
         ("AWS_REGION", "AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY", "AWS_SESSION_TOKEN", "BEDROCK_MODEL_ID")}
    if not all(s[k] for k in ("AWS_REGION", "AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY", "BEDROCK_MODEL_ID")):
        return None
    return s


def _hmac(key: bytes, msg: str) -> bytes:
    return hmac.new(key, msg.encode(), hashlib.sha256).digest()


def signed_request(s: dict, method: str, host: str, path: str, body: bytes, service: str = "bedrock",
                   now: dt.datetime | None = None) -> urllib.request.Request:
    now = now or dt.datetime.now(dt.timezone.utc)
    amz, day = now.strftime("%Y%m%dT%H%M%SZ"), now.strftime("%Y%m%d")
    headers = {"host": host, "x-amz-date": amz, "content-type": "application/json",
               "x-amz-content-sha256": hashlib.sha256(body).hexdigest()}
    if s.get("AWS_SESSION_TOKEN"):
        headers["x-amz-security-token"] = s["AWS_SESSION_TOKEN"]
    canon_path = "/".join(urllib.parse.quote(urllib.parse.unquote(p), safe="-_.~") for p in path.split("/"))
    names = sorted(headers)
    canonical = "\n".join([method, canon_path, "", "".join(f"{k}:{headers[k]}\n" for k in names), ";".join(names),
                           headers["x-amz-content-sha256"]])
    scope = f"{day}/{s['AWS_REGION']}/{service}/aws4_request"
    to_sign = "\n".join(["AWS4-HMAC-SHA256", amz, scope, hashlib.sha256(canonical.encode()).hexdigest()])
    key = _hmac(_hmac(_hmac(_hmac(("AWS4" + s["AWS_SECRET_ACCESS_KEY"]).encode(), day), s["AWS_REGION"]), service),
                "aws4_request")
    sig = hmac.new(key, to_sign.encode(), hashlib.sha256).hexdigest()
    headers["authorization"] = (f"AWS4-HMAC-SHA256 Credential={s['AWS_ACCESS_KEY_ID']}/{scope}, "
                                f"SignedHeaders={';'.join(names)}, Signature={sig}")
    return urllib.request.Request(f"https://{host}{path}", data=body or None, method=method, headers=headers)


class BedrockError(RuntimeError):
    pass


class Bedrock:
    """converse(...) posts to bedrock-runtime /model/{id}/converse. `transport(req) -> dict` can be replaced in tests."""

    def __init__(self, s: dict | None = None, transport=None):
        self.s = s or settings()
        self.transport = transport or self._send

    @property
    def model(self) -> str | None:
        return self.s["BEDROCK_MODEL_ID"] if self.s else None

    @staticmethod
    def _send(req: urllib.request.Request) -> dict:
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                return json.loads(r.read().decode())
        except urllib.error.HTTPError as e:
            raise BedrockError(f"Bedrock {e.code}: {e.read().decode()[:300]}") from None

    def converse(self, messages: list, system: str, tools: list | None = None, max_tokens: int = 2000) -> dict:
        if not self.s:
            raise BedrockError("Bedrock is not configured")
        body = {"messages": messages, "system": [{"text": system}],
                "inferenceConfig": {"maxTokens": max_tokens}}  # newer Claude models refuse temperature
        if tools:
            body["toolConfig"] = {"tools": [{"toolSpec": t} for t in tools]}
        path = f"/model/{urllib.parse.quote(self.s['BEDROCK_MODEL_ID'], safe='')}/converse"
        host = f"bedrock-runtime.{self.s['AWS_REGION']}.amazonaws.com"
        return self.transport(signed_request(self.s, "POST", host, path, json.dumps(body).encode()))

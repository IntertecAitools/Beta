"""Minimal S3 client for the Ozone S3 gateway on 127.0.0.1:9878 (path-style, AWS SigV4), standard library only.

The local Ozone runs with security off: it checks that requests are SigV4-signed but not who signed them, so the
access key here is a fixed label and there is no secret to keep.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import hmac
import urllib.parse
import urllib.request

ENDPOINT = "http://127.0.0.1:9878"
REGION = "us-east-1"
ACCESS = "beta-loader"
SECRET = "unused-security-off"


def _sign(key: bytes, msg: str) -> bytes:
    return hmac.new(key, msg.encode(), hashlib.sha256).digest()


def request(method: str, path: str, body: bytes = b"", query: dict | None = None) -> bytes:
    u = urllib.parse.urlsplit(ENDPOINT)
    now = dt.datetime.now(dt.timezone.utc)
    amz, day = now.strftime("%Y%m%dT%H%M%SZ"), now.strftime("%Y%m%d")
    payload = hashlib.sha256(body).hexdigest()
    path = urllib.parse.quote(path, safe="/-_.~")
    qs = "&".join(f"{urllib.parse.quote(k, safe='-_.~')}={urllib.parse.quote(str(v), safe='-_.~')}"
                  for k, v in sorted((query or {}).items()))
    headers = {"host": u.netloc, "x-amz-content-sha256": payload, "x-amz-date": amz}
    signed = ";".join(sorted(headers))
    canon = "\n".join([method, path, qs, "".join(f"{k}:{headers[k]}\n" for k in sorted(headers)), signed, payload])
    scope = f"{day}/{REGION}/s3/aws4_request"
    to_sign = "\n".join(["AWS4-HMAC-SHA256", amz, scope, hashlib.sha256(canon.encode()).hexdigest()])
    k = _sign(_sign(_sign(_sign(("AWS4" + SECRET).encode(), day), REGION), "s3"), "aws4_request")
    sig = hmac.new(k, to_sign.encode(), hashlib.sha256).hexdigest()
    headers["Authorization"] = f"AWS4-HMAC-SHA256 Credential={ACCESS}/{scope}, SignedHeaders={signed}, Signature={sig}"
    req = urllib.request.Request(ENDPOINT + path + (f"?{qs}" if qs else ""), data=body if method == "PUT" else None,
                                 method=method, headers={k: v for k, v in headers.items() if k != "host"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()


def put(bucket: str, key: str, data: bytes) -> None:
    request("PUT", f"/{bucket}/{key}", data)


def delete(bucket: str, key: str) -> None:
    request("DELETE", f"/{bucket}/{key}")


def list_keys(bucket: str, prefix: str) -> list[str]:
    import re
    xml = request("GET", f"/{bucket}", query={"list-type": "2", "prefix": prefix, "max-keys": "1000"}).decode()
    return re.findall(r"<Key>(.*?)</Key>", xml)

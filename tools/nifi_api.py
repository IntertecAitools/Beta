"""Small client for the local NiFi REST API (https://localhost:8443/nifi-api), standard library only.

NiFi runs with its own self-signed certificate on this machine, so certificate checks are switched off for
this local address only. The single-user password is read from the beta-nifi container's environment at run time; it is never
printed or stored.
"""
from __future__ import annotations

import json
import ssl
import subprocess
import urllib.error
import urllib.parse
import urllib.request

BASE = "https://localhost:8443/nifi-api"   # NiFi checks SNI: its certificate is issued to localhost
_CTX = ssl.create_default_context()
_CTX.check_hostname = False
_CTX.verify_mode = ssl.CERT_NONE        # local self-signed certificate, localhost only


class Nifi:
    def __init__(self):
        self.token = None

    def login(self) -> None:
        env = lambda k: subprocess.run(["docker", "exec", __import__("os").environ.get("BETA_STACK_PREFIX", "beta") + "-nifi", "printenv", k], capture_output=True,  # noqa: E731
                                       text=True, check=True).stdout.strip()
        body = urllib.parse.urlencode(dict(username=env("SINGLE_USER_CREDENTIALS_USERNAME"),
                                           password=env("SINGLE_USER_CREDENTIALS_PASSWORD"))).encode()
        req = urllib.request.Request(BASE + "/access/token", data=body, method="POST",
                                     headers={"Content-Type": "application/x-www-form-urlencoded"})
        with urllib.request.urlopen(req, context=_CTX, timeout=60) as r:
            self.token = r.read().decode()

    def call(self, method: str, path: str, body=None):
        req = urllib.request.Request(BASE + path, data=None if body is None else json.dumps(body).encode(), method=method,
                                     headers={"Authorization": f"Bearer {self.token}", "Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, context=_CTX, timeout=120) as r:
                txt = r.read().decode()
                return json.loads(txt) if txt.strip().startswith(("{", "[")) else txt
        except urllib.error.HTTPError as e:
            raise RuntimeError(f"{method} {path}: {e.code} {e.read().decode()[:400]}") from None

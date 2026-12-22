"""Sign-in with a username and password for the platform admin.

The password is never stored in the repository: only a salted PBKDF2 hash, in BETA_ADMIN_PASSWORD_HASH in the
untracked .env (set it with tools/set_admin_password.py). The other roles are reached from the platform admin's
user switcher, as before."""
from __future__ import annotations

import hashlib
import hmac
import os
import secrets

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from .users import PLATFORM_ADMIN_ID

ADMIN_USERNAME = "admin"
ITERATIONS = 240_000


def hash_password(password: str, salt: str | None = None, iterations: int = ITERATIONS) -> str:
    salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), iterations).hex()
    return f"pbkdf2_sha256${iterations}${salt}${digest}"


def check_password(password: str, stored: str) -> bool:
    try:
        algo, iterations, salt, digest = stored.split("$")
    except ValueError:
        return False
    if algo != "pbkdf2_sha256":
        return False
    return hmac.compare_digest(hash_password(password, salt, int(iterations)).split("$")[3], digest)


class LoginIn(BaseModel):
    username: str
    password: str


def router(db) -> APIRouter:
    r = APIRouter()

    @r.post("/api/login")
    def login(body: LoginIn):
        stored = os.environ.get("BETA_ADMIN_PASSWORD_HASH", "")
        if not stored:
            raise HTTPException(503, "Sign-in is not set up on this server yet.")
        if body.username.strip().lower() != ADMIN_USERNAME or not check_password(body.password, stored):
            db.audit(None, "login_failed", "user", body.username.strip()[:40])
            raise HTTPException(401, "The username or password is not correct.")
        u = db.user(PLATFORM_ADMIN_ID)
        db.audit(u, "login", "user", u["id"])
        return u

    return r

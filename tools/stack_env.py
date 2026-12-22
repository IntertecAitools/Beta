"""Fill the secrets Beta's platform needs (deploy/docker-compose.yml) into the untracked .env.

Only missing keys are added; existing values are kept. Nothing is printed except the key names, so no secret
appears on screen or in a log. Read a value privately with: findstr NIFI_PASSWORD .env

Usage: python -I tools/stack_env.py
"""
import secrets
from pathlib import Path

ENV = Path(__file__).resolve().parents[1] / ".env"
KEYS = {
    "BETA_S3_ACCESS_KEY": lambda: "beta",
    "BETA_S3_SECRET_KEY": lambda: secrets.token_urlsafe(24),
    "NIFI_PASSWORD": lambda: secrets.token_urlsafe(18),        # NiFi needs at least 12 characters
    "SUPERSET_ADMIN_PASSWORD": lambda: secrets.token_urlsafe(18),
    "SUPERSET_SECRET_KEY": lambda: secrets.token_urlsafe(42),
    "ODOO_DB_PASSWORD": lambda: secrets.token_urlsafe(24),
}


def main():
    text = ENV.read_text(encoding="utf-8") if ENV.exists() else ""
    have = {l.split("=", 1)[0].strip() for l in text.splitlines() if "=" in l and not l.lstrip().startswith("#")}
    add = [k for k in KEYS if k not in have]
    if add:
        lines = ([""] if text and not text.endswith("\n") else []) + [f"{k}={KEYS[k]()}" for k in add]
        with ENV.open("a", encoding="utf-8", newline="\n") as f:
            f.write("\n".join(lines) + "\n")
    print("added: " + (", ".join(add) if add else "nothing (all set)"))


if __name__ == "__main__":
    main()

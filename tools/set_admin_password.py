"""Set the platform admin's sign-in password (username: admin).

Writes only a salted hash, BETA_ADMIN_PASSWORD_HASH, into the untracked .env next to run.py. The password itself
is never written anywhere. Usage: python -I tools/set_admin_password.py   (asks for the password)"""
from __future__ import annotations

import getpass
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "app" / "backend"))
from beta_demo.auth import hash_password  # noqa: E402

KEY = "BETA_ADMIN_PASSWORD_HASH"


def main() -> None:
    pw = sys.stdin.readline().rstrip("\n") if not sys.stdin.isatty() else getpass.getpass("New admin password: ")
    if len(pw) < 8:
        sys.exit("Use at least 8 characters.")
    env = ROOT / ".env"
    lines = [l for l in env.read_text(encoding="utf-8").splitlines() if not l.startswith(KEY + "=")] if env.exists() else []
    lines.append(f"{KEY}={hash_password(pw)}")
    env.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Saved the admin password hash in {env.name}. Restart the app to use it.")


if __name__ == "__main__":
    main()

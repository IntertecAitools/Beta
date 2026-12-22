"""The app's own data (quotations, drawing uploads, partner requests, chat history): pack it to carry to another
machine, and restore it there. No passwords are in it (users are names and roles; secrets live only in .env).

    python -I tools/app_data.py export <folder>     # from app/state (or BETA_STATE_DIR) while the app runs
    deploy/install.py restores <repo>/app_data into the new server's app data, only if that is still empty.
"""
from __future__ import annotations

import os
import shutil
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STATE = Path(os.environ.get("BETA_STATE_DIR", ROOT / "app" / "state"))
DB = "beta_demo.sqlite"


def export(out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    src = sqlite3.connect(f"file:{STATE / DB}?mode=ro", uri=True)
    dst = sqlite3.connect(out / DB)
    src.backup(dst)                     # a consistent copy even while the app writes
    dst.close(); src.close()
    for name in ("uploads", "reports"):
        if (STATE / name).is_dir():
            shutil.copytree(STATE / name, out / name, dirs_exist_ok=True)
    if (STATE / "prism_load.json").exists():
        shutil.copy2(STATE / "prism_load.json", out / "prism_load.json")
    n = sqlite3.connect(out / DB).execute("SELECT (SELECT COUNT(*) FROM quotation), (SELECT COUNT(*) FROM upload_batch)").fetchone()
    print(f"app data packed: {n[0]} quotation(s), {n[1]} drawing upload(s) -> {out}")


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] != "export":
        raise SystemExit(__doc__)
    export(Path(sys.argv[2]))

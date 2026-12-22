"""Back up and restore the demo state (Part 1.3). Run with python -I.

  demo_state.py canonical <dir>        build a fresh canonical demo state in <dir> (Q-BI-0001 pending GM Sales)
  demo_state.py backup <state> <dir>   copy a live state folder into <dir> (SQLite online backup + uploads/reports)
  demo_state.py check <dir>            print what a state folder holds; exit 1 unless it is the canonical demo state
  demo_state.py restore <dir> <state>  move <state> aside to <state>.before-restore-<time>, then copy <dir> into <state>

The scripts scripts\\backup_demo.ps1 and scripts\\restore_demo.ps1 call this. Backups stay out of git (demo_backup/).
"""
import os
import shutil
import sqlite3
import sys
import tempfile
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DB = "beta_demo.sqlite"
CANONICAL_TOTAL = "348423.53"


def canonical(dest: Path) -> None:
    if dest.exists():
        shutil.rmtree(dest)
    dest.mkdir(parents=True)
    os.environ["BETA_STATE_DIR"] = str(dest)
    sys.path.insert(0, str(ROOT / "app" / "backend"))
    from fastapi.testclient import TestClient
    from beta_demo.api import create_app
    with TestClient(create_app(state_dir=dest, seed_demo=True)) as c:
        c.get("/api/health")
    print(f"canonical demo state written to {dest}")


def backup(state: Path, dest: Path) -> None:
    src = state / DB
    if not src.exists():
        sys.exit(f"no {DB} in {state}")
    tmp = Path(tempfile.mkdtemp(prefix="demo_backup_", dir=dest.parent if dest.parent.exists() else None))
    a, b = sqlite3.connect(src), sqlite3.connect(tmp / DB)
    try:
        a.backup(b)
    finally:                         # close explicitly: `with` only commits, and Windows keeps open files locked
        a.close(); b.close()
    for sub in ("uploads", "reports"):
        if (state / sub).exists():
            shutil.copytree(state / sub, tmp / sub)
    if dest.exists():
        shutil.rmtree(dest)
    tmp.rename(dest)
    print(f"backed up {state} to {dest}")


def check(d: Path) -> int:
    db = d / DB
    if not db.exists():
        print(f"FAIL no {DB} in {d}")
        return 1
    c = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    try:
        rows = c.execute("SELECT quote_no, version, status, submitted_total FROM quotation ORDER BY quote_no").fetchall()
    finally:
        c.close()
    print(f"quotations in {d}: {rows}")
    ok = rows == [("Q-BI-0001", 1, "Pending approval", CANONICAL_TOTAL)]
    print("PASS canonical demo state" if ok else "FAIL not the canonical demo state (expected only Q-BI-0001 v1, Pending approval, 348423.53)")
    return 0 if ok else 1


def restore(src: Path, state: Path) -> None:
    if not (src / DB).exists():
        sys.exit(f"no {DB} in {src}: make a backup first (scripts\\backup_demo.ps1)")
    if state.exists():
        aside = state.with_name(f"{state.name}.before-restore-{datetime.now():%Y%m%d-%H%M%S}")
        state.rename(aside)          # fails if the app still holds the database open
        print(f"previous state kept in {aside}")
    shutil.copytree(src, state)
    print(f"restored {src} to {state}")


if __name__ == "__main__":
    cmd, *args = sys.argv[1:] or ["help"]
    if cmd == "canonical" and len(args) == 1:
        canonical(Path(args[0]).resolve())
    elif cmd == "backup" and len(args) == 2:
        backup(Path(args[0]).resolve(), Path(args[1]).resolve())
    elif cmd == "check" and len(args) == 1:
        sys.exit(check(Path(args[0]).resolve()))
    elif cmd == "restore" and len(args) == 2:
        restore(Path(args[0]).resolve(), Path(args[1]).resolve())
    else:
        sys.exit(__doc__)

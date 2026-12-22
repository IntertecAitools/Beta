"""Run every UC5 bank question on both engines, the app's read-only SQLite copy of the dataset files and PRISM
(Trino on iceberg.beta_silver), for several assistant users and both reference dates, and compare the rows.
Usage: python -I tools/uc5_trino_parity.py   (needs the silver tables loaded by tools/prism_load.py)"""
from __future__ import annotations

import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "app" / "backend"))
from beta_demo import uc5  # noqa: E402
from beta_demo.db import Database  # noqa: E402
from beta_demo.repository import LocalFileRepository  # noqa: E402
from beta_demo.uc5_trino import Uc5Trino  # noqa: E402


def norm(v):
    if isinstance(v, bool):
        return int(v)
    if isinstance(v, float):
        return None if math.isnan(v) else round(v, 2)
    if isinstance(v, int):
        return v
    if v is None:
        return None
    s = str(v)
    return s[:16].replace(" ", "T") if len(s) >= 16 and s[4] == "-" and s[10] in " T" else s


def main() -> int:
    import tempfile
    db = Database(Path(tempfile.mkdtemp()) / "parity.sqlite")
    svc = uc5.Uc5Service(LocalFileRepository(), db)
    tr = Uc5Trino()
    users = [u for u in svc.users.values()]
    picks = {u["role"]: u for u in users}.values()           # one user per role
    bad = 0
    for qid in sorted(uc5.QUERIES):
        for user in picks:
            for as_of in (uc5.AS_OF, uc5.ALT_AS_OF):
                a = svc.run(user, qid, as_of)
                _, cols, rows = tr.run(a["sql"], a["params"])
                left = sorted(tuple(norm(r[c]) for c in a["columns"]) for r in a["rows"])
                right = sorted(tuple(norm(v) for v in r) for r in rows)
                if cols != a["columns"] or left != right:
                    bad += 1
                    print(f"DIFF {qid} {user['user_id']} {as_of}: files {len(left)} rows, PRISM {len(right)} rows")
                    for x, y in list(zip(left, right))[:2]:
                        if x != y:
                            print("   files:", x, "\n   PRISM:", y)
        print(f"{qid} checked")
    print("parity:", "all questions match" if not bad else f"{bad} differences")
    return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(main())

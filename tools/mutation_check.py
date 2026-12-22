"""Mutation check (close-out 2): apply one break, run the end-to-end test and the verifier, revert with git.

Usage from the repository root:  .venv\\Scripts\\python.exe -I tools\\mutation_check.py .
Needs a clean git working tree for the three files it changes; each is restored with `git checkout`."""
import subprocess
import sys
from pathlib import Path

ROOT = Path(sys.argv[1] if len(sys.argv) > 1 else ".").resolve()
PY = str(ROOT / ".venv" / "Scripts" / "python.exe")
B = "app/backend/beta_demo/"
MUTATIONS = {
    "a_spare_per_line": (B + "uc2.py",
        '''        out[column] = {"base": base, "with_spare": apply_spare(base, spare_pct)''',
        '''        out[column] = {"base": base, "with_spare": sum(apply_spare(int(r[column]), spare_pct) for r in rows)'''),
    "b_ap03_route": (B + "approval.py",
        '''            role = r["approver"].split(", then")[0].strip()   # AP-08: "Export sales manager, then the value-band approver"''',
        '''            role = r["approver"].split(", then")[0].strip()   # AP-08: "Export sales manager, then the value-band approver"
            if r["rule_id"] == "AP-03":
                role = "GM Sales"   # MUTATION'''),
    "c_customer_leak": (B + "quote_docs.py",
        '''    ws.cell(r + 2, 1, CUSTOMER_NOTE)''',
        '''    ws.cell(r + 2, 1, CUSTOMER_NOTE)
    ws.cell(r + 3, 1, f"Margin {quote['totals']['margin_pct'] * 100:.0f}%, supplier discount 50%")   # MUTATION''',
        '''               Spacer(1, 4 * mm), Paragraph(CUSTOMER_NOTE, st["BodyText"])])''',
        '''               Spacer(1, 4 * mm), Paragraph(CUSTOMER_NOTE, st["BodyText"]),
               Paragraph(f"Margin {quote['totals']['margin_pct'] * 100:.0f}%, supplier discount 50%", st["BodyText"])])   # MUTATION'''),
}


def run(cmd):
    p = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
    return p.returncode, p.stdout + p.stderr


for name, (path, *pairs) in MUTATIONS.items():
    f = ROOT / path
    src = f.read_text(encoding="utf-8")
    for old, new in zip(pairs[::2], pairs[1::2]):
        assert src.count(old) == 1, name
        src = src.replace(old, new)
    f.write_text(src, encoding="utf-8")
    print(f"\n==================== MUTATION {name} ({path})")
    print(run(["git", "diff", "--stat"])[1].strip())
    rc, out = run([PY, "-m", "pytest", "-o", "addopts=", "-q", "-p", "no:cacheprovider",
                   "app/backend/tests/test_m7_end_to_end.py::test_drawing_upload_to_approved_quotation"])
    lines = out.strip().splitlines()
    print(f"-- end-to-end test (exit {rc}):")
    print("\n".join([l for l in lines if l.startswith("E ")][:4] + lines[-1:]))
    rc, out = run([PY, "-I", "tools/verify_independent.py"])
    print(f"-- verifier (exit {rc}):")
    print("\n".join(l[:230] for l in out.splitlines() if l.startswith("[FAILED") or " checks in " in l))
    run(["git", "checkout", "--", path])
    print("-- reverted:", "clean" if not run(["git", "status", "--porcelain", "--", path])[1].strip() else "NOT CLEAN")

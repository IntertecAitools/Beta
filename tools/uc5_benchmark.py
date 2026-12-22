"""Re-run the UC5 benchmark (FR-5-04) against a running app, over HTTP. Standard library only; imports nothing from the app.

The app asks each of the 20 bank questions as the first assistant user of its role and compares the rows with the
reference computed by tools/uc5_reference.py (plain Python over the raw CSVs). Reference computed by Intertec, not
Beta's expected answers (BRD Q6 open). There is no nightly schedule: run this script, or POST /api/uc5/benchmark.

    .venv\\Scripts\\python.exe -I tools\\uc5_benchmark.py [--base-url http://127.0.0.1:8000]
"""
import argparse
import json
import sys
import urllib.request

ap = argparse.ArgumentParser()
ap.add_argument("--base-url", default="http://127.0.0.1:8000")
a = ap.parse_args()
req = urllib.request.Request(a.base_url.rstrip("/") + "/api/uc5/benchmark", method="POST",
                             headers={"X-Demo-User": "demo-estimator"}, data=b"")
with urllib.request.urlopen(req, timeout=120) as r:
    b = json.loads(r.read())
for x in b["results"]:
    print(f"{x['question_id']} {'EQUAL    ' if x['passed'] else 'DIFFERENT'} {x['asked_as']:<22} rows {x['rows']:>3} / ref {x['reference_rows']:>3}  {x['ms']:>7} ms  {x['detail']}")
print(f"\n{b['passed']}/{b['total']} equal to the reference; median {b['median_ms']} ms, worst {b['worst_ms']} ms ({b['brd_target']}).")
print(b["label"] + ".")
if b["empty"]:
    print(f"Empty answers: {', '.join(b['empty'])}. {b['empty_note']}")
sys.exit(0 if b["passed"] == b["total"] else 1)

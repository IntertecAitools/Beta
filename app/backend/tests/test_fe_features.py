"""Frontend pass: docs/feature_status.csv agrees with the backend.

A screen flagged BUILT (or BUILT-UNVALIDATED) must have endpoints that do not answer 501 "not built";
a NOT-BUILT screen's endpoints must answer 501, so the UI shows its "Not built yet" state.
"""
import csv

import pytest

from beta_demo import features
from conftest import as_user


def flag_problems(client, rows, headers) -> list[str]:
    """Every disagreement between a feature's status flag and what its endpoints answer."""
    problems = []
    for f in rows:
        for method, path in features.PROBES[f["feature_id"]]:
            r = client.request(method, path, headers=headers, json={} if method in ("POST", "PUT") else None)
            if f["status"] == "NOT-BUILT":
                if r.status_code != 501:
                    problems.append(f"{f['feature_id']} is NOT-BUILT but {method} {path} answers {r.status_code}")
            elif r.status_code == 501:
                problems.append(f"{f['feature_id']} is {f['status']} but {method} {path} answers 501 not built")
            elif r.status_code >= 500:
                problems.append(f"{f['feature_id']}: {method} {path} answers {r.status_code}")
    return problems


def test_csv_has_the_five_columns_and_known_statuses():
    rows = features.read_features()
    with open(features.FEATURES_CSV, newline="", encoding="utf-8") as fh:
        assert next(csv.reader(fh)) == ["feature_id", "name", "status", "validated_on", "note"]
    assert {r["status"] for r in rows} <= set(features.STATUSES)
    for r in rows:
        assert r["note"].strip(), f"{r['feature_id']} has no note"
        if r["status"] == "BUILT":
            assert r["validated_on"], f"{r['feature_id']} is BUILT without validated_on"


def test_every_feature_has_probes_and_every_stub_a_feature():
    ids = {r["feature_id"] for r in features.read_features()}
    assert ids == set(features.PROBES), "CSV and PROBES must list the same features"
    assert {fid for _, _, fid in features.STUBS} <= ids


def test_flags_agree_with_the_endpoints(client):
    problems = flag_problems(client, features.read_features(), as_user(client, "Estimator"))
    assert problems == []


@pytest.mark.parametrize("fid", ["UC2-HVAC", "VERIFY-QUEUE"])
def test_a_screen_marked_built_while_its_endpoint_is_501_fails(client, fid):
    rows = [dict(r, status="BUILT") if r["feature_id"] == fid else r for r in features.read_features()]
    problems = flag_problems(client, rows, as_user(client, "Estimator"))
    assert problems and all(p.startswith(f"{fid} is BUILT but") for p in problems), problems


def test_a_built_endpoint_flagged_not_built_also_fails(client):
    rows = [dict(r, status="NOT-BUILT") if r["feature_id"] == "UC2-SCH" else r for r in features.read_features()]
    problems = flag_problems(client, rows, as_user(client, "Estimator"))
    assert problems == ["UC2-SCH is NOT-BUILT but GET /api/uc2/sch?project=SP-01 answers 200"]


def test_stub_message_and_401_without_user(client):
    r = client.get("/api/uc2/hvac-schedule")
    assert r.status_code == 401
    r = client.get("/api/uc2/hvac-schedule", headers=as_user(client, "Estimator"))
    assert r.status_code == 501
    assert r.json()["detail"] == ("Not built yet: UC2 HVAC outlet schedule (UC2-HVAC). "
                                  "See docs/feature_status.csv.")


def test_erp_status_is_not_swallowed_by_the_export_route(client):
    from test_m6_approval import _new_sp01
    q = _new_sp01(client)
    r = client.get(f"/api/uc3/quotes/{q['id']}/erp-status", headers=as_user(client, "Estimator"))
    assert r.status_code == 200 and r.json()["status"] in ("Not posted", "Posted", "Failed")


def test_features_endpoint_serves_the_csv(client):
    assert client.get("/api/features").json() == features.read_features()


def test_build_status_counts_and_must_totals(client):
    b = client.get("/api/build-status").json()
    rows = features.read_features()
    assert b["counts"] == {s: sum(1 for r in rows if r["status"] == s) for s in features.STATUSES}
    # The totals stated in docs/MUST_TRACEABILITY.md (41 Must rows, UC4 and UC5 included on branch uc45).
    assert b["must"]["by_status"] == {"MET": 8, "MET-DEMO": 11, "PARTIAL": 19, "NOT MET": 3}
    assert b["must"]["total"] == 41


def test_meta_says_demo_mode_and_preparer_roles(client):
    m = client.get("/api/meta").json()
    assert m["demo_mode"] is True
    assert m["preparer_roles"] == ["Estimator", "Sales manager"]


def test_bad_status_is_rejected(tmp_path):
    p = tmp_path / "f.csv"
    p.write_text("feature_id,name,status,validated_on,note\nX,x,DONE,,n\n", encoding="utf-8")
    with pytest.raises(ValueError, match="allowed: BUILT, BUILT-UNVALIDATED, NOT-BUILT"):
        features.read_features(p)


# ---------------------------------------------------------------- Part 0.2: the CSV agrees with MUST_TRACEABILITY.md

def test_every_feature_is_linked_to_its_must_rows_or_says_why_not():
    ids = [r["feature_id"] for r in features.read_features()]
    assert sorted(ids) == sorted(features.MUST_LINKS), "every CSV feature needs a MUST_LINKS entry and no extra ones"
    must = features.must_statuses()
    for fid, (kind, frs, why) in features.MUST_LINKS.items():
        assert kind in ("covers", "gap", "none"), fid
        assert all(fr in must for fr in frs), f"{fid} names an FR that is not a Must row: {frs}"
        assert (kind == "none") == (not frs), fid
        if kind == "none":
            assert why.strip(), f"{fid}: say why it has no Must row"


def test_feature_status_csv_agrees_with_must_traceability():
    assert features.must_disagreements() == []


@pytest.mark.parametrize("fid,status", [("UC2-SCH", "BUILT-UNVALIDATED"), ("UC3-COSTING", "BUILT"),
                                        ("UC3-RATIOS", "BUILT-UNVALIDATED"), ("AUTH-LOGIN", "BUILT")])
def test_a_csv_flag_that_contradicts_the_must_table_fails(fid, status):
    rows = [dict(r, status=status) if r["feature_id"] == fid else r for r in features.read_features()]
    problems = features.must_disagreements(rows=rows)
    assert problems and all(p.startswith(fid) for p in problems), problems


@pytest.mark.parametrize("fr,status,fid", [("FR-2-03", "PARTIAL", "UC2-SCH"), ("FR-3-03", "MET", "UC3-RATIOS"),
                                           ("FR-3-06", "NOT MET", "UC3-APPROVAL")])
def test_a_must_status_that_contradicts_the_csv_fails(fr, status, fid):
    must = dict(features.must_statuses(), **{fr: status})
    problems = features.must_disagreements(must=must)
    assert any(p.startswith(fid) for p in problems), problems


def test_must_statuses_are_read_from_the_document():
    must = features.must_statuses()
    assert len(must) == 41
    assert must["FR-1B-02"] == "MET" and must["FR-1A-01"] == "PARTIAL" and must["FR-3-08"] == "PARTIAL"
    assert must["FR-1B-06"] == "MET"          # "MET (grilles)" in the table

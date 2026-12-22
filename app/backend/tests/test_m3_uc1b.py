"""M3: UC1B single selection, wrapping the reference selection_engine.py unchanged."""
import pytest

from conftest import as_user

OUTS = ["velocity_ms", "total_pressure_pa", "throw_low_m", "throw_mid_m", "throw_high_m", "nc",
        "sand_efficiency_pct", "water_penetration_l_m2_h"]


@pytest.fixture()
def svc(client):
    return client.app.state.uc1b


# ------------------------------------------------------------------ acceptance: 80 reference runs

def test_all_80_reference_runs_reproduced_via_api(client):
    r = client.get("/api/uc1b/reference-runs").json()
    assert r["total"] == 80
    bad = [x for x in r["runs"] if not x["match"]]
    assert bad == [], bad[:3]
    assert r["matched"] == 80


def test_engine_is_the_reference_file(svc, repo):
    assert svc.engine_path == repo.file_path("selection_engine")


def test_explain_agrees_with_engine_on_every_reference_run(svc, repo):
    for run in repo.table("selection_reference_runs").itertuples():
        nn = lambda v: None if v != v else v  # NaN -> None
        res = svc.select_raw(run.family, run.pattern, run.duty, run.airflow, nn(run.max_nc), nn(run.max_velocity_ms), nn(run.size_given))
        chosen = [s for s in res["sizes"] if s["status"] in ("chosen", "checked", "largest, still fails")]
        assert len(chosen) == 1 and chosen[0]["size"] == res["result"]["size"], run.case_id


# ------------------------------------------------------------------ labels

def test_every_value_is_labelled(svc, repo):
    for run in repo.table("selection_reference_runs").itertuples():
        nn = lambda v: None if v != v else v
        res = svc.select_raw(run.family, run.pattern, run.duty, run.airflow, nn(run.max_nc), nn(run.max_velocity_ms), nn(run.size_given))
        shown = {v["field"] for v in res["values"]}
        for o in OUTS:
            if res["result"].get(o) is not None:
                assert o in shown, (run.case_id, o)
        for v in res["values"]:
            assert v["basis"] and v["data_class"] in ("beta_certified", "from_certified", "intertec_derived", "stand_in"), (run.case_id, v)
            if v["data_class"] == "beta_certified":
                assert v["basis"] == "Tested", (run.case_id, v)
            assert v["unit"] is not None


def test_derived_rows_are_labelled_derived(client):
    # BRD meeting example: SAR, supply, max NC 25, 25 L/s (SEL-REF-001)
    r = client.post("/api/uc1b/select", headers=as_user(client, "Estimator"), json=dict(
        group="Grilles and registers", model="SAR", duty="Supply", deflection="0", airflow=25, max_nc=25)).json()
    assert r["status"] == "ok"
    assert r["result"]["size"] == "200x100"
    assert r["result"]["basis"] == "Estimated (scaled below range, Derived)"
    assert {v["data_class"] for v in r["values"]} == {"intertec_derived"}
    assert {v["basis"] for v in r["values"]} == {"Estimated"}


def test_tested_interpolation_is_from_certified_points(client):
    r = client.post("/api/uc1b/select", headers=as_user(client, "Estimator"), json=dict(
        group="Grilles and registers", model="SAR", duty="Supply", deflection="0", airflow=180, max_nc=30)).json()
    assert r["result"]["size"] == "300x200" and r["result"]["basis"] == "Interpolated"
    assert {v["data_class"] for v in r["values"]} == {"from_certified"}  # interpolated: not itself certified
    assert len(r["points_used"]) == 2 and all(p["data_status"] == "Tested" for p in r["points_used"])


# ------------------------------------------------------------------ size search and rejection reasons

def test_smaller_sizes_rejected_with_reason(client):
    r = client.post("/api/uc1b/select", headers=as_user(client, "Estimator"), json=dict(
        group="Grilles and registers", model="SAG", duty="Supply", deflection="0", airflow=180, max_nc=30)).json()
    sizes = r["sizes"]
    i = next(k for k, s in enumerate(sizes) if s["status"] == "chosen")
    assert sizes[i]["size"] == "300x200"
    for s in sizes[:i]:
        assert s["status"] in ("fails", "skipped") and s["reason"]
    assert any("NC" in s["reason"] for s in sizes[:i] if s["status"] == "fails")
    for s in sizes[i + 1:]:
        assert s["status"] == "not needed" and "300x200" in s["reason"]


def test_no_size_meets_limits(client):
    # SEL-REF-058: ceiling diffuser 1000 L/s, NC 25 -> largest size, still fails
    r = client.post("/api/uc1b/select", headers=as_user(client, "Estimator"), json=dict(
        group="Ceiling diffusers", model="4WSAD", duty="Supply", airflow=1000, max_nc=25)).json()
    assert r["result"]["meets_limits"] is False and r["result"]["size"] == "600x600"
    assert r["sizes"][-1]["status"] == "largest, still fails"


def test_checking_a_given_size(client):
    # SEL-REF-002: contractor asks for 450 x 150 at 180 L/s
    r = client.post("/api/uc1b/select", headers=as_user(client, "Estimator"), json=dict(
        group="Grilles and registers", model="SAR", duty="Supply", deflection="0", airflow=180, max_nc=30, size="450x150")).json()
    assert r["result"]["size"] == "450x150" and r["result"]["meets_limits"] is True
    assert [s["status"] for s in r["sizes"]] == ["checked"]


# ------------------------------------------------------------------ product-specific inputs

def test_linear_grille_uses_airflow_per_metre(client, svc):
    r = client.post("/api/uc1b/select", headers=as_user(client, "Estimator"), json=dict(
        group="Linear grilles", model="SLR", duty="Supply", width=102, length=1500, airflow=450)).json()
    ref = svc.engine.select("Linear grilles", "0 deg, 12 mm spacing", 300.0, "Supply", None, None, None, "102 mm wide")
    assert r["result"]["size"] == "102 mm wide"
    assert r["result"]["velocity_ms"] == ref["velocity_ms"] == 2.95  # SEL-REF-064
    calc = next(v for v in r["values"] if v["field"] == "airflow_per_m")
    assert calc["value"] == 300.0 and calc["basis"] == "Calculated"


def test_louver_uses_airflow_per_m2_of_face(client):
    r = client.post("/api/uc1b/select", headers=as_user(client, "Estimator"), json=dict(
        group="Louvers", model="STL", airflow=900, face_width=1000, face_height=1000)).json()
    assert r["status"] == "ok"
    assert r["result"]["basis"] == "Interpolated (Stand-in)"  # SEL-REF-069
    assert r["result"]["sand_efficiency_pct"] == 95.6
    assert {v["data_class"] for v in r["values"] if v["basis"] != "Calculated"} == {"stand_in"}
    assert r["not_produced"] == ["Face area needed", "Free area"]


def test_return_duty_has_no_data(client):
    r = client.post("/api/uc1b/select", headers=as_user(client, "Estimator"), json=dict(
        group="Grilles and registers", model="RAR", duty="Return", deflection="0", airflow=180, max_nc=30)).json()
    assert r["status"] == "no_data" and "return" in r["message"].lower()


def test_model_without_table_has_no_data(client):
    r = client.post("/api/uc1b/select", headers=as_user(client, "Estimator"), json=dict(
        group="Ceiling diffusers", model="SADB", duty="Supply", airflow=200, max_nc=30)).json()
    assert r["status"] == "no_data" and "SADB" in r["message"]


def test_unknown_size_is_reported_not_scaled(client):
    r = client.post("/api/uc1b/select", headers=as_user(client, "Estimator"), json=dict(
        group="Grilles and registers", model="SAR", duty="Supply", deflection="0", airflow=180, size="999x999")).json()
    assert r["status"] == "no_data" and "999x999" in r["message"]


# ------------------------------------------------------------------ implausible values are flagged, not altered

def test_negative_extrapolation_is_flagged_not_changed(client):
    # SEL-REF-031: 800 L/s, NC 25 -> 500x200 with total pressure -39.35 Pa in the reference
    r = client.post("/api/uc1b/select", headers=as_user(client, "Estimator"), json=dict(
        group="Grilles and registers", model="SAR", duty="Supply", deflection="0", airflow=800, max_nc=25)).json()
    assert r["result"]["size"] == "500x200" and r["result"]["total_pressure_pa"] == -39.35
    assert any("negative" in w.lower() for w in r["warnings"])


def test_data_quality_check_finds_falling_pressure_curve(client):
    dq = client.get("/api/uc1b/data-quality").json()
    hit = [d for d in dq if d["size"] == "500x200" and d["pattern"] == "0 deg" and d["column"] == "total_pressure_pa"]
    assert hit and hit[0]["to_perf_id"] == "PF-00360"


def test_suspect_rows_are_the_six_212_lps_points(svc, repo):
    """OQ-M3-1: the suspect rows are computed (falling pressure in Tested data), not typed in."""
    sus = svc.suspect_rows()
    perf = repo.table("performance").set_index("perf_id")
    assert sorted(sus) == [f"PF-0036{i}" for i in range(6)]
    assert set(perf.loc[sorted(sus), "airflow"]) == {212.0}
    assert set(perf.loc[sorted(sus), "data_status"]) == {"Tested"}


def test_result_using_a_suspect_row_names_it(client):
    r = client.post("/api/uc1b/select", headers=as_user(client, "Estimator"), json=dict(
        group="Grilles and registers", model="SAR", duty="Supply", deflection="0", airflow=800, max_nc=25)).json()
    w = " ".join(r["warnings"])
    assert "PF-00360" in w and "possible data-entry error; verify against the catalogue PDF" in w


def test_reference_runs_state_their_provenance_and_negatives(client, repo):
    r = client.get("/api/uc1b/reference-runs").json()
    ref = repo.table("selection_reference_runs")
    neg = sorted(ref[(ref[OUTS] < 0).any(axis=1)].case_id)
    assert r["with_negative_output"] == neg and len(neg) == 17
    assert "selection_engine.py" in r["note"] and "not correctness against Beta's software" in r["note"]
    assert sorted(r["suspect_rows"]) == [f"PF-0036{i}" for i in range(6)]


def test_open_questions_listed_for_data_and_rules_page(client):
    oq = {q["id"]: q for q in client.get("/api/open-questions").json()}
    assert "option 1" in oq["OQ-M3-1"]["decision"]
    assert "PF-00360 to PF-00365" in oq["OQ-M3-1"]["question"]


# ------------------------------------------------------------------ screens, runs, audit

def test_screens_from_csv(client):
    s = client.get("/api/uc1b/screens").json()
    groups = {g["group"]: g for g in s["product_groups"]}
    assert groups["Grilles and registers"]["available"] is True
    assert groups["Flow bar (future)"]["available"] is False
    assert groups["Linear slot diffusers"]["available"] is False
    g = s["forms"]["Grilles and registers"]
    assert [f["field"] for f in g["inputs"]] == ["Model", "Duty", "Deflection", "Airflow (duty point)", "Maximum NC",
                                                 "Maximum velocity", "Size (optional, to check)"]
    assert [f["field"] for f in s["project_fields"]][:2] == ["Project name", "Project location"]


def test_run_saved_and_audited(client):
    h = as_user(client, "Estimator")
    r = client.post("/api/uc1b/select", headers=h, json=dict(
        group="Grilles and registers", model="SAR", duty="Supply", deflection="0", airflow=180, max_nc=30,
        project={"Project name": "Demo"})).json()
    runs = client.get("/api/uc1b/runs").json()
    assert runs[0]["id"] == r["run_id"] and runs[0]["inputs"]["project"] == {"Project name": "Demo"}
    assert client.get("/api/audit").json()[0]["action"] == "select_outlet"


def test_select_needs_user(client):
    assert client.post("/api/uc1b/select", json=dict(group="Louvers", model="STL", airflow=900)).status_code == 401

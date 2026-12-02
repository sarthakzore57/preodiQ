from io import BytesIO
import openpyxl


def test_auth_protected_routes(client):
    assert client.get("/api/dashboard/summary").status_code == 401


def test_full_api_workflow_edit_conflict_lock_and_exports(client, auth_headers):
    # 1. Seed demo data & generate timetable via API
    r_seed = client.post("/api/demo/seed?reset=true&generate_timetable=true", headers=auth_headers)
    assert r_seed.status_code == 200
    ver_id = r_seed.json()["summary"]["generated_version_id"]

    # 2. Dashboard reflects real DB figures
    r_dash = client.get("/api/dashboard/summary", headers=auth_headers)
    assert r_dash.status_code == 200
    counts = r_dash.json()["counts"]
    assert counts["academic_years"] == 4
    assert counts["divisions"] == 10
    assert counts["scheduled_sessions"] == 250
    assert counts["scheduling_conflicts"] == 0

    # 3. Feasibility endpoint
    r_feas = client.post("/api/timetable/feasibility", headers=auth_headers)
    assert r_feas.status_code == 200
    assert r_feas.json()["is_feasible"] is True

    # 4. Get generated version sessions
    r_ver = client.get(f"/api/timetable/versions/{ver_id}", headers=auth_headers)
    assert r_ver.status_code == 200
    sessions = r_ver.json()["sessions"]
    assert len(sessions) == 250

    # 5. Attempt conflicting manual edit (move session A onto session B's exact division+day+period)
    theory_sessions = [s for s in sessions if s["session_type"] == "theory"]
    s_a = theory_sessions[0]
    s_b = next(s for s in theory_sessions[1:] if s["division_id"] == s_a["division_id"] and (s["day"], s["period_number"]) != (s_a["day"], s_a["period_number"]))
    r_bad_edit = client.put(
        f"/api/timetable/sessions/{s_a['id']}",
        json={"day": s_b["day"], "period_number": s_b["period_number"]},
        headers=auth_headers,
    )
    assert r_bad_edit.status_code == 409

    # 6. Lock a session and Regenerate Remaining Timetable
    r_lock = client.put(
        f"/api/timetable/sessions/{s_a['id']}",
        json={"is_locked": True},
        headers=auth_headers,
    )
    assert r_lock.status_code == 200
    assert r_lock.json()["is_locked"] is True

    r_regen = client.post(
        "/api/timetable/regenerate-remaining",
        json={"name": "Regenerated Demo", "base_version_id": ver_id},
        headers=auth_headers,
    )
    assert r_regen.status_code == 200
    assert r_regen.json()["locked_preserved_count"] == 1
    assert r_regen.json()["validation"]["is_valid"] is True

    # 7. Export PDF and verify valid PDF bytes
    r_pdf = client.get(f"/api/exports/pdf?version_id={ver_id}&view_type=department", headers=auth_headers)
    assert r_pdf.status_code == 200
    assert r_pdf.content.startswith(b"%PDF")
    assert len(r_pdf.content) > 2000

    # 8. Export Excel and verify workbook sheets
    r_xlsx = client.get(f"/api/exports/excel?version_id={ver_id}&view_type=department", headers=auth_headers)
    assert r_xlsx.status_code == 200
    wb = openpyxl.load_workbook(BytesIO(r_xlsx.content))
    assert len(wb.sheetnames) == 10


def test_vercel_preview_cors_allowed(client):
    preview_origin = "https://preodi-bhltgflr6-sarthakzore237-1949s-projects.vercel.app"
    res = client.options(
        "/api/health",
        headers={
            "Origin": preview_origin,
            "Access-Control-Request-Method": "GET",
        },
    )
    assert res.status_code == 200
    assert res.headers.get("access-control-allow-origin") == preview_origin

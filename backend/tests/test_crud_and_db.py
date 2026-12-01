def test_crud_and_duplicate_prevention(client, auth_headers):
    # 1. Create department
    r = client.post(
        "/api/academic/departments",
        json={"code": "COMP", "name": "Computer Engineering", "hod_name": "Dr. Rao"},
        headers=auth_headers,
    )
    assert r.status_code == 201
    dept_id = r.json()["id"]

    # Duplicate department code rejected
    r_dup = client.post(
        "/api/academic/departments",
        json={"code": "COMP", "name": "Duplicate Dept"},
        headers=auth_headers,
    )
    assert r_dup.status_code == 409

    # 2. Create academic year + update + duplicate prevention
    r_yr = client.post(
        "/api/academic/years",
        json={"department_id": dept_id, "code": "SE", "name": "Second Year", "semester": 3, "order": 2},
        headers=auth_headers,
    )
    assert r_yr.status_code == 201
    yr_id = r_yr.json()["id"]

    assert (
        client.post(
            "/api/academic/years",
            json={"department_id": dept_id, "code": "SE", "name": "Dup", "semester": 3, "order": 2},
            headers=auth_headers,
        ).status_code
        == 409
    )

    r_yr_upd = client.put(f"/api/academic/years/{yr_id}", json={"name": "Second Year Engg"}, headers=auth_headers)
    assert r_yr_upd.status_code == 200
    assert r_yr_upd.json()["name"] == "Second Year Engg"

    # 3. Create division + batch
    r_div = client.post(
        "/api/academic/divisions",
        json={"department_id": dept_id, "academic_year_id": yr_id, "code": "SE-A", "name": "SE-A", "strength": 60},
        headers=auth_headers,
    )
    assert r_div.status_code == 201
    div_id = r_div.json()["id"]

    r_batch = client.post(
        "/api/academic/batches",
        json={"division_id": div_id, "academic_year_id": yr_id, "code": "SE-A1", "name": "Batch A1", "strength": 20},
        headers=auth_headers,
    )
    assert r_batch.status_code == 201

    # 4. Subject CRUD + duplicate code rejection
    r_sub = client.post(
        "/api/subjects",
        json={
            "code": "CS201",
            "name": "Algorithms",
            "academic_year_id": yr_id,
            "semester": 3,
            "subject_type": "theory",
            "theory_sessions_per_week": 3,
        },
        headers=auth_headers,
    )
    assert r_sub.status_code == 201
    sub_id = r_sub.json()["id"]
    assert (
        client.post(
            "/api/subjects",
            json={
                "code": "CS201",
                "name": "Algorithms Dup",
                "academic_year_id": yr_id,
                "semester": 3,
                "subject_type": "theory",
                "theory_sessions_per_week": 3,
            },
            headers=auth_headers,
        ).status_code
        == 409
    )

    # 5. Teacher CRUD + duplicate email/id rejection
    r_t = client.post(
        "/api/teachers",
        json={
            "teacher_id": "T901",
            "name": "Prof. Test",
            "department_id": dept_id,
            "email": "test.prof@college.edu",
        },
        headers=auth_headers,
    )
    assert r_t.status_code == 201
    t_id = r_t.json()["id"]
    assert (
        client.post(
            "/api/teachers",
            json={
                "teacher_id": "T901",
                "name": "Prof. Dup",
                "department_id": dept_id,
                "email": "other@college.edu",
            },
            headers=auth_headers,
        ).status_code
        == 409
    )

    # 6. Classroom & Laboratory CRUD + duplicates
    r_cr = client.post(
        "/api/classrooms",
        json={"room_code": "R101", "name": "Room 101", "capacity": 65, "room_type": "general_classroom"},
        headers=auth_headers,
    )
    assert r_cr.status_code == 201
    cr_id = r_cr.json()["id"]
    assert (
        client.post(
            "/api/classrooms",
            json={"room_code": "R101", "name": "Room 101 Dup", "capacity": 65, "room_type": "general_classroom"},
            headers=auth_headers,
        ).status_code
        == 409
    )

    r_lab = client.post(
        "/api/laboratories",
        json={"lab_code": "L101", "name": "Lab 101", "capacity": 25, "room_type": "computer_lab"},
        headers=auth_headers,
    )
    assert r_lab.status_code == 201
    lab_id = r_lab.json()["id"]
    assert (
        client.post(
            "/api/laboratories",
            json={"lab_code": "L101", "name": "Lab 101 Dup", "capacity": 25, "room_type": "computer_lab"},
            headers=auth_headers,
        ).status_code
        == 409
    )

    # 7. Delete records cleanly
    assert client.delete(f"/api/classrooms/{cr_id}", headers=auth_headers).status_code == 200
    assert client.delete(f"/api/laboratories/{lab_id}", headers=auth_headers).status_code == 200
    assert client.delete(f"/api/teachers/{t_id}", headers=auth_headers).status_code == 200
    assert client.delete(f"/api/subjects/{sub_id}", headers=auth_headers).status_code == 200
    assert client.delete(f"/api/academic/divisions/{div_id}", headers=auth_headers).status_code == 200
    assert client.delete(f"/api/academic/years/{yr_id}", headers=auth_headers).status_code == 200

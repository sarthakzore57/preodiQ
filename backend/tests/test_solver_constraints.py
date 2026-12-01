from copy import deepcopy
from backend.app.engine.context import load_scheduling_context
from backend.app.engine.feasibility import check_feasibility
from backend.app.engine.solver import solve_timetable
from backend.app.engine.validator import validate_timetable
from backend.app.models.schedule_config import BreakConfig, build_period_slots
from backend.app.seed.demo_data import seed_demo_data


def _base_context():
    shift1 = {
        "id": "SH1",
        "code": "MORN",
        "name": "Morning",
        "start_time": "08:00",
        "end_time": "12:00",
        "working_days": ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"],
        "lecture_duration_minutes": 60,
        "num_periods": 4,
        "breaks": [],
        "period_slots": [p.model_dump() for p in build_period_slots("08:00", 60, 4, [])],
        "available_room_ids": [],
        "assigned_year_ids": ["Y1"],
        "assigned_division_ids": [],
    }
    return {
        "target_year_ids": ["Y1"],
        "academic_years": [{"id": "Y1", "code": "TY", "name": "Third Year", "semester": 5, "shift_id": "SH1"}],
        "divisions": [
            {"id": "D1", "code": "TY-A", "name": "TY-A", "academic_year_id": "Y1", "strength": 60, "shift_id": "SH1"},
            {"id": "D2", "code": "TY-B", "name": "TY-B", "academic_year_id": "Y1", "strength": 60, "shift_id": "SH1"},
        ],
        "batches": [],
        "subjects": [],
        "teachers": [],
        "classrooms": [
            {"id": "CR1", "room_code": "CR1", "name": "Room 1", "capacity": 70, "room_type": "general_classroom", "available_days": ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"], "unavailable_slots": [], "equipment": []},
            {"id": "CR2", "room_code": "CR2", "name": "Room 2", "capacity": 70, "room_type": "general_classroom", "available_days": ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"], "unavailable_slots": [], "equipment": []},
        ],
        "laboratories": [],
        "shifts": [shift1],
        "subject_allocations": [],
        "electives": [],
        "constraints": {"enforce_elective_sync": True},
    }


def test_shared_teacher_and_same_subject_different_teachers():
    ctx = _base_context()
    ctx["subjects"] = [
        {"id": "S1", "code": "ML", "name": "Machine Learning", "academic_year_id": "Y1", "subject_type": "theory", "theory_sessions_per_week": 3, "practical_sessions_per_week": 0, "lecture_duration_periods": 1, "required_classroom_type": "general_classroom", "required_equipment": []},
        {"id": "S2", "code": "AI", "name": "Artificial Intelligence", "academic_year_id": "Y1", "subject_type": "theory", "theory_sessions_per_week": 3, "practical_sessions_per_week": 0, "lecture_duration_periods": 1, "required_classroom_type": "general_classroom", "required_equipment": []},
    ]
    ctx["teachers"] = [
        {"id": "T1", "teacher_id": "T1", "name": "Shared Teacher", "available_days": ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"], "unavailable_slots": [], "preferred_slots": [], "max_sessions_per_day": 4, "max_sessions_per_week": 15, "max_consecutive_sessions": 3},
        {"id": "T2", "teacher_id": "T2", "name": "Alt Teacher A", "available_days": ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"], "unavailable_slots": [], "preferred_slots": [], "max_sessions_per_day": 4, "max_sessions_per_week": 15, "max_consecutive_sessions": 3},
        {"id": "T3", "teacher_id": "T3", "name": "Alt Teacher B", "available_days": ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"], "unavailable_slots": [], "preferred_slots": [], "max_sessions_per_day": 4, "max_sessions_per_week": 15, "max_consecutive_sessions": 3},
    ]
    ctx["subject_allocations"] = [
        {"id": "A1", "subject_id": "S1", "academic_year_id": "Y1", "division_id": "D1", "batch_id": None, "session_category": "theory", "teacher_ids": ["T1"]},
        {"id": "A2", "subject_id": "S1", "academic_year_id": "Y1", "division_id": "D2", "batch_id": None, "session_category": "theory", "teacher_ids": ["T1"]},
        {"id": "A3", "subject_id": "S2", "academic_year_id": "Y1", "division_id": "D1", "batch_id": None, "session_category": "theory", "teacher_ids": ["T2"]},
        {"id": "A4", "subject_id": "S2", "academic_year_id": "Y1", "division_id": "D2", "batch_id": None, "session_category": "theory", "teacher_ids": ["T3"]},
    ]
    res = solve_timetable(ctx)
    assert res["solver_status"] in ("OPTIMAL", "FEASIBLE")
    assert res["validation"]["is_valid"] is True
    assert len(res["sessions"]) == 12


def test_joint_teachers_and_teacher_availability():
    ctx = _base_context()
    ctx["divisions"] = [ctx["divisions"][0]]
    ctx["subjects"] = [
        {"id": "S1", "code": "SE", "name": "Software Engg", "academic_year_id": "Y1", "subject_type": "theory", "theory_sessions_per_week": 2, "practical_sessions_per_week": 0, "lecture_duration_periods": 1, "required_classroom_type": "general_classroom", "required_equipment": []},
        {"id": "S2", "code": "DB", "name": "DBMS", "academic_year_id": "Y1", "subject_type": "theory", "theory_sessions_per_week": 2, "practical_sessions_per_week": 0, "lecture_duration_periods": 1, "required_classroom_type": "general_classroom", "required_equipment": []},
    ]
    # T1 unavailable Mon, Tue, Wed -> only Thu & Fri
    ctx["teachers"] = [
        {"id": "T1", "teacher_id": "T1", "name": "Joint T1", "available_days": ["Thursday", "Friday"], "unavailable_slots": [], "preferred_slots": [], "max_sessions_per_day": 4, "max_sessions_per_week": 10, "max_consecutive_sessions": 2},
        {"id": "T2", "teacher_id": "T2", "name": "Joint T2", "available_days": ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"], "unavailable_slots": [{"day": "Thursday", "period_number": 1}], "preferred_slots": [], "max_sessions_per_day": 4, "max_sessions_per_week": 10, "max_consecutive_sessions": 2},
    ]
    ctx["subject_allocations"] = [
        {"id": "A1", "subject_id": "S1", "academic_year_id": "Y1", "division_id": "D1", "batch_id": None, "session_category": "theory", "teacher_ids": ["T1", "T2"]},
        {"id": "A2", "subject_id": "S2", "academic_year_id": "Y1", "division_id": "D1", "batch_id": None, "session_category": "theory", "teacher_ids": ["T2"]},
    ]
    res = solve_timetable(ctx)
    assert res["solver_status"] in ("OPTIMAL", "FEASIBLE")
    assert res["validation"]["is_valid"] is True
    s1_sessions = [s for s in res["sessions"] if s["subject_id"] == "S1"]
    assert len(s1_sessions) == 2
    for s in s1_sessions:
        assert s["day"] in ("Thursday", "Friday")
        assert not (s["day"] == "Thursday" and s["period_number"] == 1)
        assert set(s["teacher_ids"]) == {"T1", "T2"}


def test_practical_batches_consecutive_and_lab_allocation():
    ctx = _base_context()
    ctx["divisions"] = [ctx["divisions"][0]]
    ctx["batches"] = [
        {"id": "B1", "code": "TY-A1", "name": "A1", "division_id": "D1", "academic_year_id": "Y1", "strength": 20},
        {"id": "B2", "code": "TY-A2", "name": "A2", "division_id": "D1", "academic_year_id": "Y1", "strength": 20},
    ]
    ctx["laboratories"] = [
        {"id": "L1", "lab_code": "L1", "name": "ML Lab 1", "capacity": 25, "room_type": "computer_lab", "supported_subject_ids": ["S1"], "equipment": [], "available_days": ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"], "unavailable_slots": []},
        {"id": "L2", "lab_code": "L2", "name": "ML Lab 2", "capacity": 25, "room_type": "computer_lab", "supported_subject_ids": ["S1"], "equipment": [], "available_days": ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"], "unavailable_slots": []},
    ]
    ctx["subjects"] = [
        {"id": "S1", "code": "MLL", "name": "ML Lab", "academic_year_id": "Y1", "subject_type": "practical", "theory_sessions_per_week": 0, "practical_sessions_per_week": 1, "practical_duration_periods": 2, "required_lab_type": "computer_lab", "required_equipment": []},
    ]
    ctx["teachers"] = [
        {"id": "T1", "teacher_id": "T1", "name": "Lab T1", "available_days": ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"], "unavailable_slots": [], "preferred_slots": [], "max_sessions_per_day": 4, "max_sessions_per_week": 10, "max_consecutive_sessions": 2},
        {"id": "T2", "teacher_id": "T2", "name": "Lab T2", "available_days": ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"], "unavailable_slots": [], "preferred_slots": [], "max_sessions_per_day": 4, "max_sessions_per_week": 10, "max_consecutive_sessions": 2},
    ]
    ctx["subject_allocations"] = [
        {"id": "A1", "subject_id": "S1", "academic_year_id": "Y1", "division_id": "D1", "batch_id": "B1", "session_category": "practical", "teacher_ids": ["T1"]},
        {"id": "A2", "subject_id": "S1", "academic_year_id": "Y1", "division_id": "D1", "batch_id": "B2", "session_category": "practical", "teacher_ids": ["T2"]},
    ]
    res = solve_timetable(ctx)
    assert res["solver_status"] in ("OPTIMAL", "FEASIBLE")
    assert res["validation"]["is_valid"] is True
    for s in res["sessions"]:
        assert s["duration_periods"] == 2
        assert s["room_kind"] == "laboratory"


def test_overlapping_multiple_shifts_and_room_availability():
    ctx = _base_context()
    # Second shift overlaps Morning (10:00 - 14:00 overlaps 08:00 - 12:00 at 10:00-12:00!)
    shift2 = {
        "id": "SH2",
        "code": "MID",
        "name": "Midday",
        "start_time": "10:00",
        "end_time": "14:00",
        "working_days": ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"],
        "lecture_duration_minutes": 60,
        "num_periods": 4,
        "breaks": [],
        "period_slots": [p.model_dump() for p in build_period_slots("10:00", 60, 4, [])],
        "available_room_ids": [],
        "assigned_year_ids": ["Y2"],
        "assigned_division_ids": [],
    }
    ctx["shifts"].append(shift2)
    ctx["target_year_ids"] = ["Y1", "Y2"]
    ctx["academic_years"].append({"id": "Y2", "code": "BE", "name": "Final Year", "semester": 7, "shift_id": "SH2"})
    ctx["divisions"] = [
        {"id": "D1", "code": "TY-A", "name": "TY-A", "academic_year_id": "Y1", "strength": 60, "shift_id": "SH1"},
        {"id": "D2", "code": "BE-A", "name": "BE-A", "academic_year_id": "Y2", "strength": 60, "shift_id": "SH2"},
    ]
    ctx["classrooms"] = [ctx["classrooms"][0]]  # Only ONE classroom shared across overlapping shifts!
    ctx["classrooms"][0]["unavailable_slots"] = [{"day": "Monday", "period_number": 1}]
    ctx["subjects"] = [
        {"id": "S1", "code": "S1", "name": "Subj 1", "academic_year_id": "Y1", "subject_type": "theory", "theory_sessions_per_week": 4, "practical_sessions_per_week": 0, "lecture_duration_periods": 1, "required_classroom_type": "general_classroom", "required_equipment": []},
        {"id": "S2", "code": "S2", "name": "Subj 2", "academic_year_id": "Y2", "subject_type": "theory", "theory_sessions_per_week": 4, "practical_sessions_per_week": 0, "lecture_duration_periods": 1, "required_classroom_type": "general_classroom", "required_equipment": []},
    ]
    ctx["teachers"] = [
        {"id": "T1", "teacher_id": "T1", "name": "Shared Across Shifts", "available_days": ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"], "unavailable_slots": [], "preferred_slots": [], "max_sessions_per_day": 4, "max_sessions_per_week": 15, "max_consecutive_sessions": 4},
    ]
    ctx["subject_allocations"] = [
        {"id": "A1", "subject_id": "S1", "academic_year_id": "Y1", "division_id": "D1", "batch_id": None, "session_category": "theory", "teacher_ids": ["T1"]},
        {"id": "A2", "subject_id": "S2", "academic_year_id": "Y2", "division_id": "D2", "batch_id": None, "session_category": "theory", "teacher_ids": ["T1"]},
    ]
    res = solve_timetable(ctx)
    assert res["solver_status"] in ("OPTIMAL", "FEASIBLE")
    assert res["validation"]["is_valid"] is True
    assert res["validation"]["teacher_conflicts"] == 0
    assert res["validation"]["classroom_conflicts"] == 0


def test_elective_synchronization_and_locked_partial_regeneration():
    ctx = _base_context()
    ctx["classrooms"].append({"id": "CR3", "room_code": "CR3", "name": "Room 3", "capacity": 70, "room_type": "general_classroom", "available_days": ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"], "unavailable_slots": [], "equipment": []})
    ctx["subjects"] = [
        {"id": "S_CORE", "code": "CORE", "name": "Core AI", "academic_year_id": "Y1", "subject_type": "theory", "theory_sessions_per_week": 2, "practical_sessions_per_week": 0, "lecture_duration_periods": 1, "required_classroom_type": "general_classroom", "required_equipment": []},
        {"id": "EL1", "code": "EL1", "name": "Cloud", "academic_year_id": "Y1", "subject_type": "theory", "theory_sessions_per_week": 2, "practical_sessions_per_week": 0, "lecture_duration_periods": 1, "required_classroom_type": "general_classroom", "required_equipment": [], "is_elective": True},
        {"id": "EL2", "code": "EL2", "name": "Cyber", "academic_year_id": "Y1", "subject_type": "theory", "theory_sessions_per_week": 2, "practical_sessions_per_week": 0, "lecture_duration_periods": 1, "required_classroom_type": "general_classroom", "required_equipment": [], "is_elective": True},
    ]
    ctx["teachers"] = [
        {"id": "T1", "teacher_id": "T1", "name": "T1", "available_days": ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"], "unavailable_slots": [], "preferred_slots": [], "max_sessions_per_day": 4, "max_sessions_per_week": 15, "max_consecutive_sessions": 2},
        {"id": "T2", "teacher_id": "T2", "name": "T2", "available_days": ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"], "unavailable_slots": [], "preferred_slots": [], "max_sessions_per_day": 4, "max_sessions_per_week": 15, "max_consecutive_sessions": 2},
        {"id": "T3", "teacher_id": "T3", "name": "T3", "available_days": ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"], "unavailable_slots": [], "preferred_slots": [], "max_sessions_per_day": 4, "max_sessions_per_week": 15, "max_consecutive_sessions": 2},
    ]
    ctx["subject_allocations"] = [
        {"id": "A1", "subject_id": "S_CORE", "academic_year_id": "Y1", "division_id": "D1", "batch_id": None, "session_category": "theory", "teacher_ids": ["T1"]},
        {"id": "A2", "subject_id": "S_CORE", "academic_year_id": "Y1", "division_id": "D2", "batch_id": None, "session_category": "theory", "teacher_ids": ["T1"]},
    ]
    ctx["electives"] = [
        {
            "id": "EG1",
            "code": "TY-EL",
            "name": "TY Elective",
            "academic_year_id": "Y1",
            "division_ids": ["D1", "D2"],
            "sessions_per_week": 2,
            "duration_periods": 1,
            "synchronize_divisions": True,
            "options": [
                {"subject_id": "EL1", "teacher_ids": ["T2"], "classroom_id": "CR1", "student_group_name": "Cloud"},
                {"subject_id": "EL2", "teacher_ids": ["T3"], "classroom_id": "CR2", "student_group_name": "Cyber"},
            ],
        }
    ]
    res1 = solve_timetable(ctx)
    assert res1["validation"]["is_valid"] is True
    el_sessions = [s for s in res1["sessions"] if s["session_type"] == "elective"]
    assert len(el_sessions) == 4
    el1_slots = {(s["day"], s["period_number"]) for s in el_sessions if s["subject_id"] == "EL1"}
    el2_slots = {(s["day"], s["period_number"]) for s in el_sessions if s["subject_id"] == "EL2"}
    assert el1_slots == el2_slots  # Hard sync!

    # Lock one core session and regenerate remaining
    locked_target = deepcopy(next(s for s in res1["sessions"] if s["subject_id"] == "S_CORE"))
    locked_target["is_locked"] = True
    res2 = solve_timetable(ctx, locked_sessions=[locked_target])
    assert res2["validation"]["is_valid"] is True
    assert res2["validation"]["locked_session_violations"] == 0


def test_infeasible_conditions_and_independent_conflict_detection():
    # 1. Impossible teacher workload
    ctx = _base_context()
    ctx["divisions"] = [ctx["divisions"][0]]
    ctx["subjects"] = [
        {"id": "S1", "code": "S1", "name": "Heavy Subj", "academic_year_id": "Y1", "subject_type": "theory", "theory_sessions_per_week": 10, "practical_sessions_per_week": 0, "lecture_duration_periods": 1, "required_classroom_type": "general_classroom", "required_equipment": []},
    ]
    ctx["teachers"] = [
        {"id": "T1", "teacher_id": "T1", "name": "Overloaded", "available_days": ["Monday", "Tuesday"], "unavailable_slots": [], "preferred_slots": [], "max_sessions_per_day": 2, "max_sessions_per_week": 5, "max_consecutive_sessions": 2},
    ]
    ctx["subject_allocations"] = [
        {"id": "A1", "subject_id": "S1", "academic_year_id": "Y1", "division_id": "D1", "batch_id": None, "session_category": "theory", "teacher_ids": ["T1"]},
    ]
    feas = check_feasibility(ctx)
    assert feas.is_feasible is False
    assert any(e.conflict_type == "teacher_workload_exceeded" for e in feas.errors)
    res = solve_timetable(ctx)
    assert res["solver_status"] == "INFEASIBLE"

    # 2. Insufficient classroom capacity
    ctx2 = _base_context()
    ctx2["divisions"] = [ctx2["divisions"][0]]
    ctx2["classrooms"] = [{"id": "CR_SM", "room_code": "SMALL", "name": "Small Room", "capacity": 20, "room_type": "general_classroom", "available_days": ["Monday"], "unavailable_slots": [], "equipment": []}]
    ctx2["subjects"] = [ctx["subjects"][0]]
    ctx2["subjects"][0]["theory_sessions_per_week"] = 1
    ctx2["teachers"] = [{"id": "T1", "teacher_id": "T1", "name": "T1", "available_days": ["Monday"], "unavailable_slots": [], "preferred_slots": [], "max_sessions_per_day": 4, "max_sessions_per_week": 10, "max_consecutive_sessions": 2}]
    ctx2["subject_allocations"] = ctx["subject_allocations"]
    feas2 = check_feasibility(ctx2)
    assert feas2.is_feasible is False
    assert any(e.conflict_type == "insufficient_or_incompatible_classroom" for e in feas2.errors)

    # 3. Missing subject teacher allocation
    ctx3 = _base_context()
    ctx3["divisions"] = [ctx3["divisions"][0]]
    ctx3["subjects"] = [ctx2["subjects"][0]]
    feas3 = check_feasibility(ctx3)
    assert feas3.is_feasible is False
    assert any(e.conflict_type == "missing_teacher_allocation" for e in feas3.errors)

    # 4. Independent validator detects injected teacher, room, division, and lab conflicts
    ctx_val = _base_context()
    ctx_val["subjects"] = [
        {"id": "S1", "code": "S1", "name": "S1", "academic_year_id": "Y1", "subject_type": "theory", "theory_sessions_per_week": 1, "practical_sessions_per_week": 0, "lecture_duration_periods": 1, "required_classroom_type": "general_classroom", "required_equipment": []},
    ]
    ctx_val["teachers"] = [{"id": "T1", "teacher_id": "T1", "name": "T1", "available_days": ["Monday"], "unavailable_slots": [], "preferred_slots": [], "max_sessions_per_day": 4, "max_sessions_per_week": 10, "max_consecutive_sessions": 2}]
    ctx_val["subject_allocations"] = [
        {"id": "A1", "subject_id": "S1", "academic_year_id": "Y1", "division_id": "D1", "batch_id": None, "session_category": "theory", "teacher_ids": ["T1"]},
    ]
    clashing = [
        {"academic_year_id": "Y1", "division_id": "D1", "batch_id": None, "subject_id": "S1", "session_type": "theory", "teacher_ids": ["T1"], "room_id": "CR1", "room_kind": "classroom", "shift_id": "SH1", "day": "Monday", "period_number": 1, "duration_periods": 1, "start_time": "08:00", "end_time": "09:00"},
        {"academic_year_id": "Y1", "division_id": "D1", "batch_id": None, "subject_id": "S1", "session_type": "theory", "teacher_ids": ["T1"], "room_id": "CR1", "room_kind": "classroom", "shift_id": "SH1", "day": "Monday", "period_number": 1, "duration_periods": 1, "start_time": "08:00", "end_time": "09:00"},
    ]
    v_res = validate_timetable(clashing, ctx_val)
    assert v_res.is_valid is False
    assert v_res.teacher_conflicts >= 1
    assert v_res.classroom_conflicts >= 1
    assert v_res.division_conflicts >= 1


def test_full_demo_dataset_generation_and_independent_validation(clean_db):
    summary = seed_demo_data(reset=True, generate_timetable=True)
    assert summary["divisions"] == 10
    assert summary["years"] == 4
    assert summary["teachers"] >= 15
    assert summary["subjects"] >= 20
    assert summary["validation_passed"] is True
    assert summary["scheduled_sessions"] == 250

    ctx = load_scheduling_context(clean_db)
    sessions = []
    for s in clean_db.timetable_sessions.find({"version_id": summary["generated_version_id"]}):
        s["id"] = str(s.pop("_id"))
        sessions.append(s)

    v = validate_timetable(sessions, ctx)
    assert v.is_valid is True
    assert v.teacher_conflicts == 0
    assert v.classroom_conflicts == 0
    assert v.laboratory_conflicts == 0
    assert v.division_conflicts == 0
    assert v.batch_conflicts == 0
    assert v.elective_sync_violations == 0
    assert v.missing_session_violations == 0

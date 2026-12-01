"""
Idempotent Demo Dataset Seeder & Demo Timetable Generator for the
Artificial Intelligence & Data Science (AI & DS) Department.

Run directly:
    python -m backend.app.seed.demo_data
"""
from datetime import datetime, timezone
import logging
import sys
from pathlib import Path
from typing import Any, Dict, List, Tuple
from pymongo import UpdateOne

if __name__ == "__main__" and not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
    __package__ = "backend.app.seed"

from ..auth import ensure_demo_admin_user
from ..database import ensure_indexes, get_sync_db
from ..engine.context import load_scheduling_context
from ..engine.feasibility import check_feasibility
from ..engine.solver import solve_timetable
from ..models.common import DAYS_OF_WEEK, new_id, parse_time_to_minutes
from ..models.schedule_config import BreakConfig, build_period_slots

logger = logging.getLogger("timetable.seed")


def _upsert(col, unique_filter: Dict[str, Any], doc_body: Dict[str, Any]) -> Dict[str, Any]:
    existing = col.find_one(unique_filter)
    if existing:
        col.update_one({"_id": existing["_id"]}, {"$set": doc_body})
        return col.find_one({"_id": existing["_id"]})
    doc = {"_id": new_id(), **doc_body}
    col.insert_one(doc)
    return doc


def seed_demo_data(reset: bool = False, generate_timetable: bool = True) -> Dict[str, Any]:
    db = get_sync_db()
    ensure_indexes(db)
    admin = ensure_demo_admin_user()

    if reset:
        for cname in [
            "departments",
            "academic_years",
            "divisions",
            "batches",
            "subjects",
            "teachers",
            "subject_allocations",
            "classrooms",
            "laboratories",
            "shifts",
            "time_slots",
            "electives",
            "scheduling_constraints",
            "timetable_versions",
            "timetable_sessions",
        ]:
            db[cname].delete_many({})

    # 1. Department
    dept = _upsert(
        db.departments,
        {"code": "AIDS"},
        {
            "code": "AIDS",
            "name": "Artificial Intelligence and Data Science",
            "hod_name": "Dr. Rajesh Kulkarni",
            "description": "B.E. Artificial Intelligence & Data Science Department (4 Years, 10 Divisions)",
        },
    )
    dept_id = str(dept["_id"])

    # 2. Classrooms (7 classrooms) & Laboratories (6 labs)
    classroom_specs = [
        ("CR-101", "Lecture Hall 101", "Main Academic Block", "1st Floor", 70, "general_classroom", ["Projector", "Smartboard"]),
        ("CR-102", "Lecture Hall 102", "Main Academic Block", "1st Floor", 70, "general_classroom", ["Projector", "Whiteboard"]),
        ("CR-103", "Lecture Hall 103", "Main Academic Block", "1st Floor", 70, "general_classroom", ["Projector", "Whiteboard"]),
        ("CR-104", "Lecture Hall 104", "Main Academic Block", "2nd Floor", 70, "general_classroom", ["Projector", "Audio System"]),
        ("CR-105", "Lecture Hall 105", "Main Academic Block", "2nd Floor", 70, "general_classroom", ["Projector", "Smartboard"]),
        ("CR-106", "Lecture Hall 106", "Main Academic Block", "2nd Floor", 70, "general_classroom", ["Projector", "Whiteboard"]),
        ("CR-107", "AI Seminar Hall 107", "AI & DS Wing", "3rd Floor", 80, "seminar_room", ["Projector", "Smartboard", "Audio System"]),
    ]
    classrooms: Dict[str, Dict[str, Any]] = {}
    for code, name, bldg, flr, cap, rtype, eq in classroom_specs:
        classrooms[code] = _upsert(
            db.classrooms,
            {"room_code": code},
            {
                "room_code": code,
                "name": name,
                "building": bldg,
                "floor": flr,
                "capacity": cap,
                "room_type": rtype,
                "available_days": list(DAYS_OF_WEEK),
                "unavailable_slots": [],
                "equipment": eq,
            },
        )

    lab_specs = [
        ("LAB-C1", "Programming Lab 1", "AI & DS Innovation Wing", "1st Floor", 25, "computer_lab", ["Desktop PCs (25)", "GCC/Python", "Projector"]),
        ("LAB-C2", "Systems & DBMS Lab 2", "AI & DS Innovation Wing", "1st Floor", 25, "computer_lab", ["Desktop PCs (25)", "PostgreSQL/MongoDB", "Projector"]),
        ("LAB-C3", "Data Science & Cloud Lab 3", "AI & DS Innovation Wing", "2nd Floor", 25, "computer_lab", ["Desktop PCs (25)", "Docker/Spark", "Projector"]),
        ("LAB-ML", "Machine Learning & AI Lab", "AI & DS Innovation Wing", "2nd Floor", 25, "computer_lab", ["Workstations (25)", "CUDA/Jupyter", "Projector"]),
        ("LAB-EC", "Basic Electronics Lab", "Engineering Sciences Block", "Ground Floor", 25, "electronics_lab", ["CRO", "Function Generators", "Breadboards"]),
        ("LAB-PH", "Engineering Physics Lab", "Engineering Sciences Block", "Ground Floor", 25, "specialized_lab", ["Optical Bench", "Laser Kits", "Spectrometer"]),
        ("LAB-DL", "Deep Learning & Big Data GPU Lab", "AI & DS Innovation Wing", "3rd Floor", 25, "specialized_lab", ["GPU Nodes", "Hadoop/Spark Cluster", "Projector"]),
    ]
    labs: Dict[str, Dict[str, Any]] = {}
    for code, name, bldg, flr, cap, rtype, eq in lab_specs:
        labs[code] = _upsert(
            db.laboratories,
            {"lab_code": code},
            {
                "lab_code": code,
                "name": name,
                "building": bldg,
                "floor": flr,
                "capacity": cap,
                "room_type": rtype,
                "supported_subject_ids": [],
                "equipment": eq,
                "available_days": list(DAYS_OF_WEEK),
                "unavailable_slots": [],
            },
        )

    # 3. Shifts: Morning (07:30-12:30) and Afternoon (12:30-17:30)
    morning_breaks = [BreakConfig(name="Morning Recess", after_period=3, duration_minutes=25)]
    morning_slots = [s.model_dump() for s in build_period_slots("07:30", 55, 5, morning_breaks)]
    afternoon_breaks = [BreakConfig(name="Afternoon Recess", after_period=3, duration_minutes=25)]
    afternoon_slots = [s.model_dump() for s in build_period_slots("12:30", 55, 5, afternoon_breaks)]

    morning_shift = _upsert(
        db.shifts,
        {"code": "MORNING"},
        {
            "code": "MORNING",
            "name": "Morning Shift (07:30 - 12:30)",
            "start_time": "07:30",
            "end_time": "12:30",
            "working_days": list(DAYS_OF_WEEK),
            "lecture_duration_minutes": 55,
            "num_periods": 5,
            "breaks": [b.model_dump() for b in morning_breaks],
            "period_slots": morning_slots,
            "available_room_ids": [],
            "assigned_year_ids": [],
            "assigned_division_ids": [],
        },
    )
    afternoon_shift = _upsert(
        db.shifts,
        {"code": "AFTERNOON"},
        {
            "code": "AFTERNOON",
            "name": "Afternoon Shift (12:30 - 17:30)",
            "start_time": "12:30",
            "end_time": "17:30",
            "working_days": list(DAYS_OF_WEEK),
            "lecture_duration_minutes": 55,
            "num_periods": 5,
            "breaks": [b.model_dump() for b in afternoon_breaks],
            "period_slots": afternoon_slots,
            "available_room_ids": [],
            "assigned_year_ids": [],
            "assigned_division_ids": [],
        },
    )

    for sh in (morning_shift, afternoon_shift):
        sh_id = str(sh["_id"])
        db.time_slots.delete_many({"shift_id": sh_id})
        ts_docs = []
        for day in sh["working_days"]:
            for ps in sh["period_slots"]:
                if not ps["is_break"]:
                    ts_docs.append({
                        "_id": new_id(),
                        "shift_id": sh_id,
                        "day": day,
                        "period_number": ps["period_number"],
                        "start_time": ps["start_time"],
                        "end_time": ps["end_time"],
                        "start_min": parse_time_to_minutes(ps["start_time"]),
                        "end_min": parse_time_to_minutes(ps["end_time"]),
                        "is_break": False,
                    })
        if ts_docs:
            db.time_slots.insert_many(ts_docs)

    morning_id = str(morning_shift["_id"])
    afternoon_id = str(afternoon_shift["_id"])

    # 4. Academic Years (4 years)
    year_specs = [
        ("FY", "First Year", 1, morning_id, 1),
        ("SY", "Second Year", 3, morning_id, 2),
        ("TY", "Third Year", 5, afternoon_id, 3),
        ("BE", "Final Year", 7, afternoon_id, 4),
    ]
    years: Dict[str, Dict[str, Any]] = {}
    for code, name, sem, sh_id, order in year_specs:
        years[code] = _upsert(
            db.academic_years,
            {"department_id": dept_id, "code": code},
            {
                "department_id": dept_id,
                "code": code,
                "name": name,
                "semester": sem,
                "shift_id": sh_id,
                "order": order,
            },
        )

    db.shifts.update_one({"_id": morning_shift["_id"]}, {"$set": {"assigned_year_ids": [str(years["FY"]["_id"]), str(years["SY"]["_id"])]}})
    db.shifts.update_one({"_id": afternoon_shift["_id"]}, {"$set": {"assigned_year_ids": [str(years["TY"]["_id"]), str(years["BE"]["_id"])]}})

    # 5. Divisions (10 divisions) & Practical Batches (3 batches each = 30 batches)
    div_specs = [
        ("FY", "FY-A", 60, morning_id),
        ("FY", "FY-B", 60, morning_id),
        ("FY", "FY-C", 60, morning_id),
        ("SY", "SY-A", 60, morning_id),
        ("SY", "SY-B", 60, morning_id),
        ("TY", "TY-A", 60, afternoon_id),
        ("TY", "TY-B", 60, afternoon_id),
        ("TY", "TY-C", 60, afternoon_id),
        ("BE", "BE-A", 60, afternoon_id),
        ("BE", "BE-B", 60, afternoon_id),
    ]
    divisions: Dict[str, Dict[str, Any]] = {}
    batches: Dict[str, List[Dict[str, Any]]] = {}
    for ycode, dcode, strength, sh_id in div_specs:
        yid = str(years[ycode]["_id"])
        div_doc = _upsert(
            db.divisions,
            {"department_id": dept_id, "code": dcode},
            {
                "department_id": dept_id,
                "academic_year_id": yid,
                "code": dcode,
                "name": dcode,
                "strength": strength,
                "shift_id": sh_id,
            },
        )
        divisions[dcode] = div_doc
        did = str(div_doc["_id"])
        div_batches = []
        for idx in (1, 2, 3):
            bcode = f"{dcode}{idx}"
            bdoc = _upsert(
                db.batches,
                {"division_id": did, "code": bcode},
                {
                    "division_id": did,
                    "academic_year_id": yid,
                    "code": bcode,
                    "name": f"Batch {bcode}",
                    "strength": 20,
                },
            )
            div_batches.append(bdoc)
        batches[dcode] = div_batches

    # 6. Subjects (24 realistic subjects across FY, SY, TY, BE including electives)
    # Format: (code, name, ycode, sem, stype, th_wk, pr_wk, th_dur, pr_dur, cr_type, lab_type, is_elec, diff)
    subject_specs = [
        # FY
        ("FY-M1", "Engineering Mathematics-I", "FY", 1, "theory", 4, 0, 1, 1, "general_classroom", None, False, "high"),
        ("FY-PC", "Programming in C", "FY", 1, "combined", 3, 1, 1, 2, "general_classroom", "computer_lab", False, "normal"),
        ("FY-BE", "Basic Electronics", "FY", 1, "combined", 3, 1, 1, 2, "general_classroom", "electronics_lab", False, "normal"),
        ("FY-EP", "Engineering Physics", "FY", 1, "combined", 2, 1, 1, 2, "general_classroom", "specialized_lab", False, "normal"),
        ("FY-EC", "Engineering Chemistry", "FY", 1, "theory", 2, 0, 1, 1, "general_classroom", None, False, "normal"),
        ("FY-CS", "Communication Skills", "FY", 1, "theory", 2, 0, 1, 1, "general_classroom", None, False, "normal"),
        # SY
        ("SY-DS", "Data Structures", "SY", 3, "combined", 4, 1, 1, 2, "general_classroom", "computer_lab", False, "high"),
        ("SY-DBMS", "Database Management Systems", "SY", 3, "combined", 3, 1, 1, 2, "general_classroom", "computer_lab", False, "normal"),
        ("SY-OOP", "Object-Oriented Programming", "SY", 3, "combined", 3, 1, 1, 2, "general_classroom", "computer_lab", False, "normal"),
        ("SY-CN", "Computer Networks", "SY", 3, "theory", 3, 0, 1, 1, "general_classroom", None, False, "normal"),
        ("SY-DM", "Discrete Mathematics", "SY", 3, "theory", 3, 0, 1, 1, "general_classroom", None, False, "high"),
        ("SY-OS", "Operating Systems", "SY", 3, "theory", 2, 0, 1, 1, "general_classroom", None, False, "normal"),
        # TY
        ("TY-ML", "Machine Learning", "TY", 5, "combined", 3, 1, 1, 2, "general_classroom", "computer_lab", False, "high"),
        ("TY-AI", "Artificial Intelligence", "TY", 5, "combined", 3, 1, 1, 2, "general_classroom", "computer_lab", False, "high"),
        ("TY-WT", "Web Technology", "TY", 5, "combined", 3, 1, 1, 2, "general_classroom", "computer_lab", False, "normal"),
        ("TY-SE", "Software Engineering", "TY", 5, "theory", 3, 0, 1, 1, "general_classroom", None, False, "normal"),
        ("TY-TOC", "Theory of Computation", "TY", 5, "theory", 3, 0, 1, 1, "general_classroom", None, False, "high"),
        ("TY-EL-CC", "Cloud Computing", "TY", 5, "theory", 3, 0, 1, 1, "general_classroom", None, True, "normal"),
        ("TY-EL-CS", "Cyber Security", "TY", 5, "theory", 3, 0, 1, 1, "general_classroom", None, True, "normal"),
        ("TY-EL-DM", "Data Mining & Warehousing", "TY", 5, "theory", 3, 0, 1, 1, "general_classroom", None, True, "normal"),
        # BE
        ("BE-DL", "Deep Learning", "BE", 7, "combined", 3, 1, 1, 2, "general_classroom", "specialized_lab", False, "high"),
        ("BE-BDA", "Big Data Analytics", "BE", 7, "combined", 3, 1, 1, 2, "general_classroom", "computer_lab", False, "normal"),
        ("BE-NLP", "Natural Language Processing", "BE", 7, "theory", 3, 0, 1, 1, "general_classroom", None, False, "high"),
        ("BE-MP", "Major Project", "BE", 7, "practical", 0, 1, 1, 2, "general_classroom", "computer_lab", False, "normal"),
        ("BE-EL-RL", "Reinforcement Learning", "BE", 7, "theory", 2, 0, 1, 1, "general_classroom", None, True, "normal"),
        ("BE-EL-CV", "Computer Vision & GenAI", "BE", 7, "theory", 2, 0, 1, 1, "general_classroom", None, True, "normal"),
    ]
    subjects: Dict[str, Dict[str, Any]] = {}
    for (code, name, ycode, sem, stype, th_wk, pr_wk, th_dur, pr_dur, cr_type, lab_type, is_elec, diff) in subject_specs:
        subjects[code] = _upsert(
            db.subjects,
            {"code": code},
            {
                "code": code,
                "name": name,
                "academic_year_id": str(years[ycode]["_id"]),
                "semester": sem,
                "applicable_division_ids": [],
                "subject_type": stype,
                "theory_sessions_per_week": th_wk,
                "practical_sessions_per_week": pr_wk,
                "lecture_duration_periods": th_dur,
                "practical_duration_periods": pr_dur,
                "requires_consecutive_theory": False,
                "required_classroom_type": cr_type,
                "required_lab_type": lab_type,
                "required_equipment": [],
                "is_elective": is_elec,
                "elective_group_id": None,
                "priority": 2 if diff == "high" else 1,
                "difficulty_level": diff,
                "full_division_practical": False,
            },
        )

    # Link specialized labs explicitly to supported subjects if helpful, or leave empty for type/equipment match
    db.laboratories.update_one(
        {"_id": labs["LAB-PH"]["_id"]},
        {"$set": {"supported_subject_ids": [str(subjects["FY-EP"]["_id"])]}},
    )
    db.laboratories.update_one(
        {"_id": labs["LAB-EC"]["_id"]},
        {"$set": {"supported_subject_ids": [str(subjects["FY-BE"]["_id"])]}},
    )

    # 7. Teachers (20 realistic faculty members across AI & DS)
    teacher_specs = [
        ("T001", "Dr. Rajesh Kulkarni", "rajesh.kulkarni@aids.college.edu", 4, 20, 2, list(DAYS_OF_WEEK), [{"day": "Saturday", "period_number": 5, "reason": "HOD Department Review"}], [{"day": "Tuesday", "period_number": 1}]),
        ("T002", "Dr. Sneha Deshmukh", "sneha.deshmukh@aids.college.edu", 5, 22, 3, list(DAYS_OF_WEEK), [], [{"day": "Monday", "period_number": 2}]),
        ("T003", "Prof. Vikram Joshi", "vikram.joshi@aids.college.edu", 4, 20, 2, list(DAYS_OF_WEEK), [{"day": "Monday", "period_number": 1, "reason": "Research Seminar"}], []),
        ("T004", "Prof. Priya Nair", "priya.nair@aids.college.edu", 4, 20, 2, list(DAYS_OF_WEEK), [], []),
        ("T005", "Dr. Amitabh Verma", "amitabh.verma@aids.college.edu", 4, 20, 2, list(DAYS_OF_WEEK), [], []),
        ("T006", "Prof. Kavita Sharma", "kavita.sharma@aids.college.edu", 4, 20, 2, list(DAYS_OF_WEEK), [], []),
        ("T007", "Prof. Rohan Patil", "rohan.patil@aids.college.edu", 4, 20, 2, list(DAYS_OF_WEEK), [], []),
        ("T008", "Dr. Meera Iyer", "meera.iyer@aids.college.edu", 4, 20, 2, ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"], [], []),
        ("T009", "Prof. Siddharth Rao", "siddharth.rao@aids.college.edu", 4, 20, 2, list(DAYS_OF_WEEK), [], []),
        ("T010", "Prof. Neha Kulkarni", "neha.kulkarni@aids.college.edu", 4, 20, 2, list(DAYS_OF_WEEK), [], []),
        ("T011", "Prof. Arjun Mehta", "arjun.mehta@aids.college.edu", 4, 20, 2, list(DAYS_OF_WEEK), [], []),
        ("T012", "Dr. Pooja Hegde", "pooja.hegde@aids.college.edu", 4, 20, 2, list(DAYS_OF_WEEK), [{"day": "Friday", "period_number": 5, "reason": "Lab Audit"}], []),
        ("T013", "Prof. Nikhil Bansal", "nikhil.bansal@aids.college.edu", 4, 20, 2, list(DAYS_OF_WEEK), [], []),
        ("T014", "Prof. Ananya Chatterjee", "ananya.c@aids.college.edu", 5, 22, 3, list(DAYS_OF_WEEK), [], []),
        ("T015", "Dr. Suresh Menon", "suresh.menon@aids.college.edu", 4, 20, 2, list(DAYS_OF_WEEK), [], []),
        ("T016", "Prof. Tanvi Gokhale", "tanvi.gokhale@aids.college.edu", 5, 22, 2, list(DAYS_OF_WEEK), [], []),
        ("T017", "Prof. Harshvardhan Singh", "harsh.singh@aids.college.edu", 5, 22, 2, list(DAYS_OF_WEEK), [], []),
        ("T018", "Dr. Divya Krishnan", "divya.krishnan@aids.college.edu", 5, 22, 2, list(DAYS_OF_WEEK), [], []),
        ("T019", "Prof. Aditya Deshpande", "aditya.deshpande@aids.college.edu", 4, 20, 2, list(DAYS_OF_WEEK), [], []),
        ("T020", "Dr. Swati Bhattacharya", "swati.bhattacharya@aids.college.edu", 4, 20, 2, list(DAYS_OF_WEEK), [], []),
    ]
    teachers: Dict[str, Dict[str, Any]] = {}
    for tid, name, email, m_day, m_wk, m_consec, avail_days, unavail, pref in teacher_specs:
        teachers[tid] = _upsert(
            db.teachers,
            {"teacher_id": tid},
            {
                "teacher_id": tid,
                "name": name,
                "department_id": dept_id,
                "email": email,
                "phone": "+91-9820000" + tid[-3:],
                "subject_ids": [],
                "assigned_year_ids": [],
                "assigned_division_ids": [],
                "available_days": avail_days,
                "unavailable_slots": unavail,
                "preferred_slots": pref,
                "max_sessions_per_day": m_day,
                "max_sessions_per_week": m_wk,
                "max_consecutive_sessions": m_consec,
            },
        )

    pending_allocs: List[Tuple[Dict[str, Any], Dict[str, Any]]] = []

    def _alloc(div_code: str, subj_code: str, cat: str, teacher_codes: List[str], batch_idx: int = None):
        div_doc = divisions[div_code]
        subj_doc = subjects[subj_code]
        bid = str(batches[div_code][batch_idx]["_id"]) if batch_idx is not None else None
        t_ids = [str(teachers[tc]["_id"]) for tc in teacher_codes]
        pending_allocs.append((
            {
                "subject_id": str(subj_doc["_id"]),
                "division_id": str(div_doc["_id"]),
                "batch_id": bid,
                "session_category": cat,
            },
            {
                "subject_id": str(subj_doc["_id"]),
                "academic_year_id": str(div_doc["academic_year_id"]),
                "division_id": str(div_doc["_id"]),
                "batch_id": bid,
                "session_category": cat,
                "teacher_ids": t_ids,
                "preferred_room_id": None,
                "sessions_per_week": None,
                "duration_periods": None,
                "is_joint_teaching": len(t_ids) > 1,
            },
        ))

    # --- FY Allocations (Morning) ---
    # Shared teachers across FY-A/B/C + different teachers for different divisions
    _alloc("FY-A", "FY-M1", "theory", ["T005"])
    _alloc("FY-B", "FY-M1", "theory", ["T005"])
    _alloc("FY-C", "FY-M1", "theory", ["T006"])

    _alloc("FY-A", "FY-PC", "theory", ["T007"])
    _alloc("FY-B", "FY-PC", "theory", ["T007"])
    _alloc("FY-C", "FY-PC", "theory", ["T009"])

    _alloc("FY-A", "FY-BE", "theory", ["T010"])
    _alloc("FY-B", "FY-BE", "theory", ["T010"])
    _alloc("FY-C", "FY-BE", "theory", ["T011"])

    _alloc("FY-A", "FY-EP", "theory", ["T012"])
    _alloc("FY-B", "FY-EP", "theory", ["T012"])
    _alloc("FY-C", "FY-EP", "theory", ["T012"])

    _alloc("FY-A", "FY-EC", "theory", ["T013"])
    _alloc("FY-B", "FY-EC", "theory", ["T013"])
    _alloc("FY-C", "FY-EC", "theory", ["T013"])

    _alloc("FY-A", "FY-CS", "theory", ["T014"])
    _alloc("FY-B", "FY-CS", "theory", ["T014"])
    _alloc("FY-C", "FY-CS", "theory", ["T014"])

    # FY Practical Batches (different teachers per batch!)
    for dcode, t_pc, t_be, t_ep in [
        ("FY-A", ["T007", "T009", "T019"], ["T010", "T011", "T020"], ["T012", "T019", "T008"]),
        ("FY-B", ["T007", "T019", "T016"], ["T010", "T020", "T017"], ["T012", "T020", "T008"]),
        ("FY-C", ["T009", "T016", "T019"], ["T011", "T017", "T020"], ["T012", "T008", "T019"]),
    ]:
        for b_i in range(3):
            _alloc(dcode, "FY-PC", "practical", [t_pc[b_i]], batch_idx=b_i)
            _alloc(dcode, "FY-BE", "practical", [t_be[b_i]], batch_idx=b_i)
            _alloc(dcode, "FY-EP", "practical", [t_ep[b_i]], batch_idx=b_i)

    # --- SY Allocations (Morning) ---
    _alloc("SY-A", "SY-DS", "theory", ["T003"])
    _alloc("SY-B", "SY-DS", "theory", ["T004"])
    _alloc("SY-A", "SY-DBMS", "theory", ["T006"])
    _alloc("SY-B", "SY-DBMS", "theory", ["T006"])
    _alloc("SY-A", "SY-OOP", "theory", ["T011"])
    _alloc("SY-B", "SY-OOP", "theory", ["T019"])
    _alloc("SY-A", "SY-CN", "theory", ["T015"])
    _alloc("SY-B", "SY-CN", "theory", ["T015"])
    _alloc("SY-A", "SY-DM", "theory", ["T005"])
    _alloc("SY-B", "SY-DM", "theory", ["T008"])
    _alloc("SY-A", "SY-OS", "theory", ["T020"])
    _alloc("SY-B", "SY-OS", "theory", ["T020"])

    for dcode, t_ds, t_db, t_oop in [
        ("SY-A", ["T003", "T004", "T019"], ["T006", "T010", "T015"], ["T011", "T017", "T009"]),
        ("SY-B", ["T004", "T003", "T020"], ["T006", "T015", "T020"], ["T019", "T011", "T017"]),
    ]:
        for b_i in range(3):
            _alloc(dcode, "SY-DS", "practical", [t_ds[b_i]], batch_idx=b_i)
            _alloc(dcode, "SY-DBMS", "practical", [t_db[b_i]], batch_idx=b_i)
            _alloc(dcode, "SY-OOP", "practical", [t_oop[b_i]], batch_idx=b_i)

    # --- TY Allocations (Afternoon) ---
    # Dr. Sneha Deshmukh (T002) teaches ML across TY-A, TY-B, TY-C!
    _alloc("TY-A", "TY-ML", "theory", ["T002"])
    _alloc("TY-B", "TY-ML", "theory", ["T002"])
    _alloc("TY-C", "TY-ML", "theory", ["T002"])

    _alloc("TY-A", "TY-AI", "theory", ["T001"])
    _alloc("TY-B", "TY-AI", "theory", ["T018"])
    _alloc("TY-C", "TY-AI", "theory", ["T018"])

    _alloc("TY-A", "TY-WT", "theory", ["T009"])
    _alloc("TY-B", "TY-WT", "theory", ["T014"])
    _alloc("TY-C", "TY-WT", "theory", ["T014"])

    # Jointly taught session: TY-SE in TY-A taught by Dr. Rajesh Kulkarni (T001) & Prof. Ananya Chatterjee (T014)
    _alloc("TY-A", "TY-SE", "theory", ["T001", "T014"])
    _alloc("TY-B", "TY-SE", "theory", ["T010"])
    _alloc("TY-C", "TY-SE", "theory", ["T010"])

    _alloc("TY-A", "TY-TOC", "theory", ["T008"])
    _alloc("TY-B", "TY-TOC", "theory", ["T008"])
    _alloc("TY-C", "TY-TOC", "theory", ["T005"])

    for dcode, t_ml, t_ai, t_wt in [
        ("TY-A", ["T002", "T018", "T003"], ["T001", "T015", "T010"], ["T009", "T014", "T016"]),
        ("TY-B", ["T002", "T003", "T018"], ["T018", "T015", "T004"], ["T014", "T009", "T016"]),
        ("TY-C", ["T003", "T002", "T004"], ["T018", "T001", "T015"], ["T014", "T016", "T009"]),
    ]:
        for b_i in range(3):
            _alloc(dcode, "TY-ML", "practical", [t_ml[b_i]], batch_idx=b_i)
            _alloc(dcode, "TY-AI", "practical", [t_ai[b_i]], batch_idx=b_i)
            _alloc(dcode, "TY-WT", "practical", [t_wt[b_i]], batch_idx=b_i)

    # --- BE Allocations (Afternoon) ---
    _alloc("BE-A", "BE-DL", "theory", ["T018"])
    _alloc("BE-B", "BE-DL", "theory", ["T002"])
    _alloc("BE-A", "BE-BDA", "theory", ["T013"])
    _alloc("BE-B", "BE-BDA", "theory", ["T013"])
    _alloc("BE-A", "BE-NLP", "theory", ["T004"])
    _alloc("BE-B", "BE-NLP", "theory", ["T004"])

    for dcode, t_dl, t_bda, t_mp in [
        ("BE-A", ["T018", "T002", "T019"], ["T013", "T011", "T017"], ["T001", "T012", "T007"]),
        ("BE-B", ["T002", "T018", "T020"], ["T013", "T017", "T011"], ["T012", "T001", "T007"]),
    ]:
        for b_i in range(3):
            _alloc(dcode, "BE-DL", "practical", [t_dl[b_i]], batch_idx=b_i)
            _alloc(dcode, "BE-BDA", "practical", [t_bda[b_i]], batch_idx=b_i)
            _alloc(dcode, "BE-MP", "practical", [t_mp[b_i]], batch_idx=b_i)

    if pending_allocs:
        if reset:
            db.subject_allocations.insert_many([{"_id": new_id(), **body} for _f, body in pending_allocs])
        else:
            db.subject_allocations.bulk_write([
                UpdateOne(filt, {"$set": body, "$setOnInsert": {"_id": new_id()}}, upsert=True)
                for filt, body in pending_allocs
            ])

    # 8. Electives (Synchronized across divisions!)
    _upsert(
        db.electives,
        {"code": "TY-EL1"},
        {
            "code": "TY-EL1",
            "name": "TY Professional Elective I (Synchronized)",
            "academic_year_id": str(years["TY"]["_id"]),
            "division_ids": [str(divisions["TY-A"]["_id"]), str(divisions["TY-B"]["_id"]), str(divisions["TY-C"]["_id"])],
            "sessions_per_week": 3,
            "duration_periods": 1,
            "synchronize_divisions": True,
            "options": [
                {
                    "subject_id": str(subjects["TY-EL-CC"]["_id"]),
                    "teacher_ids": [str(teachers["T015"]["_id"])],
                    "classroom_id": str(classrooms["CR-101"]["_id"]),
                    "student_group_name": "Track A: Cloud Computing",
                    "division_id": None,
                },
                {
                    "subject_id": str(subjects["TY-EL-CS"]["_id"]),
                    "teacher_ids": [str(teachers["T016"]["_id"])],
                    "classroom_id": str(classrooms["CR-102"]["_id"]),
                    "student_group_name": "Track B: Cyber Security",
                    "division_id": None,
                },
                {
                    "subject_id": str(subjects["TY-EL-DM"]["_id"]),
                    "teacher_ids": [str(teachers["T017"]["_id"])],
                    "classroom_id": str(classrooms["CR-103"]["_id"]),
                    "student_group_name": "Track C: Data Mining",
                    "division_id": None,
                },
            ],
        },
    )

    _upsert(
        db.electives,
        {"code": "BE-EL1"},
        {
            "code": "BE-EL1",
            "name": "BE Honors Elective I (Synchronized)",
            "academic_year_id": str(years["BE"]["_id"]),
            "division_ids": [str(divisions["BE-A"]["_id"]), str(divisions["BE-B"]["_id"])],
            "sessions_per_week": 2,
            "duration_periods": 1,
            "synchronize_divisions": True,
            "options": [
                {
                    "subject_id": str(subjects["BE-EL-RL"]["_id"]),
                    "teacher_ids": [str(teachers["T005"]["_id"])],
                    "classroom_id": str(classrooms["CR-104"]["_id"]),
                    "student_group_name": "Track A: Reinforcement Learning",
                    "division_id": None,
                },
                {
                    "subject_id": str(subjects["BE-EL-CV"]["_id"]),
                    "teacher_ids": [str(teachers["T006"]["_id"])],
                    "classroom_id": str(classrooms["CR-105"]["_id"]),
                    "student_group_name": "Track B: Computer Vision & GenAI",
                    "division_id": None,
                },
            ],
        },
    )

    # 9. Global Scheduling Constraints
    _upsert(
        db.scheduling_constraints,
        {"config_key": "global"},
        {
            "config_key": "global",
            "department_id": dept_id,
            "working_days": list(DAYS_OF_WEEK),
            "solver_time_limit_seconds": 30,
            "max_consecutive_lectures_per_division": 3,
            "max_difficult_subjects_per_day": 2,
            "avoid_student_gaps_weight": 8,
            "avoid_teacher_gaps_weight": 6,
            "spread_subjects_weight": 8,
            "preferred_slot_weight": 5,
            "practical_spread_weight": 7,
            "workload_balance_weight": 5,
            "room_utilization_weight": 3,
            "avoid_excessive_shifts_weight": 6,
            "enforce_elective_sync": True,
        },
    )

    summary: Dict[str, Any] = {
        "department": dept["name"],
        "years": db.academic_years.count_documents({}),
        "divisions": db.divisions.count_documents({}),
        "batches": db.batches.count_documents({}),
        "subjects": db.subjects.count_documents({}),
        "teachers": db.teachers.count_documents({}),
        "allocations": db.subject_allocations.count_documents({}),
        "classrooms": db.classrooms.count_documents({}),
        "laboratories": db.laboratories.count_documents({}),
        "shifts": db.shifts.count_documents({}),
        "electives": db.electives.count_documents({}),
    }

    if generate_timetable:
        ctx = load_scheduling_context(db)
        feas = check_feasibility(ctx)
        summary["feasibility"] = feas.model_dump()
        if not feas.is_feasible:
            raise RuntimeError(f"Demo dataset feasibility failed: {feas.errors}")

        result = solve_timetable(ctx, time_limit_seconds=45)
        if result["solver_status"] not in ("OPTIMAL", "FEASIBLE") or not result["validation"]["is_valid"]:
            raise RuntimeError(f"Demo timetable generation failed: {result.get('issues')}")

        db.timetable_versions.update_many({}, {"$set": {"is_active": False}})
        version_id = new_id()
        val = result["validation"]
        qi = result["quality_indicators"]
        sessions = result["sessions"]
        version_doc = {
            "_id": version_id,
            "name": "AI & DS Department Demo Timetable",
            "department_id": dept_id,
            "academic_year_ids": ctx["target_year_ids"],
            "solver_status": result["solver_status"],
            "optimization_score": result["optimization_score"],
            "quality_indicators": qi,
            "metrics": {
                "total_sessions": len(sessions),
                "scheduled_sessions": len(sessions),
                "unscheduled_sessions": 0,
                "teacher_conflicts": val["teacher_conflicts"],
                "classroom_conflicts": val["classroom_conflicts"],
                "laboratory_conflicts": val["laboratory_conflicts"],
                "division_conflicts": val["division_conflicts"],
                "batch_conflicts": val["batch_conflicts"],
                "teacher_utilization_pct": qi.get("teacher_utilization_pct", 0.0),
                "room_utilization_pct": qi.get("room_utilization_pct", 0.0),
                "solve_time_seconds": result.get("solve_time_seconds", 0.0),
            },
            "validation_passed": val["is_valid"],
            "validation_report": val,
            "is_active": True,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "created_by": admin.get("email", "admin"),
            "parent_version_id": None,
        }
        db.timetable_versions.insert_one(version_doc)
        db.timetable_sessions.insert_many([{"_id": new_id(), "version_id": version_id, **s} for s in sessions])

        summary["generated_version_id"] = version_id
        summary["solver_status"] = result["solver_status"]
        summary["optimization_score"] = result["optimization_score"]
        summary["scheduled_sessions"] = len(sessions)
        summary["validation_passed"] = val["is_valid"]

    return summary


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    res = seed_demo_data(reset=True, generate_timetable=True)
    print("Demo Seed & Generation Complete:")
    for k, v in res.items():
        if k != "feasibility":
            print(f"  {k}: {v}")

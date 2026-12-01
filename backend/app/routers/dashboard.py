from collections import defaultdict
from fastapi import APIRouter, Depends
from ..auth import get_current_admin
from ..database import get_sync_db
from ..engine.context import load_scheduling_context
from ..engine.feasibility import check_feasibility
from ..models.common import serialize_doc

router = APIRouter(prefix="/api/dashboard", tags=["Dashboard & Analytics"], dependencies=[Depends(get_current_admin)])


@router.get("/summary")
def get_dashboard_summary():
    db = get_sync_db()
    total_years = db.academic_years.count_documents({})
    total_divisions = db.divisions.count_documents({})
    total_teachers = db.teachers.count_documents({})
    total_subjects = db.subjects.count_documents({})
    total_classrooms = db.classrooms.count_documents({})
    total_labs = db.laboratories.count_documents({})

    latest_version = db.timetable_versions.find_one({"is_active": True}, sort=[("created_at", -1)])
    if not latest_version:
        latest_version = db.timetable_versions.find_one({}, sort=[("created_at", -1)])

    ctx = load_scheduling_context(db)
    feasibility = check_feasibility(ctx)

    scheduled_sessions = 0
    pending_sessions = feasibility.total_required_sessions
    scheduling_conflicts = len(feasibility.errors)
    teacher_util_pct = 0.0
    room_util_pct = 0.0
    latest_out = None

    if latest_version:
        vid = str(latest_version["_id"])
        scheduled_sessions = db.timetable_sessions.count_documents({"version_id": vid})
        metrics = latest_version.get("metrics", {})
        pending_sessions = max(0, metrics.get("unscheduled_sessions", 0))
        scheduling_conflicts = (
            metrics.get("teacher_conflicts", 0)
            + metrics.get("classroom_conflicts", 0)
            + metrics.get("laboratory_conflicts", 0)
            + metrics.get("division_conflicts", 0)
            + metrics.get("batch_conflicts", 0)
        )
        teacher_util_pct = metrics.get("teacher_utilization_pct", 0.0)
        room_util_pct = metrics.get("room_utilization_pct", 0.0)
        latest_out = serialize_doc(latest_version)

    return {
        "counts": {
            "academic_years": total_years,
            "divisions": total_divisions,
            "teachers": total_teachers,
            "subjects": total_subjects,
            "classrooms": total_classrooms,
            "laboratories": total_labs,
            "scheduled_sessions": scheduled_sessions,
            "pending_sessions": pending_sessions,
            "scheduling_conflicts": scheduling_conflicts,
            "feasibility_issues": len(feasibility.errors),
        },
        "utilization": {
            "teacher_utilization_pct": teacher_util_pct,
            "room_utilization_pct": room_util_pct,
        },
        "latest_timetable": latest_out,
        "feasibility": feasibility.model_dump(),
    }


@router.get("/analytics")
def get_analytics():
    db = get_sync_db()
    latest = db.timetable_versions.find_one({"is_active": True}, sort=[("created_at", -1)])
    if not latest:
        latest = db.timetable_versions.find_one({}, sort=[("created_at", -1)])

    teachers = {str(t["_id"]): t for t in db.teachers.find({})}
    classrooms = {str(c["_id"]): c for c in db.classrooms.find({})}
    labs = {str(l["_id"]): l for l in db.laboratories.find({})}
    years = {str(y["_id"]): y for y in db.academic_years.find({})}
    shifts = {str(s["_id"]): s for s in db.shifts.find({})}

    sessions = list(db.timetable_sessions.find({"version_id": str(latest["_id"])})) if latest else []

    teacher_periods = defaultdict(int)
    room_periods = defaultdict(int)
    session_type_counts = defaultdict(int)
    day_counts = defaultdict(int)
    year_counts = defaultdict(int)
    shift_counts = defaultdict(int)

    for s in sessions:
        dur = int(s.get("duration_periods", 1))
        for tid in s.get("teacher_ids", []):
            teacher_periods[tid] += dur
        room_periods[s["room_id"]] += dur
        session_type_counts[s.get("session_type", "theory")] += 1
        day_counts[s["day"]] += 1
        ycode = years.get(s.get("academic_year_id"), {}).get("code", s.get("year_code", "Other"))
        year_counts[ycode] += 1
        sname = shifts.get(s.get("shift_id"), {}).get("name", "Shift")
        shift_counts[sname] += 1

    teacher_chart = []
    for tid, t in sorted(teachers.items(), key=lambda x: x[1].get("name", "")):
        assigned = teacher_periods.get(tid, 0)
        max_w = t.get("max_sessions_per_week", 18)
        teacher_chart.append({
            "name": t["name"].replace("Dr. ", "").replace("Prof. ", ""),
            "full_name": t["name"],
            "assigned_periods": assigned,
            "max_periods": max_w,
            "utilization_pct": round(100.0 * assigned / max(1, max_w), 1),
        })

    room_chart = []
    for cid, c in classrooms.items():
        used = room_periods.get(cid, 0)
        room_chart.append({
            "name": c["room_code"],
            "full_name": c["name"],
            "kind": "Classroom",
            "used_periods": used,
        })
    for lid, l in labs.items():
        used = room_periods.get(lid, 0)
        room_chart.append({
            "name": l["lab_code"],
            "full_name": l["name"],
            "kind": "Laboratory",
            "used_periods": used,
        })

    return {
        "version_name": latest.get("name") if latest else None,
        "teacher_workload": teacher_chart,
        "room_utilization": room_chart,
        "session_types": [{"name": k.title(), "count": v} for k, v in session_type_counts.items()],
        "sessions_by_day": [{"day": d, "count": day_counts.get(d, 0)} for d in ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"]],
        "sessions_by_year": [{"year": k, "count": v} for k, v in year_counts.items()],
        "sessions_by_shift": [{"shift": k, "count": v} for k, v in shift_counts.items()],
    }

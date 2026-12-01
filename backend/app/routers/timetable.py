from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from ..auth import get_current_admin
from ..config import get_settings
from ..database import get_sync_db
from ..engine.context import load_scheduling_context
from ..engine.feasibility import check_feasibility
from ..engine.solver import solve_timetable
from ..engine.time_utils import get_shift_teaching_periods
from ..engine.validator import validate_timetable
from ..models.common import new_id, serialize_doc, serialize_docs
from ..models.timetable import (
    BulkLockRequest,
    GenerateTimetableRequest,
    SessionEditRequest,
)

router = APIRouter(prefix="/api/timetable", tags=["Timetable Engine & Management"], dependencies=[Depends(get_current_admin)])


@router.post("/feasibility")
def run_feasibility_check(
    department_id: Optional[str] = Query(None),
    academic_year_ids: Optional[List[str]] = Query(None),
):
    db = get_sync_db()
    ctx = load_scheduling_context(db, department_id=department_id, academic_year_ids=academic_year_ids)
    report = check_feasibility(ctx)
    return report.model_dump()


def _save_generated_version(
    db,
    name: str,
    ctx: Dict[str, Any],
    result: Dict[str, Any],
    created_by: str,
    parent_version_id: Optional[str] = None,
) -> Dict[str, Any]:
    validation = result["validation"]
    version_id = new_id()
    db.timetable_versions.update_many({}, {"$set": {"is_active": False}})

    qi = result.get("quality_indicators", {})
    sessions = result["sessions"]
    version_doc = {
        "_id": version_id,
        "name": name,
        "department_id": None,
        "academic_year_ids": ctx.get("target_year_ids", []),
        "solver_status": result["solver_status"],
        "optimization_score": result["optimization_score"],
        "quality_indicators": qi,
        "metrics": {
            "total_sessions": len(sessions) + result.get("unscheduled_count", 0),
            "scheduled_sessions": len(sessions),
            "unscheduled_sessions": result.get("unscheduled_count", 0),
            "teacher_conflicts": validation["teacher_conflicts"],
            "classroom_conflicts": validation["classroom_conflicts"],
            "laboratory_conflicts": validation["laboratory_conflicts"],
            "division_conflicts": validation["division_conflicts"],
            "batch_conflicts": validation["batch_conflicts"],
            "teacher_utilization_pct": qi.get("teacher_utilization_pct", 0.0),
            "room_utilization_pct": qi.get("room_utilization_pct", 0.0),
            "solve_time_seconds": result.get("solve_time_seconds", 0.0),
        },
        "validation_passed": validation["is_valid"],
        "validation_report": validation,
        "is_active": True,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "created_by": created_by,
        "parent_version_id": parent_version_id,
    }
    db.timetable_versions.insert_one(version_doc)

    session_docs = []
    for s in sessions:
        doc = {"_id": new_id(), "version_id": version_id, **s}
        session_docs.append(doc)
    if session_docs:
        db.timetable_sessions.insert_many(session_docs)

    return serialize_doc(version_doc)


@router.post("/generate")
def generate_timetable(
    payload: GenerateTimetableRequest,
    current_admin: dict = Depends(get_current_admin),
):
    db = get_sync_db()
    settings = get_settings()
    ctx = load_scheduling_context(
        db,
        department_id=payload.department_id,
        academic_year_ids=payload.academic_year_ids or None,
    )
    time_limit = payload.time_limit_seconds or ctx.get("constraints", {}).get(
        "solver_time_limit_seconds", settings.DEFAULT_SOLVER_TIME_LIMIT_SECONDS
    )

    locked_sessions: Optional[List[Dict[str, Any]]] = None
    if payload.base_version_id:
        locked_sessions = serialize_docs(
            list(db.timetable_sessions.find({"version_id": payload.base_version_id, "is_locked": True}))
        )

    result = solve_timetable(ctx, time_limit_seconds=int(time_limit), locked_sessions=locked_sessions)
    if result["solver_status"] not in ("OPTIMAL", "FEASIBLE") or not result["validation"] or not result["validation"]["is_valid"]:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={
                "message": "Timetable generation failed feasibility or validation checks.",
                "solver_status": result["solver_status"],
                "issues": result.get("issues", []),
                "feasibility": result.get("feasibility"),
                "validation": result.get("validation"),
            },
        )

    saved_version = _save_generated_version(
        db,
        name=payload.name,
        ctx=ctx,
        result=result,
        created_by=current_admin.get("email", "admin"),
        parent_version_id=payload.base_version_id,
    )
    return {
        "version": saved_version,
        "solver_status": result["solver_status"],
        "optimization_score": result["optimization_score"],
        "quality_indicators": result["quality_indicators"],
        "validation": result["validation"],
    }


@router.post("/regenerate-remaining")
def regenerate_remaining(
    payload: GenerateTimetableRequest,
    current_admin: dict = Depends(get_current_admin),
):
    if not payload.base_version_id:
        raise HTTPException(status_code=400, detail="base_version_id is required to regenerate remaining timetable")
    db = get_sync_db()
    base = db.timetable_versions.find_one({"_id": payload.base_version_id})
    if not base:
        raise HTTPException(status_code=404, detail="Base timetable version not found")

    settings = get_settings()
    ctx = load_scheduling_context(
        db,
        department_id=payload.department_id,
        academic_year_ids=payload.academic_year_ids or base.get("academic_year_ids") or None,
    )
    time_limit = payload.time_limit_seconds or ctx.get("constraints", {}).get(
        "solver_time_limit_seconds", settings.DEFAULT_SOLVER_TIME_LIMIT_SECONDS
    )
    locked_sessions = serialize_docs(
        list(db.timetable_sessions.find({"version_id": payload.base_version_id, "is_locked": True}))
    )

    result = solve_timetable(ctx, time_limit_seconds=int(time_limit), locked_sessions=locked_sessions)
    if result["solver_status"] not in ("OPTIMAL", "FEASIBLE") or not result["validation"] or not result["validation"]["is_valid"]:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={
                "message": "Partial regeneration could not satisfy all constraints with locked sessions preserved.",
                "solver_status": result["solver_status"],
                "issues": result.get("issues", []),
                "validation": result.get("validation"),
            },
        )

    new_name = payload.name if payload.name != "Department Timetable" else f"{base['name']} (Regenerated)"
    saved_version = _save_generated_version(
        db,
        name=new_name,
        ctx=ctx,
        result=result,
        created_by=current_admin.get("email", "admin"),
        parent_version_id=payload.base_version_id,
    )
    return {
        "version": saved_version,
        "locked_preserved_count": len(locked_sessions),
        "solver_status": result["solver_status"],
        "optimization_score": result["optimization_score"],
        "validation": result["validation"],
    }


@router.get("/versions")
def list_versions():
    db = get_sync_db()
    return serialize_docs(list(db.timetable_versions.find({}).sort("created_at", -1)))


@router.get("/versions/compare")
def compare_versions(v1: str = Query(...), v2: str = Query(...)):
    db = get_sync_db()
    doc1 = db.timetable_versions.find_one({"_id": v1})
    doc2 = db.timetable_versions.find_one({"_id": v2})
    if not doc1 or not doc2:
        raise HTTPException(status_code=404, detail="One or both timetable versions not found")
    s1 = serialize_docs(list(db.timetable_sessions.find({"version_id": v1})))
    s2 = serialize_docs(list(db.timetable_sessions.find({"version_id": v2})))

    sig1 = {(s["division_id"], s.get("batch_id"), s["subject_id"], s["day"], s["period_number"], s["room_id"]) for s in s1}
    sig2 = {(s["division_id"], s.get("batch_id"), s["subject_id"], s["day"], s["period_number"], s["room_id"]) for s in s2}
    return {
        "version_1": serialize_doc(doc1),
        "version_2": serialize_doc(doc2),
        "identical_placements": len(sig1 & sig2),
        "changed_placements": len(sig1 ^ sig2),
    }


@router.get("/versions/{version_id}")
def get_version_detail(
    version_id: str,
    academic_year_id: Optional[str] = Query(None),
    division_id: Optional[str] = Query(None),
    teacher_id: Optional[str] = Query(None),
    room_id: Optional[str] = Query(None),
    batch_id: Optional[str] = Query(None),
):
    db = get_sync_db()
    ver = db.timetable_versions.find_one({"_id": version_id})
    if not ver:
        raise HTTPException(status_code=404, detail="Timetable version not found")

    filt: Dict[str, Any] = {"version_id": version_id}
    if academic_year_id:
        filt["academic_year_id"] = academic_year_id
    if division_id:
        filt["division_id"] = division_id
    if teacher_id:
        filt["teacher_ids"] = teacher_id
    if room_id:
        filt["room_id"] = room_id
    if batch_id:
        filt["batch_id"] = batch_id

    sessions = serialize_docs(list(db.timetable_sessions.find(filt).sort([("day", 1), ("period_number", 1)])))
    return {
        "version": serialize_doc(ver),
        "sessions": sessions,
    }


@router.post("/versions/{version_id}/activate")
def activate_version(version_id: str):
    db = get_sync_db()
    ver = db.timetable_versions.find_one({"_id": version_id})
    if not ver:
        raise HTTPException(status_code=404, detail="Timetable version not found")
    db.timetable_versions.update_many({}, {"$set": {"is_active": False}})
    updated = db.timetable_versions.find_one_and_update(
        {"_id": version_id},
        {"$set": {"is_active": True}},
        return_document=True,
    )
    return serialize_doc(updated)


@router.delete("/versions/{version_id}")
def delete_version(version_id: str):
    db = get_sync_db()
    res = db.timetable_versions.delete_one({"_id": version_id})
    if res.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Timetable version not found")
    db.timetable_sessions.delete_many({"version_id": version_id})
    return {"message": "Timetable version deleted"}


@router.post("/versions/{version_id}/validate")
def validate_version(version_id: str):
    db = get_sync_db()
    ver = db.timetable_versions.find_one({"_id": version_id})
    if not ver:
        raise HTTPException(status_code=404, detail="Timetable version not found")
    ctx = load_scheduling_context(db, academic_year_ids=ver.get("academic_year_ids") or None)
    sessions = serialize_docs(list(db.timetable_sessions.find({"version_id": version_id})))
    validation = validate_timetable(sessions, ctx)
    return validation.model_dump()


@router.post("/versions/{version_id}/bulk-lock")
def bulk_lock_sessions(version_id: str, payload: BulkLockRequest):
    db = get_sync_db()
    if not db.timetable_versions.find_one({"_id": version_id}):
        raise HTTPException(status_code=404, detail="Timetable version not found")

    filt: Dict[str, Any] = {"version_id": version_id}
    if payload.scope == "session":
        filt["_id"] = payload.target_id
    elif payload.scope == "division":
        filt["division_id"] = payload.target_id
    elif payload.scope == "teacher":
        filt["teacher_ids"] = payload.target_id

    res = db.timetable_sessions.update_many(
        filt,
        {"$set": {"is_locked": payload.locked, "lock_scope": payload.scope if payload.locked else None}},
    )
    return {"modified_count": res.modified_count, "locked": payload.locked}


@router.put("/sessions/{session_id}")
def edit_session(session_id: str, payload: SessionEditRequest):
    """
    Modify a session (move slot, change room, change teachers, lock/unlock).
    Every modification triggers full conflict validation; invalid changes are rejected.
    """
    db = get_sync_db()
    existing = db.timetable_sessions.find_one({"_id": session_id})
    if not existing:
        raise HTTPException(status_code=404, detail="Timetable session not found")

    version_id = existing["version_id"]
    ver = db.timetable_versions.find_one({"_id": version_id})
    if not ver:
        raise HTTPException(status_code=404, detail="Parent timetable version not found")

    candidate = dict(existing)
    if payload.day is not None:
        candidate["day"] = payload.day
    if payload.period_number is not None:
        candidate["period_number"] = payload.period_number
    if payload.shift_id is not None:
        candidate["shift_id"] = payload.shift_id
    if payload.room_id is not None:
        candidate["room_id"] = payload.room_id
        lab = db.laboratories.find_one({"_id": payload.room_id})
        cr = db.classrooms.find_one({"_id": payload.room_id})
        if lab:
            candidate["room_kind"] = "laboratory"
            candidate["room_name"] = lab["name"]
            candidate["room_code"] = lab["lab_code"]
        elif cr:
            candidate["room_kind"] = "classroom"
            candidate["room_name"] = cr["name"]
            candidate["room_code"] = cr["room_code"]
        else:
            raise HTTPException(status_code=404, detail="Target classroom/laboratory not found")
    if payload.room_kind is not None:
        candidate["room_kind"] = payload.room_kind
    if payload.teacher_ids is not None:
        candidate["teacher_ids"] = payload.teacher_ids
        t_docs = list(db.teachers.find({"_id": {"$in": payload.teacher_ids}}))
        t_map = {str(t["_id"]): t["name"] for t in t_docs}
        candidate["teacher_names"] = [t_map.get(tid, tid) for tid in payload.teacher_ids]
    if payload.is_locked is not None:
        candidate["is_locked"] = payload.is_locked
        candidate["lock_scope"] = payload.lock_scope or ("session" if payload.is_locked else None)

    # Recompute start_time & end_time from shift period_slots
    shift = db.shifts.find_one({"_id": candidate["shift_id"]})
    if not shift:
        raise HTTPException(status_code=404, detail="Shift not found")
    teaching = get_shift_teaching_periods(shift)
    p_start = int(candidate["period_number"])
    dur = int(candidate.get("duration_periods", 1))
    needed = list(range(p_start, p_start + dur))
    if not all(p in teaching for p in needed):
        raise HTTPException(
            status_code=409,
            detail={
                "message": f"Invalid period placement: period(s) {needed} do not exist in shift '{shift['name']}'.",
                "issues": [{"conflict_type": "working_hour_violation", "explanation": f"Periods {needed} are outside {shift['name']}."}],
            },
        )
    candidate["start_time"] = teaching[needed[0]]["start_time"]
    candidate["end_time"] = teaching[needed[-1]]["end_time"]

    # Load all sessions for this version and substitute candidate
    all_sessions = serialize_docs(list(db.timetable_sessions.find({"version_id": version_id})))
    cand_ser = serialize_doc(candidate)
    replaced = [cand_ser if s["id"] == session_id else s for s in all_sessions]

    ctx = load_scheduling_context(db, academic_year_ids=ver.get("academic_year_ids") or None)
    validation = validate_timetable(replaced, ctx)
    if not validation.is_valid:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "message": validation.issues[0].explanation if validation.issues else "Edit introduces scheduling conflict.",
                "issues": [i.model_dump() for i in validation.issues],
                "validation": validation.model_dump(),
            },
        )

    update_fields = {k: v for k, v in candidate.items() if k != "_id"}
    saved = db.timetable_sessions.find_one_and_update(
        {"_id": session_id},
        {"$set": update_fields},
        return_document=True,
    )
    return serialize_doc(saved)


@router.delete("/sessions/{session_id}")
def delete_session(session_id: str):
    db = get_sync_db()
    existing = db.timetable_sessions.find_one({"_id": session_id})
    if not existing:
        raise HTTPException(status_code=404, detail="Session not found")
    if existing.get("is_locked"):
        raise HTTPException(status_code=409, detail="Cannot delete a locked session. Unlock it first.")
    db.timetable_sessions.delete_one({"_id": session_id})
    return {"message": "Session deleted"}

from collections import defaultdict
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pymongo.errors import DuplicateKeyError
from ..auth import get_current_admin
from ..database import get_sync_db
from ..models.common import new_id, serialize_doc, serialize_docs
from ..models.subject import (
    SubjectAllocationCreate,
    SubjectAllocationUpdate,
    SubjectCreate,
    SubjectUpdate,
)

router = APIRouter(prefix="/api", tags=["Subjects & Allocations"], dependencies=[Depends(get_current_admin)])


@router.get("/subjects")
def list_subjects(academic_year_id: Optional[str] = Query(None)):
    db = get_sync_db()
    filt = {"academic_year_id": academic_year_id} if academic_year_id else {}
    return serialize_docs(list(db.subjects.find(filt).sort("code", 1)))


@router.post("/subjects", status_code=status.HTTP_201_CREATED)
def create_subject(payload: SubjectCreate):
    db = get_sync_db()
    if not db.academic_years.find_one({"_id": payload.academic_year_id}):
        raise HTTPException(status_code=404, detail="Referenced academic year not found")
    doc = {"_id": new_id(), **payload.model_dump()}
    try:
        db.subjects.insert_one(doc)
    except DuplicateKeyError:
        raise HTTPException(status_code=409, detail=f"Subject code '{payload.code}' already exists")
    return serialize_doc(doc)


@router.put("/subjects/{subject_id}")
def update_subject(subject_id: str, payload: SubjectUpdate):
    db = get_sync_db()
    updates = {k: v for k, v in payload.model_dump().items() if v is not None}
    try:
        res = db.subjects.find_one_and_update({"_id": subject_id}, {"$set": updates}, return_document=True)
    except DuplicateKeyError:
        raise HTTPException(status_code=409, detail="Subject code already exists")
    if not res:
        raise HTTPException(status_code=404, detail="Subject not found")
    return serialize_doc(res)


@router.delete("/subjects/{subject_id}")
def delete_subject(subject_id: str):
    db = get_sync_db()
    res = db.subjects.delete_one({"_id": subject_id})
    if res.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Subject not found")
    db.subject_allocations.delete_many({"subject_id": subject_id})
    return {"message": "Subject deleted"}


# --- Subject Allocations ---
@router.get("/allocations")
def list_allocations(
    academic_year_id: Optional[str] = Query(None),
    division_id: Optional[str] = Query(None),
    subject_id: Optional[str] = Query(None),
):
    db = get_sync_db()
    filt = {}
    if academic_year_id:
        filt["academic_year_id"] = academic_year_id
    if division_id:
        filt["division_id"] = division_id
    if subject_id:
        filt["subject_id"] = subject_id
    allocs = serialize_docs(list(db.subject_allocations.find(filt)))
    # Enrich with names for UI convenience
    subjects = {str(s["_id"]): s for s in db.subjects.find({})}
    divs = {str(d["_id"]): d for d in db.divisions.find({})}
    batches = {str(b["_id"]): b for b in db.batches.find({})}
    teachers = {str(t["_id"]): t for t in db.teachers.find({})}
    for a in allocs:
        subj = subjects.get(a["subject_id"], {})
        a["subject_name"] = subj.get("name", "")
        a["subject_code"] = subj.get("code", "")
        a["division_code"] = divs.get(a["division_id"], {}).get("code", "")
        a["batch_code"] = batches.get(a.get("batch_id"), {}).get("code", "") if a.get("batch_id") else ""
        a["teacher_names"] = [teachers.get(tid, {}).get("name", tid) for tid in a.get("teacher_ids", [])]
        a["is_joint_teaching"] = len(a.get("teacher_ids", [])) > 1
        cat = a.get("session_category", "theory")
        a["effective_sessions_per_week"] = a.get("sessions_per_week") or (
            subj.get("theory_sessions_per_week", 0) if cat == "theory" else subj.get("practical_sessions_per_week", 0)
        )
        a["effective_duration_periods"] = a.get("duration_periods") or (
            subj.get("lecture_duration_periods", 1) if cat == "theory" else subj.get("practical_duration_periods", 2)
        )
    return allocs


@router.get("/allocations/summary")
def allocation_summary():
    """Return missing teacher allocations and per-teacher allocated weekly workload."""
    db = get_sync_db()
    subjects = {str(s["_id"]): s for s in db.subjects.find({})}
    divisions = list(db.divisions.find({}))
    batches = list(db.batches.find({}))
    teachers = {str(t["_id"]): t for t in db.teachers.find({})}
    allocs = list(db.subject_allocations.find({}))
    electives = list(db.electives.find({}))

    batches_by_div = defaultdict(list)
    for b in batches:
        batches_by_div[b["division_id"]].append(b)

    alloc_map = defaultdict(list)
    teacher_load = defaultdict(int)
    for a in allocs:
        alloc_map[(a["division_id"], a["subject_id"], a.get("session_category", "theory"))].append(a)
        subj = subjects.get(a["subject_id"], {})
        cat = a.get("session_category", "theory")
        cnt = a.get("sessions_per_week") or (
            subj.get("theory_sessions_per_week", 0) if cat == "theory" else subj.get("practical_sessions_per_week", 0)
        )
        dur = a.get("duration_periods") or (
            subj.get("lecture_duration_periods", 1) if cat == "theory" else subj.get("practical_duration_periods", 2)
        )
        for tid in a.get("teacher_ids", []):
            teacher_load[tid] += cnt * dur

    for eg in electives:
        cnt = eg.get("sessions_per_week", 0)
        dur = eg.get("duration_periods", 1)
        for opt in eg.get("options", []):
            for tid in opt.get("teacher_ids", []):
                teacher_load[tid] += cnt * dur

    missing = []
    for subj in subjects.values():
        if subj.get("is_elective"):
            continue
        sid = str(subj["_id"])
        yid = subj["academic_year_id"]
        app_divs = subj.get("applicable_division_ids", [])
        target_divs = [
            d for d in divisions
            if d["academic_year_id"] == yid and (not app_divs or str(d["_id"]) in app_divs)
        ]
        for d in target_divs:
            did = str(d["_id"])
            if subj.get("theory_sessions_per_week", 0) > 0:
                if not alloc_map.get((did, sid, "theory")):
                    missing.append({
                        "division_id": did,
                        "division_code": d["code"],
                        "subject_id": sid,
                        "subject_name": subj["name"],
                        "session_category": "theory",
                        "batch_code": None,
                    })
            if subj.get("practical_sessions_per_week", 0) > 0:
                p_allocs = alloc_map.get((did, sid, "practical"), [])
                div_b = batches_by_div.get(did, [])
                if subj.get("full_division_practical") or not div_b:
                    if not p_allocs:
                        missing.append({
                            "division_id": did,
                            "division_code": d["code"],
                            "subject_id": sid,
                            "subject_name": subj["name"],
                            "session_category": "practical",
                            "batch_code": None,
                        })
                else:
                    covered = {a.get("batch_id") for a in p_allocs}
                    if None not in covered:
                        for b in div_b:
                            if str(b["_id"]) not in covered:
                                missing.append({
                                    "division_id": did,
                                    "division_code": d["code"],
                                    "subject_id": sid,
                                    "subject_name": subj["name"],
                                    "session_category": "practical",
                                    "batch_code": b["code"],
                                })

    workloads = []
    for tid, t in teachers.items():
        alloc_p = teacher_load.get(tid, 0)
        max_p = t.get("max_sessions_per_week", 18)
        workloads.append({
            "teacher_id": tid,
            "teacher_code": t.get("teacher_id"),
            "name": t["name"],
            "allocated_periods": alloc_p,
            "max_sessions_per_week": max_p,
            "overloaded": alloc_p > max_p,
        })

    return {"missing_allocations": missing, "teacher_workloads": workloads}


@router.post("/allocations", status_code=status.HTTP_201_CREATED)
def create_allocation(payload: SubjectAllocationCreate):
    db = get_sync_db()
    if not db.subjects.find_one({"_id": payload.subject_id}):
        raise HTTPException(status_code=404, detail="Subject not found")
    if not db.divisions.find_one({"_id": payload.division_id}):
        raise HTTPException(status_code=404, detail="Division not found")
    for tid in payload.teacher_ids:
        if not db.teachers.find_one({"_id": tid}):
            raise HTTPException(status_code=404, detail=f"Teacher '{tid}' not found")

    doc = {
        "_id": new_id(),
        **payload.model_dump(),
        "is_joint_teaching": len(payload.teacher_ids) > 1,
    }
    try:
        db.subject_allocations.insert_one(doc)
    except DuplicateKeyError:
        raise HTTPException(
            status_code=409,
            detail="Allocation already exists for this subject, division, batch, and category",
        )
    return serialize_doc(doc)


@router.put("/allocations/{alloc_id}")
def update_allocation(alloc_id: str, payload: SubjectAllocationUpdate):
    db = get_sync_db()
    updates = {k: v for k, v in payload.model_dump().items() if v is not None}
    if "teacher_ids" in updates:
        updates["teacher_ids"] = list(dict.fromkeys(updates["teacher_ids"]))
        if not updates["teacher_ids"]:
            raise HTTPException(status_code=400, detail="At least one teacher is required")
        updates["is_joint_teaching"] = len(updates["teacher_ids"]) > 1
    try:
        res = db.subject_allocations.find_one_and_update({"_id": alloc_id}, {"$set": updates}, return_document=True)
    except DuplicateKeyError:
        raise HTTPException(status_code=409, detail="Duplicate allocation conflict")
    if not res:
        raise HTTPException(status_code=404, detail="Allocation not found")
    return serialize_doc(res)


@router.delete("/allocations/{alloc_id}")
def delete_allocation(alloc_id: str):
    db = get_sync_db()
    res = db.subject_allocations.delete_one({"_id": alloc_id})
    if res.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Allocation not found")
    return {"message": "Allocation deleted"}

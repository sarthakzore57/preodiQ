from fastapi import APIRouter, Depends, HTTPException, status
from pymongo.errors import DuplicateKeyError
from ..auth import get_current_admin
from ..database import get_sync_db
from ..models.common import new_id, parse_time_to_minutes, serialize_doc, serialize_docs
from ..models.schedule_config import BreakConfig, ShiftCreate, ShiftUpdate, build_period_slots

router = APIRouter(prefix="/api/shifts", tags=["Shifts & Time Slots"], dependencies=[Depends(get_current_admin)])


def sync_time_slots_for_shift(db, shift_doc: dict) -> None:
    shift_id = str(shift_doc["_id"])
    db.time_slots.delete_many({"shift_id": shift_id})
    docs = []
    for day in shift_doc.get("working_days", []):
        for ps in shift_doc.get("period_slots", []):
            if ps.get("is_break"):
                continue
            docs.append({
                "_id": new_id(),
                "shift_id": shift_id,
                "day": day,
                "period_number": ps["period_number"],
                "start_time": ps["start_time"],
                "end_time": ps["end_time"],
                "start_min": parse_time_to_minutes(ps["start_time"]),
                "end_min": parse_time_to_minutes(ps["end_time"]),
                "is_break": False,
            })
    if docs:
        db.time_slots.insert_many(docs)


@router.get("")
def list_shifts():
    db = get_sync_db()
    return serialize_docs(list(db.shifts.find({}).sort("start_time", 1)))


@router.post("", status_code=status.HTTP_201_CREATED)
def create_shift(payload: ShiftCreate):
    db = get_sync_db()
    doc = {"_id": new_id(), **payload.model_dump()}
    try:
        db.shifts.insert_one(doc)
    except DuplicateKeyError:
        raise HTTPException(status_code=409, detail=f"Shift code '{payload.code}' already exists")
    sync_time_slots_for_shift(db, doc)
    return serialize_doc(doc)


@router.put("/{shift_id}")
def update_shift(shift_id: str, payload: ShiftUpdate):
    db = get_sync_db()
    existing = db.shifts.find_one({"_id": shift_id})
    if not existing:
        raise HTTPException(status_code=404, detail="Shift not found")
    updates = {k: v for k, v in payload.model_dump().items() if v is not None}
    # Rebuild period_slots if timing parameters changed and period_slots wasn't explicitly overridden
    if "period_slots" not in updates and any(
        k in updates for k in ("start_time", "lecture_duration_minutes", "num_periods", "breaks")
    ):
        st = updates.get("start_time", existing["start_time"])
        ld = updates.get("lecture_duration_minutes", existing["lecture_duration_minutes"])
        np_ = updates.get("num_periods", existing["num_periods"])
        raw_breaks = updates.get("breaks", existing.get("breaks", []))
        brk_objs = [BreakConfig(**b) if isinstance(b, dict) else b for b in raw_breaks]
        updates["period_slots"] = [p.model_dump() for p in build_period_slots(st, ld, np_, brk_objs)]

    try:
        res = db.shifts.find_one_and_update({"_id": shift_id}, {"$set": updates}, return_document=True)
    except DuplicateKeyError:
        raise HTTPException(status_code=409, detail="Shift code already exists")
    sync_time_slots_for_shift(db, res)
    return serialize_doc(res)


@router.delete("/{shift_id}")
def delete_shift(shift_id: str):
    db = get_sync_db()
    res = db.shifts.delete_one({"_id": shift_id})
    if res.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Shift not found")
    db.time_slots.delete_many({"shift_id": shift_id})
    return {"message": "Shift deleted"}

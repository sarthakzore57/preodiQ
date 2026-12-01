from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pymongo.errors import DuplicateKeyError
from ..auth import get_current_admin
from ..database import get_sync_db
from ..models.common import new_id, serialize_doc, serialize_docs
from ..models.schedule_config import ElectiveGroupCreate, ElectiveGroupUpdate

router = APIRouter(prefix="/api/electives", tags=["Electives"], dependencies=[Depends(get_current_admin)])


@router.get("")
def list_electives(academic_year_id: Optional[str] = Query(None)):
    db = get_sync_db()
    filt = {"academic_year_id": academic_year_id} if academic_year_id else {}
    return serialize_docs(list(db.electives.find(filt).sort("code", 1)))


@router.post("", status_code=status.HTTP_201_CREATED)
def create_elective(payload: ElectiveGroupCreate):
    db = get_sync_db()
    doc = {"_id": new_id(), **payload.model_dump()}
    try:
        db.electives.insert_one(doc)
    except DuplicateKeyError:
        raise HTTPException(status_code=409, detail=f"Elective group '{payload.code}' already exists")
    return serialize_doc(doc)


@router.put("/{elective_id}")
def update_elective(elective_id: str, payload: ElectiveGroupUpdate):
    db = get_sync_db()
    updates = {k: v for k, v in payload.model_dump().items() if v is not None}
    try:
        res = db.electives.find_one_and_update({"_id": elective_id}, {"$set": updates}, return_document=True)
    except DuplicateKeyError:
        raise HTTPException(status_code=409, detail="Elective code already exists")
    if not res:
        raise HTTPException(status_code=404, detail="Elective group not found")
    return serialize_doc(res)


@router.delete("/{elective_id}")
def delete_elective(elective_id: str):
    db = get_sync_db()
    res = db.electives.delete_one({"_id": elective_id})
    if res.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Elective group not found")
    return {"message": "Elective group deleted"}

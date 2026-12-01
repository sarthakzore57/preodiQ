from fastapi import APIRouter, Depends, HTTPException, status
from pymongo.errors import DuplicateKeyError
from ..auth import get_current_admin
from ..database import get_sync_db
from ..models.common import new_id, serialize_doc, serialize_docs
from ..models.facility import (
    ClassroomCreate,
    ClassroomUpdate,
    LaboratoryCreate,
    LaboratoryUpdate,
)

router = APIRouter(prefix="/api", tags=["Classrooms & Laboratories"], dependencies=[Depends(get_current_admin)])


# --- Classrooms ---
@router.get("/classrooms")
def list_classrooms():
    db = get_sync_db()
    return serialize_docs(list(db.classrooms.find({}).sort("room_code", 1)))


@router.post("/classrooms", status_code=status.HTTP_201_CREATED)
def create_classroom(payload: ClassroomCreate):
    db = get_sync_db()
    doc = {"_id": new_id(), **payload.model_dump()}
    try:
        db.classrooms.insert_one(doc)
    except DuplicateKeyError:
        raise HTTPException(status_code=409, detail=f"Classroom code '{payload.room_code}' already exists")
    return serialize_doc(doc)


@router.put("/classrooms/{classroom_id}")
def update_classroom(classroom_id: str, payload: ClassroomUpdate):
    db = get_sync_db()
    updates = {k: v for k, v in payload.model_dump().items() if v is not None}
    try:
        res = db.classrooms.find_one_and_update({"_id": classroom_id}, {"$set": updates}, return_document=True)
    except DuplicateKeyError:
        raise HTTPException(status_code=409, detail="Classroom code already exists")
    if not res:
        raise HTTPException(status_code=404, detail="Classroom not found")
    return serialize_doc(res)


@router.delete("/classrooms/{classroom_id}")
def delete_classroom(classroom_id: str):
    db = get_sync_db()
    res = db.classrooms.delete_one({"_id": classroom_id})
    if res.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Classroom not found")
    return {"message": "Classroom deleted"}


# --- Laboratories ---
@router.get("/laboratories")
def list_laboratories():
    db = get_sync_db()
    return serialize_docs(list(db.laboratories.find({}).sort("lab_code", 1)))


@router.post("/laboratories", status_code=status.HTTP_201_CREATED)
def create_laboratory(payload: LaboratoryCreate):
    db = get_sync_db()
    doc = {"_id": new_id(), **payload.model_dump()}
    try:
        db.laboratories.insert_one(doc)
    except DuplicateKeyError:
        raise HTTPException(status_code=409, detail=f"Laboratory code '{payload.lab_code}' already exists")
    return serialize_doc(doc)


@router.put("/laboratories/{lab_id}")
def update_laboratory(lab_id: str, payload: LaboratoryUpdate):
    db = get_sync_db()
    updates = {k: v for k, v in payload.model_dump().items() if v is not None}
    try:
        res = db.laboratories.find_one_and_update({"_id": lab_id}, {"$set": updates}, return_document=True)
    except DuplicateKeyError:
        raise HTTPException(status_code=409, detail="Laboratory code already exists")
    if not res:
        raise HTTPException(status_code=404, detail="Laboratory not found")
    return serialize_doc(res)


@router.delete("/laboratories/{lab_id}")
def delete_laboratory(lab_id: str):
    db = get_sync_db()
    res = db.laboratories.delete_one({"_id": lab_id})
    if res.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Laboratory not found")
    return {"message": "Laboratory deleted"}

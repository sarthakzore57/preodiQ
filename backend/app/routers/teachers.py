from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pymongo.errors import DuplicateKeyError
from ..auth import get_current_admin
from ..database import get_sync_db
from ..models.common import new_id, serialize_doc, serialize_docs
from ..models.teacher import TeacherCreate, TeacherUpdate

router = APIRouter(prefix="/api/teachers", tags=["Teachers"], dependencies=[Depends(get_current_admin)])


@router.get("")
def list_teachers(department_id: Optional[str] = Query(None)):
    db = get_sync_db()
    filt = {"department_id": department_id} if department_id else {}
    return serialize_docs(list(db.teachers.find(filt).sort("teacher_id", 1)))


@router.post("", status_code=status.HTTP_201_CREATED)
def create_teacher(payload: TeacherCreate):
    db = get_sync_db()
    doc = {"_id": new_id(), **payload.model_dump()}
    try:
        db.teachers.insert_one(doc)
    except DuplicateKeyError:
        raise HTTPException(status_code=409, detail=f"Teacher ID '{payload.teacher_id}' or email '{payload.email}' already exists")
    return serialize_doc(doc)


@router.put("/{teacher_doc_id}")
def update_teacher(teacher_doc_id: str, payload: TeacherUpdate):
    db = get_sync_db()
    updates = {k: v for k, v in payload.model_dump().items() if v is not None}
    try:
        res = db.teachers.find_one_and_update({"_id": teacher_doc_id}, {"$set": updates}, return_document=True)
    except DuplicateKeyError:
        raise HTTPException(status_code=409, detail="Teacher ID or email already exists")
    if not res:
        raise HTTPException(status_code=404, detail="Teacher not found")
    return serialize_doc(res)


@router.delete("/{teacher_doc_id}")
def delete_teacher(teacher_doc_id: str):
    db = get_sync_db()
    res = db.teachers.delete_one({"_id": teacher_doc_id})
    if res.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Teacher not found")
    # Remove teacher from allocations
    db.subject_allocations.update_many(
        {"teacher_ids": teacher_doc_id},
        {"$pull": {"teacher_ids": teacher_doc_id}},
    )
    return {"message": "Teacher deleted"}

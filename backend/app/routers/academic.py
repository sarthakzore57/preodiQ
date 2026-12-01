from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pymongo.errors import DuplicateKeyError
from ..auth import get_current_admin
from ..database import get_sync_db
from ..models.academic import (
    AcademicYearCreate,
    AcademicYearUpdate,
    BatchCreate,
    BatchUpdate,
    DepartmentCreate,
    DepartmentUpdate,
    DivisionCreate,
    DivisionUpdate,
)
from ..models.common import new_id, serialize_doc, serialize_docs

router = APIRouter(prefix="/api/academic", tags=["Academic Structure"], dependencies=[Depends(get_current_admin)])


# --- Departments ---
@router.get("/departments")
def list_departments():
    db = get_sync_db()
    return serialize_docs(list(db.departments.find({}).sort("name", 1)))


@router.post("/departments", status_code=status.HTTP_201_CREATED)
def create_department(payload: DepartmentCreate):
    db = get_sync_db()
    doc = {"_id": new_id(), **payload.model_dump()}
    try:
        db.departments.insert_one(doc)
    except DuplicateKeyError:
        raise HTTPException(status_code=409, detail=f"Department with code '{payload.code}' already exists")
    return serialize_doc(doc)


@router.put("/departments/{dept_id}")
def update_department(dept_id: str, payload: DepartmentUpdate):
    db = get_sync_db()
    updates = {k: v for k, v in payload.model_dump().items() if v is not None}
    if not updates:
        doc = db.departments.find_one({"_id": dept_id})
        if not doc:
            raise HTTPException(status_code=404, detail="Department not found")
        return serialize_doc(doc)
    try:
        res = db.departments.find_one_and_update({"_id": dept_id}, {"$set": updates}, return_document=True)
    except DuplicateKeyError:
        raise HTTPException(status_code=409, detail="Department code already exists")
    if not res:
        raise HTTPException(status_code=404, detail="Department not found")
    return serialize_doc(res)


@router.delete("/departments/{dept_id}")
def delete_department(dept_id: str):
    db = get_sync_db()
    res = db.departments.delete_one({"_id": dept_id})
    if res.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Department not found")
    return {"message": "Department deleted"}


# --- Academic Years ---
@router.get("/years")
def list_years(department_id: Optional[str] = Query(None)):
    db = get_sync_db()
    filt = {"department_id": department_id} if department_id else {}
    return serialize_docs(list(db.academic_years.find(filt).sort("order", 1)))


@router.post("/years", status_code=status.HTTP_201_CREATED)
def create_year(payload: AcademicYearCreate):
    db = get_sync_db()
    if not db.departments.find_one({"_id": payload.department_id}):
        raise HTTPException(status_code=404, detail="Referenced department not found")
    doc = {"_id": new_id(), **payload.model_dump()}
    try:
        db.academic_years.insert_one(doc)
    except DuplicateKeyError:
        raise HTTPException(status_code=409, detail=f"Academic year '{payload.code}' already exists in this department")
    return serialize_doc(doc)


@router.put("/years/{year_id}")
def update_year(year_id: str, payload: AcademicYearUpdate):
    db = get_sync_db()
    updates = {k: v for k, v in payload.model_dump().items() if v is not None}
    try:
        res = db.academic_years.find_one_and_update({"_id": year_id}, {"$set": updates}, return_document=True)
    except DuplicateKeyError:
        raise HTTPException(status_code=409, detail="Academic year code already exists")
    if not res:
        raise HTTPException(status_code=404, detail="Academic year not found")
    return serialize_doc(res)


@router.delete("/years/{year_id}")
def delete_year(year_id: str):
    db = get_sync_db()
    res = db.academic_years.delete_one({"_id": year_id})
    if res.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Academic year not found")
    # Cascade clean divisions and batches under this year
    div_ids = [d["_id"] for d in db.divisions.find({"academic_year_id": year_id}, {"_id": 1})]
    if div_ids:
        db.batches.delete_many({"division_id": {"$in": div_ids}})
        db.divisions.delete_many({"academic_year_id": year_id})
    db.subject_allocations.delete_many({"academic_year_id": year_id})
    return {"message": "Academic year deleted"}


# --- Divisions ---
@router.get("/divisions")
def list_divisions(academic_year_id: Optional[str] = Query(None), department_id: Optional[str] = Query(None)):
    db = get_sync_db()
    filt = {}
    if academic_year_id:
        filt["academic_year_id"] = academic_year_id
    if department_id:
        filt["department_id"] = department_id
    return serialize_docs(list(db.divisions.find(filt).sort("code", 1)))


@router.post("/divisions", status_code=status.HTTP_201_CREATED)
def create_division(payload: DivisionCreate):
    db = get_sync_db()
    if not db.academic_years.find_one({"_id": payload.academic_year_id}):
        raise HTTPException(status_code=404, detail="Referenced academic year not found")
    doc = {"_id": new_id(), **payload.model_dump()}
    try:
        db.divisions.insert_one(doc)
    except DuplicateKeyError:
        raise HTTPException(status_code=409, detail=f"Division '{payload.code}' already exists in this department")
    return serialize_doc(doc)


@router.put("/divisions/{division_id}")
def update_division(division_id: str, payload: DivisionUpdate):
    db = get_sync_db()
    updates = {k: v for k, v in payload.model_dump().items() if v is not None}
    try:
        res = db.divisions.find_one_and_update({"_id": division_id}, {"$set": updates}, return_document=True)
    except DuplicateKeyError:
        raise HTTPException(status_code=409, detail="Division code already exists")
    if not res:
        raise HTTPException(status_code=404, detail="Division not found")
    return serialize_doc(res)


@router.delete("/divisions/{division_id}")
def delete_division(division_id: str):
    db = get_sync_db()
    res = db.divisions.delete_one({"_id": division_id})
    if res.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Division not found")
    db.batches.delete_many({"division_id": division_id})
    db.subject_allocations.delete_many({"division_id": division_id})
    return {"message": "Division deleted"}


# --- Practical Batches ---
@router.get("/batches")
def list_batches(division_id: Optional[str] = Query(None), academic_year_id: Optional[str] = Query(None)):
    db = get_sync_db()
    filt = {}
    if division_id:
        filt["division_id"] = division_id
    if academic_year_id:
        filt["academic_year_id"] = academic_year_id
    return serialize_docs(list(db.batches.find(filt).sort("code", 1)))


@router.post("/batches", status_code=status.HTTP_201_CREATED)
def create_batch(payload: BatchCreate):
    db = get_sync_db()
    if not db.divisions.find_one({"_id": payload.division_id}):
        raise HTTPException(status_code=404, detail="Referenced division not found")
    doc = {"_id": new_id(), **payload.model_dump()}
    try:
        db.batches.insert_one(doc)
    except DuplicateKeyError:
        raise HTTPException(status_code=409, detail=f"Batch '{payload.code}' already exists in this division")
    return serialize_doc(doc)


@router.put("/batches/{batch_id}")
def update_batch(batch_id: str, payload: BatchUpdate):
    db = get_sync_db()
    updates = {k: v for k, v in payload.model_dump().items() if v is not None}
    try:
        res = db.batches.find_one_and_update({"_id": batch_id}, {"$set": updates}, return_document=True)
    except DuplicateKeyError:
        raise HTTPException(status_code=409, detail="Batch code already exists in this division")
    if not res:
        raise HTTPException(status_code=404, detail="Batch not found")
    return serialize_doc(res)


@router.delete("/batches/{batch_id}")
def delete_batch(batch_id: str):
    db = get_sync_db()
    res = db.batches.delete_one({"_id": batch_id})
    if res.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Batch not found")
    db.subject_allocations.delete_many({"batch_id": batch_id})
    return {"message": "Batch deleted"}

from typing import Any, Dict, List, Optional
from pymongo.database import Database
from ..models.common import serialize_docs


def load_scheduling_context(
    db: Database,
    department_id: Optional[str] = None,
    academic_year_ids: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """Load all collections required by feasibility checker, solver, and validator."""
    year_filter: Dict[str, Any] = {}
    if department_id:
        year_filter["department_id"] = department_id
    years = serialize_docs(list(db.academic_years.find(year_filter).sort("order", 1)))
    all_year_ids = [y["id"] for y in years]
    target_year_ids = academic_year_ids if academic_year_ids else all_year_ids

    div_filter: Dict[str, Any] = {}
    if department_id:
        div_filter["department_id"] = department_id
    divisions = serialize_docs(list(db.divisions.find(div_filter).sort("code", 1)))
    batches = serialize_docs(list(db.batches.find({}).sort("code", 1)))
    subjects = serialize_docs(list(db.subjects.find({}).sort("code", 1)))
    teachers = serialize_docs(list(db.teachers.find({}).sort("teacher_id", 1)))
    classrooms = serialize_docs(list(db.classrooms.find({}).sort("room_code", 1)))
    laboratories = serialize_docs(list(db.laboratories.find({}).sort("lab_code", 1)))
    shifts = serialize_docs(list(db.shifts.find({}).sort("start_time", 1)))
    subject_allocations = serialize_docs(list(db.subject_allocations.find({})))
    electives = serialize_docs(list(db.electives.find({}).sort("code", 1)))
    constraints_doc = db.scheduling_constraints.find_one({"config_key": "global"}) or {}
    if "_id" in constraints_doc:
        constraints_doc["id"] = str(constraints_doc.pop("_id"))

    return {
        "target_year_ids": target_year_ids,
        "academic_years": years,
        "divisions": divisions,
        "batches": batches,
        "subjects": subjects,
        "teachers": teachers,
        "classrooms": classrooms,
        "laboratories": laboratories,
        "shifts": shifts,
        "subject_allocations": subject_allocations,
        "electives": electives,
        "constraints": constraints_doc,
    }

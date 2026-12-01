from fastapi import APIRouter, Depends
from ..auth import get_current_admin
from ..database import get_sync_db
from ..models.common import new_id, serialize_doc
from ..models.schedule_config import SchedulingConstraintConfig

router = APIRouter(prefix="/api/constraints", tags=["Timetable Configuration"], dependencies=[Depends(get_current_admin)])


@router.get("")
def get_constraints():
    db = get_sync_db()
    doc = db.scheduling_constraints.find_one({"config_key": "global"})
    if not doc:
        default_cfg = SchedulingConstraintConfig()
        doc = {"_id": new_id(), **default_cfg.model_dump()}
        db.scheduling_constraints.insert_one(doc)
    return serialize_doc(doc)


@router.put("")
def update_constraints(payload: SchedulingConstraintConfig):
    db = get_sync_db()
    data = payload.model_dump()
    data["config_key"] = "global"
    existing = db.scheduling_constraints.find_one({"config_key": "global"})
    if existing:
        res = db.scheduling_constraints.find_one_and_update(
            {"config_key": "global"},
            {"$set": data},
            return_document=True,
        )
        return serialize_doc(res)
    doc = {"_id": new_id(), **data}
    db.scheduling_constraints.insert_one(doc)
    return serialize_doc(doc)

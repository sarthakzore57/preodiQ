from fastapi import APIRouter, Depends, HTTPException, Query
from ..auth import get_current_admin
from ..seed.demo_data import seed_demo_data

router = APIRouter(prefix="/api/demo", tags=["Demo Data"], dependencies=[Depends(get_current_admin)])


@router.post("/seed")
def trigger_demo_seed(
    reset: bool = Query(True),
    generate_timetable: bool = Query(True),
):
    try:
        summary = seed_demo_data(reset=reset, generate_timetable=generate_timetable)
        return {"message": "AI & DS demo data seeded successfully", "summary": summary}
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Demo seeding failed: {exc}")

from typing import List, Optional
from pydantic import BaseModel, EmailStr, Field, field_validator
from .common import DAYS_OF_WEEK, TimeRestriction


class TeacherCreate(BaseModel):
    teacher_id: str = Field(..., min_length=2, max_length=20)
    name: str = Field(..., min_length=2, max_length=100)
    department_id: str
    email: EmailStr
    phone: Optional[str] = ""
    subject_ids: List[str] = Field(default_factory=list)
    assigned_year_ids: List[str] = Field(default_factory=list)
    assigned_division_ids: List[str] = Field(default_factory=list)
    available_days: List[str] = Field(default_factory=lambda: list(DAYS_OF_WEEK))
    unavailable_slots: List[TimeRestriction] = Field(default_factory=list)
    preferred_slots: List[TimeRestriction] = Field(default_factory=list)
    max_sessions_per_day: int = Field(4, ge=1, le=12)
    max_sessions_per_week: int = Field(18, ge=1, le=50)
    max_consecutive_sessions: int = Field(2, ge=1, le=8)

    @field_validator("available_days")
    @classmethod
    def validate_days(cls, v: List[str]) -> List[str]:
        for d in v:
            if d not in DAYS_OF_WEEK:
                raise ValueError(f"Invalid day '{d}'")
        return v


class TeacherUpdate(BaseModel):
    teacher_id: Optional[str] = Field(None, min_length=2, max_length=20)
    name: Optional[str] = Field(None, min_length=2, max_length=100)
    department_id: Optional[str] = None
    email: Optional[EmailStr] = None
    phone: Optional[str] = None
    subject_ids: Optional[List[str]] = None
    assigned_year_ids: Optional[List[str]] = None
    assigned_division_ids: Optional[List[str]] = None
    available_days: Optional[List[str]] = None
    unavailable_slots: Optional[List[TimeRestriction]] = None
    preferred_slots: Optional[List[TimeRestriction]] = None
    max_sessions_per_day: Optional[int] = Field(None, ge=1, le=12)
    max_sessions_per_week: Optional[int] = Field(None, ge=1, le=50)
    max_consecutive_sessions: Optional[int] = Field(None, ge=1, le=8)

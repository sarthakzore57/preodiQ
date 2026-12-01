from typing import List, Literal, Optional
from pydantic import BaseModel, Field, field_validator
from .common import DAYS_OF_WEEK, TimeRestriction


RoomType = Literal[
    "general_classroom",
    "computer_lab",
    "electronics_lab",
    "seminar_room",
    "specialized_lab",
]
LabType = Literal["computer_lab", "electronics_lab", "specialized_lab"]


class ClassroomCreate(BaseModel):
    room_code: str = Field(..., min_length=2, max_length=25)
    name: str = Field(..., min_length=2, max_length=80)
    building: str = Field("Main Academic Block", max_length=80)
    floor: str = Field("1st Floor", max_length=30)
    capacity: int = Field(65, ge=5, le=500)
    room_type: RoomType = "general_classroom"
    available_days: List[str] = Field(default_factory=lambda: list(DAYS_OF_WEEK))
    unavailable_slots: List[TimeRestriction] = Field(default_factory=list)
    equipment: List[str] = Field(default_factory=list)

    @field_validator("available_days")
    @classmethod
    def validate_days(cls, v: List[str]) -> List[str]:
        for d in v:
            if d not in DAYS_OF_WEEK:
                raise ValueError(f"Invalid day '{d}'")
        return v


class ClassroomUpdate(BaseModel):
    room_code: Optional[str] = Field(None, min_length=2, max_length=25)
    name: Optional[str] = Field(None, min_length=2, max_length=80)
    building: Optional[str] = None
    floor: Optional[str] = None
    capacity: Optional[int] = Field(None, ge=5, le=500)
    room_type: Optional[RoomType] = None
    available_days: Optional[List[str]] = None
    unavailable_slots: Optional[List[TimeRestriction]] = None
    equipment: Optional[List[str]] = None


class LaboratoryCreate(BaseModel):
    lab_code: str = Field(..., min_length=2, max_length=25)
    name: str = Field(..., min_length=2, max_length=80)
    building: str = Field("AI & DS Innovation Wing", max_length=80)
    floor: str = Field("2nd Floor", max_length=30)
    capacity: int = Field(25, ge=5, le=200)
    room_type: LabType = "computer_lab"
    supported_subject_ids: List[str] = Field(default_factory=list)
    equipment: List[str] = Field(default_factory=list)
    available_days: List[str] = Field(default_factory=lambda: list(DAYS_OF_WEEK))
    unavailable_slots: List[TimeRestriction] = Field(default_factory=list)

    @field_validator("available_days")
    @classmethod
    def validate_days(cls, v: List[str]) -> List[str]:
        for d in v:
            if d not in DAYS_OF_WEEK:
                raise ValueError(f"Invalid day '{d}'")
        return v


class LaboratoryUpdate(BaseModel):
    lab_code: Optional[str] = Field(None, min_length=2, max_length=25)
    name: Optional[str] = Field(None, min_length=2, max_length=80)
    building: Optional[str] = None
    floor: Optional[str] = None
    capacity: Optional[int] = Field(None, ge=5, le=200)
    room_type: Optional[LabType] = None
    supported_subject_ids: Optional[List[str]] = None
    equipment: Optional[List[str]] = None
    available_days: Optional[List[str]] = None
    unavailable_slots: Optional[List[TimeRestriction]] = None

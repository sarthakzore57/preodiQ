from typing import List, Literal, Optional
from pydantic import BaseModel, Field, model_validator


SubjectType = Literal["theory", "practical", "combined"]
SessionCategory = Literal["theory", "practical", "elective"]


class SubjectCreate(BaseModel):
    code: str = Field(..., min_length=2, max_length=25)
    name: str = Field(..., min_length=2, max_length=120)
    academic_year_id: str
    semester: int = Field(..., ge=1, le=10)
    applicable_division_ids: List[str] = Field(default_factory=list)
    subject_type: SubjectType = "theory"
    theory_sessions_per_week: int = Field(0, ge=0, le=20)
    practical_sessions_per_week: int = Field(0, ge=0, le=20)
    lecture_duration_periods: int = Field(1, ge=1, le=4)
    practical_duration_periods: int = Field(2, ge=1, le=6)
    requires_consecutive_theory: bool = False
    required_classroom_type: str = "general_classroom"
    required_lab_type: Optional[str] = None
    required_equipment: List[str] = Field(default_factory=list)
    is_elective: bool = False
    elective_group_id: Optional[str] = None
    priority: int = Field(1, ge=1, le=5)
    difficulty_level: Literal["normal", "high"] = "normal"
    full_division_practical: bool = False

    @model_validator(mode="after")
    def validate_session_counts(self):
        if self.subject_type == "theory" and self.theory_sessions_per_week <= 0:
            raise ValueError("Theory subject must require at least 1 theory session per week")
        if self.subject_type == "practical" and self.practical_sessions_per_week <= 0:
            raise ValueError("Practical subject must require at least 1 practical session per week")
        if self.subject_type == "combined" and (
            self.theory_sessions_per_week <= 0 and self.practical_sessions_per_week <= 0
        ):
            raise ValueError("Combined subject must have theory or practical sessions per week")
        return self


class SubjectUpdate(BaseModel):
    code: Optional[str] = Field(None, min_length=2, max_length=25)
    name: Optional[str] = Field(None, min_length=2, max_length=120)
    academic_year_id: Optional[str] = None
    semester: Optional[int] = Field(None, ge=1, le=10)
    applicable_division_ids: Optional[List[str]] = None
    subject_type: Optional[SubjectType] = None
    theory_sessions_per_week: Optional[int] = Field(None, ge=0, le=20)
    practical_sessions_per_week: Optional[int] = Field(None, ge=0, le=20)
    lecture_duration_periods: Optional[int] = Field(None, ge=1, le=4)
    practical_duration_periods: Optional[int] = Field(None, ge=1, le=6)
    requires_consecutive_theory: Optional[bool] = None
    required_classroom_type: Optional[str] = None
    required_lab_type: Optional[str] = None
    required_equipment: Optional[List[str]] = None
    is_elective: Optional[bool] = None
    elective_group_id: Optional[str] = None
    priority: Optional[int] = Field(None, ge=1, le=5)
    difficulty_level: Optional[Literal["normal", "high"]] = None
    full_division_practical: Optional[bool] = None


class SubjectAllocationCreate(BaseModel):
    subject_id: str
    academic_year_id: str
    division_id: str
    batch_id: Optional[str] = None
    session_category: SessionCategory = "theory"
    teacher_ids: List[str] = Field(..., min_length=1)
    preferred_room_id: Optional[str] = None
    sessions_per_week: Optional[int] = Field(None, ge=1, le=20)
    duration_periods: Optional[int] = Field(None, ge=1, le=6)

    @model_validator(mode="after")
    def clean_teachers(self):
        deduped = list(dict.fromkeys([t for t in self.teacher_ids if t]))
        if not deduped:
            raise ValueError("At least one teacher must be assigned")
        self.teacher_ids = deduped
        return self


class SubjectAllocationUpdate(BaseModel):
    teacher_ids: Optional[List[str]] = None
    preferred_room_id: Optional[str] = None
    sessions_per_week: Optional[int] = Field(None, ge=1, le=20)
    duration_periods: Optional[int] = Field(None, ge=1, le=6)
    batch_id: Optional[str] = None
    session_category: Optional[SessionCategory] = None

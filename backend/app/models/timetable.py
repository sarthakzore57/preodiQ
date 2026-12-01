from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field


SolverStatus = Literal["OPTIMAL", "FEASIBLE", "INFEASIBLE", "UNKNOWN", "MODEL_INVALID"]
SessionType = Literal["theory", "practical", "elective"]


class ConflictIssue(BaseModel):
    conflict_type: str
    severity: Literal["error", "warning"] = "error"
    affected_year: str = ""
    affected_division: str = ""
    subject: str = ""
    resource: str = ""
    explanation: str
    suggested_correction: str


class FeasibilityReport(BaseModel):
    is_feasible: bool
    summary: str
    total_required_sessions: int = 0
    total_required_periods: int = 0
    errors: List[ConflictIssue] = Field(default_factory=list)
    warnings: List[ConflictIssue] = Field(default_factory=list)


class GenerateTimetableRequest(BaseModel):
    name: str = Field("Department Timetable", min_length=2, max_length=120)
    department_id: Optional[str] = None
    academic_year_ids: List[str] = Field(default_factory=list)
    time_limit_seconds: Optional[int] = Field(None, ge=5, le=300)
    base_version_id: Optional[str] = None
    preserve_locked_only: bool = False


class SessionEditRequest(BaseModel):
    day: Optional[str] = None
    period_number: Optional[int] = Field(None, ge=1, le=20)
    shift_id: Optional[str] = None
    room_id: Optional[str] = None
    room_kind: Optional[Literal["classroom", "laboratory"]] = None
    teacher_ids: Optional[List[str]] = None
    is_locked: Optional[bool] = None
    lock_scope: Optional[Literal["session", "division", "teacher"]] = None


class BulkLockRequest(BaseModel):
    scope: Literal["session", "division", "teacher"]
    target_id: str
    locked: bool = True


class TimetableSessionOut(BaseModel):
    id: str
    version_id: str
    academic_year_id: str
    division_id: str
    batch_id: Optional[str] = None
    subject_id: str
    allocation_id: Optional[str] = None
    elective_group_id: Optional[str] = None
    session_type: SessionType
    teacher_ids: List[str]
    room_id: str
    room_kind: Literal["classroom", "laboratory"]
    shift_id: str
    day: str
    period_number: int
    duration_periods: int
    start_time: str
    end_time: str
    is_locked: bool = False
    lock_scope: Optional[str] = None
    subject_name: str = ""
    subject_code: str = ""
    teacher_names: List[str] = Field(default_factory=list)
    room_name: str = ""
    room_code: str = ""
    division_name: str = ""
    year_code: str = ""
    batch_name: str = ""


class ValidationResult(BaseModel):
    is_valid: bool
    teacher_conflicts: int = 0
    classroom_conflicts: int = 0
    laboratory_conflicts: int = 0
    division_conflicts: int = 0
    batch_conflicts: int = 0
    elective_sync_violations: int = 0
    missing_session_violations: int = 0
    duration_violations: int = 0
    working_hour_violations: int = 0
    compatibility_violations: int = 0
    locked_session_violations: int = 0
    issues: List[ConflictIssue] = Field(default_factory=list)

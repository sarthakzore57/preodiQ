from typing import List, Optional
from pydantic import BaseModel, Field, field_validator, model_validator
from .common import DAYS_OF_WEEK, minutes_to_time_str, parse_time_to_minutes


class BreakConfig(BaseModel):
    name: str = "Short Break"
    after_period: int = Field(..., ge=1, le=12)
    duration_minutes: int = Field(15, ge=5, le=90)
    start_time: Optional[str] = None
    end_time: Optional[str] = None


class PeriodSlotDef(BaseModel):
    period_number: int = Field(..., ge=0, le=20)
    start_time: str
    end_time: str
    is_break: bool = False
    label: str = ""

    @field_validator("start_time", "end_time")
    @classmethod
    def validate_time(cls, v: str) -> str:
        parse_time_to_minutes(v)
        return v


def build_period_slots(
    start_time: str,
    lecture_duration_minutes: int,
    num_periods: int,
    breaks: List[BreakConfig],
) -> List[PeriodSlotDef]:
    """Generate sequential teaching period slots and break entries from shift parameters."""
    cursor = parse_time_to_minutes(start_time)
    break_by_after = {b.after_period: b for b in breaks}
    slots: List[PeriodSlotDef] = []
    for p in range(1, num_periods + 1):
        p_start = cursor
        p_end = cursor + lecture_duration_minutes
        slots.append(
            PeriodSlotDef(
                period_number=p,
                start_time=minutes_to_time_str(p_start),
                end_time=minutes_to_time_str(p_end),
                is_break=False,
                label=f"Period {p}",
            )
        )
        cursor = p_end
        if p in break_by_after:
            brk = break_by_after[p]
            b_start = parse_time_to_minutes(brk.start_time) if brk.start_time else cursor
            b_end = (
                parse_time_to_minutes(brk.end_time)
                if brk.end_time
                else b_start + brk.duration_minutes
            )
            slots.append(
                PeriodSlotDef(
                    period_number=0,
                    start_time=minutes_to_time_str(b_start),
                    end_time=minutes_to_time_str(b_end),
                    is_break=True,
                    label=brk.name,
                )
            )
            cursor = b_end
    return slots


class ShiftCreate(BaseModel):
    code: str = Field(..., min_length=2, max_length=25)
    name: str = Field(..., min_length=2, max_length=80)
    start_time: str = "07:30"
    end_time: str = "12:30"
    working_days: List[str] = Field(default_factory=lambda: list(DAYS_OF_WEEK))
    lecture_duration_minutes: int = Field(55, ge=20, le=180)
    num_periods: int = Field(5, ge=1, le=14)
    breaks: List[BreakConfig] = Field(default_factory=list)
    period_slots: List[PeriodSlotDef] = Field(default_factory=list)
    available_room_ids: List[str] = Field(default_factory=list)
    assigned_year_ids: List[str] = Field(default_factory=list)
    assigned_division_ids: List[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_and_populate_slots(self):
        s_min = parse_time_to_minutes(self.start_time)
        e_min = parse_time_to_minutes(self.end_time)
        if e_min <= s_min:
            raise ValueError("Shift end_time must be after start_time")
        for d in self.working_days:
            if d not in DAYS_OF_WEEK:
                raise ValueError(f"Invalid working day '{d}'")
        if not self.period_slots:
            self.period_slots = build_period_slots(
                self.start_time,
                self.lecture_duration_minutes,
                self.num_periods,
                self.breaks,
            )
        return self


class ShiftUpdate(BaseModel):
    code: Optional[str] = Field(None, min_length=2, max_length=25)
    name: Optional[str] = Field(None, min_length=2, max_length=80)
    start_time: Optional[str] = None
    end_time: Optional[str] = None
    working_days: Optional[List[str]] = None
    lecture_duration_minutes: Optional[int] = Field(None, ge=20, le=180)
    num_periods: Optional[int] = Field(None, ge=1, le=14)
    breaks: Optional[List[BreakConfig]] = None
    period_slots: Optional[List[PeriodSlotDef]] = None
    available_room_ids: Optional[List[str]] = None
    assigned_year_ids: Optional[List[str]] = None
    assigned_division_ids: Optional[List[str]] = None


class ElectiveOption(BaseModel):
    subject_id: str
    teacher_ids: List[str] = Field(..., min_length=1)
    classroom_id: Optional[str] = None
    student_group_name: str = Field(..., min_length=1, max_length=80)
    division_id: Optional[str] = None


class ElectiveGroupCreate(BaseModel):
    code: str = Field(..., min_length=2, max_length=25)
    name: str = Field(..., min_length=2, max_length=120)
    academic_year_id: str
    division_ids: List[str] = Field(..., min_length=1)
    sessions_per_week: int = Field(3, ge=1, le=15)
    duration_periods: int = Field(1, ge=1, le=4)
    synchronize_divisions: bool = True
    options: List[ElectiveOption] = Field(default_factory=list)


class ElectiveGroupUpdate(BaseModel):
    code: Optional[str] = Field(None, min_length=2, max_length=25)
    name: Optional[str] = Field(None, min_length=2, max_length=120)
    academic_year_id: Optional[str] = None
    division_ids: Optional[List[str]] = None
    sessions_per_week: Optional[int] = Field(None, ge=1, le=15)
    duration_periods: Optional[int] = Field(None, ge=1, le=4)
    synchronize_divisions: Optional[bool] = None
    options: Optional[List[ElectiveOption]] = None


class SchedulingConstraintConfig(BaseModel):
    config_key: str = "global"
    department_id: Optional[str] = None
    working_days: List[str] = Field(default_factory=lambda: list(DAYS_OF_WEEK))
    solver_time_limit_seconds: int = Field(30, ge=5, le=300)
    max_consecutive_lectures_per_division: int = Field(3, ge=1, le=8)
    max_difficult_subjects_per_day: int = Field(2, ge=1, le=6)
    avoid_student_gaps_weight: int = Field(8, ge=0, le=20)
    avoid_teacher_gaps_weight: int = Field(6, ge=0, le=20)
    spread_subjects_weight: int = Field(8, ge=0, le=20)
    preferred_slot_weight: int = Field(5, ge=0, le=20)
    practical_spread_weight: int = Field(7, ge=0, le=20)
    workload_balance_weight: int = Field(5, ge=0, le=20)
    room_utilization_weight: int = Field(3, ge=0, le=20)
    avoid_excessive_shifts_weight: int = Field(6, ge=0, le=20)
    enforce_elective_sync: bool = True

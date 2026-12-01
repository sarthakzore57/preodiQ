from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Set, Tuple
from ..models.common import DAYS_OF_WEEK, intervals_overlap, parse_time_to_minutes


@dataclass(frozen=True)
class CandidateSlot:
    shift_id: str
    shift_name: str
    day: str
    start_period: int
    duration_periods: int
    start_time: str
    end_time: str
    start_min: int
    end_min: int
    occupied_periods: Tuple[int, ...]


def get_shift_teaching_periods(shift: Dict[str, Any]) -> Dict[int, Dict[str, Any]]:
    """Return period_number -> period_slot dict for non-break teaching periods."""
    out: Dict[int, Dict[str, Any]] = {}
    for ps in shift.get("period_slots", []):
        if not ps.get("is_break", False) and ps.get("period_number", 0) > 0:
            out[int(ps["period_number"])] = ps
    return out


def has_break_between(shift: Dict[str, Any], start_min: int, end_min: int) -> bool:
    """Check whether any configured break falls strictly inside [start_min, end_min]."""
    for ps in shift.get("period_slots", []):
        if ps.get("is_break", False):
            b_start = parse_time_to_minutes(ps["start_time"])
            b_end = parse_time_to_minutes(ps["end_time"])
            if start_min < b_start and b_end < end_min:
                return True
            if intervals_overlap(start_min, end_min, b_start, b_end):
                return True
    return False


def build_candidate_slots_for_shift(
    shift: Dict[str, Any],
    duration_periods: int,
    allowed_days: Optional[List[str]] = None,
    allow_across_break: bool = False,
) -> List[CandidateSlot]:
    """Build all valid contiguous multi-period placements within a shift."""
    teaching = get_shift_teaching_periods(shift)
    if not teaching:
        return []

    shift_id = str(shift.get("id") or shift.get("_id"))
    shift_name = shift.get("name", shift.get("code", ""))
    working_days = [
        d for d in shift.get("working_days", DAYS_OF_WEEK)
        if allowed_days is None or d in allowed_days
    ]
    sorted_periods = sorted(teaching.keys())
    candidates: List[CandidateSlot] = []

    for day in working_days:
        for p in sorted_periods:
            needed = tuple(range(p, p + duration_periods))
            if not all(np_ in teaching for np_ in needed):
                continue
            first_ps = teaching[needed[0]]
            last_ps = teaching[needed[-1]]
            s_min = parse_time_to_minutes(first_ps["start_time"])
            e_min = parse_time_to_minutes(last_ps["end_time"])
            if not allow_across_break and duration_periods > 1:
                if has_break_between(shift, s_min, e_min):
                    continue
            candidates.append(
                CandidateSlot(
                    shift_id=shift_id,
                    shift_name=shift_name,
                    day=day,
                    start_period=p,
                    duration_periods=duration_periods,
                    start_time=first_ps["start_time"],
                    end_time=last_ps["end_time"],
                    start_min=s_min,
                    end_min=e_min,
                    occupied_periods=needed,
                )
            )
    return candidates


def restriction_blocks_slot(
    restriction: Dict[str, Any],
    day: str,
    start_min: int,
    end_min: int,
    occupied_periods: Tuple[int, ...],
) -> bool:
    """Return True if a TimeRestriction dict blocks the given slot."""
    if restriction.get("day") != day:
        return False
    r_period = restriction.get("period_number")
    r_start = restriction.get("start_time")
    r_end = restriction.get("end_time")

    if r_period is not None and r_period in occupied_periods:
        return True
    if r_start and r_end:
        rs = parse_time_to_minutes(r_start)
        re_ = parse_time_to_minutes(r_end)
        if intervals_overlap(start_min, end_min, rs, re_):
            return True
    if r_period is None and not (r_start and r_end):
        # Entire day blocked
        return True
    return False


def is_resource_available_at_slot(
    resource: Dict[str, Any],
    slot: CandidateSlot,
) -> bool:
    """Check available_days and unavailable_slots on a teacher, classroom, or laboratory."""
    avail_days = resource.get("available_days")
    if avail_days is not None and len(avail_days) > 0 and slot.day not in avail_days:
        return False
    for r in resource.get("unavailable_slots", []):
        if restriction_blocks_slot(r, slot.day, slot.start_min, slot.end_min, slot.occupied_periods):
            return False
    return True


def is_teacher_preferred_slot(teacher: Dict[str, Any], slot: CandidateSlot) -> bool:
    for r in teacher.get("preferred_slots", []):
        if restriction_blocks_slot(r, slot.day, slot.start_min, slot.end_min, slot.occupied_periods):
            return True
    return False


def resolve_division_shift(
    division: Dict[str, Any],
    year_map: Dict[str, Dict[str, Any]],
    shifts: List[Dict[str, Any]],
) -> Optional[Dict[str, Any]]:
    """Determine the assigned shift for a division with fallback to year, shift assignments, or default."""
    shift_by_id = {str(s.get("id") or s.get("_id")): s for s in shifts}
    div_id = str(division.get("id") or division.get("_id"))
    year_id = division.get("academic_year_id")

    if division.get("shift_id") and division["shift_id"] in shift_by_id:
        return shift_by_id[division["shift_id"]]

    year = year_map.get(year_id)
    if year and year.get("shift_id") and year["shift_id"] in shift_by_id:
        return shift_by_id[year["shift_id"]]

    for s in shifts:
        if div_id in s.get("assigned_division_ids", []):
            return s
    for s in shifts:
        if year_id in s.get("assigned_year_ids", []):
            return s

    return shifts[0] if shifts else None


def collect_time_checkpoints(shifts: List[Dict[str, Any]]) -> Dict[str, List[int]]:
    """Collect all distinct period start_min checkpoints per day across all shifts."""
    by_day: Dict[str, Set[int]] = {d: set() for d in DAYS_OF_WEEK}
    for s in shifts:
        teaching = get_shift_teaching_periods(s)
        days = s.get("working_days", DAYS_OF_WEEK)
        for d in days:
            for ps in teaching.values():
                by_day.setdefault(d, set()).add(parse_time_to_minutes(ps["start_time"]))
    return {d: sorted(mins) for d, mins in by_day.items() if mins}

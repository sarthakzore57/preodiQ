from typing import Any, Dict, List, Optional, Set, Tuple
from ..models.common import intervals_overlap, parse_time_to_minutes
from ..models.timetable import ConflictIssue, ValidationResult
from .time_utils import (
    CandidateSlot,
    build_candidate_slots_for_shift,
    is_resource_available_at_slot,
    resolve_division_shift,
)


def _session_label(sess: Dict[str, Any], subj_map: Dict[str, Any], div_map: Dict[str, Any]) -> str:
    subj = subj_map.get(sess.get("subject_id"), {})
    div = div_map.get(sess.get("division_id"), {})
    return f"{subj.get('code', sess.get('subject_id'))} ({div.get('code', sess.get('division_id'))})"


def _session_interval(sess: Dict[str, Any]) -> Tuple[int, int]:
    return (
        parse_time_to_minutes(sess["start_time"]),
        parse_time_to_minutes(sess["end_time"]),
    )


def validate_timetable(
    sessions: List[Dict[str, Any]],
    context: Dict[str, Any],
    locked_baseline: Optional[List[Dict[str, Any]]] = None,
) -> ValidationResult:
    """
    Independently validate a complete timetable without relying on OR-Tools internals.
    Checks pairwise overlaps, weekly session counts, practical consecutive durations,
    working shifts/hours, resource compatibility & availability, elective sync, and locks.
    """
    issues: List[ConflictIssue] = []

    years = {str(y.get("id") or y.get("_id")): y for y in context.get("academic_years", [])}
    divs = {str(d.get("id") or d.get("_id")): d for d in context.get("divisions", [])}
    batches = {str(b.get("id") or b.get("_id")): b for b in context.get("batches", [])}
    subjects = {str(s.get("id") or s.get("_id")): s for s in context.get("subjects", [])}
    teachers = {str(t.get("id") or t.get("_id")): t for t in context.get("teachers", [])}
    classrooms = {str(c.get("id") or c.get("_id")): c for c in context.get("classrooms", [])}
    labs = {str(l.get("id") or l.get("_id")): l for l in context.get("laboratories", [])}
    shifts = context.get("shifts", [])
    shift_map = {str(s.get("id") or s.get("_id")): s for s in shifts}
    allocations = context.get("subject_allocations", [])
    electives = context.get("electives", [])
    config = context.get("constraints", {})

    teacher_conflicts = 0
    classroom_conflicts = 0
    laboratory_conflicts = 0
    division_conflicts = 0
    batch_conflicts = 0
    elective_sync_violations = 0
    missing_session_violations = 0
    duration_violations = 0
    working_hour_violations = 0
    compatibility_violations = 0
    locked_session_violations = 0

    # 1. Pairwise overlap checks across ALL sessions
    n = len(sessions)
    intervals = [_session_interval(s) for s in sessions]
    for i in range(n):
        s1 = sessions[i]
        start1, end1 = intervals[i]
        for j in range(i + 1, n):
            s2 = sessions[j]
            if s1["day"] != s2["day"]:
                continue
            start2, end2 = intervals[j]
            if not intervals_overlap(start1, end1, start2, end2):
                continue

            # Common teacher(s)
            common_teachers = set(s1.get("teacher_ids", [])) & set(s2.get("teacher_ids", []))
            for tid in common_teachers:
                teacher_conflicts += 1
                t_name = teachers.get(tid, {}).get("name", tid)
                issues.append(
                    ConflictIssue(
                        conflict_type="teacher_conflict",
                        affected_year=years.get(s1.get("academic_year_id"), {}).get("code", ""),
                        affected_division=divs.get(s1.get("division_id"), {}).get("code", ""),
                        subject=_session_label(s1, subjects, divs),
                        resource=t_name,
                        explanation=f"Teacher {t_name} is double-booked on {s1['day']} ({s1['start_time']}-{s1['end_time']} vs {s2['start_time']}-{s2['end_time']}).",
                        suggested_correction="Move one of the overlapping sessions to a different time slot or assign another teacher.",
                    )
                )

            # Common room (classroom or laboratory)
            if s1.get("room_id") and s1.get("room_id") == s2.get("room_id"):
                rid = s1["room_id"]
                if s1.get("room_kind") == "laboratory" or rid in labs:
                    laboratory_conflicts += 1
                    r_name = labs.get(rid, {}).get("name", rid)
                    ctype = "laboratory_conflict"
                else:
                    classroom_conflicts += 1
                    r_name = classrooms.get(rid, {}).get("name", rid)
                    ctype = "classroom_conflict"
                issues.append(
                    ConflictIssue(
                        conflict_type=ctype,
                        affected_year=years.get(s1.get("academic_year_id"), {}).get("code", ""),
                        affected_division=divs.get(s1.get("division_id"), {}).get("code", ""),
                        subject=_session_label(s1, subjects, divs),
                        resource=r_name,
                        explanation=f"Room {r_name} is assigned to two overlapping sessions on {s1['day']} ({s1['start_time']}-{s1['end_time']} vs {s2['start_time']}-{s2['end_time']}).",
                        suggested_correction="Assign an alternate compatible classroom/laboratory or reschedule one session.",
                    )
                )

            # Division & Batch conflicts
            # Note: cross-division shared elective tracks sharing a group are allowed only if
            # they belong to different elective options of the SAME elective group & occurrence.
            same_elective_group = (
                s1.get("session_type") == "elective"
                and s2.get("session_type") == "elective"
                and s1.get("elective_group_id")
                and s1.get("elective_group_id") == s2.get("elective_group_id")
            )
            if not same_elective_group and s1.get("division_id") == s2.get("division_id"):
                div_code = divs.get(s1.get("division_id"), {}).get("code", "")
                b1 = s1.get("batch_id")
                b2 = s2.get("batch_id")
                if b1 is None or b2 is None:
                    # At least one is a full-division session
                    division_conflicts += 1
                    issues.append(
                        ConflictIssue(
                            conflict_type="division_conflict",
                            affected_year=years.get(s1.get("academic_year_id"), {}).get("code", ""),
                            affected_division=div_code,
                            subject=_session_label(s1, subjects, divs),
                            resource=div_code,
                            explanation=f"Division {div_code} has overlapping sessions on {s1['day']} ({s1['start_time']}-{s1['end_time']} vs {s2['start_time']}-{s2['end_time']}).",
                            suggested_correction="Move one session to an empty slot for this division.",
                        )
                    )
                elif b1 == b2:
                    batch_conflicts += 1
                    b_name = batches.get(b1, {}).get("code", b1)
                    issues.append(
                        ConflictIssue(
                            conflict_type="batch_conflict",
                            affected_year=years.get(s1.get("academic_year_id"), {}).get("code", ""),
                            affected_division=div_code,
                            subject=_session_label(s1, subjects, divs),
                            resource=b_name,
                            explanation=f"Batch {b_name} has two overlapping practical sessions on {s1['day']} ({s1['start_time']}-{s1['end_time']}).",
                            suggested_correction="Move one batch practical to another slot.",
                        )
                    )

    # 2. Working hours, availability, room compatibility & capacity per session
    shift_candidates_cache: Dict[Tuple[str, int], Set[Tuple[str, int, str, str]]] = {}
    for s in sessions:
        div = divs.get(s.get("division_id"), {})
        subj = subjects.get(s.get("subject_id"), {})
        shift = shift_map.get(s.get("shift_id"))
        expected_shift = resolve_division_shift(div, years, shifts) if div else shift
        if not shift or (expected_shift and str(expected_shift.get("id") or expected_shift.get("_id")) != s.get("shift_id")):
            working_hour_violations += 1
            issues.append(
                ConflictIssue(
                    conflict_type="shift_violation",
                    affected_year=years.get(s.get("academic_year_id"), {}).get("code", ""),
                    affected_division=div.get("code", ""),
                    subject=subj.get("name", ""),
                    resource=s.get("shift_id", ""),
                    explanation=f"Session for {div.get('code', '')} is outside its assigned working shift.",
                    suggested_correction="Place session inside the division's assigned shift.",
                )
            )
            continue

        dur = int(s.get("duration_periods", 1))
        cache_key = (s["shift_id"], dur)
        if cache_key not in shift_candidates_cache:
            cands = build_candidate_slots_for_shift(shift, dur)
            shift_candidates_cache[cache_key] = {
                (c.day, c.start_period, c.start_time, c.end_time) for c in cands
            }
        if (s["day"], int(s["period_number"]), s["start_time"], s["end_time"]) not in shift_candidates_cache[cache_key]:
            working_hour_violations += 1
            issues.append(
                ConflictIssue(
                    conflict_type="working_hour_violation",
                    affected_year=years.get(s.get("academic_year_id"), {}).get("code", ""),
                    affected_division=div.get("code", ""),
                    subject=subj.get("name", ""),
                    resource=shift.get("name", ""),
                    explanation=f"Session slot {s['day']} P{s['period_number']} ({s['start_time']}-{s['end_time']}, dur={dur}) is not a valid contiguous slot in {shift.get('name', '')}.",
                    suggested_correction="Use a valid contiguous non-break slot within the shift.",
                )
            )

        slot_obj = CandidateSlot(
            shift_id=s["shift_id"],
            shift_name=shift.get("name", ""),
            day=s["day"],
            start_period=int(s["period_number"]),
            duration_periods=dur,
            start_time=s["start_time"],
            end_time=s["end_time"],
            start_min=parse_time_to_minutes(s["start_time"]),
            end_min=parse_time_to_minutes(s["end_time"]),
            occupied_periods=tuple(range(int(s["period_number"]), int(s["period_number"]) + dur)),
        )

        # Teacher availability
        for tid in s.get("teacher_ids", []):
            t = teachers.get(tid)
            if not t:
                compatibility_violations += 1
                issues.append(
                    ConflictIssue(
                        conflict_type="missing_teacher",
                        affected_division=div.get("code", ""),
                        subject=subj.get("name", ""),
                        resource=tid,
                        explanation=f"Assigned teacher {tid} does not exist.",
                        suggested_correction="Assign a valid teacher.",
                    )
                )
            elif not is_resource_available_at_slot(t, slot_obj):
                working_hour_violations += 1
                issues.append(
                    ConflictIssue(
                        conflict_type="teacher_availability_violation",
                        affected_year=years.get(s.get("academic_year_id"), {}).get("code", ""),
                        affected_division=div.get("code", ""),
                        subject=subj.get("name", ""),
                        resource=t.get("name", tid),
                        explanation=f"Teacher {t.get('name')} is unavailable on {s['day']} ({s['start_time']}-{s['end_time']}).",
                        suggested_correction="Reschedule to a slot where the teacher is available.",
                    )
                )

        # Room availability, capacity, compatibility
        rid = s.get("room_id")
        room = labs.get(rid) if s.get("room_kind") == "laboratory" else classrooms.get(rid)
        if room is None:
            room = classrooms.get(rid) or labs.get(rid)
        if not room:
            compatibility_violations += 1
            issues.append(
                ConflictIssue(
                    conflict_type="invalid_room",
                    affected_division=div.get("code", ""),
                    subject=subj.get("name", ""),
                    resource=rid or "",
                    explanation="Assigned classroom/laboratory not found.",
                    suggested_correction="Select a valid classroom or laboratory.",
                )
            )
        else:
            if not is_resource_available_at_slot(room, slot_obj):
                working_hour_violations += 1
                issues.append(
                    ConflictIssue(
                        conflict_type="room_availability_violation",
                        affected_division=div.get("code", ""),
                        subject=subj.get("name", ""),
                        resource=room.get("name", rid),
                        explanation=f"Room {room.get('name')} is unavailable on {s['day']} ({s['start_time']}-{s['end_time']}).",
                        suggested_correction="Move to an available room or time slot.",
                    )
                )
            shift_rooms = shift.get("available_room_ids", [])
            if shift_rooms and rid not in shift_rooms:
                compatibility_violations += 1
                issues.append(
                    ConflictIssue(
                        conflict_type="shift_room_violation",
                        affected_division=div.get("code", ""),
                        subject=subj.get("name", ""),
                        resource=room.get("name", rid),
                        explanation=f"Room {room.get('name')} is not configured for {shift.get('name', '')}.",
                        suggested_correction="Pick a room allowed in this shift.",
                    )
                )

            if s.get("batch_id"):
                req_cap = batches.get(s["batch_id"], {}).get("strength", 20)
            elif s.get("session_type") == "elective":
                req_cap = min(div.get("strength", 60), max(20, div.get("strength", 60)))
                # If elective group has multiple options across divisions, check reasonable group capacity
                eg = next((e for e in electives if str(e.get("id") or e.get("_id")) == s.get("elective_group_id")), None)
                if eg and len(eg.get("options", [])) > 1:
                    total_str = sum(divs.get(d_id, {}).get("strength", 60) for d_id in eg.get("division_ids", []))
                    req_cap = max(20, (total_str + len(eg["options"]) - 1) // len(eg["options"]))
            else:
                req_cap = div.get("strength", 60)

            if room.get("capacity", 0) < req_cap:
                compatibility_violations += 1
                issues.append(
                    ConflictIssue(
                        conflict_type="capacity_violation",
                        affected_year=years.get(s.get("academic_year_id"), {}).get("code", ""),
                        affected_division=div.get("code", ""),
                        subject=subj.get("name", ""),
                        resource=room.get("name", rid),
                        explanation=f"Room {room.get('name')} capacity ({room.get('capacity')}) is less than required strength ({req_cap}).",
                        suggested_correction="Assign a larger classroom/laboratory.",
                    )
                )

            if s.get("session_type") == "practical":
                if s.get("room_kind") != "laboratory" and rid not in labs:
                    compatibility_violations += 1
                    issues.append(
                        ConflictIssue(
                            conflict_type="room_type_mismatch",
                            affected_division=div.get("code", ""),
                            subject=subj.get("name", ""),
                            resource=room.get("name", rid),
                            explanation="Practical session must be scheduled in a laboratory.",
                            suggested_correction="Assign a compatible laboratory.",
                        )
                    )
                elif subj:
                    req_lab_type = subj.get("required_lab_type")
                    if req_lab_type and room.get("room_type") != req_lab_type:
                        compatibility_violations += 1
                        issues.append(
                            ConflictIssue(
                                conflict_type="lab_type_mismatch",
                                affected_division=div.get("code", ""),
                                subject=subj.get("name", ""),
                                resource=room.get("name", rid),
                                explanation=f"Lab {room.get('name')} type ({room.get('room_type')}) does not match required {req_lab_type}.",
                                suggested_correction="Assign a compatible laboratory.",
                            )
                        )
                    supported = room.get("supported_subject_ids", [])
                    if supported and s.get("subject_id") not in supported:
                        compatibility_violations += 1
                        issues.append(
                            ConflictIssue(
                                conflict_type="lab_subject_mismatch",
                                affected_division=div.get("code", ""),
                                subject=subj.get("name", ""),
                                resource=room.get("name", rid),
                                explanation=f"Lab {room.get('name')} does not support {subj.get('name')}.",
                                suggested_correction="Update lab supported subjects or use a supported lab.",
                            )
                        )

    # 3. Verify weekly session counts & practical consecutive durations per allocation
    target_year_ids = set(context.get("target_year_ids") or years.keys())
    for alloc in allocations:
        if alloc.get("academic_year_id") not in target_year_ids:
            continue
        subj = subjects.get(alloc.get("subject_id"))
        if not subj:
            continue
        if subj.get("is_elective") and alloc.get("session_category") == "elective":
            continue
        cat = alloc.get("session_category", "theory")
        expected_count = alloc.get("sessions_per_week")
        if expected_count is None:
            expected_count = (
                subj.get("theory_sessions_per_week", 0)
                if cat == "theory"
                else subj.get("practical_sessions_per_week", 0)
            )
        expected_dur = alloc.get("duration_periods")
        if expected_dur is None:
            expected_dur = (
                subj.get("lecture_duration_periods", 1)
                if cat == "theory"
                else subj.get("practical_duration_periods", 2)
            )

        matched = [
            s
            for s in sessions
            if s.get("division_id") == alloc.get("division_id")
            and s.get("subject_id") == alloc.get("subject_id")
            and s.get("batch_id") == alloc.get("batch_id")
            and s.get("session_type") == cat
        ]
        if len(matched) != expected_count:
            missing_session_violations += 1
            div_code = divs.get(alloc.get("division_id"), {}).get("code", "")
            issues.append(
                ConflictIssue(
                    conflict_type="session_count_mismatch",
                    affected_year=years.get(alloc.get("academic_year_id"), {}).get("code", ""),
                    affected_division=div_code,
                    subject=subj.get("name", ""),
                    resource=batches.get(alloc.get("batch_id"), {}).get("code", div_code),
                    explanation=f"Expected {expected_count} weekly {cat} sessions for {subj.get('name')} ({div_code}), found {len(matched)}.",
                    suggested_correction="Regenerate timetable or add missing sessions.",
                )
            )
        for m in matched:
            if int(m.get("duration_periods", 1)) != int(expected_dur):
                duration_violations += 1
                issues.append(
                    ConflictIssue(
                        conflict_type="duration_mismatch",
                        affected_division=divs.get(alloc.get("division_id"), {}).get("code", ""),
                        subject=subj.get("name", ""),
                        explanation=f"Session duration is {m.get('duration_periods')} periods, expected {expected_dur}.",
                        suggested_correction="Fix session duration and regenerate.",
                    )
                )

    # 4. Elective synchronization verification
    enforce_sync = config.get("enforce_elective_sync", True)
    for eg in electives:
        if eg.get("academic_year_id") not in target_year_ids:
            continue
        eg_id = str(eg.get("id") or eg.get("_id"))
        eg_sessions = [s for s in sessions if s.get("elective_group_id") == eg_id]
        expected_per_opt = int(eg.get("sessions_per_week", 0))
        num_opts = len(eg.get("options", []))
        if num_opts == 0:
            continue
        if len(eg_sessions) != expected_per_opt * num_opts:
            missing_session_violations += 1
            issues.append(
                ConflictIssue(
                    conflict_type="elective_count_mismatch",
                    affected_year=years.get(eg.get("academic_year_id"), {}).get("code", ""),
                    subject=eg.get("name", ""),
                    explanation=f"Elective group {eg.get('name')} expected {expected_per_opt * num_opts} total option sessions, found {len(eg_sessions)}.",
                    suggested_correction="Ensure all elective options have valid teachers/rooms and regenerate.",
                )
            )
        if enforce_sync and eg.get("synchronize_divisions", True):
            # Each distinct (day, period_number) occupied by this elective group must hold ALL options simultaneously
            slot_groups: Dict[Tuple[str, int], List[Dict[str, Any]]] = {}
            for es in eg_sessions:
                slot_groups.setdefault((es["day"], int(es["period_number"])), []).append(es)
            for (d, p), group_items in slot_groups.items():
                if len(group_items) != num_opts:
                    elective_sync_violations += 1
                    issues.append(
                        ConflictIssue(
                            conflict_type="elective_sync_violation",
                            affected_year=years.get(eg.get("academic_year_id"), {}).get("code", ""),
                            subject=eg.get("name", ""),
                            resource=f"{d} P{p}",
                            explanation=f"Elective {eg.get('name')} at {d} P{p} only has {len(group_items)}/{num_opts} synchronized options scheduled simultaneously.",
                            suggested_correction="Schedule all elective tracks in the exact same time slot.",
                        )
                    )

    # 5. Locked session preservation
    if locked_baseline:
        curr_by_key: Dict[Tuple[Any, ...], List[Dict[str, Any]]] = {}
        for s in sessions:
            key = (s.get("division_id"), s.get("batch_id"), s.get("subject_id"), s.get("session_type"), s["day"], int(s["period_number"]))
            curr_by_key.setdefault(key, []).append(s)
        for locked in locked_baseline:
            if not locked.get("is_locked"):
                continue
            key = (locked.get("division_id"), locked.get("batch_id"), locked.get("subject_id"), locked.get("session_type"), locked["day"], int(locked["period_number"]))
            matches = curr_by_key.get(key, [])
            if not any(
                m.get("room_id") == locked.get("room_id")
                and set(m.get("teacher_ids", [])) == set(locked.get("teacher_ids", []))
                for m in matches
            ):
                locked_session_violations += 1
                issues.append(
                    ConflictIssue(
                        conflict_type="locked_session_violation",
                        affected_division=divs.get(locked.get("division_id"), {}).get("code", ""),
                        subject=subjects.get(locked.get("subject_id"), {}).get("name", ""),
                        resource=f"{locked['day']} P{locked['period_number']}",
                        explanation="A locked session was moved or altered during regeneration.",
                        suggested_correction="Restore locked session position and resources.",
                    )
                )

    is_valid = len(issues) == 0
    return ValidationResult(
        is_valid=is_valid,
        teacher_conflicts=teacher_conflicts,
        classroom_conflicts=classroom_conflicts,
        laboratory_conflicts=laboratory_conflicts,
        division_conflicts=division_conflicts,
        batch_conflicts=batch_conflicts,
        elective_sync_violations=elective_sync_violations,
        missing_session_violations=missing_session_violations,
        duration_violations=duration_violations,
        working_hour_violations=working_hour_violations,
        compatibility_violations=compatibility_violations,
        locked_session_violations=locked_session_violations,
        issues=issues,
    )

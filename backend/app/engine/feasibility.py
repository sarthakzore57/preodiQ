from collections import defaultdict
from typing import Any, Dict, List, Set, Tuple
from ..models.timetable import ConflictIssue, FeasibilityReport
from .time_utils import (
    build_candidate_slots_for_shift,
    is_resource_available_at_slot,
    resolve_division_shift,
)


def check_feasibility(context: Dict[str, Any]) -> FeasibilityReport:
    """
    Analyze all academic structures, allocations, teachers, rooms, labs, shifts,
    and electives before running OR-Tools, returning detailed actionable diagnostics.
    """
    errors: List[ConflictIssue] = []
    warnings: List[ConflictIssue] = []

    years = context.get("academic_years", [])
    year_map = {str(y.get("id") or y.get("_id")): y for y in years}
    target_year_ids = set(context.get("target_year_ids") or year_map.keys())

    divisions = [
        d for d in context.get("divisions", [])
        if d.get("academic_year_id") in target_year_ids
    ]
    div_map = {str(d.get("id") or d.get("_id")): d for d in divisions}
    batches = context.get("batches", [])
    batches_by_div: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for b in batches:
        batches_by_div[b.get("division_id", "")].append(b)

    subjects = context.get("subjects", [])
    subj_map = {str(s.get("id") or s.get("_id")): s for s in subjects}
    teachers = context.get("teachers", [])
    teacher_map = {str(t.get("id") or t.get("_id")): t for t in teachers}
    classrooms = context.get("classrooms", [])
    classroom_map = {str(c.get("id") or c.get("_id")): c for c in classrooms}
    labs = context.get("laboratories", [])
    lab_map = {str(l.get("id") or l.get("_id")): l for l in labs}
    shifts = context.get("shifts", [])
    allocations = context.get("subject_allocations", [])
    electives = [
        e for e in context.get("electives", [])
        if e.get("academic_year_id") in target_year_ids
    ]

    if not years or not divisions:
        errors.append(
            ConflictIssue(
                conflict_type="missing_academic_structure",
                explanation="No academic years or divisions configured for generation.",
                suggested_correction="Create at least one academic year and division.",
            )
        )
        return FeasibilityReport(
            is_feasible=False,
            summary="Missing academic structure.",
            errors=errors,
            warnings=warnings,
        )

    if not shifts:
        errors.append(
            ConflictIssue(
                conflict_type="missing_shifts",
                explanation="No working shifts configured.",
                suggested_correction="Create at least one shift with working days and periods.",
            )
        )
        return FeasibilityReport(
            is_feasible=False,
            summary="No shifts configured.",
            errors=errors,
            warnings=warnings,
        )

    # Map allocations by (division_id, subject_id, session_category)
    allocs_by_div_subj_cat: Dict[Tuple[str, str, str], List[Dict[str, Any]]] = defaultdict(list)
    for a in allocations:
        if a.get("academic_year_id") in target_year_ids:
            allocs_by_div_subj_cat[(a["division_id"], a["subject_id"], a.get("session_category", "theory"))].append(a)

    # 1. Check division shift resolution
    div_shift_map: Dict[str, Dict[str, Any]] = {}
    for div in divisions:
        did = str(div.get("id") or div.get("_id"))
        sh = resolve_division_shift(div, year_map, shifts)
        if not sh:
            errors.append(
                ConflictIssue(
                    conflict_type="missing_shift_assignment",
                    affected_year=year_map.get(div["academic_year_id"], {}).get("code", ""),
                    affected_division=div["code"],
                    explanation=f"Division {div['code']} has no assigned working shift.",
                    suggested_correction="Assign a shift to this division or its academic year.",
                )
            )
        else:
            div_shift_map[did] = sh

    # 2. Check missing teacher allocations for applicable subjects
    for subj in subjects:
        sid = str(subj.get("id") or subj.get("_id"))
        yid = subj.get("academic_year_id")
        if yid not in target_year_ids or subj.get("is_elective"):
            continue
        app_divs = subj.get("applicable_division_ids", [])
        target_divs = [
            d for d in divisions
            if d.get("academic_year_id") == yid and (not app_divs or str(d.get("id") or d.get("_id")) in app_divs)
        ]
        for div in target_divs:
            did = str(div.get("id") or div.get("_id"))
            ycode = year_map.get(yid, {}).get("code", "")
            if subj.get("theory_sessions_per_week", 0) > 0:
                t_allocs = allocs_by_div_subj_cat.get((did, sid, "theory"), [])
                if not t_allocs or any(not a.get("teacher_ids") for a in t_allocs):
                    errors.append(
                        ConflictIssue(
                            conflict_type="missing_teacher_allocation",
                            affected_year=ycode,
                            affected_division=div["code"],
                            subject=subj["name"],
                            explanation=f"Subject '{subj['name']}' requires theory lectures for {div['code']} but has no teacher allocated.",
                            suggested_correction="Assign teacher(s) in Subject Allocations.",
                        )
                    )
            if subj.get("practical_sessions_per_week", 0) > 0:
                p_allocs = allocs_by_div_subj_cat.get((did, sid, "practical"), [])
                div_batches = batches_by_div.get(did, [])
                if subj.get("full_division_practical") or not div_batches:
                    if not p_allocs or any(not a.get("teacher_ids") for a in p_allocs):
                        errors.append(
                            ConflictIssue(
                                conflict_type="missing_teacher_allocation",
                                affected_year=ycode,
                                affected_division=div["code"],
                                subject=subj["name"],
                                explanation=f"Practical '{subj['name']}' for {div['code']} has no teacher allocated.",
                                suggested_correction="Assign practical teacher(s) in Subject Allocations.",
                            )
                        )
                else:
                    covered_batches = {a.get("batch_id") for a in p_allocs if a.get("teacher_ids")}
                    # Also allow a full-div practical allocation if batch_id is None
                    if None not in covered_batches:
                        for b in div_batches:
                            bid = str(b.get("id") or b.get("_id"))
                            if bid not in covered_batches:
                                errors.append(
                                    ConflictIssue(
                                        conflict_type="missing_batch_teacher_allocation",
                                        affected_year=ycode,
                                        affected_division=div["code"],
                                        subject=subj["name"],
                                        resource=b["code"],
                                        explanation=f"Practical '{subj['name']}' for batch {b['code']} has no teacher allocated.",
                                        suggested_correction=f"Allocate a teacher for {subj['name']} - {b['code']}.",
                                    )
                                )

    # 3. Analyze all tasks for slots, rooms, labs, teacher load, division capacity
    total_sessions = 0
    total_periods = 0
    teacher_required_periods: Dict[str, int] = defaultdict(int)
    teacher_required_slots_pool: Dict[str, Set[Tuple[str, int]]] = defaultdict(set)
    div_full_periods: Dict[str, int] = defaultdict(int)
    div_batch_periods: Dict[str, Dict[str, int]] = defaultdict(lambda: defaultdict(int))
    shift_theory_periods: Dict[str, int] = defaultdict(int)
    shift_practical_periods: Dict[str, int] = defaultdict(int)

    for alloc in allocations:
        if alloc.get("academic_year_id") not in target_year_ids:
            continue
        subj = subj_map.get(alloc.get("subject_id"))
        div = div_map.get(alloc.get("division_id"))
        if not subj or not div:
            continue
        if subj.get("is_elective") and alloc.get("session_category") == "elective":
            continue

        did = str(div.get("id") or div.get("_id"))
        yid = alloc["academic_year_id"]
        ycode = year_map.get(yid, {}).get("code", "")
        sh = div_shift_map.get(did)
        if not sh:
            continue
        sh_id = str(sh.get("id") or sh.get("_id"))
        cat = alloc.get("session_category", "theory")
        sess_count = alloc.get("sessions_per_week")
        if sess_count is None:
            sess_count = subj.get("theory_sessions_per_week", 0) if cat == "theory" else subj.get("practical_sessions_per_week", 0)
        dur = alloc.get("duration_periods")
        if dur is None:
            dur = subj.get("lecture_duration_periods", 1) if cat == "theory" else subj.get("practical_duration_periods", 2)

        if sess_count <= 0:
            continue

        total_sessions += sess_count
        total_periods += sess_count * dur

        if alloc.get("batch_id"):
            div_batch_periods[did][alloc["batch_id"]] += sess_count * dur
        else:
            div_full_periods[did] += sess_count * dur

        if cat == "practical":
            shift_practical_periods[sh_id] += sess_count * dur
        else:
            shift_theory_periods[sh_id] += sess_count * dur

        # Check shift has contiguous slots of duration `dur`
        cands = build_candidate_slots_for_shift(sh, dur)
        if not cands:
            errors.append(
                ConflictIssue(
                    conflict_type="impossible_duration",
                    affected_year=ycode,
                    affected_division=div["code"],
                    subject=subj["name"],
                    resource=sh["name"],
                    explanation=f"Shift '{sh['name']}' has no break-free contiguous {dur}-period slots for '{subj['name']}'.",
                    suggested_correction="Adjust shift breaks or reduce session duration.",
                )
            )
            continue

        # Check joint/assigned teachers exist and have enough available slots
        t_objs = [teacher_map.get(tid) for tid in alloc.get("teacher_ids", [])]
        if any(t is None for t in t_objs):
            errors.append(
                ConflictIssue(
                    conflict_type="invalid_teacher_reference",
                    affected_year=ycode,
                    affected_division=div["code"],
                    subject=subj["name"],
                    explanation="One or more assigned teachers no longer exist.",
                    suggested_correction="Reassign valid teachers in Subject Allocations.",
                )
            )
            continue

        for tid in alloc.get("teacher_ids", []):
            teacher_required_periods[tid] += sess_count * dur

        valid_teacher_slots = [
            c for c in cands if all(is_resource_available_at_slot(t, c) for t in t_objs)
        ]
        for tid in alloc.get("teacher_ids", []):
            for c in valid_teacher_slots:
                for p in c.occupied_periods:
                    teacher_required_slots_pool[tid].add((c.day, p))

        if len(valid_teacher_slots) < sess_count:
            t_names = ", ".join(t["name"] for t in t_objs)
            errors.append(
                ConflictIssue(
                    conflict_type="teacher_availability_conflict",
                    affected_year=ycode,
                    affected_division=div["code"],
                    subject=subj["name"],
                    resource=t_names,
                    explanation=f"Teacher(s) {t_names} only have {len(valid_teacher_slots)} available slot(s) of duration {dur} in {sh['name']}, but {sess_count} sessions are required.",
                    suggested_correction="Expand teacher availability or assign another teacher.",
                )
            )

        # Check compatible classrooms or laboratories
        req_strength = (
            next((b.get("strength", 20) for b in batches if str(b.get("id") or b.get("_id")) == alloc.get("batch_id")), 20)
            if alloc.get("batch_id")
            else div.get("strength", 60)
        )
        shift_allowed_rooms = set(sh.get("available_room_ids", []))
        pref_room = alloc.get("preferred_room_id")

        if cat == "practical":
            req_lab_type = subj.get("required_lab_type")
            req_eq = set(subj.get("required_equipment", []))
            compat_labs = []
            for lab in labs:
                lid = str(lab.get("id") or lab.get("_id"))
                if pref_room and lid != pref_room:
                    continue
                if shift_allowed_rooms and lid not in shift_allowed_rooms:
                    continue
                if lab.get("capacity", 0) < req_strength:
                    continue
                if req_lab_type and lab.get("room_type") != req_lab_type:
                    continue
                if not req_eq.issubset(set(lab.get("equipment", []))):
                    continue
                sup = lab.get("supported_subject_ids", [])
                if sup and subj.get("id", str(subj.get("_id"))) not in sup and str(subj.get("_id")) not in sup:
                    continue
                if any(is_resource_available_at_slot(lab, c) for c in valid_teacher_slots):
                    compat_labs.append(lab)
            if not compat_labs:
                errors.append(
                    ConflictIssue(
                        conflict_type="incompatible_or_missing_laboratory",
                        affected_year=ycode,
                        affected_division=div["code"],
                        subject=subj["name"],
                        resource=lab_map.get(pref_room, {}).get("name", req_lab_type or "Laboratory"),
                        explanation=f"No compatible available laboratory found for '{subj['name']}' (strength {req_strength}, type {req_lab_type or 'any'}).",
                        suggested_correction="Add a compatible laboratory, increase lab capacity, or update lab supported subjects.",
                    )
                )
        else:
            req_cr_type = subj.get("required_classroom_type", "general_classroom")
            req_eq = set(subj.get("required_equipment", []))
            compat_rooms = []
            for cr in classrooms:
                cid = str(cr.get("id") or cr.get("_id"))
                if pref_room and cid != pref_room:
                    continue
                if shift_allowed_rooms and cid not in shift_allowed_rooms:
                    continue
                if cr.get("capacity", 0) < req_strength:
                    continue
                if req_cr_type and cr.get("room_type") != req_cr_type:
                    continue
                if not req_eq.issubset(set(cr.get("equipment", []))):
                    continue
                if any(is_resource_available_at_slot(cr, c) for c in valid_teacher_slots):
                    compat_rooms.append(cr)
            if not compat_rooms:
                errors.append(
                    ConflictIssue(
                        conflict_type="insufficient_or_incompatible_classroom",
                        affected_year=ycode,
                        affected_division=div["code"],
                        subject=subj["name"],
                        resource=classroom_map.get(pref_room, {}).get("name", req_cr_type),
                        explanation=f"No compatible classroom (type '{req_cr_type}', capacity >= {req_strength}) available for '{subj['name']}'.",
                        suggested_correction="Add a larger classroom of the required type or check room availability.",
                    )
                )

    # 4. Check Electives
    for eg in electives:
        yid = eg.get("academic_year_id")
        ycode = year_map.get(yid, {}).get("code", "")
        eg_divs = [div_map[did] for did in eg.get("division_ids", []) if did in div_map]
        if not eg_divs:
            continue
        sh = div_shift_map.get(str(eg_divs[0].get("id") or eg_divs[0].get("_id")))
        if not sh:
            continue
        sh_id = str(sh.get("id") or sh.get("_id"))
        dur = int(eg.get("duration_periods", 1))
        cnt = int(eg.get("sessions_per_week", 1))
        opts = eg.get("options", [])
        if not opts:
            errors.append(
                ConflictIssue(
                    conflict_type="empty_elective_group",
                    affected_year=ycode,
                    subject=eg["name"],
                    explanation=f"Elective group '{eg['name']}' has no elective subject options configured.",
                    suggested_correction="Add elective options with teachers and classrooms.",
                )
            )
            continue

        total_sessions += cnt * len(opts)
        total_periods += cnt * len(opts) * dur
        shift_theory_periods[sh_id] += cnt * len(opts) * dur
        for d in eg_divs:
            did = str(d.get("id") or d.get("_id"))
            div_full_periods[did] += cnt * dur

        cands = build_candidate_slots_for_shift(sh, dur)
        # Check each option's teachers & rooms, plus simultaneous slot existence if synchronized
        opt_valid_slots: List[Set[Tuple[str, int]]] = []
        seen_opt_teachers: List[Set[str]] = []
        for opt in opts:
            tids = opt.get("teacher_ids", [])
            t_objs = [teacher_map.get(tid) for tid in tids if tid in teacher_map]
            if len(t_objs) != len(tids) or not t_objs:
                errors.append(
                    ConflictIssue(
                        conflict_type="missing_elective_teacher",
                        affected_year=ycode,
                        subject=eg["name"],
                        explanation=f"An option in elective '{eg['name']}' has missing/invalid teachers.",
                        suggested_correction="Assign valid teachers to all elective options.",
                    )
                )
                continue
            for tid in tids:
                teacher_required_periods[tid] += cnt * dur
            seen_opt_teachers.append(set(tids))
            valid_c = [
                c for c in cands if all(is_resource_available_at_slot(t, c) for t in t_objs)
            ]
            opt_valid_slots.append({(c.day, c.start_period) for c in valid_c})

        if eg.get("synchronize_divisions", True) and len(opt_valid_slots) == len(opts):
            # Check teacher overlap across synchronized options
            all_t_union: Set[str] = set()
            for ts in seen_opt_teachers:
                overlap_t = all_t_union & ts
                if overlap_t:
                    tname = teacher_map.get(next(iter(overlap_t)), {}).get("name", "")
                    errors.append(
                        ConflictIssue(
                            conflict_type="elective_teacher_conflict",
                            affected_year=ycode,
                            subject=eg["name"],
                            resource=tname,
                            explanation=f"Teacher {tname} is assigned to multiple simultaneous options in synchronized elective '{eg['name']}'.",
                            suggested_correction="Assign different teachers to simultaneous elective tracks.",
                        )
                    )
                all_t_union |= ts

            common_slots = set.intersection(*opt_valid_slots) if opt_valid_slots else set()
            if len(common_slots) < cnt:
                errors.append(
                    ConflictIssue(
                        conflict_type="elective_sync_conflict",
                        affected_year=ycode,
                        subject=eg["name"],
                        explanation=f"Synchronized elective '{eg['name']}' requires {cnt} common slot(s), but participating teachers/shifts only share {len(common_slots)} common slot(s).",
                        suggested_correction="Adjust teacher availability or disable division synchronization for this elective.",
                    )
                )

    # 5. Teacher total workload vs limits & available slots
    for tid, req_p in teacher_required_periods.items():
        t = teacher_map.get(tid)
        if not t:
            continue
        max_w = t.get("max_sessions_per_week", 18)
        if req_p > max_w:
            errors.append(
                ConflictIssue(
                    conflict_type="teacher_workload_exceeded",
                    resource=t["name"],
                    explanation=f"Teacher {t['name']} is allocated {req_p} weekly periods, exceeding max_sessions_per_week ({max_w}).",
                    suggested_correction="Reallocate some divisions/batches to other teachers or raise the teacher's weekly limit.",
                )
            )
        max_daily_cap = t.get("max_sessions_per_day", 4) * len(t.get("available_days", []) or [1, 2, 3, 4, 5, 6])
        if req_p > max_daily_cap:
            errors.append(
                ConflictIssue(
                    conflict_type="teacher_daily_capacity_exceeded",
                    resource=t["name"],
                    explanation=f"Teacher {t['name']} requires {req_p} periods/week, exceeding daily limit capacity ({max_daily_cap} across available days).",
                    suggested_correction="Increase available days/daily limit or reduce assigned sessions.",
                )
            )

    # 6. Division weekly period capacity
    for div in divisions:
        did = str(div.get("id") or div.get("_id"))
        sh = div_shift_map.get(did)
        if not sh:
            continue
        avail_p = len(build_candidate_slots_for_shift(sh, 1))
        batch_max = max(div_batch_periods[did].values()) if div_batch_periods[did] else 0
        min_needed = div_full_periods[did] + batch_max
        if min_needed > avail_p:
            errors.append(
                ConflictIssue(
                    conflict_type="insufficient_weekly_periods",
                    affected_year=year_map.get(div["academic_year_id"], {}).get("code", ""),
                    affected_division=div["code"],
                    resource=sh["name"],
                    explanation=f"Division {div['code']} requires at least {min_needed} weekly periods (theory/elective={div_full_periods[did]} + max batch practicals={batch_max}), exceeding {avail_p} available periods in {sh['name']}.",
                    suggested_correction="Add periods/days to the shift or reduce required weekly sessions.",
                )
            )

    # 7. Aggregate classroom & lab capacity per shift
    for sh in shifts:
        sh_id = str(sh.get("id") or sh.get("_id"))
        avail_p = len(build_candidate_slots_for_shift(sh, 1))
        allowed = set(sh.get("available_room_ids", []))
        sh_classrooms = [c for c in classrooms if not allowed or str(c.get("id") or c.get("_id")) in allowed]
        sh_labs = [l for l in labs if not allowed or str(l.get("id") or l.get("_id")) in allowed]
        cr_cap = len(sh_classrooms) * avail_p
        lab_cap = len(sh_labs) * avail_p
        if shift_theory_periods[sh_id] > cr_cap:
            errors.append(
                ConflictIssue(
                    conflict_type="insufficient_classrooms",
                    resource=sh["name"],
                    explanation=f"Shift '{sh['name']}' needs {shift_theory_periods[sh_id]} classroom-periods/week, but {len(sh_classrooms)} classroom(s) only provide {cr_cap}.",
                    suggested_correction="Add more classrooms or assign divisions across multiple shifts.",
                )
            )
        if shift_practical_periods[sh_id] > lab_cap:
            errors.append(
                ConflictIssue(
                    conflict_type="insufficient_laboratories",
                    resource=sh["name"],
                    explanation=f"Shift '{sh['name']}' needs {shift_practical_periods[sh_id]} lab-periods/week, but {len(sh_labs)} lab(s) only provide {lab_cap}.",
                    suggested_correction="Add more laboratories or shift practicals across days/shifts.",
                )
            )
        # Also check disjoint 2-period practical block capacity per lab type
        cands_2 = build_candidate_slots_for_shift(sh, 2)
        blocks_per_day = {}
        for c in cands_2:
            blocks_per_day.setdefault(c.day, []).append(c)
        disjoint_blocks_per_lab = 0
        for day, b_list in blocks_per_day.items():
            # Greedy maximum disjoint intervals
            sorted_b = sorted(b_list, key=lambda x: x.end_min)
            last_end = -1
            for b in sorted_b:
                if b.start_min >= last_end:
                    disjoint_blocks_per_lab += 1
                    last_end = b.end_min
        max_disjoint_2p_slots = len(sh_labs) * disjoint_blocks_per_lab
        needed_2p_blocks = shift_practical_periods[sh_id] // 2
        if shift_practical_periods[sh_id] > 0 and needed_2p_blocks > max_disjoint_2p_slots:
            errors.append(
                ConflictIssue(
                    conflict_type="insufficient_laboratories",
                    resource=sh["name"],
                    explanation=f"Shift '{sh['name']}' requires {needed_2p_blocks} multi-period practical blocks, exceeding {max_disjoint_2p_slots} disjoint lab blocks across {len(sh_labs)} lab(s).",
                    suggested_correction="Add more laboratories or add non-overlapping periods to the shift.",
                )
            )

    is_feasible = len(errors) == 0
    summary = (
        f"Feasibility check passed for {total_sessions} sessions ({total_periods} periods)."
        if is_feasible
        else f"Feasibility check found {len(errors)} blocking issue(s) across {total_sessions} required sessions."
    )
    return FeasibilityReport(
        is_feasible=is_feasible,
        summary=summary,
        total_required_sessions=total_sessions,
        total_required_periods=total_periods,
        errors=errors,
        warnings=warnings,
    )

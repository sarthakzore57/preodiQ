from collections import defaultdict
from dataclasses import dataclass
import os
import time
from typing import Any, Dict, List, Optional, Set, Tuple
from ortools.sat.python import cp_model
from ..models.common import DAYS_OF_WEEK
from ..models.timetable import ConflictIssue
from .feasibility import check_feasibility
from .time_utils import (
    CandidateSlot,
    build_candidate_slots_for_shift,
    collect_time_checkpoints,
    get_shift_teaching_periods,
    is_resource_available_at_slot,
    is_teacher_preferred_slot,
    resolve_division_shift,
)
from .validator import validate_timetable


@dataclass
class SessionTask:
    task_idx: int
    academic_year_id: str
    division_id: str
    batch_id: Optional[str]
    subject_id: str
    allocation_id: Optional[str]
    elective_group_id: Optional[str]
    elective_occurrence: Optional[int]
    elective_option_idx: Optional[int]
    elective_sync: bool
    elective_division_ids: Tuple[str, ...]
    session_type: str  # theory | practical | elective
    duration_periods: int
    teacher_ids: Tuple[str, ...]
    preferred_room_id: Optional[str]
    difficulty_level: str
    required_classroom_type: str
    required_lab_type: Optional[str]
    required_equipment: Tuple[str, ...]
    required_capacity: int
    shift: Dict[str, Any]
    locked_spec: Optional[Tuple[str, str, int, str]] = None


def _expand_tasks(
    context: Dict[str, Any],
    locked_sessions: Optional[List[Dict[str, Any]]] = None,
) -> Tuple[List[SessionTask], List[ConflictIssue]]:
    years = {str(y.get("id") or y.get("_id")): y for y in context.get("academic_years", [])}
    target_year_ids = set(context.get("target_year_ids") or years.keys())
    divs = {str(d.get("id") or d.get("_id")): d for d in context.get("divisions", [])}
    batches = {str(b.get("id") or b.get("_id")): b for b in context.get("batches", [])}
    subjects = {str(s.get("id") or s.get("_id")): s for s in context.get("subjects", [])}
    shifts = context.get("shifts", [])
    allocations = context.get("subject_allocations", [])
    electives = [
        e for e in context.get("electives", [])
        if e.get("academic_year_id") in target_year_ids
    ]

    locked_pool: Dict[Tuple[Any, ...], List[Dict[str, Any]]] = defaultdict(list)
    if locked_sessions:
        for ls in locked_sessions:
            if ls.get("is_locked"):
                key = (
                    ls.get("division_id"),
                    ls.get("batch_id"),
                    ls.get("subject_id"),
                    ls.get("session_type"),
                    ls.get("elective_group_id"),
                )
                locked_pool[key].append(ls)

    tasks: List[SessionTask] = []
    issues: List[ConflictIssue] = []

    for alloc in allocations:
        if alloc.get("academic_year_id") not in target_year_ids:
            continue
        subj = subjects.get(alloc.get("subject_id"))
        div = divs.get(alloc.get("division_id"))
        if not subj or not div:
            continue
        if subj.get("is_elective") and alloc.get("session_category") == "elective":
            continue
        sh = resolve_division_shift(div, years, shifts)
        if not sh:
            continue

        cat = alloc.get("session_category", "theory")
        sess_count = alloc.get("sessions_per_week")
        if sess_count is None:
            sess_count = (
                subj.get("theory_sessions_per_week", 0)
                if cat == "theory"
                else subj.get("practical_sessions_per_week", 0)
            )
        dur = alloc.get("duration_periods")
        if dur is None:
            dur = (
                subj.get("lecture_duration_periods", 1)
                if cat == "theory"
                else subj.get("practical_duration_periods", 2)
            )

        batch_id = alloc.get("batch_id")
        req_cap = (
            batches.get(batch_id, {}).get("strength", 20)
            if batch_id
            else div.get("strength", 60)
        )
        lock_key = (
            alloc["division_id"],
            batch_id,
            alloc["subject_id"],
            cat,
            None,
        )
        avail_locks = locked_pool.get(lock_key, [])

        for _ in range(int(sess_count)):
            locked_spec = None
            teacher_ids = tuple(alloc.get("teacher_ids", []))
            if avail_locks:
                ls = avail_locks.pop(0)
                locked_spec = (ls["shift_id"], ls["day"], int(ls["period_number"]), ls["room_id"])
                if ls.get("teacher_ids"):
                    teacher_ids = tuple(ls["teacher_ids"])
            tasks.append(
                SessionTask(
                    task_idx=len(tasks),
                    academic_year_id=alloc["academic_year_id"],
                    division_id=alloc["division_id"],
                    batch_id=batch_id,
                    subject_id=alloc["subject_id"],
                    allocation_id=str(alloc.get("id") or alloc.get("_id")),
                    elective_group_id=None,
                    elective_occurrence=None,
                    elective_option_idx=None,
                    elective_sync=False,
                    elective_division_ids=(),
                    session_type=cat,
                    duration_periods=int(dur),
                    teacher_ids=teacher_ids,
                    preferred_room_id=alloc.get("preferred_room_id"),
                    difficulty_level=subj.get("difficulty_level", "normal"),
                    required_classroom_type=subj.get("required_classroom_type", "general_classroom"),
                    required_lab_type=subj.get("required_lab_type"),
                    required_equipment=tuple(subj.get("required_equipment", [])),
                    required_capacity=int(req_cap),
                    shift=sh,
                    locked_spec=locked_spec,
                )
            )

    for eg in electives:
        eg_id = str(eg.get("id") or eg.get("_id"))
        eg_div_ids = [did for did in eg.get("division_ids", []) if did in divs]
        if not eg_div_ids:
            continue
        sh = resolve_division_shift(divs[eg_div_ids[0]], years, shifts)
        if not sh:
            continue
        opts = eg.get("options", [])
        num_opts = len(opts)
        if num_opts == 0:
            continue
        total_strength = sum(divs[did].get("strength", 60) for did in eg_div_ids)
        shared_cap = max(20, (total_strength + num_opts - 1) // num_opts)
        dur = int(eg.get("duration_periods", 1))
        cnt = int(eg.get("sessions_per_week", 1))

        for occ in range(cnt):
            for opt_idx, opt in enumerate(opts):
                subj = subjects.get(opt.get("subject_id"), {})
                div_id_for_opt = opt.get("division_id") or eg_div_ids[opt_idx % len(eg_div_ids)]
                req_cap = (
                    divs[opt["division_id"]].get("strength", 60)
                    if opt.get("division_id") and opt["division_id"] in divs
                    else shared_cap
                )
                lock_key = (
                    div_id_for_opt,
                    None,
                    opt["subject_id"],
                    "elective",
                    eg_id,
                )
                avail_locks = locked_pool.get(lock_key, [])
                locked_spec = None
                teacher_ids = tuple(opt.get("teacher_ids", []))
                if avail_locks:
                    ls = avail_locks.pop(0)
                    locked_spec = (ls["shift_id"], ls["day"], int(ls["period_number"]), ls["room_id"])
                    if ls.get("teacher_ids"):
                        teacher_ids = tuple(ls["teacher_ids"])
                tasks.append(
                    SessionTask(
                        task_idx=len(tasks),
                        academic_year_id=eg["academic_year_id"],
                        division_id=div_id_for_opt,
                        batch_id=None,
                        subject_id=opt["subject_id"],
                        allocation_id=None,
                        elective_group_id=eg_id,
                        elective_occurrence=occ,
                        elective_option_idx=opt_idx,
                        elective_sync=bool(eg.get("synchronize_divisions", True)),
                        elective_division_ids=tuple(eg_div_ids),
                        session_type="elective",
                        duration_periods=dur,
                        teacher_ids=teacher_ids,
                        preferred_room_id=opt.get("classroom_id"),
                        difficulty_level=subj.get("difficulty_level", "normal"),
                        required_classroom_type=subj.get("required_classroom_type", "general_classroom"),
                        required_lab_type=None,
                        required_equipment=tuple(subj.get("required_equipment", [])),
                        required_capacity=int(req_cap),
                        shift=sh,
                        locked_spec=locked_spec,
                    )
                )

    return tasks, issues


def _compute_task_candidates(
    tasks: List[SessionTask],
    context: Dict[str, Any],
) -> Tuple[List[List[Tuple[CandidateSlot, Dict[str, Any], str]]], Optional[ConflictIssue]]:
    years = {str(y.get("id") or y.get("_id")): y for y in context.get("academic_years", [])}
    divs = {str(d.get("id") or d.get("_id")): d for d in context.get("divisions", [])}
    subjects = {str(s.get("id") or s.get("_id")): s for s in context.get("subjects", [])}
    teachers = {str(t.get("id") or t.get("_id")): t for t in context.get("teachers", [])}
    classrooms = context.get("classrooms", [])
    labs = context.get("laboratories", [])

    classroom_map = {str(c.get("id") or c.get("_id")): c for c in classrooms}
    lab_map = {str(l.get("id") or l.get("_id")): l for l in labs}
    slot_cache: Dict[Tuple[str, int], List[CandidateSlot]] = {}

    def get_slots(shift: Dict[str, Any], dur: int) -> List[CandidateSlot]:
        sid = str(shift.get("id") or shift.get("_id"))
        key = (sid, dur)
        if key not in slot_cache:
            slot_cache[key] = build_candidate_slots_for_shift(shift, dur)
        return slot_cache[key]

    all_cands: List[List[Tuple[CandidateSlot, Dict[str, Any], str]]] = []
    for task in tasks:
        sh = task.shift
        shift_allowed_rooms = set(sh.get("available_room_ids", []))
        slots = get_slots(sh, task.duration_periods)
        t_objs = [teachers[tid] for tid in task.teacher_ids if tid in teachers]

        compat_rooms: List[Tuple[Dict[str, Any], str]] = []
        if task.session_type == "practical":
            req_eq = set(task.required_equipment)
            for lab in labs:
                lid = str(lab.get("id") or lab.get("_id"))
                if task.preferred_room_id and lid != task.preferred_room_id:
                    continue
                if shift_allowed_rooms and lid not in shift_allowed_rooms:
                    continue
                if lab.get("capacity", 0) < task.required_capacity:
                    continue
                if task.required_lab_type and lab.get("room_type") != task.required_lab_type:
                    continue
                if not req_eq.issubset(set(lab.get("equipment", []))):
                    continue
                sup = lab.get("supported_subject_ids", [])
                if sup and task.subject_id not in sup:
                    continue
                compat_rooms.append((lab, "laboratory"))
        else:
            req_eq = set(task.required_equipment)
            for cr in classrooms:
                cid = str(cr.get("id") or cr.get("_id"))
                if task.preferred_room_id and cid != task.preferred_room_id:
                    continue
                if shift_allowed_rooms and cid not in shift_allowed_rooms:
                    continue
                if cr.get("capacity", 0) < task.required_capacity:
                    continue
                if task.required_classroom_type and cr.get("room_type") != task.required_classroom_type:
                    continue
                if not req_eq.issubset(set(cr.get("equipment", []))):
                    continue
                compat_rooms.append((cr, "classroom"))

        cands: List[Tuple[CandidateSlot, Dict[str, Any], str]] = []
        if task.locked_spec is not None:
            l_shift, l_day, l_period, l_room = task.locked_spec
            matched_slots = [s for s in slots if s.shift_id == l_shift and s.day == l_day and s.start_period == l_period]
            matched_room = lab_map.get(l_room) or classroom_map.get(l_room)
            matched_kind = "laboratory" if l_room in lab_map else "classroom"
            if matched_slots and matched_room:
                cands.append((matched_slots[0], matched_room, matched_kind))
        else:
            for s in slots:
                if not all(is_resource_available_at_slot(t, s) for t in t_objs):
                    continue
                for r_dict, r_kind in compat_rooms:
                    if is_resource_available_at_slot(r_dict, s):
                        cands.append((s, r_dict, r_kind))

        if not cands:
            subj_name = subjects.get(task.subject_id, {}).get("name", task.subject_id)
            div_code = divs.get(task.division_id, {}).get("code", task.division_id)
            return [], ConflictIssue(
                conflict_type="no_valid_placement",
                affected_year=years.get(task.academic_year_id, {}).get("code", ""),
                affected_division=div_code,
                subject=subj_name,
                explanation=f"No valid (time slot, room) combination exists for '{subj_name}' ({div_code}).",
                suggested_correction="Check teacher/room availability, locked session validity, or room compatibility.",
            )
        all_cands.append(cands)
    return all_cands, None


def _build_cp_model(
    tasks: List[SessionTask],
    task_candidates: List[List[Tuple[CandidateSlot, Dict[str, Any], str]]],
    context: Dict[str, Any],
    include_soft_objectives: bool = True,
) -> Dict[str, Any]:
    years = {str(y.get("id") or y.get("_id")): y for y in context.get("academic_years", [])}
    divs = {str(d.get("id") or d.get("_id")): d for d in context.get("divisions", [])}
    batches = {str(b.get("id") or b.get("_id")): b for b in context.get("batches", [])}
    teachers = {str(t.get("id") or t.get("_id")): t for t in context.get("teachers", [])}
    shifts = context.get("shifts", [])
    config = context.get("constraints", {})

    model = cp_model.CpModel()
    vars_by_task: List[List[cp_model.IntVar]] = []

    teacher_ckpt_vars: Dict[Tuple[str, str, int], List[cp_model.IntVar]] = defaultdict(list)
    room_ckpt_vars: Dict[Tuple[str, str, int], List[cp_model.IntVar]] = defaultdict(list)
    div_full_ckpt_vars: Dict[Tuple[str, str, int], List[cp_model.IntVar]] = defaultdict(list)
    div_batch_ckpt_vars: Dict[Tuple[str, str, str, int], List[cp_model.IntVar]] = defaultdict(list)
    teacher_day_period_terms: Dict[Tuple[str, str], List[Tuple[int, cp_model.IntVar]]] = defaultdict(list)
    teacher_shift_day_period_vars: Dict[Tuple[str, str, str, int], List[cp_model.IntVar]] = defaultdict(list)
    div_day_period_vars: Dict[Tuple[str, str, int], List[cp_model.IntVar]] = defaultdict(list)
    div_subj_day_vars: Dict[Tuple[str, str, str], List[cp_model.IntVar]] = defaultdict(list)
    batch_prac_day_vars: Dict[Tuple[str, str], List[cp_model.IntVar]] = defaultdict(list)
    div_diff_day_vars: Dict[Tuple[str, str], List[cp_model.IntVar]] = defaultdict(list)
    elective_slot_vars: Dict[Tuple[str, int, int, str, int], List[cp_model.IntVar]] = defaultdict(list)
    teacher_day_shift_used: Dict[Tuple[str, str, str], List[cp_model.IntVar]] = defaultdict(list)
    preferred_vars: List[cp_model.IntVar] = []
    checkpoints_by_day = collect_time_checkpoints(shifts)

    for task, cands in zip(tasks, task_candidates):
        t_objs = [teachers[tid] for tid in task.teacher_ids if tid in teachers]
        t_vars: List[cp_model.IntVar] = []
        slot_var_groups: Dict[Tuple[str, str, int], Tuple[CandidateSlot, List[cp_model.IntVar]]] = {}
        for c_idx, (slot_obj, r_dict, _r_kind) in enumerate(cands):
            v = model.NewBoolVar(f"x_{task.task_idx}_{c_idx}")
            t_vars.append(v)
            rid = str(r_dict.get("id") or r_dict.get("_id"))

            for ckpt_min in checkpoints_by_day.get(slot_obj.day, []):
                if slot_obj.start_min <= ckpt_min < slot_obj.end_min:
                    room_ckpt_vars[(rid, slot_obj.day, ckpt_min)].append(v)

            s_key = (slot_obj.shift_id, slot_obj.day, slot_obj.start_period)
            if s_key not in slot_var_groups:
                slot_var_groups[s_key] = (slot_obj, [])
            slot_var_groups[s_key][1].append(v)

        for s_key, (slot_obj, group_vars) in slot_var_groups.items():
            if len(group_vars) == 1:
                sv = group_vars[0]
            else:
                sv = model.NewBoolVar(f"s_{task.task_idx}_{s_key[1]}_{s_key[2]}")
                model.Add(sv == sum(group_vars))

            for ckpt_min in checkpoints_by_day.get(slot_obj.day, []):
                if slot_obj.start_min <= ckpt_min < slot_obj.end_min:
                    for tid in task.teacher_ids:
                        teacher_ckpt_vars[(tid, slot_obj.day, ckpt_min)].append(sv)
                    if task.session_type == "elective" and task.elective_sync:
                        if task.elective_option_idx == 0:
                            for edid in task.elective_division_ids:
                                div_full_ckpt_vars[(edid, slot_obj.day, ckpt_min)].append(sv)
                    elif task.batch_id:
                        div_batch_ckpt_vars[(task.division_id, task.batch_id, slot_obj.day, ckpt_min)].append(sv)
                    else:
                        div_full_ckpt_vars[(task.division_id, slot_obj.day, ckpt_min)].append(sv)

            for tid in task.teacher_ids:
                teacher_day_period_terms[(tid, slot_obj.day)].append((task.duration_periods, sv))
                teacher_day_shift_used[(tid, slot_obj.day, slot_obj.shift_id)].append(sv)
                for p in slot_obj.occupied_periods:
                    teacher_shift_day_period_vars[(tid, slot_obj.shift_id, slot_obj.day, p)].append(sv)

            if any(is_teacher_preferred_slot(t, slot_obj) for t in t_objs):
                preferred_vars.append(sv)

            if task.session_type == "elective" and task.elective_sync:
                if task.elective_option_idx == 0:
                    for edid in task.elective_division_ids:
                        for p in slot_obj.occupied_periods:
                            div_day_period_vars[(edid, slot_obj.day, p)].append(sv)
                elective_slot_vars[
                    (task.elective_group_id or "", task.elective_occurrence or 0, task.elective_option_idx or 0, slot_obj.day, slot_obj.start_period)
                ].append(sv)
            else:
                if not task.batch_id:
                    for p in slot_obj.occupied_periods:
                        div_day_period_vars[(task.division_id, slot_obj.day, p)].append(sv)
                    div_subj_day_vars[(task.division_id, task.subject_id, slot_obj.day)].append(sv)
                    if task.difficulty_level == "high":
                        div_diff_day_vars[(task.division_id, slot_obj.day)].append(sv)
                else:
                    batch_prac_day_vars[(task.batch_id, slot_obj.day)].append(sv)

        model.AddExactlyOne(t_vars)
        vars_by_task.append(t_vars)

    for vlist in teacher_ckpt_vars.values():
        if len(vlist) > 1:
            model.AddAtMostOne(vlist)

    for vlist in room_ckpt_vars.values():
        if len(vlist) > 1:
            model.AddAtMostOne(vlist)

    div_batches_map: Dict[str, List[str]] = defaultdict(list)
    for b in batches.values():
        div_batches_map[b["division_id"]].append(str(b.get("id") or b.get("_id")))

    for did in divs:
        batch_ids = div_batches_map.get(did, [])
        for day, ckpts in checkpoints_by_day.items():
            for ckpt_min in ckpts:
                full_vars = div_full_ckpt_vars.get((did, day, ckpt_min), [])
                if not batch_ids:
                    if len(full_vars) > 1:
                        model.AddAtMostOne(full_vars)
                else:
                    for bid in batch_ids:
                        combined = full_vars + div_batch_ckpt_vars.get((did, bid, day, ckpt_min), [])
                        if len(combined) > 1:
                            model.AddAtMostOne(combined)

    for (tid, _day), terms in teacher_day_period_terms.items():
        max_day = teachers[tid].get("max_sessions_per_day", 4)
        model.Add(sum(dur * var for dur, var in terms) <= max_day)

    for tid, t in teachers.items():
        max_consec = int(t.get("max_consecutive_sessions", 2))
        for sh in shifts:
            sh_id = str(sh.get("id") or sh.get("_id"))
            periods = sorted(get_shift_teaching_periods(sh).keys())
            if len(periods) <= max_consec:
                continue
            for day in sh.get("working_days", DAYS_OF_WEEK):
                for idx in range(len(periods) - max_consec):
                    window = periods[idx : idx + max_consec + 1]
                    win_vars: List[cp_model.IntVar] = []
                    for p in window:
                        win_vars.extend(teacher_shift_day_period_vars.get((tid, sh_id, day, p), []))
                    if len(win_vars) > max_consec:
                        model.Add(sum(win_vars) <= max_consec)

    enforce_sync = config.get("enforce_elective_sync", True)
    if enforce_sync:
        eg_occ_keys: Dict[Tuple[str, int], Set[int]] = defaultdict(set)
        eg_slots_seen: Dict[Tuple[str, int], Set[Tuple[str, int]]] = defaultdict(set)
        for (eg_id, occ, opt_idx, day, sp) in elective_slot_vars.keys():
            eg_occ_keys[(eg_id, occ)].add(opt_idx)
            eg_slots_seen[(eg_id, occ)].add((day, sp))

        for (eg_id, occ), opt_indices in eg_occ_keys.items():
            if len(opt_indices) <= 1:
                continue
            sorted_opts = sorted(opt_indices)
            base_opt = sorted_opts[0]
            for day, sp in eg_slots_seen[(eg_id, occ)]:
                base_sum = sum(elective_slot_vars.get((eg_id, occ, base_opt, day, sp), []))
                for other_opt in sorted_opts[1:]:
                    other_sum = sum(elective_slot_vars.get((eg_id, occ, other_opt, day, sp), []))
                    model.Add(base_sum == other_sum)

    penalties: List[Any] = []
    spread_excess_vars: List[cp_model.IntVar] = []
    max_possible_penalty = 1
    pref_bonus = 0
    total_penalty_expr: Any = 0

    if include_soft_objectives:
        w_spread = int(config.get("spread_subjects_weight", 8))
        w_prac_spread = int(config.get("practical_spread_weight", 7))
        w_stu_gaps = int(config.get("avoid_student_gaps_weight", 8))
        w_teach_gaps = int(config.get("avoid_teacher_gaps_weight", 6))
        w_pref = int(config.get("preferred_slot_weight", 5))
        w_diff = 5
        w_consec_div = 6
        w_shift = int(config.get("avoid_excessive_shifts_weight", 6))
        max_diff_day = int(config.get("max_difficult_subjects_per_day", 2))
        max_consec_div = int(config.get("max_consecutive_lectures_per_division", 3))

        if w_spread > 0:
            for (did, sid, day), vlist in div_subj_day_vars.items():
                if len(vlist) > 1:
                    excess = model.NewIntVar(0, len(vlist) - 1, f"spread_{did}_{sid}_{day}")
                    model.Add(excess >= sum(vlist) - 1)
                    penalties.append(w_spread * excess)
                    spread_excess_vars.append(excess)
                    max_possible_penalty += w_spread * (len(vlist) - 1)

        if w_prac_spread > 0:
            for (bid, day), vlist in batch_prac_day_vars.items():
                if len(vlist) > 1:
                    excess = model.NewIntVar(0, len(vlist) - 1, f"p_spread_{bid}_{day}")
                    model.Add(excess >= sum(vlist) - 1)
                    penalties.append(w_prac_spread * excess)
                    max_possible_penalty += w_prac_spread * (len(vlist) - 1)

        for (did, day), vlist in div_diff_day_vars.items():
            if len(vlist) > max_diff_day:
                excess = model.NewIntVar(0, len(vlist) - max_diff_day, f"diff_{did}_{day}")
                model.Add(excess >= sum(vlist) - max_diff_day)
                penalties.append(w_diff * excess)
                max_possible_penalty += w_diff * (len(vlist) - max_diff_day)

        for did, div in divs.items():
            sh = resolve_division_shift(div, years, shifts)
            if not sh:
                continue
            periods = sorted(get_shift_teaching_periods(sh).keys())
            if len(periods) < 3:
                continue
            for day in sh.get("working_days", DAYS_OF_WEEK):
                p_occ: Dict[int, cp_model.IntVar] = {}
                for p in periods:
                    pv = list(div_day_period_vars.get((did, day, p), []))
                    if pv:
                        bvar = model.NewBoolVar(f"div_occ_{did}_{day}_{p}")
                        model.AddMaxEquality(bvar, pv)
                        p_occ[p] = bvar
                if w_stu_gaps > 0 and len(periods) >= 3:
                    for idx in range(1, len(periods) - 1):
                        p_prev, p_cur, p_next = periods[idx - 1], periods[idx], periods[idx + 1]
                        if p_prev in p_occ and p_cur in p_occ and p_next in p_occ:
                            gap = model.NewBoolVar(f"sgap_{did}_{day}_{p_cur}")
                            model.Add(gap >= p_occ[p_prev] + p_occ[p_next] - p_occ[p_cur] - 1)
                            penalties.append(w_stu_gaps * gap)
                            max_possible_penalty += w_stu_gaps
                if len(periods) > max_consec_div:
                    for idx in range(len(periods) - max_consec_div):
                        window = [p_occ[p] for p in periods[idx : idx + max_consec_div + 1] if p in p_occ]
                        if len(window) > max_consec_div:
                            over = model.NewBoolVar(f"consec_div_{did}_{day}_{idx}")
                            model.Add(sum(window) - max_consec_div <= over)
                            penalties.append(w_consec_div * over)
                            max_possible_penalty += w_consec_div

        if w_teach_gaps > 0:
            for tid in teachers:
                for sh in shifts:
                    sh_id = str(sh.get("id") or sh.get("_id"))
                    periods = sorted(get_shift_teaching_periods(sh).keys())
                    if len(periods) < 3:
                        continue
                    for day in sh.get("working_days", DAYS_OF_WEEK):
                        t_occ = {}
                        for p in periods:
                            pv = teacher_shift_day_period_vars.get((tid, sh_id, day, p), [])
                            if pv:
                                bv = model.NewBoolVar(f"t_occ_{tid}_{sh_id}_{day}_{p}")
                                model.Add(bv == sum(pv))
                                t_occ[p] = bv
                        if len(t_occ) >= 3:
                            for idx in range(1, len(periods) - 1):
                                p1, p2, p3 = periods[idx - 1], periods[idx], periods[idx + 1]
                                if p1 in t_occ and p2 in t_occ and p3 in t_occ:
                                    tgap = model.NewBoolVar(f"tgap_{tid}_{sh_id}_{day}_{p2}")
                                    model.Add(tgap >= t_occ[p1] + t_occ[p3] - t_occ[p2] - 1)
                                    penalties.append(w_teach_gaps * tgap)
                                    max_possible_penalty += w_teach_gaps

        if w_shift > 0 and len(shifts) > 1:
            for tid in teachers:
                for day in DAYS_OF_WEEK:
                    shift_flags = []
                    for sh in shifts:
                        sh_id = str(sh.get("id") or sh.get("_id"))
                        sv = teacher_day_shift_used.get((tid, day, sh_id), [])
                        if sv:
                            sf = model.NewBoolVar(f"tsh_{tid}_{day}_{sh_id}")
                            model.AddMaxEquality(sf, sv)
                            shift_flags.append(sf)
                    if len(shift_flags) > 1:
                        extra_sh = model.NewIntVar(0, len(shift_flags) - 1, f"tsh_ex_{tid}_{day}")
                        model.Add(extra_sh >= sum(shift_flags) - 1)
                        penalties.append(w_shift * extra_sh)
                        max_possible_penalty += w_shift * (len(shift_flags) - 1)

        pref_bonus = w_pref * sum(preferred_vars) if (w_pref > 0 and preferred_vars) else 0
        total_penalty_expr = sum(penalties) if penalties else 0
        model.Minimize(total_penalty_expr - pref_bonus)

    return {
        "model": model,
        "vars_by_task": vars_by_task,
        "penalties": penalties,
        "total_penalty_expr": total_penalty_expr,
        "max_possible_penalty": max_possible_penalty,
        "preferred_vars": preferred_vars,
        "spread_excess_vars": spread_excess_vars,
    }


def solve_timetable(
    context: Dict[str, Any],
    time_limit_seconds: int = 30,
    locked_sessions: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """
    Two-stage warm-started discrete CP-SAT scheduler with probing disabled on Stage 1
    for rapid hard-feasible solutions, followed by warm-started soft optimization.
    """
    t0 = time.perf_counter()
    feasibility = check_feasibility(context)

    years = {str(y.get("id") or y.get("_id")): y for y in context.get("academic_years", [])}
    divs = {str(d.get("id") or d.get("_id")): d for d in context.get("divisions", [])}
    batches = {str(b.get("id") or b.get("_id")): b for b in context.get("batches", [])}
    subjects = {str(s.get("id") or s.get("_id")): s for s in context.get("subjects", [])}
    teachers = {str(t.get("id") or t.get("_id")): t for t in context.get("teachers", [])}
    classrooms = context.get("classrooms", [])
    labs = context.get("laboratories", [])
    shifts = context.get("shifts", [])

    if not feasibility.is_feasible:
        return {
            "solver_status": "INFEASIBLE",
            "sessions": [],
            "unscheduled_count": feasibility.total_required_sessions,
            "optimization_score": 0.0,
            "quality_indicators": {},
            "solve_time_seconds": round(time.perf_counter() - t0, 3),
            "feasibility": feasibility.model_dump(),
            "issues": [e.model_dump() for e in feasibility.errors],
            "validation": None,
        }

    tasks, _ = _expand_tasks(context, locked_sessions=locked_sessions)
    if not tasks:
        return {
            "solver_status": "INFEASIBLE",
            "sessions": [],
            "unscheduled_count": 0,
            "optimization_score": 0.0,
            "quality_indicators": {},
            "solve_time_seconds": round(time.perf_counter() - t0, 3),
            "feasibility": feasibility.model_dump(),
            "issues": [
                ConflictIssue(
                    conflict_type="no_tasks",
                    explanation="No schedulable sessions were found from current allocations and electives.",
                    suggested_correction="Create subject allocations or elective groups before generating.",
                ).model_dump()
            ],
            "validation": None,
        }

    task_candidates, cand_issue = _compute_task_candidates(tasks, context)
    if cand_issue is not None:
        return {
            "solver_status": "INFEASIBLE",
            "sessions": [],
            "unscheduled_count": len(tasks),
            "optimization_score": 0.0,
            "quality_indicators": {},
            "solve_time_seconds": round(time.perf_counter() - t0, 3),
            "feasibility": feasibility.model_dump(),
            "issues": [cand_issue.model_dump()],
            "validation": None,
        }

    status_map = {
        cp_model.OPTIMAL: "OPTIMAL",
        cp_model.FEASIBLE: "FEASIBLE",
        cp_model.INFEASIBLE: "INFEASIBLE",
        cp_model.UNKNOWN: "UNKNOWN",
        cp_model.MODEL_INVALID: "MODEL_INVALID",
    }

    workers = min(4, os.cpu_count() or 2)

    # Stage 1: Fast feasibility solve with probing disabled
    stage1 = _build_cp_model(tasks, task_candidates, context, include_soft_objectives=False)
    s1_solver = cp_model.CpSolver()
    s1_solver.parameters.max_time_in_seconds = float(max(25.0, time_limit_seconds * 0.75))
    s1_solver.parameters.num_search_workers = workers
    s1_solver.parameters.cp_model_probing_level = 0
    s1_solver.parameters.random_seed = 42
    s1_status = s1_solver.Solve(stage1["model"])

    if s1_status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        solve_elapsed = round(time.perf_counter() - t0, 3)
        solver_status = status_map.get(s1_status, "UNKNOWN")
        return {
            "solver_status": solver_status,
            "sessions": [],
            "unscheduled_count": len(tasks),
            "optimization_score": 0.0,
            "quality_indicators": {},
            "solve_time_seconds": solve_elapsed,
            "feasibility": feasibility.model_dump(),
            "issues": [
                ConflictIssue(
                    conflict_type="solver_infeasible",
                    explanation=f"OR-Tools CP-SAT solver returned status '{solver_status}'. Global constraints across teachers, rooms, batches, shifts, or locked sessions could not be satisfied simultaneously.",
                    suggested_correction="Review teacher availability restrictions, shared resources across shifts, or unlock conflicting locked sessions.",
                ).model_dump()
            ],
            "validation": None,
        }

    chosen_from_s1: List[int] = []
    for t_idx in range(len(tasks)):
        picked = next(
            i for i, v in enumerate(stage1["vars_by_task"][t_idx]) if s1_solver.Value(v) == 1
        )
        chosen_from_s1.append(picked)

    # Stage 2: Warm-started soft-constraint optimization
    stage2 = _build_factorized = _build_cp_model(tasks, task_candidates, context, include_soft_objectives=True)
    for t_idx, picked_c in enumerate(chosen_from_s1):
        for c_idx, var in enumerate(stage2["vars_by_task"][t_idx]):
            stage2["model"].AddHint(var, 1 if c_idx == picked_c else 0)

    remaining_budget = max(5.0, min(10.0, float(time_limit_seconds) - (time.perf_counter() - t0)))
    s2_solver = cp_model.CpSolver()
    s2_solver.parameters.max_time_in_seconds = remaining_budget
    s2_solver.parameters.num_search_workers = workers
    s2_solver.parameters.cp_model_probing_level = 0
    s2_solver.parameters.random_seed = 42
    s2_status = s2_solver.Solve(stage2["model"])

    use_stage2 = s2_status in (cp_model.OPTIMAL, cp_model.FEASIBLE)
    active_solver = s2_solver if use_stage2 else s1_solver
    active_vars = stage2["vars_by_task"] if use_stage2 else stage1["vars_by_task"]
    solver_status = status_map.get(s2_status if use_stage2 else s1_status, "FEASIBLE")
    solve_elapsed = round(time.perf_counter() - t0, 3)

    generated_sessions: List[Dict[str, Any]] = []
    for t_idx, task in enumerate(tasks):
        chosen_cand = None
        for c_idx, cand in enumerate(task_candidates[t_idx]):
            if active_solver.Value(active_vars[t_idx][c_idx]) == 1:
                chosen_cand = cand
                break
        if not chosen_cand:
            continue
        slot_obj, r_dict, r_kind = chosen_cand
        rid = str(r_dict.get("id") or r_dict.get("_id"))
        subj = subjects.get(task.subject_id, {})
        div = divs.get(task.division_id, {})
        year = years.get(task.academic_year_id, {})
        batch = batches.get(task.batch_id, {}) if task.batch_id else {}
        t_names = [teachers.get(tid, {}).get("name", tid) for tid in task.teacher_ids]

        generated_sessions.append(
            {
                "academic_year_id": task.academic_year_id,
                "division_id": task.division_id,
                "batch_id": task.batch_id,
                "subject_id": task.subject_id,
                "allocation_id": task.allocation_id,
                "elective_group_id": task.elective_group_id,
                "session_type": task.session_type,
                "teacher_ids": list(task.teacher_ids),
                "room_id": rid,
                "room_kind": r_kind,
                "shift_id": slot_obj.shift_id,
                "day": slot_obj.day,
                "period_number": slot_obj.start_period,
                "duration_periods": task.duration_periods,
                "start_time": slot_obj.start_time,
                "end_time": slot_obj.end_time,
                "is_locked": task.locked_spec is not None,
                "lock_scope": "session" if task.locked_spec is not None else None,
                "subject_name": subj.get("name", ""),
                "subject_code": subj.get("code", ""),
                "teacher_names": t_names,
                "room_name": r_dict.get("name", ""),
                "room_code": r_dict.get("room_code") or r_dict.get("lab_code", ""),
                "division_name": div.get("name", div.get("code", "")),
                "year_code": year.get("code", ""),
                "batch_name": batch.get("name", batch.get("code", "")) if task.batch_id else "",
            }
        )

    validation = validate_timetable(generated_sessions, context, locked_baseline=locked_sessions)

    if use_stage2:
        penalty_val = active_solver.Value(stage2["total_penalty_expr"]) if stage2["penalties"] else 0
        pref_hits = sum(active_solver.Value(v) for v in stage2["preferred_vars"]) if stage2["preferred_vars"] else 0
        spread_excess_total = sum(active_solver.Value(ev) for ev in stage2["spread_excess_vars"])
        max_pen = stage2["max_possible_penalty"]
    else:
        penalty_val = 0
        pref_hits = 0
        spread_excess_total = 0
        max_pen = 1

    norm_penalty = min(1.0, penalty_val / max(1, max_pen * 0.25))
    score = round(max(0.0, min(100.0, 100.0 * (1.0 - 0.55 * norm_penalty) + (5.0 * pref_hits / max(1, len(tasks))))), 2)

    total_teacher_cap = sum(t.get("max_sessions_per_week", 18) for t in teachers.values()) or 1
    total_teacher_assigned = sum(s["duration_periods"] for s in generated_sessions for _ in s["teacher_ids"])
    teacher_util = round(min(100.0, 100.0 * total_teacher_assigned / total_teacher_cap), 1)

    total_room_slots = 0
    for sh in shifts:
        sp = len(build_candidate_slots_for_shift(sh, 1))
        allowed = set(sh.get("available_room_ids", []))
        cnt_r = len([c for c in classrooms if not allowed or str(c.get("id") or c.get("_id")) in allowed])
        cnt_l = len([l for l in labs if not allowed or str(l.get("id") or l.get("_id")) in allowed])
        total_room_slots += sp * (cnt_r + cnt_l)
    used_room_periods = sum(s["duration_periods"] for s in generated_sessions)
    room_util = round(min(100.0, 100.0 * used_room_periods / max(1, total_room_slots)), 1)

    quality_indicators = {
        "total_penalty": int(penalty_val),
        "preferred_slot_matches": int(pref_hits),
        "subject_spread_score": round(max(0.0, 100.0 - 5.0 * spread_excess_total), 1),
        "teacher_utilization_pct": teacher_util,
        "room_utilization_pct": room_util,
        "solve_time_seconds": solve_elapsed,
        "proven_optimal": solver_status == "OPTIMAL",
    }

    return {
        "solver_status": solver_status,
        "sessions": generated_sessions,
        "unscheduled_count": len(tasks) - len(generated_sessions),
        "optimization_score": score,
        "quality_indicators": quality_indicators,
        "solve_time_seconds": solve_elapsed,
        "feasibility": feasibility.model_dump(),
        "issues": [i.model_dump() for i in validation.issues],
        "validation": validation.model_dump(),
    }

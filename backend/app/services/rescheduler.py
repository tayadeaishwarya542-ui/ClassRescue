"""
Deterministic Multi-Disruption Timetable Rescheduling Engine.

Priorities:
1. Minimum timetable changes (preserve unaffected & previously valid entries).
2. Zero faculty clashes, zero class clashes, zero room clashes.
3. Strict laboratory constraint (practical sessions MUST be in a lab).
4. Explicit faculty subject expertise & declared free-period availability.
5. Respect ALL previously approved disruptions so earlier fixes stay valid
   and newly invalidated fixes are repaired explicitly.
6. If NO valid solution exists, clearly report the exact class and reason.
   NEVER invent a teacher, room, or unstated free period.
"""

from copy import deepcopy
from typing import Dict, List, Optional, Tuple

from sqlalchemy.orm import Session

from app.models import (
    ClassGroup,
    Disruption,
    Faculty,
    Room,
    Subject,
    TimetableEntry,
)
from app.services.clash_engine import (
    ScheduleSlotItem,
    time_to_minutes,
    times_overlap,
    validate_candidate_entry,
    validate_full_schedule,
)


def _slot_label(start: str, end: str) -> str:
    return f"{start}-{end}"


def _entry_to_snapshot(entry: TimetableEntry) -> Dict:
    return {
        "timetable_entry_id": entry.id,
        "day_of_week": entry.day_of_week,
        "start_time": entry.start_time,
        "end_time": entry.end_time,
        "class_id": entry.class_id,
        "class_name": entry.class_group.name,
        "subject_id": entry.subject_id,
        "subject_name": entry.subject.name,
        "subject_type": entry.subject.subject_type,
        "faculty_id": entry.faculty_id,
        "faculty_name": entry.faculty.name,
        "room_id": entry.room_id,
        "room_number": entry.room.room_number,
        "room_type": entry.room.room_type,
        "status": entry.status,
    }


def _entry_to_slot_item(entry: TimetableEntry) -> ScheduleSlotItem:
    return ScheduleSlotItem(
        id=entry.id,
        day_of_week=entry.day_of_week,
        start_time=entry.start_time,
        end_time=entry.end_time,
        class_id=entry.class_id,
        class_name=entry.class_group.name,
        subject_id=entry.subject_id,
        subject_name=entry.subject.name,
        subject_type=entry.subject.subject_type,
        faculty_id=entry.faculty_id,
        faculty_name=entry.faculty.name,
        room_id=entry.room_id,
        room_number=entry.room.room_number,
        room_type=entry.room.room_type,
        class_student_count=entry.class_group.student_count,
        room_capacity=entry.room.capacity,
    )


def _is_range_covered(start_time: str, end_time: str, unavail_from: str, unavail_until: Optional[str]) -> bool:
    u_start = time_to_minutes(unavail_from)
    u_end = time_to_minutes(unavail_until) if unavail_until else 24 * 60
    s = time_to_minutes(start_time)
    e = time_to_minutes(end_time)
    return s < u_end and u_start < e


def _is_resource_blocked(
    resource_type: str,
    resource_name: str,
    start_time: str,
    end_time: str,
    day_of_week: str,
    blocked_windows: List[Dict],
) -> bool:
    for bw in blocked_windows:
        if bw["day_of_week"].lower() != day_of_week.lower():
            continue
        if bw["resource_name"].lower() != resource_name.lower():
            continue
        if resource_type == "faculty" and bw["resource_type"] != "faculty":
            continue
        if resource_type in ("room", "lab") and bw["resource_type"] not in ("room", "lab"):
            continue
        if _is_range_covered(start_time, end_time, bw["unavailable_from"], bw["unavailable_until"]):
            return True
    return False


def _has_declared_free_slot(availability: List[str], start_time: str, end_time: str) -> bool:
    """Strict free-period check: resource is free ONLY during declared periods."""
    if not availability:
        return False
    target_s = time_to_minutes(start_time)
    target_e = time_to_minutes(end_time)
    for slot in availability:
        try:
            a_s_str, a_e_str = slot.split("-")
            a_s = time_to_minutes(a_s_str)
            a_e = time_to_minutes(a_e_str)
            if a_s <= target_s and target_e <= a_e:
                return True
        except Exception:
            continue
    return False


def _has_expertise(faculty: Faculty, subject: Subject) -> bool:
    req = (subject.required_expertise or subject.name).strip().lower()
    sub_name = subject.name.strip().lower()
    sub_code = subject.code.strip().lower()
    declared = [str(x).strip().lower() for x in (faculty.subject_expertise or [])]
    return req in declared or sub_name in declared or sub_code in declared


def _collect_blocked_windows(
    db: Session,
    college_id: int,
    day_of_week: str,
    new_disruption: Dict,
    exclude_disruption_id: Optional[int] = None,
) -> List[Dict]:
    """Combine all resolved/active prior disruptions with the new disruption."""
    windows: List[Dict] = []
    prior = (
        db.query(Disruption)
        .filter(
            Disruption.college_id == college_id,
            Disruption.status.in_(["resolved", "partial", "unresolved"]),
            Disruption.resource_name.isnot(None),
            Disruption.unavailable_from.isnot(None),
        )
        .all()
    )
    for d in prior:
        if exclude_disruption_id and d.id == exclude_disruption_id:
            continue
        if d.day_of_week and d.day_of_week.lower() != day_of_week.lower():
            continue
        windows.append(
            {
                "disruption_id": d.id,
                "resource_type": d.resource_type,
                "resource_name": d.resource_name,
                "unavailable_from": d.unavailable_from,
                "unavailable_until": d.unavailable_until,
                "day_of_week": d.day_of_week or day_of_week,
                "reason": d.reason,
            }
        )
    windows.append(
        {
            "disruption_id": None,
            "resource_type": new_disruption["resource_type"],
            "resource_name": new_disruption["resource_name"],
            "unavailable_from": new_disruption["unavailable_from"],
            "unavailable_until": new_disruption.get("unavailable_until"),
            "day_of_week": day_of_week,
            "reason": new_disruption.get("reason"),
        }
    )
    return windows


def _is_faculty_available_for_slot(
    faculty: Faculty,
    entry_being_moved: TimetableEntry,
    start_time: str,
    end_time: str,
    day_of_week: str,
    blocked_windows: List[Dict],
) -> bool:
    if not faculty.is_active:
        return False
    if _is_resource_blocked("faculty", faculty.name, start_time, end_time, day_of_week, blocked_windows):
        return False
    # If keeping the SAME faculty in the SAME time slot, they are already assigned here
    if faculty.id == entry_being_moved.faculty_id and start_time == entry_being_moved.start_time and end_time == entry_being_moved.end_time:
        return True
    # Otherwise, they MUST have this period explicitly listed in availability
    return _has_declared_free_slot(faculty.availability or [], start_time, end_time)


def _is_room_available_for_slot(
    room: Room,
    entry_being_moved: TimetableEntry,
    start_time: str,
    end_time: str,
    day_of_week: str,
    blocked_windows: List[Dict],
) -> bool:
    if not room.is_active:
        return False
    if _is_resource_blocked(room.room_type, room.room_number, start_time, end_time, day_of_week, blocked_windows):
        return False
    # Lab constraint check at room-type level
    if entry_being_moved.subject.subject_type.lower() == "practical" and room.room_type.lower() != "lab":
        return False
    # If keeping the SAME room in the SAME time slot, it's already booked for this entry
    if room.id == entry_being_moved.room_id and start_time == entry_being_moved.start_time and end_time == entry_being_moved.end_time:
        return True
    return _has_declared_free_slot(room.availability or [], start_time, end_time)


def _is_room_type_preferred(subject: Subject, room: Room) -> int:
    """Lower rank is better: practical->lab(0), theory->classroom(0), theory->lab(1)."""
    if subject.subject_type.lower() == "practical":
        return 0 if room.room_type.lower() == "lab" else 99
    return 0 if room.room_type.lower() == "classroom" else 1


def generate_rescheduling_plan(
    db: Session,
    college_id: int,
    disruption_info: Dict,
    day_of_week: str,
    time_slots: List[str],
    exclude_disruption_id: Optional[int] = None,
) -> Dict:
    """
    Generate a deterministically validated rescheduling plan for a disruption,
    starting from the latest persisted timetable in the database.
    """
    entries: List[TimetableEntry] = (
        db.query(TimetableEntry)
        .filter(
            TimetableEntry.college_id == college_id,
            TimetableEntry.day_of_week == day_of_week,
        )
        .order_by(TimetableEntry.start_time.asc(), TimetableEntry.id.asc())
        .all()
    )
    all_faculty: List[Faculty] = (
        db.query(Faculty).filter(Faculty.college_id == college_id, Faculty.is_active == True).all()
    )
    all_rooms: List[Room] = (
        db.query(Room).filter(Room.college_id == college_id, Room.is_active == True).all()
    )

    blocked_windows = _collect_blocked_windows(
        db, college_id, day_of_week, disruption_info, exclude_disruption_id
    )

    rtype = (disruption_info.get("resource_type") or "").lower()
    rname = disruption_info.get("resource_name") or ""
    u_from = disruption_info["unavailable_from"]
    u_until = disruption_info.get("unavailable_until")

    # Working copy of slot items so sequential fixes never collide with each other!
    working_items: Dict[int, ScheduleSlotItem] = {e.id: _entry_to_slot_item(e) for e in entries}

    # Find entries affected by the NEW disruption
    affected_entries: List[TimetableEntry] = []
    for e in entries:
        time_hit = _is_range_covered(e.start_time, e.end_time, u_from, u_until)
        if not time_hit:
            continue
        if rtype == "faculty" and e.faculty.name.lower() == rname.lower():
            affected_entries.append(e)
        elif rtype in ("room", "lab") and e.room.room_number.lower() == rname.lower():
            affected_entries.append(e)

    # Also detect if any previously modified entries were hit (so we mark repair_previous clearly)
    repaired_previous_count = sum(1 for e in affected_entries if e.status == "modified")

    # Collect candidate time slots (existing timetable slots + college configured slots)
    candidate_slots_set = set(time_slots or [])
    for e in entries:
        candidate_slots_set.add(f"{e.start_time}-{e.end_time}")
    candidate_slots = sorted(
        list(candidate_slots_set),
        key=lambda s: time_to_minutes(s.split("-")[0]),
    )

    suggestions: List[Dict] = []

    if not affected_entries:
        full_val = validate_full_schedule(list(working_items.values()))
        return {
            "affected_count": 0,
            "resolved_count": 0,
            "unresolved_count": 0,
            "repaired_previous_count": 0,
            "status": "resolved",
            "summary": (
                f"No scheduled classes are affected by {rname} being unavailable "
                f"from {u_from}" + (f" to {u_until}" if u_until else " onwards") + f" on {day_of_week}."
            ),
            "suggestions": [],
            "schedule_validation": full_val,
            "preview_timetable": [_item_to_dict(working_items[e.id], e) for e in entries],
        }

    for entry in affected_entries:
        prev_snapshot = _entry_to_snapshot(entry)
        is_prev_fix = entry.status == "modified"
        other_items = [item for eid, item in working_items.items() if eid != entry.id]
        found: Optional[Dict] = None
        diagnostic_reasons: List[str] = []

        # ── STRATEGY 1: Same time slot, keep room, replace faculty ──────────
        if rtype == "faculty":
            qualified_free = []
            free_but_unqualified = []
            for fac in all_faculty:
                if fac.id == entry.faculty_id:
                    continue
                if not _is_faculty_available_for_slot(fac, entry, entry.start_time, entry.end_time, day_of_week, blocked_windows):
                    continue
                cand = deepcopy(working_items[entry.id])
                cand.faculty_id = fac.id
                cand.faculty_name = fac.name
                val = validate_candidate_entry(cand, other_items, ignore_entry_id=entry.id)
                if not val["is_valid"]:
                    continue
                if _has_expertise(fac, entry.subject):
                    qualified_free.append((fac, cand, val))
                else:
                    free_but_unqualified.append(fac.name)

            if qualified_free:
                fac, cand, val = qualified_free[0]
                prefix = "Previously modified class repaired: " if is_prev_fix else ""
                found = {
                    "action_type": "repair_previous" if is_prev_fix else "replace_faculty",
                    "is_valid": True,
                    "proposed_faculty_id": fac.id,
                    "proposed_room_id": entry.room_id,
                    "proposed_start_time": entry.start_time,
                    "proposed_end_time": entry.end_time,
                    "previous_state": prev_snapshot,
                    "proposed_state": _slot_item_to_proposed_state(cand, prev_snapshot),
                    "explanation": (
                        f"{prefix}{fac.name} has been assigned to {entry.class_group.name} {entry.subject.name} "
                        f"({entry.start_time}–{entry.end_time}, Room {entry.room.room_number}) because "
                        f"{fac.name} is free during this period, has declared expertise in {entry.subject.name}, "
                        f"and creates zero faculty, class, or room clashes."
                    ),
                    "validation_report": val,
                }
                working_items[entry.id] = cand
            else:
                if free_but_unqualified:
                    diagnostic_reasons.append(
                        f"Free faculty during {entry.start_time}–{entry.end_time} ({', '.join(free_but_unqualified)}) "
                        f"do not have declared expertise in {entry.subject.name}."
                    )
                else:
                    diagnostic_reasons.append(
                        f"No faculty member is free during {entry.start_time}–{entry.end_time}."
                    )

        # ── STRATEGY 2: Same time slot, keep faculty, replace room/lab ──────
        if not found and rtype in ("room", "lab"):
            compatible_rooms = []
            for rm in all_rooms:
                if rm.id == entry.room_id:
                    continue
                if not _is_room_available_for_slot(rm, entry, entry.start_time, entry.end_time, day_of_week, blocked_windows):
                    continue
                pref = _is_room_type_preferred(entry.subject, rm)
                if pref >= 99:
                    continue
                cand = deepcopy(working_items[entry.id])
                cand.room_id = rm.id
                cand.room_number = rm.room_number
                cand.room_type = rm.room_type
                cand.room_capacity = rm.capacity
                val = validate_candidate_entry(cand, other_items, ignore_entry_id=entry.id)
                if val["is_valid"]:
                    compatible_rooms.append((pref, rm, cand, val))

            if compatible_rooms:
                compatible_rooms.sort(key=lambda x: (x[0], -x[1].capacity))
                _, rm, cand, val = compatible_rooms[0]
                prefix = "Previously modified class repaired: " if is_prev_fix else ""
                room_kind = "laboratory" if rm.room_type == "lab" else "classroom"
                found = {
                    "action_type": "repair_previous" if is_prev_fix else "replace_room",
                    "is_valid": True,
                    "proposed_faculty_id": entry.faculty_id,
                    "proposed_room_id": rm.id,
                    "proposed_start_time": entry.start_time,
                    "proposed_end_time": entry.end_time,
                    "previous_state": prev_snapshot,
                    "proposed_state": _slot_item_to_proposed_state(cand, prev_snapshot),
                    "explanation": (
                        f"{prefix}{entry.class_group.name} {entry.subject.name} ({entry.start_time}–{entry.end_time}) "
                        f"has been moved from {entry.room.room_number} to {rm.room_number} because "
                        f"{rm.room_number} is an available {room_kind} during this period and introduces zero clashes."
                    ),
                    "validation_report": val,
                }
                working_items[entry.id] = cand
            else:
                req_kind = "laboratory" if entry.subject.subject_type.lower() == "practical" else "classroom"
                diagnostic_reasons.append(
                    f"No compatible {req_kind} is available during {entry.start_time}–{entry.end_time}."
                )

        # ── STRATEGY 3: Reschedule to another conflict-free time slot ───────
        if not found:
            slot_candidates = []
            for slot in candidate_slots:
                st, et = slot.split("-")
                if st == entry.start_time and et == entry.end_time:
                    continue

                # Candidate faculty: prefer original faculty if free in the new slot
                fac_options: List[Faculty] = []
                if _is_faculty_available_for_slot(entry.faculty, entry, st, et, day_of_week, blocked_windows):
                    fac_options.append(entry.faculty)
                else:
                    for fac in all_faculty:
                        if fac.id == entry.faculty_id:
                            continue
                        if _has_expertise(fac, entry.subject) and _is_faculty_available_for_slot(fac, entry, st, et, day_of_week, blocked_windows):
                            fac_options.append(fac)

                if not fac_options:
                    continue

                # Candidate rooms: prefer same room if available, else compatible free room
                rm_options: List[Tuple[int, Room]] = []
                for rm in all_rooms:
                    if not _is_room_available_for_slot(rm, entry, st, et, day_of_week, blocked_windows):
                        continue
                    pref = _is_room_type_preferred(entry.subject, rm)
                    if pref >= 99:
                        continue
                    same_bonus = 0 if rm.id == entry.room_id else 1
                    rm_options.append((pref * 10 + same_bonus, rm))

                rm_options.sort(key=lambda x: x[0])

                for fac in fac_options:
                    for _, rm in rm_options:
                        cand = deepcopy(working_items[entry.id])
                        cand.start_time = st
                        cand.end_time = et
                        cand.faculty_id = fac.id
                        cand.faculty_name = fac.name
                        cand.room_id = rm.id
                        cand.room_number = rm.room_number
                        cand.room_type = rm.room_type
                        cand.room_capacity = rm.capacity
                        val = validate_candidate_entry(cand, other_items, ignore_entry_id=entry.id)
                        if val["is_valid"]:
                            change_cost = (0 if fac.id == entry.faculty_id else 2) + (0 if rm.id == entry.room_id else 1)
                            slot_candidates.append((change_cost, st, et, fac, rm, cand, val))

            if slot_candidates:
                slot_candidates.sort(key=lambda x: (x[0], time_to_minutes(x[1])))
                _, st, et, fac, rm, cand, val = slot_candidates[0]
                prefix = "Previously modified class repaired: " if is_prev_fix else ""
                reasons_parts = []
                if entry.subject.subject_type.lower() == "practical":
                    reasons_parts.append(f"{rm.room_number} is a compatible laboratory free from {st} to {et}")
                else:
                    reasons_parts.append(f"Room {rm.room_number} is free from {st} to {et}")
                if fac.id == entry.faculty_id:
                    reasons_parts.append(f"{fac.name} is free from {st} to {et}")
                else:
                    reasons_parts.append(f"{fac.name} is free from {st} to {et} and qualified for {entry.subject.name}")
                reasons_parts.append(f"{entry.class_group.name} has no other class at {st}–{et}")
                if diagnostic_reasons:
                    first_reason = diagnostic_reasons[0].rstrip(".")
                    first_reason = first_reason[0].lower() + first_reason[1:] if first_reason else first_reason
                    why_moved = f"Because {first_reason}, the session was shifted"
                else:
                    why_moved = "The session was shifted"
                found = {
                    "action_type": "repair_previous" if is_prev_fix else "reschedule_slot",
                    "is_valid": True,
                    "proposed_faculty_id": fac.id,
                    "proposed_room_id": rm.id,
                    "proposed_start_time": st,
                    "proposed_end_time": et,
                    "previous_state": prev_snapshot,
                    "proposed_state": _slot_item_to_proposed_state(cand, prev_snapshot),
                    "explanation": (
                        f"{prefix}{why_moved} from {entry.start_time}–{entry.end_time} ({entry.room.room_number}) "
                        f"to {st}–{et} ({rm.room_number}) with {fac.name}. "
                        f"Valid because {'; '.join(reasons_parts)}, with zero clashes."
                    ),
                    "validation_report": val,
                }
                working_items[entry.id] = cand
            else:
                req_kind = "laboratory" if entry.subject.subject_type.lower() == "practical" else "room"
                diagnostic_reasons.append(
                    f"No alternative time slot has {entry.class_group.name}, a qualified faculty member, "
                    f"and an available {req_kind} free at the same time."
                )

        # ── STRATEGY 4: Honestly admit no valid solution exists ─────────────
        if not found:
            suggestions.append(
                {
                    "timetable_entry_id": entry.id,
                    "action_type": "unresolved",
                    "is_valid": False,
                    "proposed_faculty_id": None,
                    "proposed_room_id": None,
                    "proposed_start_time": None,
                    "proposed_end_time": None,
                    "previous_state": prev_snapshot,
                    "proposed_state": prev_snapshot,
                    "explanation": (
                        f"No valid solution exists for {entry.class_group.name} – {entry.subject.name} "
                        f"({entry.start_time}–{entry.end_time}, original faculty: {entry.faculty.name}, "
                        f"room: {entry.room.room_number}). " + " ".join(diagnostic_reasons)
                        + " ClassRescue will not invent a teacher, room, or unverified slot."
                    ),
                    "validation_report": {
                        "is_valid": False,
                        "checks": {
                            "faculty_clash": False,
                            "class_clash": False,
                            "room_clash": False,
                            "lab_constraint": entry.subject.subject_type.lower() != "practical",
                        },
                        "errors": [{"clash_type": "no_solution", "severity": "error", "message": " ".join(diagnostic_reasons)}],
                        "warnings": [],
                    },
                }
            )
        else:
            suggestions.append({"timetable_entry_id": entry.id, **found})

    # Re-validate the ENTIRE proposed schedule deterministically
    full_val = validate_full_schedule(list(working_items.values()))
    resolved_count = sum(1 for s in suggestions if s["is_valid"])
    unresolved_count = sum(1 for s in suggestions if not s["is_valid"])

    if unresolved_count == 0:
        status = "resolved"
        summary = (
            f"Found valid, clash-free solutions for all {resolved_count} affected class(es)."
            + (f" ({repaired_previous_count} earlier fix repaired.)" if repaired_previous_count else "")
        )
    elif resolved_count > 0:
        status = "partial"
        summary = (
            f"Resolved {resolved_count} of {len(suggestions)} affected class(es). "
            f"{unresolved_count} class(es) could not be rescheduled without a clash or missing resource."
        )
    else:
        status = "unresolved"
        unresolved_names = [
            f"{s['previous_state']['class_name']} {s['previous_state']['subject_name']} ({s['previous_state']['start_time']}–{s['previous_state']['end_time']})"
            for s in suggestions
        ]
        summary = (
            f"No valid rescheduling solution exists for: {', '.join(unresolved_names)}."
        )

    # Build preview timetable reflecting proposed valid changes
    preview_map = {s["timetable_entry_id"]: s for s in suggestions}
    preview_timetable = []
    for e in entries:
        item = working_items[e.id]
        sug = preview_map.get(e.id)
        d = _item_to_dict(item, e)
        if sug:
            d["preview_status"] = "modified" if sug["is_valid"] else "unresolved"
            d["preview_explanation"] = sug["explanation"]
        else:
            d["preview_status"] = e.status
            d["preview_explanation"] = None
        preview_timetable.append(d)

    return {
        "affected_count": len(affected_entries),
        "resolved_count": resolved_count,
        "unresolved_count": unresolved_count,
        "repaired_previous_count": repaired_previous_count,
        "status": status,
        "summary": summary,
        "suggestions": suggestions,
        "schedule_validation": full_val,
        "preview_timetable": preview_timetable,
    }


def _slot_item_to_proposed_state(item: ScheduleSlotItem, prev: Dict) -> Dict:
    return {
        "timetable_entry_id": item.id,
        "day_of_week": item.day_of_week,
        "start_time": item.start_time,
        "end_time": item.end_time,
        "class_id": item.class_id,
        "class_name": item.class_name,
        "subject_id": item.subject_id,
        "subject_name": item.subject_name,
        "subject_type": item.subject_type,
        "faculty_id": item.faculty_id,
        "faculty_name": item.faculty_name,
        "room_id": item.room_id,
        "room_number": item.room_number,
        "room_type": item.room_type,
        "status": "modified",
        "changed_fields": {
            "faculty": item.faculty_id != prev["faculty_id"],
            "room": item.room_id != prev["room_id"],
            "time": (item.start_time != prev["start_time"] or item.end_time != prev["end_time"]),
        },
    }


def _item_to_dict(item: ScheduleSlotItem, original_entry: TimetableEntry) -> Dict:
    return {
        "id": original_entry.id,
        "day_of_week": item.day_of_week,
        "start_time": item.start_time,
        "end_time": item.end_time,
        "class_id": item.class_id,
        "class_name": item.class_name,
        "subject_id": item.subject_id,
        "subject_name": item.subject_name,
        "subject_type": item.subject_type,
        "faculty_id": item.faculty_id,
        "faculty_name": item.faculty_name,
        "room_id": item.room_id,
        "room_number": item.room_number,
        "room_type": item.room_type,
        "status": original_entry.status,
    }

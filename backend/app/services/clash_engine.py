"""
Independent deterministic clash detection and constraint validation engine.

IMPORTANT: Never rely on the LLM for clash detection. Every candidate timetable
change and every manual timetable edit MUST pass through this module before
being proposed as valid or committed to the database.
"""

from dataclasses import dataclass, field
from typing import Dict, List, Optional


def time_to_minutes(t: str) -> int:
    h, m = t.strip().split(":")
    return int(h) * 60 + int(m)


def times_overlap(start_a: str, end_a: str, start_b: str, end_b: str) -> bool:
    return time_to_minutes(start_a) < time_to_minutes(end_b) and time_to_minutes(start_b) < time_to_minutes(end_a)


def slot_key(start_time: str, end_time: str) -> str:
    return f"{start_time}-{end_time}"


@dataclass
class ScheduleSlotItem:
    id: Optional[int]
    day_of_week: str
    start_time: str
    end_time: str
    class_id: int
    class_name: str
    subject_id: int
    subject_name: str
    subject_type: str  # theory | practical
    faculty_id: int
    faculty_name: str
    room_id: int
    room_number: str
    room_type: str  # classroom | lab
    class_student_count: int = 0
    room_capacity: int = 999


@dataclass
class ClashViolation:
    clash_type: str  # faculty_clash | class_clash | room_clash | lab_constraint | capacity_warning | invalid_time
    severity: str    # error | warning
    message: str
    entry_ids: List[int] = field(default_factory=list)


def validate_entry_time(start_time: str, end_time: str) -> Optional[ClashViolation]:
    try:
        sm = time_to_minutes(start_time)
        em = time_to_minutes(end_time)
    except Exception:
        return ClashViolation(
            clash_type="invalid_time",
            severity="error",
            message=f"Invalid time format: {start_time}–{end_time}. Expected HH:MM.",
        )
    if sm >= em:
        return ClashViolation(
            clash_type="invalid_time",
            severity="error",
            message=f"Start time ({start_time}) must be before end time ({end_time}).",
        )
    return None


def check_lab_constraint(item: ScheduleSlotItem) -> Optional[ClashViolation]:
    if item.subject_type.lower() == "practical" and item.room_type.lower() != "lab":
        return ClashViolation(
            clash_type="lab_constraint",
            severity="error",
            message=(
                f"Lab constraint violated: '{item.subject_name}' for {item.class_name} "
                f"is a practical session and requires a laboratory, not classroom {item.room_number}."
            ),
            entry_ids=[item.id] if item.id else [],
        )
    return None


def check_capacity(item: ScheduleSlotItem) -> Optional[ClashViolation]:
    if item.class_student_count > 0 and item.room_capacity > 0 and item.class_student_count > item.room_capacity:
        return ClashViolation(
            clash_type="capacity_warning",
            severity="warning",
            message=(
                f"Room {item.room_number} capacity ({item.room_capacity}) is less than "
                f"{item.class_name} size ({item.class_student_count})."
            ),
            entry_ids=[item.id] if item.id else [],
        )
    return None


def validate_candidate_entry(
    candidate: ScheduleSlotItem,
    existing_items: List[ScheduleSlotItem],
    ignore_entry_id: Optional[int] = None,
) -> Dict:
    """Validate a single candidate timetable entry against all other active entries."""
    violations: List[ClashViolation] = []
    warnings: List[ClashViolation] = []

    time_err = validate_entry_time(candidate.start_time, candidate.end_time)
    if time_err:
        violations.append(time_err)

    lab_err = check_lab_constraint(candidate)
    if lab_err:
        violations.append(lab_err)

    cap_warn = check_capacity(candidate)
    if cap_warn:
        warnings.append(cap_warn)

    for other in existing_items:
        if ignore_entry_id is not None and other.id == ignore_entry_id:
            continue
        if candidate.id is not None and other.id == candidate.id:
            continue
        if other.day_of_week.lower() != candidate.day_of_week.lower():
            continue
        if not times_overlap(candidate.start_time, candidate.end_time, other.start_time, other.end_time):
            continue

        ids = [i for i in (candidate.id, other.id) if i is not None]

        # 1. Faculty clash
        if other.faculty_id == candidate.faculty_id:
            violations.append(
                ClashViolation(
                    clash_type="faculty_clash",
                    severity="error",
                    message=(
                        f"Faculty clash: {candidate.faculty_name} is already assigned to "
                        f"{other.class_name} ({other.subject_name}) from {other.start_time} to {other.end_time}."
                    ),
                    entry_ids=ids,
                )
            )

        # 2. Class clash
        if other.class_id == candidate.class_id:
            violations.append(
                ClashViolation(
                    clash_type="class_clash",
                    severity="error",
                    message=(
                        f"Class clash: {candidate.class_name} already has {other.subject_name} "
                        f"with {other.faculty_name} from {other.start_time} to {other.end_time}."
                    ),
                    entry_ids=ids,
                )
            )

        # 3. Room clash
        if other.room_id == candidate.room_id:
            violations.append(
                ClashViolation(
                    clash_type="room_clash",
                    severity="error",
                    message=(
                        f"Room clash: Room {candidate.room_number} is already booked for "
                        f"{other.class_name} ({other.subject_name}) from {other.start_time} to {other.end_time}."
                    ),
                    entry_ids=ids,
                )
            )

    return {
        "is_valid": len(violations) == 0,
        "checks": {
            "faculty_clash": not any(v.clash_type == "faculty_clash" for v in violations),
            "class_clash": not any(v.clash_type == "class_clash" for v in violations),
            "room_clash": not any(v.clash_type == "room_clash" for v in violations),
            "lab_constraint": not any(v.clash_type == "lab_constraint" for v in violations),
        },
        "errors": [v.__dict__ for v in violations],
        "warnings": [w.__dict__ for w in warnings],
    }


def validate_full_schedule(items: List[ScheduleSlotItem]) -> Dict:
    """Pairwise deterministic validation of an entire schedule."""
    errors: List[ClashViolation] = []
    warnings: List[ClashViolation] = []

    for i, a in enumerate(items):
        te = validate_entry_time(a.start_time, a.end_time)
        if te:
            errors.append(te)
        le = check_lab_constraint(a)
        if le:
            errors.append(le)
        cw = check_capacity(a)
        if cw:
            warnings.append(cw)

        for b in items[i + 1:]:
            if a.day_of_week.lower() != b.day_of_week.lower():
                continue
            if not times_overlap(a.start_time, a.end_time, b.start_time, b.end_time):
                continue
            ids = [x for x in (a.id, b.id) if x is not None]
            if a.faculty_id == b.faculty_id:
                errors.append(
                    ClashViolation(
                        clash_type="faculty_clash",
                        severity="error",
                        message=(
                            f"Faculty clash: {a.faculty_name} assigned to both {a.class_name} ({a.subject_name}) "
                            f"and {b.class_name} ({b.subject_name}) during {a.start_time}–{a.end_time}."
                        ),
                        entry_ids=ids,
                    )
                )
            if a.class_id == b.class_id:
                errors.append(
                    ClashViolation(
                        clash_type="class_clash",
                        severity="error",
                        message=(
                            f"Class clash: {a.class_name} has both {a.subject_name} and {b.subject_name} "
                            f"during {a.start_time}–{a.end_time}."
                        ),
                        entry_ids=ids,
                    )
                )
            if a.room_id == b.room_id:
                errors.append(
                    ClashViolation(
                        clash_type="room_clash",
                        severity="error",
                        message=(
                            f"Room clash: {a.room_number} assigned to both {a.class_name} and {b.class_name} "
                            f"during {a.start_time}–{a.end_time}."
                        ),
                        entry_ids=ids,
                    )
                )

    return {
        "is_valid": len(errors) == 0,
        "total_entries": len(items),
        "clash_count": len(errors),
        "warning_count": len(warnings),
        "errors": [e.__dict__ for e in errors],
        "warnings": [w.__dict__ for w in warnings],
    }


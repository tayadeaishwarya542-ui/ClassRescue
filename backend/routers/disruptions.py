import uuid
from datetime import datetime, timezone
from typing import List

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.audit import log_audit
from app.config import get_settings
from app.database import get_db
from app.models import (
    Disruption,
    Faculty,
    Notification,
    ReschedulingSuggestion,
    Room,
    TimetableChangeHistory,
    TimetableEntry,
    User,
)
from app.rate_limit import limit_requests
from app.schemas import (
    DisruptionAnalyzeRequest,
    DisruptionConfirmRequest,
    DisruptionResponse,
    SuggestionResponse,
)
from app.security import get_client_ip, get_current_user
from app.seed import DEFAULT_TIME_SLOTS, get_today_day_name
from app.services.ai_parser import parse_disruption_message
from app.services.clash_engine import ScheduleSlotItem, validate_full_schedule
from app.services.notifier import build_student_notice
from app.services.rescheduler import generate_rescheduling_plan

router = APIRouter(prefix="/api/disruptions", tags=["AI Rescheduler"])
settings = get_settings()


def _serialize_disruption(d: Disruption) -> DisruptionResponse:
    return DisruptionResponse(
        id=d.id,
        raw_message=d.raw_message,
        parsed_data=d.parsed_data or {},
        parser_source=d.parser_source,
        resource_type=d.resource_type,
        resource_name=d.resource_name,
        unavailable_from=d.unavailable_from,
        unavailable_until=d.unavailable_until,
        target_date=d.target_date,
        day_of_week=d.day_of_week,
        reason=d.reason,
        status=d.status,
        clarification_question=d.clarification_question,
        summary=d.summary,
        created_at=d.created_at,
        resolved_at=d.resolved_at,
        suggestions=[
            SuggestionResponse(
                id=s.id,
                timetable_entry_id=s.timetable_entry_id,
                action_type=s.action_type,
                is_valid=s.is_valid,
                previous_state=s.previous_state or {},
                proposed_state=s.proposed_state or {},
                explanation=s.explanation,
                validation_report=s.validation_report or {},
                status=s.status,
                proposed_faculty_id=s.proposed_faculty_id,
                proposed_room_id=s.proposed_room_id,
                proposed_start_time=s.proposed_start_time,
                proposed_end_time=s.proposed_end_time,
            )
            for s in d.suggestions
        ],
    )


def _get_college_context(db: Session, user: User):
    cid = user.college_id
    faculty_list = db.query(Faculty).filter(Faculty.college_id == cid, Faculty.is_active == True).all()
    room_list = db.query(Room).filter(Room.college_id == cid, Room.is_active == True).all()
    time_slots = user.college.time_slots if (user.college and user.college.time_slots) else list(DEFAULT_TIME_SLOTS)
    return (
        [f.name for f in faculty_list],
        [{"room_number": r.room_number, "room_type": r.room_type} for r in room_list],
        list(time_slots),
    )


@router.get("", response_model=List[DisruptionResponse])
def list_disruptions(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    items = (
        db.query(Disruption)
        .filter(Disruption.college_id == current_user.college_id)
        .order_by(Disruption.created_at.desc())
        .limit(50)
        .all()
    )
    return [_serialize_disruption(d) for d in items]


@router.get("/{disruption_id}", response_model=DisruptionResponse)
def get_disruption(
    disruption_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    d = (
        db.query(Disruption)
        .filter(Disruption.id == disruption_id, Disruption.college_id == current_user.college_id)
        .first()
    )
    if not d:
        raise HTTPException(status_code=404, detail="Disruption record not found.")
    return _serialize_disruption(d)


@router.post(
    "/analyze",
    dependencies=[Depends(limit_requests("ai_analyze", settings.AI_RATE_LIMIT_PER_MINUTE))],
)
def analyze_disruption(
    payload: DisruptionAnalyzeRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Step 1: Parse the coordinator's natural-language disruption message into
    structured JSON (via LLM API or deterministic NLP fallback).
    Step 2: If unambiguous, generate a deterministically validated rescheduling
    preview WITHOUT modifying the persisted timetable yet.
    """
    cid = current_user.college_id
    faculty_names, rooms_info, time_slots = _get_college_context(db, current_user)
    day_of_week = (
        get_today_day_name()
        if not payload.day_of_week or payload.day_of_week.lower() == "today"
        else payload.day_of_week
    )

    parsed = parse_disruption_message(payload.message, faculty_names, rooms_info, time_slots)

    # Allow optional manual overrides from clarification step
    if payload.resource_type:
        parsed["resource_type"] = payload.resource_type
    if payload.resource_name:
        parsed["resource_name"] = payload.resource_name
    if payload.unavailable_from:
        parsed["unavailable_from"] = payload.unavailable_from
    if payload.unavailable_until is not None:
        parsed["unavailable_until"] = payload.unavailable_until or None
    if payload.reason:
        parsed["reason"] = payload.reason
    if payload.resource_type and payload.resource_name and payload.unavailable_from:
        parsed["needs_clarification"] = False
        parsed["clarification_question"] = None

    needs_clarification = bool(parsed.get("needs_clarification")) or not parsed.get("resource_name") or not parsed.get("unavailable_from")

    disruption = Disruption(
        college_id=cid,
        reported_by=current_user.id,
        raw_message=payload.message.strip(),
        parsed_data=parsed,
        parser_source=parsed.get("parser_source", "fallback_nlp"),
        resource_type=parsed.get("resource_type"),
        resource_name=parsed.get("resource_name"),
        unavailable_from=parsed.get("unavailable_from"),
        unavailable_until=parsed.get("unavailable_until"),
        target_date=parsed.get("resolved_date") or datetime.now().strftime("%Y-%m-%d"),
        day_of_week=day_of_week,
        reason=parsed.get("reason") or "Unexpected disruption",
        status="needs_clarification" if needs_clarification else "pending",
        clarification_question=parsed.get("clarification_question"),
        summary=parsed.get("clarification_question") if needs_clarification else None,
    )
    db.add(disruption)
    db.flush()

    plan = None
    if not needs_clarification:
        plan = generate_rescheduling_plan(
            db=db,
            college_id=cid,
            disruption_info={
                "resource_type": disruption.resource_type,
                "resource_name": disruption.resource_name,
                "unavailable_from": disruption.unavailable_from,
                "unavailable_until": disruption.unavailable_until,
                "reason": disruption.reason,
            },
            day_of_week=day_of_week,
            time_slots=time_slots,
            exclude_disruption_id=disruption.id,
        )
        disruption.summary = plan["summary"]
        for s in plan["suggestions"]:
            db.add(
                ReschedulingSuggestion(
                    disruption_id=disruption.id,
                    timetable_entry_id=s["timetable_entry_id"],
                    action_type=s["action_type"],
                    is_valid=s["is_valid"],
                    proposed_faculty_id=s["proposed_faculty_id"],
                    proposed_room_id=s["proposed_room_id"],
                    proposed_start_time=s["proposed_start_time"],
                    proposed_end_time=s["proposed_end_time"],
                    previous_state=s["previous_state"],
                    proposed_state=s["proposed_state"],
                    explanation=s["explanation"],
                    validation_report=s["validation_report"],
                    status="pending",
                )
            )

    db.commit()
    db.refresh(disruption)

    log_audit(
        db,
        action="disruption_reported",
        user=current_user,
        entity_type="disruption",
        entity_id=disruption.id,
        updated_values={
            "raw_message": disruption.raw_message,
            "parsed": parsed,
            "status": disruption.status,
            "affected_count": plan["affected_count"] if plan else 0,
        },
        details=f"Analyzed disruption ({disruption.parser_source}): {disruption.raw_message}",
        ip_address=get_client_ip(request),
        commit=True,
    )

    return {
        "disruption": _serialize_disruption(disruption),
        "plan": plan,
        "available_resources": {
            "faculty": faculty_names,
            "rooms": rooms_info,
            "time_slots": time_slots,
        },
    }


@router.post(
    "/confirm",
    dependencies=[Depends(limit_requests("ai_confirm", settings.AI_RATE_LIMIT_PER_MINUTE))],
)
def confirm_and_plan(
    payload: DisruptionConfirmRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Confirm or refine extracted disruption info and regenerate a validated plan."""
    cid = current_user.college_id
    faculty_names, rooms_info, time_slots = _get_college_context(db, current_user)
    day_of_week = (
        get_today_day_name()
        if not payload.day_of_week or payload.day_of_week.lower() == "today"
        else payload.day_of_week
    )

    disruption = None
    if payload.disruption_id:
        disruption = (
            db.query(Disruption)
            .filter(Disruption.id == payload.disruption_id, Disruption.college_id == cid)
            .first()
        )

    if not disruption:
        disruption = Disruption(
            college_id=cid,
            reported_by=current_user.id,
            raw_message=payload.message or f"{payload.resource_name} unavailable from {payload.unavailable_from}",
            parser_source="coordinator_confirmed",
        )
        db.add(disruption)
        db.flush()
    else:
        # Clear old pending suggestions
        db.query(ReschedulingSuggestion).filter(ReschedulingSuggestion.disruption_id == disruption.id).delete()

    disruption.resource_type = payload.resource_type.lower()
    disruption.resource_name = payload.resource_name
    disruption.unavailable_from = payload.unavailable_from
    disruption.unavailable_until = payload.unavailable_until or None
    disruption.target_date = payload.target_date or "today"
    disruption.day_of_week = day_of_week
    disruption.reason = payload.reason
    disruption.clarification_question = None
    disruption.status = "pending"
    disruption.parsed_data = {
        **(disruption.parsed_data or {}),
        "resource_type": disruption.resource_type,
        "resource_name": disruption.resource_name,
        "unavailable_from": disruption.unavailable_from,
        "unavailable_until": disruption.unavailable_until,
        "date": disruption.target_date,
        "reason": disruption.reason,
        "needs_clarification": False,
        "clarification_question": None,
    }

    plan = generate_rescheduling_plan(
        db=db,
        college_id=cid,
        disruption_info={
            "resource_type": disruption.resource_type,
            "resource_name": disruption.resource_name,
            "unavailable_from": disruption.unavailable_from,
            "unavailable_until": disruption.unavailable_until,
            "reason": disruption.reason,
        },
        day_of_week=day_of_week,
        time_slots=time_slots,
        exclude_disruption_id=disruption.id,
    )
    disruption.summary = plan["summary"]
    for s in plan["suggestions"]:
        db.add(
            ReschedulingSuggestion(
                disruption_id=disruption.id,
                timetable_entry_id=s["timetable_entry_id"],
                action_type=s["action_type"],
                is_valid=s["is_valid"],
                proposed_faculty_id=s["proposed_faculty_id"],
                proposed_room_id=s["proposed_room_id"],
                proposed_start_time=s["proposed_start_time"],
                proposed_end_time=s["proposed_end_time"],
                previous_state=s["previous_state"],
                proposed_state=s["proposed_state"],
                explanation=s["explanation"],
                validation_report=s["validation_report"],
                status="pending",
            )
        )

    db.commit()
    db.refresh(disruption)

    return {
        "disruption": _serialize_disruption(disruption),
        "plan": plan,
        "available_resources": {
            "faculty": faculty_names,
            "rooms": rooms_info,
            "time_slots": time_slots,
        },
    }


@router.post("/{disruption_id}/approve")
def approve_and_apply_disruption(
    disruption_id: int,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Atomically apply approved suggestions to the persisted timetable ONLY AFTER
    re-running full deterministic clash validation. Generates short student notices.
    """
    cid = current_user.college_id
    disruption = (
        db.query(Disruption)
        .filter(Disruption.id == disruption_id, Disruption.college_id == cid)
        .first()
    )
    if not disruption:
        raise HTTPException(status_code=404, detail="Disruption not found.")
    if disruption.status in ("resolved", "rejected"):
        raise HTTPException(status_code=400, detail=f"Disruption is already {disruption.status}.")

    suggestions = db.query(ReschedulingSuggestion).filter(ReschedulingSuggestion.disruption_id == disruption.id).all()
    valid_suggestions = [s for s in suggestions if s.is_valid]
    unresolved_suggestions = [s for s in suggestions if not s.is_valid]

    if not suggestions:
        disruption.status = "resolved"
        disruption.resolved_at = datetime.now(timezone.utc)
        db.commit()
        return {
            "message": "Disruption acknowledged. No timetable entries were affected.",
            "applied_count": 0,
            "unresolved_count": 0,
            "notices": [],
            "disruption": _serialize_disruption(disruption),
        }

    # Build proposed full day schedule and run INDEPENDENT clash check BEFORE committing
    day = disruption.day_of_week or get_today_day_name()
    all_entries = (
        db.query(TimetableEntry)
        .filter(TimetableEntry.college_id == cid, TimetableEntry.day_of_week == day)
        .all()
    )
    entry_map = {e.id: e for e in all_entries}
    fac_map = {f.id: f for f in db.query(Faculty).filter(Faculty.college_id == cid).all()}
    rm_map = {r.id: r for r in db.query(Room).filter(Room.college_id == cid).all()}

    proposed_sug_map = {s.timetable_entry_id: s for s in valid_suggestions}
    items_for_validation: List[ScheduleSlotItem] = []

    for e in all_entries:
        sug = proposed_sug_map.get(e.id)
        if sug:
            fac = fac_map.get(sug.proposed_faculty_id) if sug.proposed_faculty_id else e.faculty
            rm = rm_map.get(sug.proposed_room_id) if sug.proposed_room_id else e.room
            st = sug.proposed_start_time or e.start_time
            et = sug.proposed_end_time or e.end_time
        else:
            fac, rm, st, et = e.faculty, e.room, e.start_time, e.end_time

        if not fac or not rm:
            raise HTTPException(status_code=409, detail="Proposed faculty or room no longer exists. Please re-analyze.")

        items_for_validation.append(
            ScheduleSlotItem(
                id=e.id,
                day_of_week=e.day_of_week,
                start_time=st,
                end_time=et,
                class_id=e.class_id,
                class_name=e.class_group.name,
                subject_id=e.subject_id,
                subject_name=e.subject.name,
                subject_type=e.subject.subject_type,
                faculty_id=fac.id,
                faculty_name=fac.name,
                room_id=rm.id,
                room_number=rm.room_number,
                room_type=rm.room_type,
                class_student_count=e.class_group.student_count,
                room_capacity=rm.capacity,
            )
        )

    final_check = validate_full_schedule(items_for_validation)
    if not final_check["is_valid"]:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Commit blocked by deterministic clash engine: {final_check['errors'][0]['message']}",
        )

    batch_id = uuid.uuid4().hex
    generated_notices: List[Notification] = []

    for sug in valid_suggestions:
        entry = entry_map.get(sug.timetable_entry_id)
        if not entry:
            continue
        prev = {
            "day_of_week": entry.day_of_week,
            "start_time": entry.start_time,
            "end_time": entry.end_time,
            "class_id": entry.class_id,
            "class_name": entry.class_group.name,
            "subject_id": entry.subject_id,
            "subject_name": entry.subject.name,
            "faculty_id": entry.faculty_id,
            "faculty_name": entry.faculty.name,
            "room_id": entry.room_id,
            "room_number": entry.room.room_number,
            "status": entry.status,
        }
        if not entry.original_snapshot:
            entry.original_snapshot = prev

        entry.faculty_id = sug.proposed_faculty_id or entry.faculty_id
        entry.room_id = sug.proposed_room_id or entry.room_id
        entry.start_time = sug.proposed_start_time or entry.start_time
        entry.end_time = sug.proposed_end_time or entry.end_time
        entry.status = "modified"
        entry.change_note = sug.explanation
        entry.last_disruption_id = disruption.id
        sug.status = "applied"

        updated = {
            "day_of_week": entry.day_of_week,
            "start_time": entry.start_time,
            "end_time": entry.end_time,
            "class_id": entry.class_id,
            "class_name": entry.class_group.name,
            "subject_id": entry.subject_id,
            "subject_name": entry.subject.name,
            "faculty_id": entry.faculty_id,
            "faculty_name": fac_map[entry.faculty_id].name,
            "room_id": entry.room_id,
            "room_number": rm_map[entry.room_id].room_number,
            "status": "modified",
        }

        db.add(
            TimetableChangeHistory(
                college_id=cid,
                batch_id=batch_id,
                timetable_entry_id=entry.id,
                disruption_id=disruption.id,
                applied_by=current_user.id,
                action="apply_suggestion",
                previous_values=prev,
                updated_values=updated,
                note=sug.explanation,
            )
        )

        notice_text = build_student_notice(
            previous_state=prev,
            proposed_state=updated,
            reason=disruption.reason or "Schedule disruption",
            schedule_date=disruption.target_date or "today",
        )
        notice = Notification(
            college_id=cid,
            disruption_id=disruption.id,
            timetable_entry_id=entry.id,
            class_name=entry.class_group.name,
            subject_name=entry.subject.name,
            original_faculty=prev["faculty_name"],
            new_faculty=updated["faculty_name"],
            original_room=prev["room_number"],
            new_room=updated["room_number"],
            original_time=f"{prev['start_time']}–{prev['end_time']}",
            new_time=f"{updated['start_time']}–{updated['end_time']}",
            schedule_date=disruption.target_date or "today",
            reason=disruption.reason or "Schedule disruption",
            notice_text=notice_text,
            delivery_status="draft",
            delivery_channel="manual_copy",
        )
        db.add(notice)
        generated_notices.append(notice)

    for sug in unresolved_suggestions:
        entry = entry_map.get(sug.timetable_entry_id)
        if entry:
            entry.status = "unresolved"
            entry.change_note = sug.explanation
            entry.last_disruption_id = disruption.id
        sug.status = "approved"

    if unresolved_suggestions and valid_suggestions:
        disruption.status = "partial"
    elif unresolved_suggestions and not valid_suggestions:
        disruption.status = "unresolved"
    else:
        disruption.status = "resolved"
    disruption.resolved_at = datetime.now(timezone.utc)

    db.commit()
    db.refresh(disruption)
    for n in generated_notices:
        db.refresh(n)

    log_audit(
        db,
        action="disruption_approved",
        user=current_user,
        entity_type="disruption",
        entity_id=disruption.id,
        updated_values={
            "status": disruption.status,
            "applied_count": len(valid_suggestions),
            "unresolved_count": len(unresolved_suggestions),
            "notices_generated": len(generated_notices),
            "clash_validation_passed": True,
        },
        details=f"Approved disruption #{disruption.id}: {len(valid_suggestions)} change(s) applied, {len(unresolved_suggestions)} unresolved.",
        ip_address=get_client_ip(request),
        commit=True,
    )

    return {
        "message": (
            f"Timetable updated safely with zero clashes. {len(valid_suggestions)} change(s) applied"
            + (f", {len(unresolved_suggestions)} unresolved." if unresolved_suggestions else ".")
        ),
        "applied_count": len(valid_suggestions),
        "unresolved_count": len(unresolved_suggestions),
        "schedule_validation": final_check,
        "notices": [
            {
                "id": n.id,
                "class_name": n.class_name,
                "subject_name": n.subject_name,
                "notice_text": n.notice_text,
                "delivery_status": n.delivery_status,
            }
            for n in generated_notices
        ],
        "disruption": _serialize_disruption(disruption),
    }


@router.post("/{disruption_id}/reject")
def reject_disruption(
    disruption_id: int,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    cid = current_user.college_id
    disruption = (
        db.query(Disruption)
        .filter(Disruption.id == disruption_id, Disruption.college_id == cid)
        .first()
    )
    if not disruption:
        raise HTTPException(status_code=404, detail="Disruption not found.")

    disruption.status = "rejected"
    db.query(ReschedulingSuggestion).filter(ReschedulingSuggestion.disruption_id == disruption.id).update(
        {"status": "rejected"}
    )
    db.commit()

    log_audit(
        db,
        action="disruption_rejected",
        user=current_user,
        entity_type="disruption",
        entity_id=disruption.id,
        details=f"Rejected proposed changes for disruption #{disruption.id}. Timetable unchanged.",
        ip_address=get_client_ip(request),
        commit=True,
    )
    return {"message": "Proposed changes rejected. The timetable was not modified."}


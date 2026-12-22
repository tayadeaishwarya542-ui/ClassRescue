import uuid
from datetime import datetime, timezone
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.audit import log_audit
from app.database import get_db
from app.models import (
    ClassGroup,
    Disruption,
    Faculty,
    Notification,
    Room,
    Subject,
    TimetableChangeHistory,
    TimetableEntry,
    User,
)
from app.schemas import TimetableCreate, TimetableEntryResponse, TimetableUpdate
from app.security import get_client_ip, get_current_user
from app.seed import get_today_day_name
from app.services.clash_engine import (
    ScheduleSlotItem,
    validate_candidate_entry,
    validate_full_schedule,
)

router = APIRouter(prefix="/api/timetable", tags=["Timetable"])


def _serialize_entry(e: TimetableEntry) -> TimetableEntryResponse:
    return TimetableEntryResponse(
        id=e.id,
        day_of_week=e.day_of_week,
        schedule_date=e.schedule_date,
        start_time=e.start_time,
        end_time=e.end_time,
        class_id=e.class_id,
        class_name=e.class_group.name,
        subject_id=e.subject_id,
        subject_name=e.subject.name,
        subject_code=e.subject.code,
        subject_type=e.subject.subject_type,
        faculty_id=e.faculty_id,
        faculty_name=e.faculty.name,
        room_id=e.room_id,
        room_number=e.room.room_number,
        room_type=e.room.room_type,
        status=e.status,
        change_note=e.change_note,
        original_snapshot=e.original_snapshot,
        last_disruption_id=e.last_disruption_id,
        updated_at=e.updated_at,
    )


def _to_slot_item(e: TimetableEntry) -> ScheduleSlotItem:
    return ScheduleSlotItem(
        id=e.id,
        day_of_week=e.day_of_week,
        start_time=e.start_time,
        end_time=e.end_time,
        class_id=e.class_id,
        class_name=e.class_group.name,
        subject_id=e.subject_id,
        subject_name=e.subject.name,
        subject_type=e.subject.subject_type,
        faculty_id=e.faculty_id,
        faculty_name=e.faculty.name,
        room_id=e.room_id,
        room_number=e.room.room_number,
        room_type=e.room.room_type,
        class_student_count=e.class_group.student_count,
        room_capacity=e.room.capacity,
    )


def _verify_foreign_keys(db: Session, college_id: int, class_id: int, subject_id: int, faculty_id: int, room_id: int):
    cls = db.query(ClassGroup).filter(ClassGroup.id == class_id, ClassGroup.college_id == college_id).first()
    sub = db.query(Subject).filter(Subject.id == subject_id, Subject.college_id == college_id).first()
    fac = db.query(Faculty).filter(Faculty.id == faculty_id, Faculty.college_id == college_id).first()
    rm = db.query(Room).filter(Room.id == room_id, Room.college_id == college_id).first()
    if not cls:
        raise HTTPException(status_code=404, detail="Selected class not found in your college.")
    if not sub:
        raise HTTPException(status_code=404, detail="Selected subject not found in your college.")
    if not fac:
        raise HTTPException(status_code=404, detail="Selected faculty member not found in your college.")
    if not rm:
        raise HTTPException(status_code=404, detail="Selected room/lab not found in your college.")
    return cls, sub, fac, rm


@router.get("", response_model=List[TimetableEntryResponse])
def list_timetable(
    day_of_week: Optional[str] = None,
    class_id: Optional[int] = None,
    faculty_id: Optional[int] = None,
    room_id: Optional[int] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(TimetableEntry).filter(TimetableEntry.college_id == current_user.college_id)
    if day_of_week and day_of_week.lower() != "all":
        target = get_today_day_name() if day_of_week.lower() == "today" else day_of_week
        q = q.filter(TimetableEntry.day_of_week.ilike(target))
    if class_id:
        q = q.filter(TimetableEntry.class_id == class_id)
    if faculty_id:
        q = q.filter(TimetableEntry.faculty_id == faculty_id)
    if room_id:
        q = q.filter(TimetableEntry.room_id == room_id)

    entries = q.order_by(TimetableEntry.day_of_week.asc(), TimetableEntry.start_time.asc(), TimetableEntry.id.asc()).all()
    return [_serialize_entry(e) for e in entries]


@router.get("/validate")
def validate_timetable(
    day_of_week: Optional[str] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(TimetableEntry).filter(TimetableEntry.college_id == current_user.college_id)
    if day_of_week and day_of_week.lower() != "all":
        target = get_today_day_name() if day_of_week.lower() == "today" else day_of_week
        q = q.filter(TimetableEntry.day_of_week.ilike(target))
    entries = q.all()
    return validate_full_schedule([_to_slot_item(e) for e in entries])


@router.get("/history")
def get_timetable_change_history(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    items = (
        db.query(TimetableChangeHistory)
        .filter(TimetableChangeHistory.college_id == current_user.college_id)
        .order_by(TimetableChangeHistory.created_at.desc())
        .limit(100)
        .all()
    )
    return [
        {
            "id": h.id,
            "batch_id": h.batch_id,
            "timetable_entry_id": h.timetable_entry_id,
            "disruption_id": h.disruption_id,
            "action": h.action,
            "previous_values": h.previous_values,
            "updated_values": h.updated_values,
            "note": h.note,
            "is_undone": h.is_undone,
            "created_at": h.created_at,
        }
        for h in items
    ]


@router.post("", response_model=TimetableEntryResponse, status_code=status.HTTP_201_CREATED)
def create_timetable_entry(
    payload: TimetableCreate,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    cid = current_user.college_id
    cls, sub, fac, rm = _verify_foreign_keys(db, cid, payload.class_id, payload.subject_id, payload.faculty_id, payload.room_id)
    day = get_today_day_name() if payload.day_of_week.lower() == "today" else payload.day_of_week

    existing = db.query(TimetableEntry).filter(TimetableEntry.college_id == cid, TimetableEntry.day_of_week == day).all()
    candidate = ScheduleSlotItem(
        id=None,
        day_of_week=day,
        start_time=payload.start_time,
        end_time=payload.end_time,
        class_id=cls.id,
        class_name=cls.name,
        subject_id=sub.id,
        subject_name=sub.name,
        subject_type=sub.subject_type,
        faculty_id=fac.id,
        faculty_name=fac.name,
        room_id=rm.id,
        room_number=rm.room_number,
        room_type=rm.room_type,
        class_student_count=cls.student_count,
        room_capacity=rm.capacity,
    )
    validation = validate_candidate_entry(candidate, [_to_slot_item(e) for e in existing])
    if not validation["is_valid"]:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=validation["errors"][0]["message"],
        )

    entry = TimetableEntry(
        college_id=cid,
        day_of_week=day,
        schedule_date=datetime.now().strftime("%Y-%m-%d"),
        start_time=payload.start_time,
        end_time=payload.end_time,
        class_id=cls.id,
        subject_id=sub.id,
        faculty_id=fac.id,
        room_id=rm.id,
        status="original",
        change_note=payload.change_note,
    )
    db.add(entry)
    db.flush()

    snapshot = {
        "day_of_week": day,
        "start_time": entry.start_time,
        "end_time": entry.end_time,
        "class_name": cls.name,
        "subject_name": sub.name,
        "faculty_name": fac.name,
        "room_number": rm.room_number,
    }
    db.add(
        TimetableChangeHistory(
            college_id=cid,
            batch_id=uuid.uuid4().hex,
            timetable_entry_id=entry.id,
            applied_by=current_user.id,
            action="manual_create",
            previous_values=None,
            updated_values=snapshot,
            note=f"Created {cls.name} {sub.name} ({day} {entry.start_time}–{entry.end_time})",
        )
    )
    db.commit()
    db.refresh(entry)

    log_audit(
        db,
        action="timetable_created",
        user=current_user,
        entity_type="timetable",
        entity_id=entry.id,
        updated_values=snapshot,
        details=f"Added timetable entry: {cls.name} {sub.name} ({entry.start_time}–{entry.end_time})",
        ip_address=get_client_ip(request),
        commit=True,
    )
    return _serialize_entry(entry)


@router.put("/{entry_id}", response_model=TimetableEntryResponse)
def update_timetable_entry(
    entry_id: int,
    payload: TimetableUpdate,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    cid = current_user.college_id
    entry = db.query(TimetableEntry).filter(TimetableEntry.id == entry_id, TimetableEntry.college_id == cid).first()
    if not entry:
        raise HTTPException(status_code=404, detail="Timetable entry not found.")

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

    day = payload.day_of_week or entry.day_of_week
    if day.lower() == "today":
        day = get_today_day_name()
    start_time = payload.start_time or entry.start_time
    end_time = payload.end_time or entry.end_time
    class_id = payload.class_id or entry.class_id
    subject_id = payload.subject_id or entry.subject_id
    faculty_id = payload.faculty_id or entry.faculty_id
    room_id = payload.room_id or entry.room_id

    cls, sub, fac, rm = _verify_foreign_keys(db, cid, class_id, subject_id, faculty_id, room_id)

    existing = db.query(TimetableEntry).filter(TimetableEntry.college_id == cid, TimetableEntry.day_of_week == day).all()
    candidate = ScheduleSlotItem(
        id=entry.id,
        day_of_week=day,
        start_time=start_time,
        end_time=end_time,
        class_id=cls.id,
        class_name=cls.name,
        subject_id=sub.id,
        subject_name=sub.name,
        subject_type=sub.subject_type,
        faculty_id=fac.id,
        faculty_name=fac.name,
        room_id=rm.id,
        room_number=rm.room_number,
        room_type=rm.room_type,
        class_student_count=cls.student_count,
        room_capacity=rm.capacity,
    )
    validation = validate_candidate_entry(candidate, [_to_slot_item(e) for e in existing], ignore_entry_id=entry.id)
    if not validation["is_valid"]:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=validation["errors"][0]["message"],
        )

    if not entry.original_snapshot:
        entry.original_snapshot = prev

    entry.day_of_week = day
    entry.start_time = start_time
    entry.end_time = end_time
    entry.class_id = cls.id
    entry.subject_id = sub.id
    entry.faculty_id = fac.id
    entry.room_id = rm.id
    entry.status = "modified"
    entry.change_note = payload.change_note or "Manually updated by coordinator"

    updated = {
        "day_of_week": day,
        "start_time": start_time,
        "end_time": end_time,
        "class_id": cls.id,
        "class_name": cls.name,
        "subject_id": sub.id,
        "subject_name": sub.name,
        "faculty_id": fac.id,
        "faculty_name": fac.name,
        "room_id": rm.id,
        "room_number": rm.room_number,
        "status": "modified",
    }

    db.add(
        TimetableChangeHistory(
            college_id=cid,
            batch_id=uuid.uuid4().hex,
            timetable_entry_id=entry.id,
            applied_by=current_user.id,
            action="manual_update",
            previous_values=prev,
            updated_values=updated,
            note=entry.change_note,
        )
    )
    db.commit()
    db.refresh(entry)

    log_audit(
        db,
        action="timetable_updated",
        user=current_user,
        entity_type="timetable",
        entity_id=entry.id,
        previous_values=prev,
        updated_values=updated,
        details=f"Manually updated {cls.name} {sub.name}",
        ip_address=get_client_ip(request),
        commit=True,
    )
    return _serialize_entry(entry)


@router.delete("/{entry_id}")
def delete_timetable_entry(
    entry_id: int,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    cid = current_user.college_id
    entry = db.query(TimetableEntry).filter(TimetableEntry.id == entry_id, TimetableEntry.college_id == cid).first()
    if not entry:
        raise HTTPException(status_code=404, detail="Timetable entry not found.")

    prev = {
        "day_of_week": entry.day_of_week,
        "start_time": entry.start_time,
        "end_time": entry.end_time,
        "class_name": entry.class_group.name,
        "subject_name": entry.subject.name,
        "faculty_name": entry.faculty.name,
        "room_number": entry.room.room_number,
    }
    db.add(
        TimetableChangeHistory(
            college_id=cid,
            batch_id=uuid.uuid4().hex,
            timetable_entry_id=None,
            applied_by=current_user.id,
            action="manual_delete",
            previous_values=prev,
            updated_values=None,
            note=f"Deleted {prev['class_name']} {prev['subject_name']}",
        )
    )
    db.delete(entry)
    db.commit()

    log_audit(
        db,
        action="timetable_deleted",
        user=current_user,
        entity_type="timetable",
        entity_id=entry_id,
        previous_values=prev,
        details=f"Deleted timetable entry: {prev['class_name']} {prev['subject_name']}",
        ip_address=get_client_ip(request),
        commit=True,
    )
    return {"message": "Timetable entry deleted."}


@router.post("/undo-latest")
def undo_latest_approved_modification(
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Safely undo the most recent approved timetable modification batch if clash-free."""
    cid = current_user.college_id
    latest = (
        db.query(TimetableChangeHistory)
        .filter(
            TimetableChangeHistory.college_id == cid,
            TimetableChangeHistory.is_undone == False,
            TimetableChangeHistory.action.in_(["apply_suggestion", "manual_update"]),
        )
        .order_by(TimetableChangeHistory.created_at.desc(), TimetableChangeHistory.id.desc())
        .first()
    )
    if not latest:
        raise HTTPException(status_code=404, detail="No approved timetable modification available to undo.")

    batch_records = (
        db.query(TimetableChangeHistory)
        .filter(
            TimetableChangeHistory.college_id == cid,
            TimetableChangeHistory.batch_id == latest.batch_id,
            TimetableChangeHistory.is_undone == False,
        )
        .all()
    )

    # Validate rollback safety before committing
    reverted_info = []
    for rec in batch_records:
        if not rec.timetable_entry_id or not rec.previous_values:
            continue
        entry = db.query(TimetableEntry).filter(
            TimetableEntry.id == rec.timetable_entry_id,
            TimetableEntry.college_id == cid,
        ).first()
        if not entry:
            continue
        prev = rec.previous_values
        other_entries = db.query(TimetableEntry).filter(
            TimetableEntry.college_id == cid,
            TimetableEntry.day_of_week == prev.get("day_of_week", entry.day_of_week),
            TimetableEntry.id != entry.id,
        ).all()
        fac = db.query(Faculty).filter(Faculty.id == prev["faculty_id"]).first()
        rm = db.query(Room).filter(Room.id == prev["room_id"]).first()
        if not fac or not rm:
            raise HTTPException(status_code=409, detail="Cannot undo because original faculty or room no longer exists.")

        cand = ScheduleSlotItem(
            id=entry.id,
            day_of_week=prev.get("day_of_week", entry.day_of_week),
            start_time=prev["start_time"],
            end_time=prev["end_time"],
            class_id=entry.class_id,
            class_name=entry.class_group.name,
            subject_id=entry.subject_id,
            subject_name=entry.subject.name,
            subject_type=entry.subject.subject_type,
            faculty_id=fac.id,
            faculty_name=fac.name,
            room_id=rm.id,
            room_number=rm.room_number,
            room_type=rm.room_type,
            class_student_count=entry.class_group.student_count,
            room_capacity=rm.capacity,
        )
        val = validate_candidate_entry(cand, [_to_slot_item(e) for e in other_entries], ignore_entry_id=entry.id)
        if not val["is_valid"]:
            raise HTTPException(
                status_code=409,
                detail=f"Cannot safely undo: {val['errors'][0]['message']}",
            )
        reverted_info.append((entry, prev, rec))

    if not reverted_info:
        raise HTTPException(status_code=400, detail="Latest change could not be restored automatically.")

    for entry, prev, rec in reverted_info:
        entry.start_time = prev["start_time"]
        entry.end_time = prev["end_time"]
        entry.faculty_id = prev["faculty_id"]
        entry.room_id = prev["room_id"]
        entry.status = prev.get("status", "original")
        if entry.status == "original":
            entry.original_snapshot = None
            entry.change_note = None
        else:
            entry.change_note = "Restored to previous state via Undo"
        rec.is_undone = True

        # If tied to a disruption, mark it rejected/undone so future disruptions don't stay blocked by it
        if rec.disruption_id:
            d = db.query(Disruption).filter(Disruption.id == rec.disruption_id).first()
            if d:
                d.status = "rejected"
                d.summary = f"Undone by coordinator on {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}"

    db.add(
        TimetableChangeHistory(
            college_id=cid,
            batch_id=uuid.uuid4().hex,
            timetable_entry_id=reverted_info[0][0].id,
            applied_by=current_user.id,
            action="undo",
            previous_values=latest.updated_values,
            updated_values=latest.previous_values,
            note=f"Undid batch {latest.batch_id[:8]} ({len(reverted_info)} entry/ies restored)",
            is_undone=True,
        )
    )
    db.commit()

    log_audit(
        db,
        action="timetable_undone",
        user=current_user,
        entity_type="timetable",
        entity_id=reverted_info[0][0].id,
        details=f"Undid {len(reverted_info)} timetable modification(s)",
        ip_address=get_client_ip(request),
        commit=True,
    )
    return {
        "message": f"Successfully undid {len(reverted_info)} timetable modification(s).",
        "restored_count": len(reverted_info),
    }


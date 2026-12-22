from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.models import (
    AuditLog,
    ClassGroup,
    Disruption,
    Faculty,
    Notification,
    Room,
    Subject,
    TimetableEntry,
    User,
)
from app.security import get_current_user
from app.seed import get_today_day_name
from app.services.clash_engine import ScheduleSlotItem, validate_full_schedule

router = APIRouter(prefix="/api/dashboard", tags=["Dashboard"])
settings = get_settings()


@router.get("/summary")
def get_dashboard_summary(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    cid = current_user.college_id
    today_day = get_today_day_name()

    total_faculty = db.query(Faculty).filter(Faculty.college_id == cid, Faculty.is_active == True).count()
    total_classes = db.query(ClassGroup).filter(ClassGroup.college_id == cid, ClassGroup.is_active == True).count()
    total_rooms = db.query(Room).filter(Room.college_id == cid, Room.is_active == True, Room.room_type == "classroom").count()
    total_labs = db.query(Room).filter(Room.college_id == cid, Room.is_active == True, Room.room_type == "lab").count()
    total_subjects = db.query(Subject).filter(Subject.college_id == cid, Subject.is_active == True).count()

    today_entries = (
        db.query(TimetableEntry)
        .filter(TimetableEntry.college_id == cid, TimetableEntry.day_of_week == today_day)
        .order_by(TimetableEntry.start_time.asc(), TimetableEntry.id.asc())
        .all()
    )

    slot_items = [
        ScheduleSlotItem(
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
        for e in today_entries
    ]
    schedule_health = validate_full_schedule(slot_items)

    active_disruptions = (
        db.query(Disruption)
        .filter(Disruption.college_id == cid, Disruption.status.in_(["pending", "needs_clarification", "unresolved", "partial"]))
        .count()
    )
    resolved_disruptions = (
        db.query(Disruption)
        .filter(Disruption.college_id == cid, Disruption.status == "resolved")
        .count()
    )
    pending_changes = (
        db.query(Disruption)
        .filter(Disruption.college_id == cid, Disruption.status == "pending")
        .count()
    )
    modified_today = sum(1 for e in today_entries if e.status == "modified")

    recent_disruptions = (
        db.query(Disruption)
        .filter(Disruption.college_id == cid)
        .order_by(Disruption.created_at.desc())
        .limit(5)
        .all()
    )
    recent_notifications = (
        db.query(Notification)
        .filter(Notification.college_id == cid)
        .order_by(Notification.created_at.desc())
        .limit(5)
        .all()
    )
    recent_activity = (
        db.query(AuditLog)
        .filter(AuditLog.college_id == cid)
        .order_by(AuditLog.created_at.desc())
        .limit(8)
        .all()
    )

    return {
        "today_day": today_day,
        "ai_provider": settings.active_ai_provider,
        "smtp_configured": settings.smtp_configured,
        "metrics": {
            "total_faculty": total_faculty,
            "total_classes": total_classes,
            "total_rooms": total_rooms,
            "total_labs": total_labs,
            "total_rooms_and_labs": total_rooms + total_labs,
            "total_subjects": total_subjects,
            "todays_lectures": len(today_entries),
            "modified_today": modified_today,
            "active_disruptions": active_disruptions,
            "resolved_disruptions": resolved_disruptions,
            "pending_changes": pending_changes,
            "clash_count": schedule_health["clash_count"],
            "schedule_is_valid": schedule_health["is_valid"],
        },
        "today_timetable": [
            {
                "id": e.id,
                "start_time": e.start_time,
                "end_time": e.end_time,
                "class_name": e.class_group.name,
                "subject_name": e.subject.name,
                "subject_type": e.subject.subject_type,
                "faculty_name": e.faculty.name,
                "room_number": e.room.room_number,
                "room_type": e.room.room_type,
                "status": e.status,
                "change_note": e.change_note,
            }
            for e in today_entries
        ],
        "recent_disruptions": [
            {
                "id": d.id,
                "raw_message": d.raw_message,
                "resource_type": d.resource_type,
                "resource_name": d.resource_name,
                "status": d.status,
                "summary": d.summary,
                "created_at": d.created_at,
            }
            for d in recent_disruptions
        ],
        "recent_notifications": [
            {
                "id": n.id,
                "class_name": n.class_name,
                "subject_name": n.subject_name,
                "notice_text": n.notice_text,
                "delivery_status": n.delivery_status,
                "created_at": n.created_at,
            }
            for n in recent_notifications
        ],
        "recent_activity": [
            {
                "id": a.id,
                "action": a.action,
                "user_email": a.user_email,
                "details": a.details,
                "created_at": a.created_at,
            }
            for a in recent_activity
        ],
    }


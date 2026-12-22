from datetime import datetime, timezone
from typing import List

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from app.audit import log_audit
from app.config import get_settings
from app.database import get_db
from app.models import Notification, User
from app.schemas import NotificationResponse, SendEmailNotificationRequest
from app.security import get_client_ip, get_current_user
from app.services.notifier import send_email_via_smtp

router = APIRouter(prefix="/api/notifications", tags=["Notifications"])
settings = get_settings()


@router.get("", response_model=List[NotificationResponse])
def list_notifications(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return (
        db.query(Notification)
        .filter(Notification.college_id == current_user.college_id)
        .order_by(Notification.created_at.desc())
        .all()
    )


@router.post("/{notification_id}/mark-sent", response_model=NotificationResponse)
def mark_notification_sent(
    notification_id: int,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Coordinator explicitly confirms they copied & shared the notice externally
    (e.g., WhatsApp class group). Clearly records manual_copy channel.
    """
    notice = (
        db.query(Notification)
        .filter(Notification.id == notification_id, Notification.college_id == current_user.college_id)
        .first()
    )
    if not notice:
        raise HTTPException(status_code=404, detail="Notification not found.")

    notice.delivery_status = "sent"
    notice.delivery_channel = "manual_copy"
    notice.delivery_note = f"Manually marked as shared by {current_user.full_name}."
    notice.sent_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(notice)

    log_audit(
        db,
        action="notification_marked_sent",
        user=current_user,
        entity_type="notification",
        entity_id=notice.id,
        details=f"Marked notice for {notice.class_name} ({notice.subject_name}) as shared manually",
        ip_address=get_client_ip(request),
        commit=True,
    )
    return notice


@router.post("/{notification_id}/send-email")
def send_notification_email(
    notification_id: int,
    payload: SendEmailNotificationRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Attempt real SMTP email delivery. Never marks as sent unless SMTP accepts it.
    """
    notice = (
        db.query(Notification)
        .filter(Notification.id == notification_id, Notification.college_id == current_user.college_id)
        .first()
    )
    if not notice:
        raise HTTPException(status_code=404, detail="Notification not found.")

    subject = f"ClassRescue Notice: {notice.class_name} {notice.subject_name} Timetable Update"
    ok, msg = send_email_via_smtp([str(e) for e in payload.recipient_emails], subject, notice.notice_text)

    if ok:
        notice.delivery_status = "sent"
        notice.delivery_channel = "smtp_email"
        notice.delivery_note = msg
        notice.sent_at = datetime.now(timezone.utc)
        db.commit()
        db.refresh(notice)
        log_audit(
            db,
            action="notification_email_sent",
            user=current_user,
            entity_type="notification",
            entity_id=notice.id,
            details=msg,
            ip_address=get_client_ip(request),
            commit=True,
        )
        return {"sent": True, "message": msg, "notification": NotificationResponse.model_validate(notice)}

    notice.delivery_note = msg
    if settings.smtp_configured:
        notice.delivery_status = "failed"
    db.commit()
    raise HTTPException(status_code=503, detail=msg)


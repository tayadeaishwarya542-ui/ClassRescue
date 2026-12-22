"""
Student notice generation and optional SMTP email delivery.

IMPORTANT: Never claim a notification has been sent unless the SMTP delivery
service actually accepts and confirms the message.
"""

import smtplib
from email.message import EmailMessage
from typing import Dict, List, Tuple

from app.config import get_settings

settings = get_settings()


def _format_12h(hhmm: str) -> str:
    try:
        h, m = map(int, hhmm.split(":"))
        suffix = "AM" if h < 12 else "PM"
        display_h = h if 1 <= h <= 12 else (12 if h == 0 else h - 12)
        return f"{display_h}:{m:02d} {suffix}" if m else f"{display_h} {suffix}"
    except Exception:
        return hhmm


def build_student_notice(previous_state: Dict, proposed_state: Dict, reason: str, schedule_date: str = "today") -> str:
    """Create a concise, class-group-ready student notice."""
    class_name = proposed_state.get("class_name") or previous_state.get("class_name")
    subject = proposed_state.get("subject_name") or previous_state.get("subject_name")

    old_time = f"{_format_12h(previous_state['start_time'])}–{_format_12h(previous_state['end_time'])}"
    new_time = f"{_format_12h(proposed_state['start_time'])}–{_format_12h(proposed_state['end_time'])}"
    old_fac = previous_state.get("faculty_name")
    new_fac = proposed_state.get("faculty_name")
    old_room = previous_state.get("room_number")
    new_room = proposed_state.get("room_number")

    changes: List[str] = []
    if old_time != new_time:
        changes.append(f"moved to {new_time}")
    if old_fac != new_fac:
        changes.append(f"assigned to {new_fac}")
    if old_room != new_room:
        changes.append(f"shifted to Room {new_room}" if not str(new_room).lower().startswith("lab") else f"shifted to {new_room}")

    if not changes:
        action_phrase = "has been reassigned"
    elif len(changes) == 1:
        action_phrase = f"has been {changes[0]}"
    elif len(changes) == 2:
        action_phrase = f"has been {changes[0]} and {changes[1]}"
    else:
        action_phrase = f"has been {', '.join(changes[:-1])}, and {changes[-1]}"

    date_phrase = "today" if schedule_date == "today" else f"on {schedule_date}"
    return (
        f"Notice: {class_name} students, your {subject} session originally scheduled "
        f"{date_phrase} from {old_time} {action_phrase}. "
        f"Reason: {reason}. Please check the updated timetable."
    )


def send_email_via_smtp(recipients: List[str], subject: str, body: str) -> Tuple[bool, str]:
    """
    Attempt real SMTP email delivery. Returns (True, message) ONLY if SMTP confirms.
    """
    if not settings.smtp_configured:
        return (
            False,
            "SMTP email service is not configured on this server (set SMTP_HOST and SMTP_FROM_EMAIL in backend/.env). "
            "Notice remains saved as draft for manual copying.",
        )
    try:
        msg = EmailMessage()
        msg["Subject"] = subject
        msg["From"] = settings.SMTP_FROM_EMAIL
        msg["To"] = ", ".join(recipients)
        msg.set_content(body)

        with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=12) as server:
            if settings.SMTP_USE_TLS:
                server.starttls()
            if settings.SMTP_USERNAME and settings.SMTP_PASSWORD:
                server.login(settings.SMTP_USERNAME, settings.SMTP_PASSWORD)
            server.send_message(msg)
        return True, f"Email accepted by SMTP server ({settings.SMTP_HOST}) for {len(recipients)} recipient(s)."
    except Exception as exc:
        return False, f"SMTP delivery failed: {exc}"

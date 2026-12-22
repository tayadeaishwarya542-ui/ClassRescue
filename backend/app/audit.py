from typing import Any, Optional
from sqlalchemy.orm import Session

from app.models import AuditLog, User


def log_audit(
    db: Session,
    action: str,
    user: Optional[User] = None,
    college_id: Optional[int] = None,
    entity_type: Optional[str] = None,
    entity_id: Optional[Any] = None,
    previous_values: Optional[dict] = None,
    updated_values: Optional[dict] = None,
    details: Optional[str] = None,
    ip_address: Optional[str] = None,
    user_email: Optional[str] = None,
    commit: bool = False,
) -> AuditLog:
    entry = AuditLog(
        college_id=college_id if college_id is not None else (user.college_id if user else None),
        user_id=user.id if user else None,
        user_email=user_email or (user.email if user else None),
        action=action,
        entity_type=entity_type,
        entity_id=str(entity_id) if entity_id is not None else None,
        previous_values=previous_values,
        updated_values=updated_values,
        details=details,
        ip_address=ip_address,
    )
    db.add(entry)
    if commit:
        db.commit()
        db.refresh(entry)
    return entry


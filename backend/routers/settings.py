from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from app.audit import log_audit
from app.config import get_settings
from app.database import get_db
from app.models import College, User
from app.schemas import CollegeSettingsUpdate
from app.security import get_client_ip, get_current_user
from app.seed import DEFAULT_TIME_SLOTS, DEFAULT_WORKING_DAYS, seed_hackathon_data_for_college

router = APIRouter(prefix="/api/settings", tags=["Settings"])
settings = get_settings()


@router.get("")
def get_settings_info(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    college = db.query(College).filter(College.id == current_user.college_id).first()
    if not college:
        raise HTTPException(status_code=404, detail="College not found.")
    return {
        "college": {
            "id": college.id,
            "name": college.name,
            "code": college.code,
            "department": college.department,
            "city": college.city,
            "time_slots": college.time_slots or list(DEFAULT_TIME_SLOTS),
            "working_days": college.working_days or list(DEFAULT_WORKING_DAYS),
        },
        "system": {
            "ai_provider": settings.active_ai_provider,
            "gemini_configured": bool(settings.GEMINI_API_KEY),
            "openai_configured": bool(settings.OPENAI_API_KEY),
            "smtp_configured": settings.smtp_configured,
            "database_engine": "postgresql" if "postgres" in settings.DATABASE_URL else "sqlite",
            "environment": settings.ENVIRONMENT,
        },
    }


@router.put("/college")
def update_college_settings(
    payload: CollegeSettingsUpdate,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    college = db.query(College).filter(College.id == current_user.college_id).first()
    if not college:
        raise HTTPException(status_code=404, detail="College not found.")

    prev = {"name": college.name, "department": college.department, "city": college.city, "time_slots": college.time_slots}
    college.name = payload.name.strip()
    college.department = payload.department.strip()
    college.city = payload.city.strip()
    if payload.time_slots:
        college.time_slots = payload.time_slots
    if payload.working_days:
        college.working_days = payload.working_days
    db.commit()
    db.refresh(college)

    log_audit(
        db,
        action="settings_updated",
        user=current_user,
        entity_type="college",
        entity_id=college.id,
        previous_values=prev,
        updated_values=payload.model_dump(),
        details="Updated college timetable settings",
        ip_address=get_client_ip(request),
        commit=True,
    )
    return {"message": "College settings updated successfully.", "college": {
        "id": college.id,
        "name": college.name,
        "code": college.code,
        "department": college.department,
        "city": college.city,
        "time_slots": college.time_slots,
        "working_days": college.working_days,
    }}


@router.post("/reset-demo-data")
def reset_demo_data(
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Restore this college's timetable & resources back to the AIgnite 2026 baseline dataset."""
    college = db.query(College).filter(College.id == current_user.college_id).first()
    if not college:
        raise HTTPException(status_code=404, detail="College not found.")

    seed_hackathon_data_for_college(db, college, reset=True)

    log_audit(
        db,
        action="demo_data_reset",
        user=current_user,
        entity_type="college",
        entity_id=college.id,
        details="Reset college resources and timetable to the AIgnite 2026 baseline dataset.",
        ip_address=get_client_ip(request),
        commit=True,
    )
    return {"message": "Dataset reset to the original AIgnite 2026 timetable."}


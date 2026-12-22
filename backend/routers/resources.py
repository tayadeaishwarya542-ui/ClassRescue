from typing import List
from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.audit import log_audit
from app.database import get_db
from app.models import ClassGroup, Faculty, Room, Subject, TimetableEntry, User
from app.schemas import (
    ClassCreate,
    ClassResponse,
    ClassUpdate,
    FacultyCreate,
    FacultyResponse,
    FacultyUpdate,
    RoomCreate,
    RoomResponse,
    RoomUpdate,
    SubjectCreate,
    SubjectResponse,
    SubjectUpdate,
)
from app.security import get_client_ip, get_current_user

router = APIRouter(prefix="/api", tags=["Resources"])


# ─── Faculty CRUD ────────────────────────────────────────────────────────────

@router.get("/faculty", response_model=List[FacultyResponse])
def list_faculty(
    include_inactive: bool = True,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(Faculty).filter(Faculty.college_id == current_user.college_id)
    if not include_inactive:
        q = q.filter(Faculty.is_active == True)
    items = q.order_by(Faculty.name.asc()).all()
    counts = dict(
        db.query(TimetableEntry.faculty_id, __import__("sqlalchemy").func.count(TimetableEntry.id))
        .filter(TimetableEntry.college_id == current_user.college_id)
        .group_by(TimetableEntry.faculty_id)
        .all()
    )
    out = []
    for f in items:
        d = FacultyResponse.model_validate(f)
        d.assigned_lectures_count = counts.get(f.id, 0)
        out.append(d)
    return out


@router.post("/faculty", response_model=FacultyResponse, status_code=status.HTTP_201_CREATED)
def create_faculty(
    payload: FacultyCreate,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    dup = (
        db.query(Faculty)
        .filter(Faculty.college_id == current_user.college_id, Faculty.name.ilike(payload.name.strip()))
        .first()
    )
    if dup:
        raise HTTPException(status_code=409, detail=f"Faculty member '{payload.name}' already exists.")

    fac = Faculty(college_id=current_user.college_id, **payload.model_dump())
    fac.name = payload.name.strip()
    db.add(fac)
    db.commit()
    db.refresh(fac)

    log_audit(
        db,
        action="faculty_created",
        user=current_user,
        entity_type="faculty",
        entity_id=fac.id,
        updated_values=payload.model_dump(mode="json"),
        details=f"Added faculty member {fac.name}",
        ip_address=get_client_ip(request),
        commit=True,
    )
    resp = FacultyResponse.model_validate(fac)
    resp.assigned_lectures_count = 0
    return resp


@router.put("/faculty/{faculty_id}", response_model=FacultyResponse)
def update_faculty(
    faculty_id: int,
    payload: FacultyUpdate,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    fac = (
        db.query(Faculty)
        .filter(Faculty.id == faculty_id, Faculty.college_id == current_user.college_id)
        .first()
    )
    if not fac:
        raise HTTPException(status_code=404, detail="Faculty member not found.")

    prev = {"name": fac.name, "department": fac.department, "subject_expertise": fac.subject_expertise, "availability": fac.availability, "is_active": fac.is_active}
    updates = payload.model_dump(exclude_unset=True)
    if "name" in updates and updates["name"]:
        updates["name"] = updates["name"].strip()
        dup = db.query(Faculty).filter(
            Faculty.college_id == current_user.college_id,
            Faculty.name.ilike(updates["name"]),
            Faculty.id != faculty_id,
        ).first()
        if dup:
            raise HTTPException(status_code=409, detail=f"Faculty name '{updates['name']}' is already in use.")

    for k, v in updates.items():
        setattr(fac, k, v)
    db.commit()
    db.refresh(fac)

    log_audit(
        db,
        action="faculty_updated",
        user=current_user,
        entity_type="faculty",
        entity_id=fac.id,
        previous_values=prev,
        updated_values=updates,
        details=f"Updated faculty member {fac.name}",
        ip_address=get_client_ip(request),
        commit=True,
    )
    resp = FacultyResponse.model_validate(fac)
    resp.assigned_lectures_count = (
        db.query(TimetableEntry).filter(TimetableEntry.faculty_id == fac.id).count()
    )
    return resp


@router.delete("/faculty/{faculty_id}")
def delete_faculty(
    faculty_id: int,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    fac = (
        db.query(Faculty)
        .filter(Faculty.id == faculty_id, Faculty.college_id == current_user.college_id)
        .first()
    )
    if not fac:
        raise HTTPException(status_code=404, detail="Faculty member not found.")

    assigned_count = db.query(TimetableEntry).filter(TimetableEntry.faculty_id == fac.id).count()
    name = fac.name
    if assigned_count > 0:
        # Soft-deactivate to protect active timetable integrity
        fac.is_active = False
        db.commit()
        action = "faculty_deactivated"
        msg = f"{name} is assigned to {assigned_count} lecture(s) and was deactivated instead of deleted."
    else:
        db.delete(fac)
        db.commit()
        action = "faculty_deleted"
        msg = f"{name} deleted successfully."

    log_audit(
        db,
        action=action,
        user=current_user,
        entity_type="faculty",
        entity_id=faculty_id,
        details=msg,
        ip_address=get_client_ip(request),
        commit=True,
    )
    return {"message": msg, "deactivated": assigned_count > 0}


# ─── Classes CRUD ────────────────────────────────────────────────────────────

@router.get("/classes", response_model=List[ClassResponse])
def list_classes(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    items = (
        db.query(ClassGroup)
        .filter(ClassGroup.college_id == current_user.college_id)
        .order_by(ClassGroup.name.asc())
        .all()
    )
    counts = dict(
        db.query(TimetableEntry.class_id, __import__("sqlalchemy").func.count(TimetableEntry.id))
        .filter(TimetableEntry.college_id == current_user.college_id)
        .group_by(TimetableEntry.class_id)
        .all()
    )
    out = []
    for c in items:
        d = ClassResponse.model_validate(c)
        d.assigned_lectures_count = counts.get(c.id, 0)
        out.append(d)
    return out


@router.post("/classes", response_model=ClassResponse, status_code=status.HTTP_201_CREATED)
def create_class(
    payload: ClassCreate,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    dup = (
        db.query(ClassGroup)
        .filter(ClassGroup.college_id == current_user.college_id, ClassGroup.name.ilike(payload.name.strip()))
        .first()
    )
    if dup:
        raise HTTPException(status_code=409, detail=f"Class '{payload.name}' already exists.")

    obj = ClassGroup(college_id=current_user.college_id, **payload.model_dump())
    obj.name = payload.name.strip()
    db.add(obj)
    db.commit()
    db.refresh(obj)

    log_audit(
        db,
        action="class_created",
        user=current_user,
        entity_type="class",
        entity_id=obj.id,
        updated_values=payload.model_dump(mode="json"),
        details=f"Added class {obj.name}",
        ip_address=get_client_ip(request),
        commit=True,
    )
    resp = ClassResponse.model_validate(obj)
    resp.assigned_lectures_count = 0
    return resp


@router.put("/classes/{class_id}", response_model=ClassResponse)
def update_class(
    class_id: int,
    payload: ClassUpdate,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    obj = (
        db.query(ClassGroup)
        .filter(ClassGroup.id == class_id, ClassGroup.college_id == current_user.college_id)
        .first()
    )
    if not obj:
        raise HTTPException(status_code=404, detail="Class not found.")

    prev = {"name": obj.name, "year": obj.year, "division": obj.division, "student_count": obj.student_count}
    updates = payload.model_dump(exclude_unset=True)
    for k, v in updates.items():
        setattr(obj, k, v.strip() if isinstance(v, str) and k == "name" else v)
    db.commit()
    db.refresh(obj)

    log_audit(
        db,
        action="class_updated",
        user=current_user,
        entity_type="class",
        entity_id=obj.id,
        previous_values=prev,
        updated_values=updates,
        details=f"Updated class {obj.name}",
        ip_address=get_client_ip(request),
        commit=True,
    )
    resp = ClassResponse.model_validate(obj)
    resp.assigned_lectures_count = db.query(TimetableEntry).filter(TimetableEntry.class_id == obj.id).count()
    return resp


@router.delete("/classes/{class_id}")
def delete_class(
    class_id: int,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    obj = (
        db.query(ClassGroup)
        .filter(ClassGroup.id == class_id, ClassGroup.college_id == current_user.college_id)
        .first()
    )
    if not obj:
        raise HTTPException(status_code=404, detail="Class not found.")

    assigned_count = db.query(TimetableEntry).filter(TimetableEntry.class_id == obj.id).count()
    if assigned_count > 0:
        raise HTTPException(
            status_code=409,
            detail=f"Cannot delete {obj.name} while it has {assigned_count} timetable entry(ies). Remove them first.",
        )
    name = obj.name
    db.delete(obj)
    db.commit()

    log_audit(
        db,
        action="class_deleted",
        user=current_user,
        entity_type="class",
        entity_id=class_id,
        details=f"Deleted class {name}",
        ip_address=get_client_ip(request),
        commit=True,
    )
    return {"message": f"Class {name} deleted successfully."}


# ─── Rooms & Labs CRUD ───────────────────────────────────────────────────────

@router.get("/rooms", response_model=List[RoomResponse])
def list_rooms(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    items = (
        db.query(Room)
        .filter(Room.college_id == current_user.college_id)
        .order_by(Room.room_type.asc(), Room.room_number.asc())
        .all()
    )
    counts = dict(
        db.query(TimetableEntry.room_id, __import__("sqlalchemy").func.count(TimetableEntry.id))
        .filter(TimetableEntry.college_id == current_user.college_id)
        .group_by(TimetableEntry.room_id)
        .all()
    )
    out = []
    for r in items:
        d = RoomResponse.model_validate(r)
        d.assigned_lectures_count = counts.get(r.id, 0)
        out.append(d)
    return out


@router.post("/rooms", response_model=RoomResponse, status_code=status.HTTP_201_CREATED)
def create_room(
    payload: RoomCreate,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    dup = (
        db.query(Room)
        .filter(Room.college_id == current_user.college_id, Room.room_number.ilike(payload.room_number.strip()))
        .first()
    )
    if dup:
        raise HTTPException(status_code=409, detail=f"Room '{payload.room_number}' already exists.")

    obj = Room(college_id=current_user.college_id, **payload.model_dump())
    obj.room_number = payload.room_number.strip()
    db.add(obj)
    db.commit()
    db.refresh(obj)

    log_audit(
        db,
        action="room_created",
        user=current_user,
        entity_type="room",
        entity_id=obj.id,
        updated_values=payload.model_dump(mode="json"),
        details=f"Added {obj.room_type} {obj.room_number}",
        ip_address=get_client_ip(request),
        commit=True,
    )
    resp = RoomResponse.model_validate(obj)
    resp.assigned_lectures_count = 0
    return resp


@router.put("/rooms/{room_id}", response_model=RoomResponse)
def update_room(
    room_id: int,
    payload: RoomUpdate,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    obj = (
        db.query(Room)
        .filter(Room.id == room_id, Room.college_id == current_user.college_id)
        .first()
    )
    if not obj:
        raise HTTPException(status_code=404, detail="Room not found.")

    prev = {"room_number": obj.room_number, "room_type": obj.room_type, "capacity": obj.capacity, "availability": obj.availability, "equipment": obj.equipment, "is_active": obj.is_active}
    updates = payload.model_dump(exclude_unset=True)
    for k, v in updates.items():
        setattr(obj, k, v.strip() if isinstance(v, str) and k == "room_number" else v)
    db.commit()
    db.refresh(obj)

    log_audit(
        db,
        action="room_updated",
        user=current_user,
        entity_type="room",
        entity_id=obj.id,
        previous_values=prev,
        updated_values=updates,
        details=f"Updated {obj.room_type} {obj.room_number}",
        ip_address=get_client_ip(request),
        commit=True,
    )
    resp = RoomResponse.model_validate(obj)
    resp.assigned_lectures_count = db.query(TimetableEntry).filter(TimetableEntry.room_id == obj.id).count()
    return resp


@router.delete("/rooms/{room_id}")
def delete_room(
    room_id: int,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    obj = (
        db.query(Room)
        .filter(Room.id == room_id, Room.college_id == current_user.college_id)
        .first()
    )
    if not obj:
        raise HTTPException(status_code=404, detail="Room not found.")

    assigned_count = db.query(TimetableEntry).filter(TimetableEntry.room_id == obj.id).count()
    if assigned_count > 0:
        raise HTTPException(
            status_code=409,
            detail=f"Cannot delete {obj.room_number} while it is used in {assigned_count} timetable entry(ies).",
        )
    rnum = obj.room_number
    db.delete(obj)
    db.commit()

    log_audit(
        db,
        action="room_deleted",
        user=current_user,
        entity_type="room",
        entity_id=room_id,
        details=f"Deleted room {rnum}",
        ip_address=get_client_ip(request),
        commit=True,
    )
    return {"message": f"Room {rnum} deleted successfully."}


# ─── Subjects CRUD ───────────────────────────────────────────────────────────

@router.get("/subjects", response_model=List[SubjectResponse])
def list_subjects(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return (
        db.query(Subject)
        .filter(Subject.college_id == current_user.college_id)
        .order_by(Subject.code.asc())
        .all()
    )


@router.post("/subjects", response_model=SubjectResponse, status_code=status.HTTP_201_CREATED)
def create_subject(
    payload: SubjectCreate,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    dup = (
        db.query(Subject)
        .filter(Subject.college_id == current_user.college_id, Subject.code.ilike(payload.code.strip()))
        .first()
    )
    if dup:
        raise HTTPException(status_code=409, detail=f"Subject code '{payload.code}' already exists.")

    obj = Subject(college_id=current_user.college_id, **payload.model_dump())
    obj.name = payload.name.strip()
    obj.code = payload.code.strip().upper()
    if not obj.required_expertise:
        obj.required_expertise = obj.name
    db.add(obj)
    db.commit()
    db.refresh(obj)

    log_audit(
        db,
        action="subject_created",
        user=current_user,
        entity_type="subject",
        entity_id=obj.id,
        updated_values=payload.model_dump(mode="json"),
        details=f"Added subject {obj.code} - {obj.name}",
        ip_address=get_client_ip(request),
        commit=True,
    )
    return obj


@router.put("/subjects/{subject_id}", response_model=SubjectResponse)
def update_subject(
    subject_id: int,
    payload: SubjectUpdate,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    obj = (
        db.query(Subject)
        .filter(Subject.id == subject_id, Subject.college_id == current_user.college_id)
        .first()
    )
    if not obj:
        raise HTTPException(status_code=404, detail="Subject not found.")

    prev = {"name": obj.name, "code": obj.code, "subject_type": obj.subject_type, "required_expertise": obj.required_expertise}
    updates = payload.model_dump(exclude_unset=True)
    for k, v in updates.items():
        if k == "code" and isinstance(v, str):
            v = v.strip().upper()
        setattr(obj, k, v)
    db.commit()
    db.refresh(obj)

    log_audit(
        db,
        action="subject_updated",
        user=current_user,
        entity_type="subject",
        entity_id=obj.id,
        previous_values=prev,
        updated_values=updates,
        details=f"Updated subject {obj.code} - {obj.name}",
        ip_address=get_client_ip(request),
        commit=True,
    )
    return obj


@router.delete("/subjects/{subject_id}")
def delete_subject(
    subject_id: int,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    obj = (
        db.query(Subject)
        .filter(Subject.id == subject_id, Subject.college_id == current_user.college_id)
        .first()
    )
    if not obj:
        raise HTTPException(status_code=404, detail="Subject not found.")

    assigned_count = db.query(TimetableEntry).filter(TimetableEntry.subject_id == obj.id).count()
    if assigned_count > 0:
        raise HTTPException(
            status_code=409,
            detail=f"Cannot delete {obj.name} while it is referenced in {assigned_count} timetable entry(ies).",
        )
    name = obj.name
    db.delete(obj)
    db.commit()

    log_audit(
        db,
        action="subject_deleted",
        user=current_user,
        entity_type="subject",
        entity_id=subject_id,
        details=f"Deleted subject {name}",
        ip_address=get_client_ip(request),
        commit=True,
    )
    return {"message": f"Subject {name} deleted successfully."}


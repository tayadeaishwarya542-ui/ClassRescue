from datetime import datetime, timezone
from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import relationship

from app.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Role(Base):
    __tablename__ = "roles"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(50), unique=True, nullable=False, index=True)  # admin, coordinator
    description = Column(String(255), nullable=True)

    users = relationship("User", back_populates="role")


class College(Base):
    __tablename__ = "colleges"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(200), nullable=False, index=True)
    code = Column(String(50), unique=True, nullable=False, index=True)
    department = Column(String(150), default="Computer Engineering")
    city = Column(String(100), default="Pune")
    time_slots = Column(JSON, nullable=False, default=list)  # e.g. ["10:00-11:00", "11:00-12:00", "12:00-13:00"]
    working_days = Column(JSON, nullable=False, default=list)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    users = relationship("User", back_populates="college", cascade="all, delete-orphan")
    faculty = relationship("Faculty", back_populates="college", cascade="all, delete-orphan")
    classes = relationship("ClassGroup", back_populates="college", cascade="all, delete-orphan")
    rooms = relationship("Room", back_populates="college", cascade="all, delete-orphan")
    subjects = relationship("Subject", back_populates="college", cascade="all, delete-orphan")
    timetable_entries = relationship("TimetableEntry", back_populates="college", cascade="all, delete-orphan")


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    college_id = Column(Integer, ForeignKey("colleges.id", ondelete="CASCADE"), nullable=False, index=True)
    role_id = Column(Integer, ForeignKey("roles.id"), nullable=False, index=True)
    full_name = Column(String(150), nullable=False)
    email = Column(String(255), unique=True, nullable=False, index=True)
    password_hash = Column(String(255), nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)
    last_login_at = Column(DateTime(timezone=True), nullable=True)
    reset_token = Column(String(255), nullable=True, index=True)
    reset_token_expires_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    college = relationship("College", back_populates="users")
    role = relationship("Role", back_populates="users")
    refresh_tokens = relationship("RefreshToken", back_populates="user", cascade="all, delete-orphan")


class RefreshToken(Base):
    __tablename__ = "refresh_tokens"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    token_jti = Column(String(128), unique=True, nullable=False, index=True)
    expires_at = Column(DateTime(timezone=True), nullable=False)
    revoked = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    user = relationship("User", back_populates="refresh_tokens")


class Faculty(Base):
    __tablename__ = "faculty"

    id = Column(Integer, primary_key=True, index=True)
    college_id = Column(Integer, ForeignKey("colleges.id", ondelete="CASCADE"), nullable=False, index=True)
    name = Column(String(150), nullable=False, index=True)
    email = Column(String(255), nullable=True)
    department = Column(String(150), default="Computer Engineering")
    subject_expertise = Column(JSON, nullable=False, default=list)  # list of subject names or codes
    # Exact free periods when faculty is NOT already teaching (e.g. ["10:00-11:00", "11:00-12:00"])
    availability = Column(JSON, nullable=False, default=list)
    notes = Column(Text, nullable=True)
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    college = relationship("College", back_populates="faculty")
    timetable_entries = relationship("TimetableEntry", back_populates="faculty")

    __table_args__ = (
        UniqueConstraint("college_id", "name", name="uq_faculty_college_name"),
    )


class ClassGroup(Base):
    __tablename__ = "classes"

    id = Column(Integer, primary_key=True, index=True)
    college_id = Column(Integer, ForeignKey("colleges.id", ondelete="CASCADE"), nullable=False, index=True)
    name = Column(String(80), nullable=False, index=True)  # e.g. SY-A
    year = Column(String(40), nullable=False, default="SY")
    division = Column(String(20), nullable=False, default="A")
    department = Column(String(150), default="Computer Engineering")
    student_count = Column(Integer, default=60, nullable=False)
    group_info = Column(String(255), nullable=True)
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    college = relationship("College", back_populates="classes")
    timetable_entries = relationship("TimetableEntry", back_populates="class_group")
    students = relationship("Student", back_populates="class_group", cascade="all, delete-orphan")

    __table_args__ = (
        UniqueConstraint("college_id", "name", name="uq_class_college_name"),
    )


class Student(Base):
    __tablename__ = "students"

    id = Column(Integer, primary_key=True, index=True)
    college_id = Column(Integer, ForeignKey("colleges.id", ondelete="CASCADE"), nullable=False, index=True)
    class_id = Column(Integer, ForeignKey("classes.id", ondelete="CASCADE"), nullable=False, index=True)
    full_name = Column(String(150), nullable=False)
    roll_number = Column(String(50), nullable=True)
    email = Column(String(255), nullable=True)
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    class_group = relationship("ClassGroup", back_populates="students")


class Room(Base):
    __tablename__ = "rooms"

    id = Column(Integer, primary_key=True, index=True)
    college_id = Column(Integer, ForeignKey("colleges.id", ondelete="CASCADE"), nullable=False, index=True)
    room_number = Column(String(80), nullable=False, index=True)  # e.g. 301, Lab 2
    room_type = Column(String(40), nullable=False, default="classroom")  # classroom | lab
    capacity = Column(Integer, default=60, nullable=False)
    # Free periods when room is available for reassignment (e.g. ["10:00-11:00", "11:00-12:00"])
    availability = Column(JSON, nullable=False, default=list)
    equipment = Column(JSON, nullable=False, default=list)
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    college = relationship("College", back_populates="rooms")
    timetable_entries = relationship("TimetableEntry", back_populates="room")

    __table_args__ = (
        UniqueConstraint("college_id", "room_number", name="uq_room_college_number"),
    )


class Subject(Base):
    __tablename__ = "subjects"

    id = Column(Integer, primary_key=True, index=True)
    college_id = Column(Integer, ForeignKey("colleges.id", ondelete="CASCADE"), nullable=False, index=True)
    name = Column(String(150), nullable=False, index=True)
    code = Column(String(50), nullable=False, index=True)
    required_expertise = Column(String(150), nullable=True)
    subject_type = Column(String(30), nullable=False, default="theory")  # theory | practical
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    college = relationship("College", back_populates="subjects")
    timetable_entries = relationship("TimetableEntry", back_populates="subject")

    __table_args__ = (
        UniqueConstraint("college_id", "code", name="uq_subject_college_code"),
    )


class TimetableEntry(Base):
    __tablename__ = "timetable"

    id = Column(Integer, primary_key=True, index=True)
    college_id = Column(Integer, ForeignKey("colleges.id", ondelete="CASCADE"), nullable=False, index=True)
    day_of_week = Column(String(20), nullable=False, default="Monday", index=True)  # Monday..Saturday
    schedule_date = Column(String(20), nullable=True, index=True)  # e.g. YYYY-MM-DD (optional override; NULL = active daily/weekly)
    start_time = Column(String(10), nullable=False, index=True)  # HH:MM e.g. "10:00"
    end_time = Column(String(10), nullable=False)    # HH:MM e.g. "11:00"
    class_id = Column(Integer, ForeignKey("classes.id", ondelete="CASCADE"), nullable=False, index=True)
    subject_id = Column(Integer, ForeignKey("subjects.id", ondelete="CASCADE"), nullable=False, index=True)
    faculty_id = Column(Integer, ForeignKey("faculty.id", ondelete="CASCADE"), nullable=False, index=True)
    room_id = Column(Integer, ForeignKey("rooms.id", ondelete="CASCADE"), nullable=False, index=True)

    status = Column(String(30), nullable=False, default="original")  # original | modified | unresolved
    change_note = Column(Text, nullable=True)
    original_snapshot = Column(JSON, nullable=True)  # preserves initial slot before first modification
    last_disruption_id = Column(Integer, ForeignKey("disruptions.id", ondelete="SET NULL"), nullable=True)

    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    college = relationship("College", back_populates="timetable_entries")
    class_group = relationship("ClassGroup", back_populates="timetable_entries")
    subject = relationship("Subject", back_populates="timetable_entries")
    faculty = relationship("Faculty", back_populates="timetable_entries")
    room = relationship("Room", back_populates="timetable_entries")

    __table_args__ = (
        Index("ix_timetable_college_day_time", "college_id", "day_of_week", "start_time"),
    )


class Disruption(Base):
    __tablename__ = "disruptions"

    id = Column(Integer, primary_key=True, index=True)
    college_id = Column(Integer, ForeignKey("colleges.id", ondelete="CASCADE"), nullable=False, index=True)
    reported_by = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    raw_message = Column(Text, nullable=False)
    parsed_data = Column(JSON, nullable=False, default=dict)
    parser_source = Column(String(40), nullable=False, default="fallback_nlp")  # gemini | openai | fallback_nlp
    resource_type = Column(String(30), nullable=True)  # faculty | room | lab
    resource_name = Column(String(150), nullable=True)
    unavailable_from = Column(String(10), nullable=True)  # HH:MM
    unavailable_until = Column(String(10), nullable=True)  # HH:MM
    target_date = Column(String(20), nullable=True)  # YYYY-MM-DD or "today"
    day_of_week = Column(String(20), nullable=True)
    reason = Column(Text, nullable=True)
    status = Column(String(30), nullable=False, default="pending")
    # needs_clarification | pending | resolved | partial | unresolved | rejected
    clarification_question = Column(Text, nullable=True)
    summary = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    resolved_at = Column(DateTime(timezone=True), nullable=True)

    suggestions = relationship("ReschedulingSuggestion", back_populates="disruption", cascade="all, delete-orphan")


class ReschedulingSuggestion(Base):
    __tablename__ = "rescheduling_suggestions"

    id = Column(Integer, primary_key=True, index=True)
    disruption_id = Column(Integer, ForeignKey("disruptions.id", ondelete="CASCADE"), nullable=False, index=True)
    timetable_entry_id = Column(Integer, ForeignKey("timetable.id", ondelete="CASCADE"), nullable=False, index=True)
    action_type = Column(String(40), nullable=False)
    # replace_faculty | replace_room | reschedule_slot | unresolved | repair_previous
    is_valid = Column(Boolean, default=False, nullable=False)
    proposed_faculty_id = Column(Integer, ForeignKey("faculty.id", ondelete="SET NULL"), nullable=True)
    proposed_room_id = Column(Integer, ForeignKey("rooms.id", ondelete="SET NULL"), nullable=True)
    proposed_start_time = Column(String(10), nullable=True)
    proposed_end_time = Column(String(10), nullable=True)
    previous_state = Column(JSON, nullable=False, default=dict)
    proposed_state = Column(JSON, nullable=False, default=dict)
    explanation = Column(Text, nullable=False)
    validation_report = Column(JSON, nullable=False, default=dict)
    status = Column(String(30), nullable=False, default="pending")  # pending | approved | rejected | applied
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    disruption = relationship("Disruption", back_populates="suggestions")


class TimetableChangeHistory(Base):
    __tablename__ = "timetable_change_history"

    id = Column(Integer, primary_key=True, index=True)
    college_id = Column(Integer, ForeignKey("colleges.id", ondelete="CASCADE"), nullable=False, index=True)
    batch_id = Column(String(64), nullable=False, index=True)  # groups changes from one approved disruption
    timetable_entry_id = Column(Integer, ForeignKey("timetable.id", ondelete="SET NULL"), nullable=True)
    disruption_id = Column(Integer, ForeignKey("disruptions.id", ondelete="SET NULL"), nullable=True)
    applied_by = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    action = Column(String(50), nullable=False)  # apply_suggestion | manual_create | manual_update | manual_delete | undo
    previous_values = Column(JSON, nullable=True)
    updated_values = Column(JSON, nullable=True)
    note = Column(Text, nullable=True)
    is_undone = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)


class Notification(Base):
    __tablename__ = "notifications"

    id = Column(Integer, primary_key=True, index=True)
    college_id = Column(Integer, ForeignKey("colleges.id", ondelete="CASCADE"), nullable=False, index=True)
    disruption_id = Column(Integer, ForeignKey("disruptions.id", ondelete="SET NULL"), nullable=True)
    timetable_entry_id = Column(Integer, ForeignKey("timetable.id", ondelete="SET NULL"), nullable=True)
    class_name = Column(String(80), nullable=False)
    subject_name = Column(String(150), nullable=False)
    original_faculty = Column(String(150), nullable=True)
    new_faculty = Column(String(150), nullable=True)
    original_room = Column(String(80), nullable=True)
    new_room = Column(String(80), nullable=True)
    original_time = Column(String(40), nullable=True)
    new_time = Column(String(40), nullable=True)
    schedule_date = Column(String(30), nullable=True)
    reason = Column(Text, nullable=True)
    notice_text = Column(Text, nullable=False)
    delivery_status = Column(String(30), nullable=False, default="draft")  # draft | sent | failed
    delivery_channel = Column(String(30), nullable=False, default="manual_copy")  # manual_copy | smtp_email
    delivery_note = Column(Text, nullable=True)
    sent_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True, index=True)
    college_id = Column(Integer, ForeignKey("colleges.id", ondelete="CASCADE"), nullable=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    user_email = Column(String(255), nullable=True)
    action = Column(String(100), nullable=False, index=True)
    entity_type = Column(String(60), nullable=True)
    entity_id = Column(String(60), nullable=True)
    previous_values = Column(JSON, nullable=True)
    updated_values = Column(JSON, nullable=True)
    details = Column(Text, nullable=True)
    ip_address = Column(String(64), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False, index=True)


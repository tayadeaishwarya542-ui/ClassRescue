from datetime import datetime
from typing import Any, List, Optional
from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


# ─── Auth Schemas ────────────────────────────────────────────────────────────

class RegisterRequest(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=150)
    email: EmailStr
    password: str = Field(..., min_length=8, max_length=72)
    confirm_password: str = Field(..., min_length=8, max_length=72)
    college_name: str = Field(..., min_length=2, max_length=200)
    role: str = Field(default="coordinator")

    @field_validator("role")
    @classmethod
    def validate_role(cls, v: str) -> str:
        clean = v.strip().lower()
        if clean not in {"coordinator", "admin"}:
            raise ValueError("Role must be 'coordinator' or 'admin'")
        return clean

    @field_validator("confirm_password")
    @classmethod
    def passwords_match(cls, v: str, info) -> str:
        pw = info.data.get("password")
        if pw and v != pw:
            raise ValueError("Passwords do not match")
        return v


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=1, max_length=72)
    remember_me: bool = True


class RefreshTokenRequest(BaseModel):
    refresh_token: str


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class ResetPasswordRequest(BaseModel):
    token: str = Field(..., min_length=10)
    new_password: str = Field(..., min_length=8, max_length=72)
    confirm_password: str = Field(..., min_length=8, max_length=72)

    @field_validator("confirm_password")
    @classmethod
    def passwords_match(cls, v: str, info) -> str:
        pw = info.data.get("new_password")
        if pw and v != pw:
            raise ValueError("Passwords do not match")
        return v


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(..., min_length=1, max_length=72)
    new_password: str = Field(..., min_length=8, max_length=72)
    confirm_password: str = Field(..., min_length=8, max_length=72)

    @field_validator("confirm_password")
    @classmethod
    def passwords_match(cls, v: str, info) -> str:
        pw = info.data.get("new_password")
        if pw and v != pw:
            raise ValueError("Passwords do not match")
        return v


class ProfileUpdateRequest(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=150)
    email: Optional[EmailStr] = None


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    full_name: str
    email: str
    role: str
    college_id: int
    college_name: str
    department: str
    is_active: bool
    last_login_at: Optional[datetime] = None
    created_at: datetime


class AuthTokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    user: UserResponse


# ─── Resource CRUD Schemas ───────────────────────────────────────────────────

class FacultyBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=150)
    email: Optional[EmailStr] = None
    department: str = Field(default="Computer Engineering", max_length=150)
    subject_expertise: List[str] = Field(default_factory=list)
    availability: List[str] = Field(default_factory=list)
    notes: Optional[str] = None
    is_active: bool = True


class FacultyCreate(FacultyBase):
    pass


class FacultyUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=150)
    email: Optional[EmailStr] = None
    department: Optional[str] = None
    subject_expertise: Optional[List[str]] = None
    availability: Optional[List[str]] = None
    notes: Optional[str] = None
    is_active: Optional[bool] = None


class FacultyResponse(FacultyBase):
    model_config = ConfigDict(from_attributes=True)
    id: int
    college_id: int
    assigned_lectures_count: int = 0
    created_at: datetime
    updated_at: datetime


class ClassBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=80)
    year: str = Field(default="SY", max_length=40)
    division: str = Field(default="A", max_length=20)
    department: str = Field(default="Computer Engineering", max_length=150)
    student_count: int = Field(default=60, ge=1, le=500)
    group_info: Optional[str] = None
    is_active: bool = True


class ClassCreate(ClassBase):
    pass


class ClassUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=80)
    year: Optional[str] = None
    division: Optional[str] = None
    department: Optional[str] = None
    student_count: Optional[int] = Field(None, ge=1, le=500)
    group_info: Optional[str] = None
    is_active: Optional[bool] = None


class ClassResponse(ClassBase):
    model_config = ConfigDict(from_attributes=True)
    id: int
    college_id: int
    assigned_lectures_count: int = 0
    created_at: datetime
    updated_at: datetime


class RoomBase(BaseModel):
    room_number: str = Field(..., min_length=1, max_length=80)
    room_type: str = Field(default="classroom")
    capacity: int = Field(default=60, ge=1, le=1000)
    availability: List[str] = Field(default_factory=list)
    equipment: List[str] = Field(default_factory=list)
    is_active: bool = True

    @field_validator("room_type")
    @classmethod
    def validate_room_type(cls, v: str) -> str:
        clean = v.strip().lower()
        if clean not in {"classroom", "lab"}:
            raise ValueError("room_type must be 'classroom' or 'lab'")
        return clean


class RoomCreate(RoomBase):
    pass


class RoomUpdate(BaseModel):
    room_number: Optional[str] = Field(None, min_length=1, max_length=80)
    room_type: Optional[str] = None
    capacity: Optional[int] = Field(None, ge=1, le=1000)
    availability: Optional[List[str]] = None
    equipment: Optional[List[str]] = None
    is_active: Optional[bool] = None

    @field_validator("room_type")
    @classmethod
    def validate_room_type(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        clean = v.strip().lower()
        if clean not in {"classroom", "lab"}:
            raise ValueError("room_type must be 'classroom' or 'lab'")
        return clean


class RoomResponse(RoomBase):
    model_config = ConfigDict(from_attributes=True)
    id: int
    college_id: int
    assigned_lectures_count: int = 0
    created_at: datetime
    updated_at: datetime


class SubjectBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=150)
    code: str = Field(..., min_length=1, max_length=50)
    required_expertise: Optional[str] = None
    subject_type: str = Field(default="theory")
    is_active: bool = True

    @field_validator("subject_type")
    @classmethod
    def validate_subject_type(cls, v: str) -> str:
        clean = v.strip().lower()
        if clean not in {"theory", "practical"}:
            raise ValueError("subject_type must be 'theory' or 'practical'")
        return clean


class SubjectCreate(SubjectBase):
    pass


class SubjectUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=150)
    code: Optional[str] = Field(None, min_length=1, max_length=50)
    required_expertise: Optional[str] = None
    subject_type: Optional[str] = None
    is_active: Optional[bool] = None

    @field_validator("subject_type")
    @classmethod
    def validate_subject_type(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        clean = v.strip().lower()
        if clean not in {"theory", "practical"}:
            raise ValueError("subject_type must be 'theory' or 'practical'")
        return clean


class SubjectResponse(SubjectBase):
    model_config = ConfigDict(from_attributes=True)
    id: int
    college_id: int
    created_at: datetime
    updated_at: datetime


# ─── Timetable Schemas ───────────────────────────────────────────────────────

class TimetableCreate(BaseModel):
    day_of_week: str = Field(default="Monday")
    start_time: str = Field(..., pattern=r"^\d{2}:\d{2}$")
    end_time: str = Field(..., pattern=r"^\d{2}:\d{2}$")
    class_id: int
    subject_id: int
    faculty_id: int
    room_id: int
    change_note: Optional[str] = None


class TimetableUpdate(BaseModel):
    day_of_week: Optional[str] = None
    start_time: Optional[str] = Field(None, pattern=r"^\d{2}:\d{2}$")
    end_time: Optional[str] = Field(None, pattern=r"^\d{2}:\d{2}$")
    class_id: Optional[int] = None
    subject_id: Optional[int] = None
    faculty_id: Optional[int] = None
    room_id: Optional[int] = None
    change_note: Optional[str] = None


class TimetableEntryResponse(BaseModel):
    id: int
    day_of_week: str
    schedule_date: Optional[str] = None
    start_time: str
    end_time: str
    class_id: int
    class_name: str
    subject_id: int
    subject_name: str
    subject_code: str
    subject_type: str
    faculty_id: int
    faculty_name: str
    room_id: int
    room_number: str
    room_type: str
    status: str
    change_note: Optional[str] = None
    original_snapshot: Optional[dict] = None
    last_disruption_id: Optional[int] = None
    updated_at: datetime


# ─── Disruption / AI Rescheduler Schemas ─────────────────────────────────────

class DisruptionAnalyzeRequest(BaseModel):
    message: str = Field(..., min_length=3, max_length=1000)
    day_of_week: Optional[str] = None
    # Optional coordinator overrides when confirming or answering clarification
    resource_type: Optional[str] = None
    resource_name: Optional[str] = None
    unavailable_from: Optional[str] = None
    unavailable_until: Optional[str] = None
    target_date: Optional[str] = None
    reason: Optional[str] = None


class DisruptionConfirmRequest(BaseModel):
    disruption_id: Optional[int] = None
    message: Optional[str] = None
    resource_type: str
    resource_name: str
    unavailable_from: str
    unavailable_until: Optional[str] = None
    target_date: str = "today"
    day_of_week: Optional[str] = None
    reason: str = "Unexpected disruption"


class SuggestionResponse(BaseModel):
    id: int
    timetable_entry_id: int
    action_type: str
    is_valid: bool
    previous_state: dict
    proposed_state: dict
    explanation: str
    validation_report: dict
    status: str
    proposed_faculty_id: Optional[int] = None
    proposed_room_id: Optional[int] = None
    proposed_start_time: Optional[str] = None
    proposed_end_time: Optional[str] = None


class DisruptionResponse(BaseModel):
    id: int
    raw_message: str
    parsed_data: dict
    parser_source: str
    resource_type: Optional[str] = None
    resource_name: Optional[str] = None
    unavailable_from: Optional[str] = None
    unavailable_until: Optional[str] = None
    target_date: Optional[str] = None
    day_of_week: Optional[str] = None
    reason: Optional[str] = None
    status: str
    clarification_question: Optional[str] = None
    summary: Optional[str] = None
    created_at: datetime
    resolved_at: Optional[datetime] = None
    suggestions: List[SuggestionResponse] = Field(default_factory=list)


# ─── Notification Schemas ────────────────────────────────────────────────────

class NotificationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    disruption_id: Optional[int] = None
    timetable_entry_id: Optional[int] = None
    class_name: str
    subject_name: str
    original_faculty: Optional[str] = None
    new_faculty: Optional[str] = None
    original_room: Optional[str] = None
    new_room: Optional[str] = None
    original_time: Optional[str] = None
    new_time: Optional[str] = None
    schedule_date: Optional[str] = None
    reason: Optional[str] = None
    notice_text: str
    delivery_status: str
    delivery_channel: str
    delivery_note: Optional[str] = None
    sent_at: Optional[datetime] = None
    created_at: datetime


class SendEmailNotificationRequest(BaseModel):
    recipient_emails: List[EmailStr] = Field(..., min_length=1)


# ─── Settings / Audit Schemas ────────────────────────────────────────────────

class CollegeSettingsUpdate(BaseModel):
    name: str = Field(..., min_length=2, max_length=200)
    department: str = Field(..., min_length=2, max_length=150)
    city: str = Field(default="Pune", max_length=100)
    time_slots: List[str] = Field(default_factory=list)
    working_days: List[str] = Field(default_factory=list)


class AuditLogResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    user_id: Optional[int] = None
    user_email: Optional[str] = None
    action: str
    entity_type: Optional[str] = None
    entity_id: Optional[str] = None
    previous_values: Optional[dict] = None
    updated_values: Optional[dict] = None
    details: Optional[str] = None
    ip_address: Optional[str] = None
    created_at: datetime


class ErrorResponse(BaseModel):
    detail: str
    errors: Optional[Any] = None


from datetime import datetime, timedelta, timezone
import re
import uuid

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.audit import log_audit
from app.config import get_settings
from app.database import get_db
from app.models import College, RefreshToken, Role, User
from app.rate_limit import limit_requests
from app.schemas import (
    AuthTokenResponse,
    ChangePasswordRequest,
    ForgotPasswordRequest,
    LoginRequest,
    ProfileUpdateRequest,
    RefreshTokenRequest,
    RegisterRequest,
    ResetPasswordRequest,
    UserResponse,
)
from app.security import (
    create_access_token,
    create_refresh_token,
    decode_refresh_token,
    generate_reset_token,
    get_client_ip,
    get_current_user,
    hash_password,
    verify_password,
)
from app.seed import DEFAULT_TIME_SLOTS, DEFAULT_WORKING_DAYS, ensure_roles, seed_hackathon_data_for_college

settings = get_settings()
router = APIRouter(prefix="/api/auth", tags=["Authentication"])


def _to_user_response(user: User) -> UserResponse:
    return UserResponse(
        id=user.id,
        full_name=user.full_name,
        email=user.email,
        role=user.role.name if user.role else "coordinator",
        college_id=user.college_id,
        college_name=user.college.name if user.college else "",
        department=user.college.department if user.college else "Computer Engineering",
        is_active=user.is_active,
        last_login_at=user.last_login_at,
        created_at=user.created_at,
    )


def _slugify_code(name: str) -> str:
    clean = re.sub(r"[^A-Za-z0-9]+", "-", name.upper()).strip("-")[:24]
    return f"{clean}-{uuid.uuid4().hex[:6].upper()}"


@router.post(
    "/register",
    response_model=AuthTokenResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(limit_requests("auth_register", settings.AUTH_RATE_LIMIT_PER_MINUTE))],
)
def register(payload: RegisterRequest, request: Request, db: Session = Depends(get_db)):
    email = payload.email.lower().strip()
    existing = db.query(User).filter(User.email == email).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email address already exists.",
        )

    roles = ensure_roles(db)
    role = roles.get(payload.role.lower())
    if not role:
        raise HTTPException(status_code=400, detail="Invalid role specified.")

    # Find or create college for tenant isolation
    college_name = payload.college_name.strip()
    college = db.query(College).filter(College.name.ilike(college_name)).first()
    is_new_college = False
    if not college:
        college = College(
            name=college_name,
            code=_slugify_code(college_name),
            department="Computer Engineering",
            city="Pune",
            time_slots=list(DEFAULT_TIME_SLOTS),
            working_days=list(DEFAULT_WORKING_DAYS),
        )
        db.add(college)
        db.flush()
        is_new_college = True

    user = User(
        college_id=college.id,
        role_id=role.id,
        full_name=payload.full_name.strip(),
        email=email,
        password_hash=hash_password(payload.password),
        is_active=True,
        last_login_at=datetime.now(timezone.utc),
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    if is_new_college:
        # Give new colleges an isolated clean sample dataset so coordinators can test immediately
        seed_hackathon_data_for_college(db, college, reset=False)

    access_token = create_access_token(user.id, user.college_id, role.name, user.email)
    refresh_token = create_refresh_token(db, user.id, remember=True)

    log_audit(
        db,
        action="user_register",
        user=user,
        entity_type="user",
        entity_id=user.id,
        updated_values={"email": user.email, "role": role.name, "college_name": college.name},
        details=f"Registered {role.name} account for {college.name}",
        ip_address=get_client_ip(request),
        commit=True,
    )

    return AuthTokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        user=_to_user_response(user),
    )


@router.post(
    "/login",
    response_model=AuthTokenResponse,
    dependencies=[Depends(limit_requests("auth_login", settings.AUTH_RATE_LIMIT_PER_MINUTE))],
)
def login(payload: LoginRequest, request: Request, db: Session = Depends(get_db)):
    email = payload.email.lower().strip()
    user = db.query(User).filter(User.email == email).first()
    if not user or not verify_password(payload.password, user.password_hash):
        log_audit(
            db,
            action="user_login_failed",
            user_email=email,
            details="Invalid email or password attempt",
            ip_address=get_client_ip(request),
            commit=True,
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password. Please check your credentials and try again.",
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This account has been deactivated. Contact your college administrator.",
        )

    user.last_login_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(user)

    role_name = user.role.name if user.role else "coordinator"
    access_token = create_access_token(user.id, user.college_id, role_name, user.email)
    refresh_token = create_refresh_token(db, user.id, remember=payload.remember_me)

    log_audit(
        db,
        action="user_login",
        user=user,
        entity_type="user",
        entity_id=user.id,
        details=f"User signed in ({role_name})",
        ip_address=get_client_ip(request),
        commit=True,
    )

    return AuthTokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        user=_to_user_response(user),
    )


@router.post("/refresh", response_model=AuthTokenResponse)
def refresh_tokens(payload: RefreshTokenRequest, db: Session = Depends(get_db)):
    decoded = decode_refresh_token(payload.refresh_token)
    jti = decoded.get("jti")
    user_id = int(decoded.get("sub", 0))

    stored = (
        db.query(RefreshToken)
        .filter(RefreshToken.token_jti == jti, RefreshToken.user_id == user_id)
        .first()
    )
    if not stored or stored.revoked:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token has been revoked. Please sign in again.",
        )

    now = datetime.now(timezone.utc)
    exp = stored.expires_at
    if exp.tzinfo is None:
        exp = exp.replace(tzinfo=timezone.utc)
    if exp < now:
        stored.revoked = True
        db.commit()
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Refresh token expired.")

    user = db.query(User).filter(User.id == user_id, User.is_active == True).first()
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found.")

    # Rotate refresh token
    stored.revoked = True
    db.commit()

    role_name = user.role.name if user.role else "coordinator"
    new_access = create_access_token(user.id, user.college_id, role_name, user.email)
    new_refresh = create_refresh_token(db, user.id, remember=True)

    return AuthTokenResponse(
        access_token=new_access,
        refresh_token=new_refresh,
        user=_to_user_response(user),
    )


@router.post("/logout")
def logout(
    request: Request,
    payload: RefreshTokenRequest | None = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if payload and payload.refresh_token:
        try:
            decoded = decode_refresh_token(payload.refresh_token)
            jti = decoded.get("jti")
            stored = db.query(RefreshToken).filter(
                RefreshToken.token_jti == jti,
                RefreshToken.user_id == current_user.id,
            ).first()
            if stored:
                stored.revoked = True
        except HTTPException:
            pass
    else:
        db.query(RefreshToken).filter(RefreshToken.user_id == current_user.id).update({"revoked": True})

    log_audit(
        db,
        action="user_logout",
        user=current_user,
        entity_type="user",
        entity_id=current_user.id,
        details="User signed out",
        ip_address=get_client_ip(request),
        commit=True,
    )
    return {"message": "Successfully logged out."}


@router.get("/me", response_model=UserResponse)
def get_me(current_user: User = Depends(get_current_user)):
    return _to_user_response(current_user)


@router.put("/profile", response_model=UserResponse)
def update_profile(
    payload: ProfileUpdateRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    prev = {"full_name": current_user.full_name, "email": current_user.email}
    current_user.full_name = payload.full_name.strip()

    if payload.email:
        new_email = payload.email.lower().strip()
        if new_email != current_user.email:
            clash = db.query(User).filter(User.email == new_email, User.id != current_user.id).first()
            if clash:
                raise HTTPException(status_code=409, detail="Email address is already in use.")
            current_user.email = new_email

    db.commit()
    db.refresh(current_user)

    log_audit(
        db,
        action="profile_updated",
        user=current_user,
        entity_type="user",
        entity_id=current_user.id,
        previous_values=prev,
        updated_values={"full_name": current_user.full_name, "email": current_user.email},
        details="Updated user profile",
        ip_address=get_client_ip(request),
        commit=True,
    )
    return _to_user_response(current_user)


@router.post("/change-password")
def change_password(
    payload: ChangePasswordRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not verify_password(payload.current_password, current_user.password_hash):
        raise HTTPException(status_code=400, detail="Current password is incorrect.")

    current_user.password_hash = hash_password(payload.new_password)
    # Revoke old refresh tokens on password change
    db.query(RefreshToken).filter(RefreshToken.user_id == current_user.id).update({"revoked": True})
    db.commit()

    log_audit(
        db,
        action="password_changed",
        user=current_user,
        entity_type="user",
        entity_id=current_user.id,
        details="User changed account password",
        ip_address=get_client_ip(request),
        commit=True,
    )
    return {"message": "Password updated successfully."}


@router.post(
    "/forgot-password",
    dependencies=[Depends(limit_requests("auth_forgot", 10))],
)
def forgot_password(payload: ForgotPasswordRequest, request: Request, db: Session = Depends(get_db)):
    email = payload.email.lower().strip()
    user = db.query(User).filter(User.email == email).first()
    if not user:
        # Generic response to prevent email enumeration
        return {
            "message": "If an account exists for that email, a password reset link has been generated.",
            "reset_token_preview": None,
        }

    token = generate_reset_token()
    user.reset_token = token
    user.reset_token_expires_at = datetime.now(timezone.utc) + timedelta(minutes=30)
    db.commit()

    log_audit(
        db,
        action="password_reset_requested",
        user=user,
        entity_type="user",
        entity_id=user.id,
        details="Password reset token generated",
        ip_address=get_client_ip(request),
        commit=True,
    )

    # Note: In production with SMTP configured, send via email and never return token in JSON.
    preview = token if settings.ENVIRONMENT != "production" and not settings.smtp_configured else None
    return {
        "message": (
            "If an account exists for that email, a password reset token has been generated. "
            + ("(Dev mode: token shown below because SMTP is not configured.)" if preview else "")
        ),
        "reset_token_preview": preview,
    }


@router.post("/reset-password")
def reset_password(payload: ResetPasswordRequest, request: Request, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.reset_token == payload.token).first()
    if not user or not user.reset_token_expires_at:
        raise HTTPException(status_code=400, detail="Invalid or expired password reset token.")

    exp = user.reset_token_expires_at
    if exp.tzinfo is None:
        exp = exp.replace(tzinfo=timezone.utc)
    if exp < datetime.now(timezone.utc):
        raise HTTPException(status_code=400, detail="Password reset token has expired.")

    user.password_hash = hash_password(payload.new_password)
    user.reset_token = None
    user.reset_token_expires_at = None
    db.query(RefreshToken).filter(RefreshToken.user_id == user.id).update({"revoked": True})
    db.commit()

    log_audit(
        db,
        action="password_reset_completed",
        user=user,
        entity_type="user",
        entity_id=user.id,
        details="Password reset via token",
        ip_address=get_client_ip(request),
        commit=True,
    )
    return {"message": "Password has been reset successfully. You can now sign in."}


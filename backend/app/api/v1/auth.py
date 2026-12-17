from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.audit import record_audit
from app.core.config import settings
from app.core.deps import get_current_user, verify_origin
from app.core.exceptions import ConflictError, UnauthorizedError
from app.core.ratelimit import client_ip, rate_limit
from app.core.security import (
    create_access_token,
    hash_password,
    hash_token,
    new_refresh_token,
    refresh_expiry,
    verify_password,
)
from app.db.session import get_db
from app.models.tenant import School, Tenant
from app.models.user import RefreshToken, User
from app.schemas.auth import (
    ChangePasswordRequest,
    LoginRequest,
    MeResponse,
    RefreshResponse,
    RegisterRequest,
    TokenResponse,
    UserOut,
)
from app.services.onboarding_service import register_tenant

router = APIRouter()
REFRESH_COOKIE = "s360_refresh"


def _user_out(user: User) -> UserOut:
    return UserOut(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        phone=user.phone,
        tenant_id=user.tenant_id,
        school_id=user.school_id,
        branch_id=user.branch_id,
        role_code=user.role_code,
        is_super_admin=user.is_super_admin,
        is_active=user.is_active,
        permissions=sorted(user.permission_codes),
    )


def _set_refresh_cookie(response: Response, raw_token: str) -> None:
    response.set_cookie(
        key=REFRESH_COOKIE,
        value=raw_token,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax",
        max_age=settings.refresh_token_expire_days * 24 * 3600,
        path="/",
    )


def _issue_tokens(db: Session, user: User, request: Request, response: Response) -> TokenResponse:
    access, expires_in = create_access_token(
        user_id=str(user.id),
        tenant_id=str(user.tenant_id) if user.tenant_id else None,
        role=user.role_code,
        is_super_admin=user.is_super_admin,
    )
    raw, token_hash = new_refresh_token()
    db.add(
        RefreshToken(
            user_id=user.id,
            token_hash=token_hash,
            expires_at=refresh_expiry(),
            user_agent=request.headers.get("user-agent", "")[:255],
            ip_address=client_ip(request),
        )
    )
    user.last_login_at = datetime.now(timezone.utc)
    db.flush()
    _set_refresh_cookie(response, raw)
    return TokenResponse(access_token=access, expires_in=expires_in)


@router.post("/register", response_model=TokenResponse, status_code=201)
def register(payload: RegisterRequest, request: Request, response: Response, db: Session = Depends(get_db)):
    rate_limit(f"register:{client_ip(request)}", limit=10, window_seconds=3600)
    tenant, school, branch, year, owner = register_tenant(db, payload)
    record_audit(
        db,
        user=owner,
        action="tenant.register",
        entity_type="tenant",
        entity_id=tenant.id,
        after={"tenant": tenant.name, "school": school.name},
        tenant_id=tenant.id,
        ip_address=client_ip(request),
    )
    tokens = _issue_tokens(db, owner, request, response)
    db.commit()
    db.refresh(owner)
    return tokens


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, request: Request, response: Response, db: Session = Depends(get_db)):
    rate_limit(f"login:{client_ip(request)}:{payload.email.lower()}", limit=15, window_seconds=300)
    user = db.scalar(select(User).where(User.email == payload.email.lower()))
    if user is None:
        raise UnauthorizedError("Invalid email or password", code="invalid_credentials")
    now = datetime.now(timezone.utc)
    if user.locked_until and user.locked_until > now:
        raise UnauthorizedError("Account temporarily locked. Try again later.", code="account_locked")
    if not verify_password(payload.password, user.password_hash):
        user.failed_login_attempts += 1
        if user.failed_login_attempts >= 5:
            from datetime import timedelta

            user.locked_until = now + timedelta(minutes=15)
            user.failed_login_attempts = 0
        db.commit()
        raise UnauthorizedError("Invalid email or password", code="invalid_credentials")
    if not user.is_active:
        raise UnauthorizedError("Account is disabled", code="inactive_user")
    user.failed_login_attempts = 0
    user.locked_until = None
    record_audit(db, user=user, action="auth.login", entity_type="user", entity_id=user.id, ip_address=client_ip(request))
    tokens = _issue_tokens(db, user, request, response)
    db.commit()
    return tokens


@router.post("/refresh", response_model=RefreshResponse)
def refresh(request: Request, response: Response, db: Session = Depends(get_db)):
    verify_origin(request, settings.cors_origins)
    raw = request.cookies.get(REFRESH_COOKIE)
    if not raw:
        raise UnauthorizedError("Missing refresh token", code="missing_refresh_token")
    token = db.scalar(select(RefreshToken).where(RefreshToken.token_hash == hash_token(raw)))
    now = datetime.now(timezone.utc)
    if token is None or token.revoked_at is not None or token.expires_at < now:
        raise UnauthorizedError("Refresh token is invalid or expired", code="invalid_refresh_token")
    user = db.get(User, token.user_id)
    if user is None or not user.is_active:
        raise UnauthorizedError("User is unavailable", code="inactive_user")
    token.revoked_at = now
    access, expires_in = create_access_token(
        user_id=str(user.id),
        tenant_id=str(user.tenant_id) if user.tenant_id else None,
        role=user.role_code,
        is_super_admin=user.is_super_admin,
    )
    new_raw, new_hash = new_refresh_token()
    db.add(
        RefreshToken(
            user_id=user.id,
            token_hash=new_hash,
            expires_at=refresh_expiry(),
            user_agent=request.headers.get("user-agent", "")[:255],
            ip_address=client_ip(request),
        )
    )
    db.commit()
    _set_refresh_cookie(response, new_raw)
    return RefreshResponse(access_token=access, expires_in=expires_in)


@router.post("/logout")
def logout(request: Request, response: Response, db: Session = Depends(get_db)):
    verify_origin(request, settings.cors_origins)
    raw = request.cookies.get(REFRESH_COOKIE)
    if raw:
        token = db.scalar(select(RefreshToken).where(RefreshToken.token_hash == hash_token(raw)))
        if token and token.revoked_at is None:
            token.revoked_at = datetime.now(timezone.utc)
            db.commit()
    response.delete_cookie(REFRESH_COOKIE, path="/")
    return {"message": "Logged out"}


@router.get("/me", response_model=MeResponse)
def me(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    tenant_name = school_name = None
    if user.tenant_id:
        tenant = db.get(Tenant, user.tenant_id)
        tenant_name = tenant.name if tenant else None
    if user.school_id:
        school = db.get(School, user.school_id)
        school_name = school.name if school else None
    return MeResponse(user=_user_out(user), tenant_name=tenant_name, school_name=school_name)


@router.post("/change-password")
def change_password(
    payload: ChangePasswordRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not verify_password(payload.current_password, user.password_hash):
        raise UnauthorizedError("Current password is incorrect", code="invalid_password")
    user.password_hash = hash_password(payload.new_password)
    db.commit()
    return {"message": "Password updated"}

from __future__ import annotations

import uuid
from dataclasses import dataclass, field

from fastapi import Depends, Header, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import ForbiddenError, UnauthorizedError
from app.core.permissions import role_has_permission
from app.core.security import decode_token
from app.db.session import get_db
from app.models.user import User

bearer_scheme = HTTPBearer(auto_error=False)


@dataclass
class TenantScope:
    tenant_id: uuid.UUID | None
    school_id: uuid.UUID | None
    branch_ids: list[uuid.UUID] | None = field(default=None)
    is_super_admin: bool = False

    def assert_tenant(self) -> uuid.UUID:
        if self.tenant_id is None:
            raise ForbiddenError("Tenant context is required. Pass X-Tenant-ID header.", code="tenant_required")
        return self.tenant_id

    def allowed_branches(self) -> list[uuid.UUID] | None:
        return self.branch_ids

    def branch_allowed(self, branch_id: uuid.UUID | None) -> bool:
        if branch_id is None:
            return True
        if self.branch_ids is None:
            return True
        return branch_id in self.branch_ids


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    if credentials is None:
        raise UnauthorizedError()
    try:
        payload = decode_token(credentials.credentials)
    except Exception:
        raise UnauthorizedError("Invalid or expired token", code="invalid_token")
    if payload.get("type") != "access":
        raise UnauthorizedError("Invalid token type", code="invalid_token")
    user_id = payload.get("sub")
    user = db.get(User, uuid.UUID(user_id)) if user_id else None
    if user is None or not user.is_active:
        raise UnauthorizedError("User not found or inactive", code="inactive_user")
    return user


def get_scope(
    user: User = Depends(get_current_user),
    x_tenant_id: str | None = Header(default=None, alias="X-Tenant-ID"),
) -> TenantScope:
    if user.is_super_admin:
        tenant_id = uuid.UUID(x_tenant_id) if x_tenant_id else None
        return TenantScope(tenant_id=tenant_id, school_id=None, branch_ids=None, is_super_admin=True)

    if user.tenant_id is None:
        raise ForbiddenError("User is not attached to a tenant", code="no_tenant")

    if user.branch_id is not None:
        branch_ids: list[uuid.UUID] | None = [user.branch_id]
        if user.branches:
            branch_ids = list({user.branch_id, *[b.id for b in user.branches]})
    elif user.branches:
        branch_ids = [b.id for b in user.branches]
    else:
        branch_ids = None

    return TenantScope(
        tenant_id=user.tenant_id,
        school_id=user.school_id,
        branch_ids=branch_ids,
        is_super_admin=False,
    )


def require_permissions(*permissions: str):
    def dependency(user: User = Depends(get_current_user)) -> User:
        for perm in permissions:
            if not role_has_permission(user.role_code, perm, is_super_admin=user.is_super_admin):
                raise ForbiddenError(f"Missing permission: {perm}", code="missing_permission")
        return user

    return dependency


def require_roles(*roles: str):
    def dependency(user: User = Depends(get_current_user)) -> User:
        if user.is_super_admin:
            return user
        if user.role_code not in roles:
            raise ForbiddenError("Your role is not permitted for this action", code="role_forbidden")
        return user

    return dependency


def verify_origin(request: Request, allowed_origins: list[str]) -> None:
    """CSRF protection for cookie-based endpoints: require a trusted Origin/Referer."""
    origin = request.headers.get("origin") or request.headers.get("referer")
    if not origin:
        raise ForbiddenError("Missing Origin header", code="csrf_origin_missing")
    if not any(origin.startswith(o) for o in allowed_origins):
        raise ForbiddenError("Untrusted origin", code="csrf_origin_invalid")

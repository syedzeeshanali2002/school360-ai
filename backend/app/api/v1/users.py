from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.v1._common import get_branch, scoped_tenant
from app.core.audit import record_audit
from app.core.deps import TenantScope, get_scope, require_permissions
from app.core.exceptions import ConflictError, ForbiddenError, NotFoundError, ValidationAppError
from app.core.security import hash_password
from app.db.session import get_db
from app.models.user import Role, User
from app.schemas.auth import UserCreateRequest, UserOut, UserUpdateRequest

router = APIRouter()


def _out(user: User) -> UserOut:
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


@router.get("/roles")
def list_roles(scope: TenantScope = Depends(get_scope), db: Session = Depends(get_db)):
    roles = db.scalars(select(Role).where(Role.is_system.is_(True)).order_by(Role.name)).all()
    return [{"code": r.code, "name": r.name, "permissions": [p.code for p in r.permissions]} for r in roles]


@router.get("/users", response_model=list[UserOut])
def list_users(
    user: User = Depends(require_permissions("user:read")),
    scope: TenantScope = Depends(get_scope),
    db: Session = Depends(get_db),
):
    tenant_id = scoped_tenant(scope)
    stmt = select(User).where(User.tenant_id == tenant_id).order_by(User.full_name)
    if scope.branch_ids is not None:
        stmt = stmt.where((User.branch_id.in_(scope.branch_ids)) | (User.branch_id.is_(None)))
    return [_out(u) for u in db.scalars(stmt).all()]


@router.post("/users", response_model=UserOut, status_code=201)
def create_user(
    payload: UserCreateRequest,
    actor: User = Depends(require_permissions("user:write")),
    scope: TenantScope = Depends(get_scope),
    db: Session = Depends(get_db),
):
    tenant_id = scoped_tenant(scope)
    if db.scalar(select(User.id).where(User.email == payload.email.lower())):
        raise ConflictError("A user with this email already exists")
    role = db.scalar(select(Role).where(Role.code == payload.role_code))
    if role is None:
        raise ValidationAppError("Invalid role_code")
    if payload.role_code == "super_admin" and not actor.is_super_admin:
        raise ForbiddenError("Only a super admin can create super admin users")
    if payload.branch_id:
        get_branch(db, scope, payload.branch_id)
    new_user = User(
        tenant_id=tenant_id,
        school_id=payload.school_id or scope.school_id,
        branch_id=payload.branch_id,
        role_id=role.id,
        email=payload.email.lower(),
        password_hash=hash_password(payload.password),
        full_name=payload.full_name,
        phone=payload.phone,
        is_active=True,
        is_super_admin=payload.role_code == "super_admin",
    )
    db.add(new_user)
    record_audit(db, user=actor, action="user.create", entity_type="user", entity_id=new_user.id, after={"role": payload.role_code, "email": new_user.email})
    db.commit()
    db.refresh(new_user)
    return _out(new_user)


@router.patch("/users/{user_id}", response_model=UserOut)
def update_user(
    user_id: uuid.UUID,
    payload: UserUpdateRequest,
    actor: User = Depends(require_permissions("user:write")),
    scope: TenantScope = Depends(get_scope),
    db: Session = Depends(get_db),
):
    target = db.get(User, user_id)
    if target is None or target.tenant_id != scoped_tenant(scope):
        raise NotFoundError("User")
    updates = payload.model_dump(exclude_unset=True)
    if "role_code" in updates and updates["role_code"]:
        role = db.scalar(select(Role).where(Role.code == updates["role_code"]))
        if role is None:
            raise ValidationAppError("Invalid role_code")
        if updates["role_code"] == "super_admin" and not actor.is_super_admin:
            raise ForbiddenError("Only a super admin can grant super admin")
        target.role_id = role.id
        target.is_super_admin = updates["role_code"] == "super_admin"
        updates.pop("role_code")
    if "branch_id" in updates and updates["branch_id"]:
        get_branch(db, scope, updates["branch_id"])
    for field, value in updates.items():
        setattr(target, field, value)
    record_audit(db, user=actor, action="user.update", entity_type="user", entity_id=target.id, after=payload.model_dump(exclude_unset=True, mode="json"))
    db.commit()
    db.refresh(target)
    return _out(target)

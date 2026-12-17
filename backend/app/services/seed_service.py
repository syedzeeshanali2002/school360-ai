from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.permissions import ALL_PERMISSIONS, ROLE_LABELS, ROLE_PERMISSIONS
from app.models.enums import RoleCode
from app.models.user import Permission, Role


def ensure_roles(db: Session) -> dict[str, Role]:
    permissions: dict[str, Permission] = {
        p.code: p for p in db.scalars(select(Permission)).all()
    }
    for code in sorted(ALL_PERMISSIONS):
        if code not in permissions:
            perm = Permission(code=code, description=code.replace(":", " ").title())
            db.add(perm)
            permissions[code] = perm
    db.flush()

    roles: dict[str, Role] = {r.code: r for r in db.scalars(select(Role)).all()}
    for code, label in ROLE_LABELS.items():
        role = roles.get(code)
        if role is None:
            role = Role(code=code, name=label, description=f"System role: {label}", is_system=True)
            db.add(role)
            db.flush()
            roles[code] = role
        wanted = ROLE_PERMISSIONS.get(code, set())
        if "*" in wanted:
            target = list(permissions.values())
        else:
            target = [permissions[c] for c in wanted if c in permissions]
        existing = {p.code for p in role.permissions}
        for perm in target:
            if perm.code not in existing:
                role.permissions.append(perm)
    db.flush()
    return roles

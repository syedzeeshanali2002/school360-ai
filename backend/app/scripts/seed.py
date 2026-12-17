"""Seed roles, permissions and an optional super admin.

Usage:
    python -m app.scripts.seed --super-email admin@school360.ai --super-password 'StrongPass123'
"""
from __future__ import annotations

import argparse

from sqlalchemy import select

from app.core.config import settings
from app.core.security import hash_password
from app.db.session import SessionLocal
from app.models.user import Role, User
from app.services.seed_service import ensure_roles


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--super-email", default="superadmin@school360.ai")
    parser.add_argument("--super-password", default="SuperAdmin123!")
    parser.add_argument("--super-name", default="Platform Super Admin")
    args = parser.parse_args()

    if settings.is_production and args.super_password == "SuperAdmin123!":
        raise SystemExit("Refusing to seed default super admin password in production")

    db = SessionLocal()
    try:
        roles = ensure_roles(db)
        existing = db.scalar(select(User).where(User.email == args.super_email.lower()))
        if existing:
            print(f"Super admin already exists: {existing.email}")
        else:
            super_admin = User(
                tenant_id=None,
                role_id=roles["super_admin"].id,
                email=args.super_email.lower(),
                password_hash=hash_password(args.super_password),
                full_name=args.super_name,
                is_active=True,
                is_super_admin=True,
            )
            db.add(super_admin)
            print(f"Created super admin: {args.super_email}")
        db.commit()
        print("Roles and permissions ensured.")
    finally:
        db.close()


if __name__ == "__main__":
    main()

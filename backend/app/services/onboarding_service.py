from __future__ import annotations

import re
import secrets
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError
from app.core.security import hash_password
from app.models.enums import RoleCode
from app.models.fee import FeeComponent
from app.models.finance import ExpenseCategory, IncomeCategory
from app.models.tenant import AcademicYear, Branch, School, SchoolClass, Tenant
from app.models.user import User
from app.services import notification_service, seed_service
from app.schemas.auth import RegisterRequest

DEFAULT_FEE_COMPONENTS = [
    ("Tuition Fee", "TUITION"),
    ("Admission Fee", "ADMISSION"),
    ("Registration Fee", "REGISTRATION"),
    ("Transportation Fee", "TRANSPORT"),
    ("Examination Fee", "EXAM"),
    ("Activity Fee", "ACTIVITY"),
    ("Library Fee", "LIBRARY"),
    ("Laboratory Fee", "LAB"),
    ("Other Charges", "OTHER"),
]

DEFAULT_INCOME = [
    ("Admission Revenue", "ADMISSION"),
    ("Transportation Revenue", "TRANSPORT"),
    ("Donations", "DONATION"),
    ("Grants", "GRANT"),
    ("Other Income", "OTHER"),
]

DEFAULT_EXPENSE = [
    ("Staff Salaries", "SALARIES"),
    ("Infrastructure", "INFRA"),
    ("Electricity", "ELECTRICITY"),
    ("Water", "WATER"),
    ("Transportation", "TRANSPORT"),
    ("Maintenance", "MAINTENANCE"),
    ("Marketing", "MARKETING"),
    ("Stationery", "STATIONERY"),
    ("Events", "EVENTS"),
    ("Other Expenses", "OTHER"),
]


def slugify(value: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
    return slug[:60] or "tenant"


def _unique_slug(db: Session, base: str) -> str:
    slug = base
    while db.scalar(select(Tenant.id).where(Tenant.slug == slug)):
        slug = f"{base}-{secrets.token_hex(2)}"
    return slug


def _current_academic_year(today: date | None = None) -> tuple[str, date, date]:
    today = today or date.today()
    start_year = today.year if today.month >= 4 else today.year - 1
    return f"{start_year}-{start_year + 1}", date(start_year, 4, 1), date(start_year + 1, 3, 31)


def register_tenant(db: Session, payload: RegisterRequest) -> tuple[Tenant, School, Branch, AcademicYear, User]:
    if db.scalar(select(User.id).where(User.email == payload.email.lower())):
        raise ConflictError("An account with this email already exists")

    roles = seed_service.ensure_roles(db)
    tenant = Tenant(
        name=payload.tenant_name,
        slug=_unique_slug(db, slugify(payload.tenant_name)),
        status="trial",
        plan="starter",
        timezone=payload.timezone,
        currency=payload.currency,
        owner_name=payload.owner_full_name,
        contact_email=payload.email.lower(),
        contact_phone=payload.phone,
        settings={},
    )
    db.add(tenant)
    db.flush()

    school = School(
        tenant_id=tenant.id,
        name=payload.school_name,
        code="MAIN",
        phone=payload.phone,
        email=payload.email.lower(),
        timezone=payload.timezone,
        currency=payload.currency,
    )
    db.add(school)
    db.flush()

    branch = Branch(
        tenant_id=tenant.id,
        school_id=school.id,
        name="Main Campus",
        code="MAIN",
        phone=payload.phone,
    )
    db.add(branch)
    db.flush()

    year_name, start, end = _current_academic_year()
    year = AcademicYear(
        tenant_id=tenant.id,
        school_id=school.id,
        name=year_name,
        start_date=start,
        end_date=end,
        is_current=True,
    )
    db.add(year)
    db.flush()

    for name, code in DEFAULT_FEE_COMPONENTS:
        db.add(FeeComponent(tenant_id=tenant.id, school_id=school.id, name=name, code=code))
    for name, code in DEFAULT_INCOME:
        db.add(
            IncomeCategory(tenant_id=tenant.id, school_id=school.id, name=name, code=code, is_system=True)
        )
    for name, code in DEFAULT_EXPENSE:
        db.add(
            ExpenseCategory(tenant_id=tenant.id, school_id=school.id, name=name, code=code, is_system=True)
        )

    owner = User(
        tenant_id=tenant.id,
        school_id=school.id,
        branch_id=branch.id,
        role_id=roles[RoleCode.SCHOOL_OWNER].id,
        email=payload.email.lower(),
        password_hash=hash_password(payload.password),
        full_name=payload.owner_full_name,
        phone=payload.phone,
        is_active=True,
        is_super_admin=False,
    )
    db.add(owner)
    db.flush()

    notification_service.ensure_school_defaults(db, tenant_id=tenant.id, school_id=school.id)
    db.flush()
    return tenant, school, branch, year, owner


def add_school_with_defaults(
    db: Session, *, tenant_id: str, name: str, code: str, timezone: str = "Asia/Kolkata", currency: str = "INR"
) -> School:
    import uuid as _uuid

    school = School(
        tenant_id=_uuid.UUID(tenant_id),
        name=name,
        code=code,
        timezone=timezone,
        currency=currency,
    )
    db.add(school)
    db.flush()
    branch = Branch(tenant_id=school.tenant_id, school_id=school.id, name="Main Campus", code="MAIN")
    db.add(branch)
    year_name, start, end = _current_academic_year()
    db.add(
        AcademicYear(
            tenant_id=school.tenant_id,
            school_id=school.id,
            name=year_name,
            start_date=start,
            end_date=end,
            is_current=True,
        )
    )
    db.flush()
    for component_name, component_code in DEFAULT_FEE_COMPONENTS:
        db.add(
            FeeComponent(
                tenant_id=school.tenant_id, school_id=school.id, name=component_name, code=component_code
            )
        )
    for cat_name, cat_code in DEFAULT_INCOME:
        db.add(
            IncomeCategory(tenant_id=school.tenant_id, school_id=school.id, name=cat_name, code=cat_code, is_system=True)
        )
    for cat_name, cat_code in DEFAULT_EXPENSE:
        db.add(
            ExpenseCategory(tenant_id=school.tenant_id, school_id=school.id, name=cat_name, code=cat_code, is_system=True)
        )
    notification_service.ensure_school_defaults(db, tenant_id=school.tenant_id, school_id=school.id)
    db.flush()
    return school

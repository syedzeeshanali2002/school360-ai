from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.v1._common import apply_branch_scope, get_branch, get_school, scoped_tenant
from app.core.audit import record_audit
from app.core.deps import TenantScope, get_scope, require_permissions
from app.core.exceptions import ConflictError, NotFoundError
from app.db.session import get_db
from app.models.tenant import AcademicYear, Branch, School, SchoolClass
from app.models.user import User
from app.schemas.common import Message
from app.schemas.school import (
    AcademicYearCreate,
    AcademicYearOut,
    BranchCreate,
    BranchOut,
    BranchUpdate,
    ClassCreate,
    ClassOut,
    SchoolCreate,
    SchoolOut,
    SchoolUpdate,
)
from app.services.onboarding_service import add_school_with_defaults

router = APIRouter()


@router.get("/schools", response_model=list[SchoolOut])
def list_schools(scope: TenantScope = Depends(get_scope), db: Session = Depends(get_db)):
    tenant_id = scoped_tenant(scope)
    stmt = select(School).where(School.tenant_id == tenant_id).order_by(School.name)
    if scope.school_id and scope.branch_ids is not None:
        stmt = stmt.where(School.id == scope.school_id)
    return db.scalars(stmt).all()


@router.post("/schools", response_model=SchoolOut, status_code=201)
def create_school(
    payload: SchoolCreate,
    user: User = Depends(require_permissions("school:write")),
    scope: TenantScope = Depends(get_scope),
    db: Session = Depends(get_db),
):
    tenant_id = scoped_tenant(scope)
    if db.scalar(select(School.id).where(School.tenant_id == tenant_id, School.code == payload.code)):
        raise ConflictError("A school with this code already exists")
    school = School(
        tenant_id=tenant_id,
        name=payload.name,
        code=payload.code,
        address=payload.address,
        city=payload.city,
        state=payload.state,
        pincode=payload.pincode,
        phone=payload.phone,
        email=payload.email,
        timezone=payload.timezone,
        currency=payload.currency,
    )
    db.add(school)
    db.flush()
    add_school_with_defaults(
        db,
        tenant_id=str(tenant_id),
        name=payload.name,
        code=payload.code,
        timezone=payload.timezone,
        currency=payload.currency,
    )
    record_audit(db, user=user, action="school.create", entity_type="school", entity_id=school.id, after={"name": school.name})
    db.commit()
    db.refresh(school)
    return school


@router.get("/schools/{school_id}", response_model=SchoolOut)
def get_school_detail(school_id: uuid.UUID, scope: TenantScope = Depends(get_scope), db: Session = Depends(get_db)):
    return get_school(db, scope, school_id)


@router.patch("/schools/{school_id}", response_model=SchoolOut)
def update_school(
    school_id: uuid.UUID,
    payload: SchoolUpdate,
    user: User = Depends(require_permissions("school:write")),
    scope: TenantScope = Depends(get_scope),
    db: Session = Depends(get_db),
):
    school = get_school(db, scope, school_id)
    before = {"name": school.name, "is_active": school.is_active}
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(school, field, value)
    record_audit(db, user=user, action="school.update", entity_type="school", entity_id=school.id, before=before, after=payload.model_dump(exclude_unset=True))
    db.commit()
    db.refresh(school)
    return school


@router.get("/branches", response_model=list[BranchOut])
def list_branches(
    school_id: uuid.UUID | None = None,
    scope: TenantScope = Depends(get_scope),
    db: Session = Depends(get_db),
):
    tenant_id = scoped_tenant(scope)
    stmt = select(Branch).where(Branch.tenant_id == tenant_id).order_by(Branch.name)
    if school_id:
        get_school(db, scope, school_id)
        stmt = stmt.where(Branch.school_id == school_id)
    stmt = apply_branch_scope(stmt, scope, Branch.id)
    return db.scalars(stmt).all()


@router.post("/branches", response_model=BranchOut, status_code=201)
def create_branch(
    payload: BranchCreate,
    user: User = Depends(require_permissions("branch:write")),
    scope: TenantScope = Depends(get_scope),
    db: Session = Depends(get_db),
):
    tenant_id = scoped_tenant(scope)
    get_school(db, scope, payload.school_id)
    if scope.branch_ids is not None:
        from app.core.exceptions import ForbiddenError

        raise ForbiddenError("Branch-scoped users cannot create branches")
    if db.scalar(select(Branch.id).where(Branch.school_id == payload.school_id, Branch.code == payload.code)):
        raise ConflictError("A branch with this code already exists in this school")
    branch = Branch(
        tenant_id=tenant_id,
        school_id=payload.school_id,
        name=payload.name,
        code=payload.code,
        address=payload.address,
        phone=payload.phone,
    )
    db.add(branch)
    record_audit(db, user=user, action="branch.create", entity_type="branch", entity_id=branch.id, after={"name": branch.name})
    db.commit()
    db.refresh(branch)
    return branch


@router.patch("/branches/{branch_id}", response_model=BranchOut)
def update_branch(
    branch_id: uuid.UUID,
    payload: BranchUpdate,
    user: User = Depends(require_permissions("branch:write")),
    scope: TenantScope = Depends(get_scope),
    db: Session = Depends(get_db),
):
    branch = get_branch(db, scope, branch_id)
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(branch, field, value)
    record_audit(db, user=user, action="branch.update", entity_type="branch", entity_id=branch.id, after=payload.model_dump(exclude_unset=True))
    db.commit()
    db.refresh(branch)
    return branch


@router.get("/academic-years", response_model=list[AcademicYearOut])
def list_academic_years(
    school_id: uuid.UUID | None = None,
    scope: TenantScope = Depends(get_scope),
    db: Session = Depends(get_db),
):
    tenant_id = scoped_tenant(scope)
    stmt = select(AcademicYear).where(AcademicYear.tenant_id == tenant_id).order_by(AcademicYear.start_date.desc())
    if school_id:
        get_school(db, scope, school_id)
        stmt = stmt.where(AcademicYear.school_id == school_id)
    return db.scalars(stmt).all()


@router.post("/academic-years", response_model=AcademicYearOut, status_code=201)
def create_academic_year(
    payload: AcademicYearCreate,
    user: User = Depends(require_permissions("academic_year:write")),
    scope: TenantScope = Depends(get_scope),
    db: Session = Depends(get_db),
):
    tenant_id = scoped_tenant(scope)
    get_school(db, scope, payload.school_id)
    if payload.end_date <= payload.start_date:
        raise ConflictError("End date must be after start date")
    year = AcademicYear(
        tenant_id=tenant_id,
        school_id=payload.school_id,
        name=payload.name,
        start_date=payload.start_date,
        end_date=payload.end_date,
        is_current=payload.is_current,
    )
    if payload.is_current:
        db.query(AcademicYear).filter(AcademicYear.school_id == payload.school_id).update({"is_current": False})
    db.add(year)
    record_audit(db, user=user, action="academic_year.create", entity_type="academic_year", entity_id=year.id, after={"name": year.name})
    db.commit()
    db.refresh(year)
    return year


@router.get("/classes", response_model=list[ClassOut])
def list_classes(
    school_id: uuid.UUID | None = None,
    branch_id: uuid.UUID | None = None,
    academic_year_id: uuid.UUID | None = None,
    scope: TenantScope = Depends(get_scope),
    db: Session = Depends(get_db),
):
    tenant_id = scoped_tenant(scope)
    stmt = select(SchoolClass).where(SchoolClass.tenant_id == tenant_id).order_by(SchoolClass.name, SchoolClass.section)
    if school_id:
        stmt = stmt.where(SchoolClass.school_id == school_id)
    if branch_id:
        stmt = stmt.where(SchoolClass.branch_id == branch_id)
    if academic_year_id:
        stmt = stmt.where(SchoolClass.academic_year_id == academic_year_id)
    stmt = apply_branch_scope(stmt, scope, SchoolClass.branch_id)
    return db.scalars(stmt).all()


@router.post("/classes", response_model=ClassOut, status_code=201)
def create_class(
    payload: ClassCreate,
    user: User = Depends(require_permissions("class:write")),
    scope: TenantScope = Depends(get_scope),
    db: Session = Depends(get_db),
):
    tenant_id = scoped_tenant(scope)
    get_school(db, scope, payload.school_id)
    get_branch(db, scope, payload.branch_id)
    school_class = SchoolClass(
        tenant_id=tenant_id,
        school_id=payload.school_id,
        branch_id=payload.branch_id,
        academic_year_id=payload.academic_year_id,
        name=payload.name,
        section=payload.section,
        grade_level=payload.grade_level,
        capacity=payload.capacity,
    )
    db.add(school_class)
    record_audit(db, user=user, action="class.create", entity_type="school_class", entity_id=school_class.id, after={"name": payload.name})
    db.commit()
    db.refresh(school_class)
    return school_class

from __future__ import annotations

import uuid
from datetime import date

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.api.v1._common import apply_branch_scope, get_branch, get_school, scoped_tenant
from app.core.audit import record_audit
from app.core.deps import TenantScope, get_current_user, get_scope, require_permissions
from app.core.exceptions import ConflictError, ForbiddenError, NotFoundError
from app.db.session import get_db
from app.models.notification import NotificationPreference
from app.models.student import Parent, Student, student_parents
from app.models.user import User
from app.schemas.common import Paginated
from app.schemas.student import (
    ParentCreate,
    ParentOut,
    StudentCreate,
    StudentLedger,
    StudentOut,
    StudentUpdate,
)
from app.services import fee_service

router = APIRouter()


def _parent_ids_for_user(db: Session, user: User) -> list[uuid.UUID]:
    return list(db.scalars(select(Parent.id).where(Parent.user_id == user.id)).all())


def assert_student_access(db: Session, *, student: Student, user: User) -> None:
    if user.is_super_admin:
        return
    if user.role_code == "parent":
        parent_ids = _parent_ids_for_user(db, user)
        if not parent_ids:
            raise ForbiddenError("No parent profile linked to this account")
        linked = db.scalar(
            select(student_parents.c.student_id).where(
                student_parents.c.student_id == student.id,
                student_parents.c.parent_id.in_(parent_ids),
            )
        )
        if linked is None:
            raise ForbiddenError("You can only access your own children's records")
        return
    if student.tenant_id != user.tenant_id:
        raise NotFoundError("Student")


def _student_out(student: Student, db: Session | None = None) -> StudentOut:
    out = StudentOut.model_validate(student)
    if db is None:
        out.parents = [ParentOut.model_validate(p) for p in student.parents]
        return out
    rows = db.execute(
        select(Parent, student_parents.c.relationship, student_parents.c.is_primary)
        .join(student_parents, student_parents.c.parent_id == Parent.id)
        .where(student_parents.c.student_id == student.id)
        .order_by(student_parents.c.is_primary.desc(), Parent.full_name)
    ).all()
    parents: list[ParentOut] = []
    for parent, relationship, is_primary in rows:
        parent_out = ParentOut.model_validate(parent)
        parent_out.relationship = relationship
        parent_out.is_primary = bool(is_primary)
        parents.append(parent_out)
    out.parents = parents
    return out


@router.get("/students", response_model=Paginated[StudentOut])
def list_students(
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=200),
    search: str | None = None,
    school_id: uuid.UUID | None = None,
    branch_id: uuid.UUID | None = None,
    class_id: uuid.UUID | None = None,
    status: str | None = None,
    user: User = Depends(get_current_user),
    scope: TenantScope = Depends(get_scope),
    db: Session = Depends(get_db),
):
    tenant_id = scoped_tenant(scope)
    stmt = select(Student).where(Student.tenant_id == tenant_id)
    count_stmt = select(func.count(Student.id)).where(Student.tenant_id == tenant_id)
    if user.role_code == "parent":
        parent_ids = _parent_ids_for_user(db, user)
        child_ids = select(student_parents.c.student_id).where(student_parents.c.parent_id.in_(parent_ids))
        stmt = stmt.where(Student.id.in_(child_ids))
        count_stmt = count_stmt.where(Student.id.in_(child_ids))
    if school_id:
        stmt = stmt.where(Student.school_id == school_id)
        count_stmt = count_stmt.where(Student.school_id == school_id)
    if branch_id:
        get_branch(db, scope, branch_id)
        stmt = stmt.where(Student.branch_id == branch_id)
        count_stmt = count_stmt.where(Student.branch_id == branch_id)
    if class_id:
        stmt = stmt.where(Student.class_id == class_id)
        count_stmt = count_stmt.where(Student.class_id == class_id)
    if status:
        stmt = stmt.where(Student.status == status)
        count_stmt = count_stmt.where(Student.status == status)
    if search:
        term = f"%{search.strip()}%"
        condition = or_(
            Student.first_name.ilike(term),
            Student.last_name.ilike(term),
            Student.admission_no.ilike(term),
        )
        stmt = stmt.where(condition)
        count_stmt = count_stmt.where(condition)
    stmt = apply_branch_scope(stmt, scope, Student.branch_id)
    count_stmt = apply_branch_scope(count_stmt, scope, Student.branch_id)

    total = int(db.scalar(count_stmt) or 0)
    students = db.scalars(
        stmt.order_by(Student.first_name, Student.last_name).offset((page - 1) * page_size).limit(page_size)
    ).all()
    return Paginated(
        items=[_student_out(s, db) for s in students],
        total=total,
        page=page,
        page_size=page_size,
        pages=max(1, (total + page_size - 1) // page_size),
    )


@router.post("/students", response_model=StudentOut, status_code=201)
def create_student(
    payload: StudentCreate,
    user: User = Depends(require_permissions("student:write")),
    scope: TenantScope = Depends(get_scope),
    db: Session = Depends(get_db),
):
    tenant_id = scoped_tenant(scope)
    get_school(db, scope, payload.school_id)
    get_branch(db, scope, payload.branch_id)
    if db.scalar(
        select(Student.id).where(Student.school_id == payload.school_id, Student.admission_no == payload.admission_no)
    ):
        raise ConflictError("Admission number already exists for this school")

    student = Student(
        tenant_id=tenant_id,
        school_id=payload.school_id,
        branch_id=payload.branch_id,
        class_id=payload.class_id,
        admission_no=payload.admission_no,
        first_name=payload.first_name,
        last_name=payload.last_name,
        date_of_birth=payload.date_of_birth,
        gender=payload.gender,
        category=payload.category,
        status=payload.status,
        enrollment_date=payload.enrollment_date or date.today(),
        address=payload.address,
        notes=payload.notes,
    )
    db.add(student)
    db.flush()

    for index, parent_payload in enumerate(payload.parents):
        parent = None
        if parent_payload.phone:
            parent = db.scalar(
                select(Parent).where(Parent.tenant_id == tenant_id, Parent.phone == parent_payload.phone)
            )
        if parent is None:
            parent = Parent(
                tenant_id=tenant_id,
                full_name=parent_payload.full_name,
                email=parent_payload.email,
                phone=parent_payload.phone,
                secondary_phone=parent_payload.secondary_phone,
                occupation=parent_payload.occupation,
                address=parent_payload.address,
            )
            db.add(parent)
            db.flush()
            db.add(
                NotificationPreference(
                    tenant_id=tenant_id,
                    parent_id=parent.id,
                    whatsapp_opted_in=parent_payload.whatsapp_opted_in,
                    email_opted_in=False,
                )
            )
        db.execute(
            student_parents.insert().values(
                student_id=student.id,
                parent_id=parent.id,
                relationship="guardian",
                is_primary=index == 0,
            )
        )
    record_audit(db, user=user, action="student.create", entity_type="student", entity_id=student.id, after={"admission_no": student.admission_no})
    db.commit()
    student = db.scalar(select(Student).where(Student.id == student.id))
    return _student_out(student, db)


@router.get("/students/{student_id}", response_model=StudentOut)
def get_student(
    student_id: uuid.UUID,
    user: User = Depends(get_current_user),
    scope: TenantScope = Depends(get_scope),
    db: Session = Depends(get_db),
):
    student = db.get(Student, student_id)
    if student is None:
        raise NotFoundError("Student")
    assert_student_access(db, student=student, user=user)
    if not user.is_super_admin and student.tenant_id != scoped_tenant(scope):
        raise NotFoundError("Student")
    return _student_out(student, db)


@router.patch("/students/{student_id}", response_model=StudentOut)
def update_student(
    student_id: uuid.UUID,
    payload: StudentUpdate,
    user: User = Depends(require_permissions("student:write")),
    scope: TenantScope = Depends(get_scope),
    db: Session = Depends(get_db),
):
    student = db.get(Student, student_id)
    if student is None or student.tenant_id != scoped_tenant(scope):
        raise NotFoundError("Student")
    before = {"class_id": str(student.class_id) if student.class_id else None, "status": student.status}
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(student, field, value)
    record_audit(db, user=user, action="student.update", entity_type="student", entity_id=student.id, before=before, after=payload.model_dump(exclude_unset=True))
    db.commit()
    db.refresh(student)
    return _student_out(student, db)


@router.get("/students/{student_id}/ledger", response_model=StudentLedger)
def student_ledger(
    student_id: uuid.UUID,
    academic_year_id: uuid.UUID | None = None,
    user: User = Depends(get_current_user),
    scope: TenantScope = Depends(get_scope),
    db: Session = Depends(get_db),
):
    student = db.get(Student, student_id)
    if student is None:
        raise NotFoundError("Student")
    assert_student_access(db, student=student, user=user)
    if not user.is_super_admin and student.tenant_id != scoped_tenant(scope):
        raise NotFoundError("Student")
    fee_service.mark_overdue_installments(db, student.tenant_id)
    db.commit()
    return fee_service.build_ledger(db, student=student, academic_year_id=academic_year_id)


@router.get("/parents", response_model=list[ParentOut])
def list_parents(
    search: str | None = None,
    scope: TenantScope = Depends(get_scope),
    db: Session = Depends(get_db),
):
    tenant_id = scoped_tenant(scope)
    stmt = select(Parent).where(Parent.tenant_id == tenant_id).order_by(Parent.full_name)
    if search:
        term = f"%{search.strip()}%"
        stmt = stmt.where(or_(Parent.full_name.ilike(term), Parent.phone.ilike(term), Parent.email.ilike(term)))
    return db.scalars(stmt.limit(100)).all()


@router.post("/parents", response_model=ParentOut, status_code=201)
def create_parent(
    payload: ParentCreate,
    user: User = Depends(require_permissions("parent:write")),
    scope: TenantScope = Depends(get_scope),
    db: Session = Depends(get_db),
):
    tenant_id = scoped_tenant(scope)
    parent = Parent(
        tenant_id=tenant_id,
        full_name=payload.full_name,
        email=payload.email,
        phone=payload.phone,
        secondary_phone=payload.secondary_phone,
        occupation=payload.occupation,
        address=payload.address,
    )
    db.add(parent)
    db.flush()
    db.add(
        NotificationPreference(
            tenant_id=tenant_id,
            parent_id=parent.id,
            whatsapp_opted_in=payload.whatsapp_opted_in,
        )
    )
    record_audit(db, user=user, action="parent.create", entity_type="parent", entity_id=parent.id, after={"name": parent.full_name})
    db.commit()
    db.refresh(parent)
    return parent

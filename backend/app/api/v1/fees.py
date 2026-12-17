from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.v1._common import get_branch, get_school, scoped_tenant
from app.core.audit import record_audit
from app.core.deps import TenantScope, get_scope, require_permissions
from app.core.exceptions import ConflictError, NotFoundError, ValidationAppError
from app.db.session import get_db
from app.models.fee import (
    FeeAdjustment,
    FeeComponent,
    FeeInstallment,
    FeeStructure,
    FeeStructureInstallment,
    FeeStructureItem,
    StudentFeeAssignment,
)
from app.models.student import Student
from app.models.user import User
from app.schemas.common import Paginated
from app.schemas.fee import (
    FeeAdjustmentCreate,
    FeeAssignmentCreate,
    FeeAssignmentOut,
    FeeComponentCreate,
    FeeComponentOut,
    FeeStructureCreate,
    FeeStructureOut,
)
from app.services import fee_service
from app.utils.money import as_str, money

router = APIRouter()


def _structure_out(structure: FeeStructure) -> FeeStructureOut:
    return FeeStructureOut(
        id=structure.id,
        tenant_id=structure.tenant_id,
        school_id=structure.school_id,
        branch_id=structure.branch_id,
        academic_year_id=structure.academic_year_id,
        class_id=structure.class_id,
        name=structure.name,
        student_category=structure.student_category,
        payment_schedule=structure.payment_schedule,
        status=structure.status,
        is_active=structure.is_active,
        notes=structure.notes,
        items=[
            {
                "id": item.id,
                "fee_component_id": item.fee_component_id,
                "amount": as_str(item.amount),
                "is_optional": item.is_optional,
            }
            for item in structure.items
        ],
        installments=[
            {
                "id": inst.id,
                "sequence": inst.sequence,
                "name": inst.name,
                "due_date": inst.due_date,
                "amount": as_str(inst.amount),
            }
            for inst in structure.installments
        ],
        total_amount=money(structure.total_amount),
    )


@router.get("/fee-components", response_model=list[FeeComponentOut])
def list_fee_components(
    school_id: uuid.UUID | None = None,
    scope: TenantScope = Depends(get_scope),
    db: Session = Depends(get_db),
):
    tenant_id = scoped_tenant(scope)
    stmt = select(FeeComponent).where(FeeComponent.tenant_id == tenant_id).order_by(FeeComponent.name)
    if school_id:
        stmt = stmt.where(FeeComponent.school_id == school_id)
    return db.scalars(stmt).all()


@router.post("/fee-components", response_model=FeeComponentOut, status_code=201)
def create_fee_component(
    payload: FeeComponentCreate,
    user: User = Depends(require_permissions("fee:write")),
    scope: TenantScope = Depends(get_scope),
    db: Session = Depends(get_db),
):
    tenant_id = scoped_tenant(scope)
    get_school(db, scope, payload.school_id)
    if db.scalar(
        select(FeeComponent.id).where(
            FeeComponent.school_id == payload.school_id, FeeComponent.code == payload.code
        )
    ):
        raise ConflictError("Fee component code already exists")
    component = FeeComponent(
        tenant_id=tenant_id,
        school_id=payload.school_id,
        name=payload.name,
        code=payload.code,
        is_recurring=payload.is_recurring,
    )
    db.add(component)
    record_audit(db, user=user, action="fee_component.create", entity_type="fee_component", entity_id=component.id)
    db.commit()
    db.refresh(component)
    return component


@router.get("/fee-structures", response_model=list[FeeStructureOut])
def list_fee_structures(
    school_id: uuid.UUID | None = None,
    branch_id: uuid.UUID | None = None,
    academic_year_id: uuid.UUID | None = None,
    class_id: uuid.UUID | None = None,
    is_active: bool | None = None,
    scope: TenantScope = Depends(get_scope),
    db: Session = Depends(get_db),
):
    tenant_id = scoped_tenant(scope)
    stmt = select(FeeStructure).where(FeeStructure.tenant_id == tenant_id).order_by(FeeStructure.created_at.desc())
    if school_id:
        stmt = stmt.where(FeeStructure.school_id == school_id)
    if branch_id:
        stmt = stmt.where(FeeStructure.branch_id == branch_id)
    if academic_year_id:
        stmt = stmt.where(FeeStructure.academic_year_id == academic_year_id)
    if class_id:
        stmt = stmt.where(FeeStructure.class_id == class_id)
    if is_active is not None:
        stmt = stmt.where(FeeStructure.is_active.is_(is_active))
    return [_structure_out(s) for s in db.scalars(stmt).all()]


@router.post("/fee-structures", response_model=FeeStructureOut, status_code=201)
def create_fee_structure(
    payload: FeeStructureCreate,
    user: User = Depends(require_permissions("fee:write")),
    scope: TenantScope = Depends(get_scope),
    db: Session = Depends(get_db),
):
    tenant_id = scoped_tenant(scope)
    get_school(db, scope, payload.school_id)
    get_branch(db, scope, payload.branch_id)
    try:
        payload.validate_totals()
    except ValueError as exc:
        raise ValidationAppError(str(exc))

    component_ids = {item.fee_component_id for item in payload.items}
    valid_components = set(
        db.scalars(
            select(FeeComponent.id).where(
                FeeComponent.tenant_id == tenant_id, FeeComponent.id.in_(component_ids)
            )
        ).all()
    )
    if valid_components != component_ids:
        raise ValidationAppError("One or more fee components are invalid for this tenant")

    structure = FeeStructure(
        tenant_id=tenant_id,
        school_id=payload.school_id,
        branch_id=payload.branch_id,
        academic_year_id=payload.academic_year_id,
        class_id=payload.class_id,
        name=payload.name,
        student_category=payload.student_category,
        payment_schedule=payload.payment_schedule,
        notes=payload.notes,
        status="active",
        is_active=True,
    )
    db.add(structure)
    db.flush()
    for item in payload.items:
        db.add(
            FeeStructureItem(
                tenant_id=tenant_id,
                fee_structure_id=structure.id,
                fee_component_id=item.fee_component_id,
                amount=money(item.amount),
                is_optional=item.is_optional,
            )
        )
    for inst in payload.installments:
        db.add(
            FeeStructureInstallment(
                tenant_id=tenant_id,
                fee_structure_id=structure.id,
                sequence=inst.sequence,
                name=inst.name,
                due_date=inst.due_date,
                amount=money(inst.amount),
            )
        )
    record_audit(db, user=user, action="fee_structure.create", entity_type="fee_structure", entity_id=structure.id, after={"name": structure.name})
    db.commit()
    db.refresh(structure)
    return _structure_out(structure)


@router.get("/fee-structures/{structure_id}", response_model=FeeStructureOut)
def get_fee_structure(
    structure_id: uuid.UUID, scope: TenantScope = Depends(get_scope), db: Session = Depends(get_db)
):
    structure = db.get(FeeStructure, structure_id)
    if structure is None or structure.tenant_id != scoped_tenant(scope):
        raise NotFoundError("Fee structure")
    return _structure_out(structure)


@router.patch("/fee-structures/{structure_id}/deactivate", response_model=FeeStructureOut)
def deactivate_fee_structure(
    structure_id: uuid.UUID,
    user: User = Depends(require_permissions("fee:write")),
    scope: TenantScope = Depends(get_scope),
    db: Session = Depends(get_db),
):
    structure = db.get(FeeStructure, structure_id)
    if structure is None or structure.tenant_id != scoped_tenant(scope):
        raise NotFoundError("Fee structure")
    structure.is_active = False
    structure.status = "inactive"
    record_audit(db, user=user, action="fee_structure.deactivate", entity_type="fee_structure", entity_id=structure.id)
    db.commit()
    db.refresh(structure)
    return _structure_out(structure)


@router.post("/fee-assignments", response_model=FeeAssignmentOut, status_code=201)
def assign_fee(
    payload: FeeAssignmentCreate,
    user: User = Depends(require_permissions("fee:write")),
    scope: TenantScope = Depends(get_scope),
    db: Session = Depends(get_db),
):
    tenant_id = scoped_tenant(scope)
    student = db.get(Student, payload.student_id)
    if student is None or student.tenant_id != tenant_id:
        raise NotFoundError("Student")
    structure = db.get(FeeStructure, payload.fee_structure_id)
    if structure is None or structure.tenant_id != tenant_id or not structure.is_active:
        raise NotFoundError("Fee structure")
    assignment = fee_service.assign_fee_structure(
        db,
        student=student,
        structure=structure,
        negotiated_total=payload.negotiated_total,
        created_by=user.id,
    )
    record_audit(
        db,
        user=user,
        action="fee.assign",
        entity_type="student_fee_assignment",
        entity_id=assignment.id,
        after={
            "negotiated_total": assignment.structure_snapshot["negotiated_total"],
            "discount_amount": assignment.structure_snapshot["discount_amount"],
        },
    )
    db.commit()
    db.refresh(assignment)
    return assignment


@router.get("/fee-assignments", response_model=list[FeeAssignmentOut])
def list_assignments(
    student_id: uuid.UUID | None = None,
    academic_year_id: uuid.UUID | None = None,
    branch_id: uuid.UUID | None = None,
    scope: TenantScope = Depends(get_scope),
    db: Session = Depends(get_db),
):
    tenant_id = scoped_tenant(scope)
    stmt = select(StudentFeeAssignment).where(StudentFeeAssignment.tenant_id == tenant_id)
    if student_id:
        stmt = stmt.where(StudentFeeAssignment.student_id == student_id)
    if academic_year_id:
        stmt = stmt.where(StudentFeeAssignment.academic_year_id == academic_year_id)
    if branch_id:
        stmt = stmt.where(StudentFeeAssignment.branch_id == branch_id)
    return db.scalars(stmt.order_by(StudentFeeAssignment.created_at.desc()).limit(500)).all()


@router.get("/fee-installments")
def list_installments(
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    student_id: uuid.UUID | None = None,
    branch_id: uuid.UUID | None = None,
    status: str | None = None,
    academic_year_id: uuid.UUID | None = None,
    due_before: date | None = None,
    due_after: date | None = None,
    overdue_only: bool = False,
    scope: TenantScope = Depends(get_scope),
    db: Session = Depends(get_db),
):
    tenant_id = scoped_tenant(scope)
    stmt = select(FeeInstallment).where(FeeInstallment.tenant_id == tenant_id)
    count_stmt = select(func.count(FeeInstallment.id)).where(FeeInstallment.tenant_id == tenant_id)
    if student_id:
        stmt = stmt.where(FeeInstallment.student_id == student_id)
        count_stmt = count_stmt.where(FeeInstallment.student_id == student_id)
    if branch_id:
        stmt = stmt.where(
            FeeInstallment.assignment_id.in_(
                select(StudentFeeAssignment.id).where(StudentFeeAssignment.branch_id == branch_id)
            )
        )
        count_stmt = count_stmt.where(
            FeeInstallment.assignment_id.in_(
                select(StudentFeeAssignment.id).where(StudentFeeAssignment.branch_id == branch_id)
            )
        )
    if status:
        stmt = stmt.where(FeeInstallment.status == status)
        count_stmt = count_stmt.where(FeeInstallment.status == status)
    if academic_year_id:
        ids = select(StudentFeeAssignment.id).where(StudentFeeAssignment.academic_year_id == academic_year_id)
        stmt = stmt.where(FeeInstallment.assignment_id.in_(ids))
        count_stmt = count_stmt.where(FeeInstallment.assignment_id.in_(ids))
    if due_before:
        stmt = stmt.where(FeeInstallment.due_date <= due_before)
        count_stmt = count_stmt.where(FeeInstallment.due_date <= due_before)
    if due_after:
        stmt = stmt.where(FeeInstallment.due_date >= due_after)
        count_stmt = count_stmt.where(FeeInstallment.due_date >= due_after)
    if overdue_only:
        stmt = stmt.where(FeeInstallment.due_date < date.today(), FeeInstallment.paid_amount < FeeInstallment.amount)
        count_stmt = count_stmt.where(FeeInstallment.due_date < date.today(), FeeInstallment.paid_amount < FeeInstallment.amount)
    total = int(db.scalar(count_stmt) or 0)
    rows = db.scalars(
        stmt.order_by(FeeInstallment.due_date.asc()).offset((page - 1) * page_size).limit(page_size)
    ).all()
    items = [
        {
            "id": r.id,
            "student_id": r.student_id,
            "sequence": r.sequence,
            "name": r.name,
            "due_date": r.due_date,
            "amount": as_str(r.amount),
            "late_fee": as_str(r.late_fee),
            "discount_amount": as_str(r.discount_amount),
            "paid_amount": as_str(r.paid_amount),
            "balance": as_str(r.balance),
            "status": r.status,
            "reminders_paused": r.reminders_paused,
        }
        for r in rows
    ]
    return {
        "items": items,
        "total": total,
        "page": page,
        "page_size": page_size,
        "pages": max(1, (total + page_size - 1) // page_size),
    }


@router.post("/fee-adjustments", status_code=201)
def create_adjustment(
    payload: FeeAdjustmentCreate,
    user: User = Depends(require_permissions("fee:write")),
    scope: TenantScope = Depends(get_scope),
    db: Session = Depends(get_db),
):
    tenant_id = scoped_tenant(scope)
    student = db.get(Student, payload.student_id)
    if student is None or student.tenant_id != tenant_id:
        raise NotFoundError("Student")
    assignment = None
    installment = None
    if payload.assignment_id:
        assignment = db.get(StudentFeeAssignment, payload.assignment_id)
        if assignment is None or assignment.tenant_id != tenant_id:
            raise NotFoundError("Fee assignment")
    if payload.installment_id:
        installment = db.get(FeeInstallment, payload.installment_id)
        if installment is None or installment.tenant_id != tenant_id:
            raise NotFoundError("Fee installment")
        if assignment is None:
            assignment = db.get(StudentFeeAssignment, installment.assignment_id)
    adjustment = fee_service.create_adjustment(
        db,
        student=student,
        adjustment_type=payload.adjustment_type,
        amount=payload.amount,
        assignment=assignment,
        installment=installment,
        reason=payload.reason,
        created_by=user.id,
    )
    record_audit(db, user=user, action="fee.adjustment", entity_type="fee_adjustment", entity_id=adjustment.id, after={"type": adjustment.adjustment_type, "amount": as_str(adjustment.amount)})
    db.commit()
    return {
        "id": adjustment.id,
        "type": adjustment.adjustment_type,
        "amount": as_str(adjustment.amount),
        "student_id": adjustment.student_id,
        "message": "Adjustment applied",
    }


@router.get("/fee-adjustments")
def list_adjustments(
    student_id: uuid.UUID | None = None,
    scope: TenantScope = Depends(get_scope),
    db: Session = Depends(get_db),
):
    tenant_id = scoped_tenant(scope)
    stmt = select(FeeAdjustment).where(FeeAdjustment.tenant_id == tenant_id)
    if student_id:
        stmt = stmt.where(FeeAdjustment.student_id == student_id)
    rows = db.scalars(stmt.order_by(FeeAdjustment.created_at.desc()).limit(200)).all()
    return [
        {
            "id": r.id,
            "student_id": r.student_id,
            "type": r.adjustment_type,
            "amount": as_str(r.amount),
            "reason": r.reason,
            "created_at": r.created_at,
        }
        for r in rows
    ]

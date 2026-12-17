from __future__ import annotations

import uuid
from datetime import date, datetime, timezone
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, NotFoundError, ValidationAppError
from app.models.fee import (
    FeeAdjustment,
    FeeInstallment,
    FeeStructure,
    StudentFeeAssignment,
)
from app.models.payment import Payment, PaymentAllocation, Refund
from app.models.student import Parent, Student, student_parents
from app.models.enums import AdjustmentType, FeeInstallmentStatus
from app.utils.money import as_str, money

ZERO = Decimal("0.00")


def _next_sequence_for_installment(installment: FeeInstallment, allocations_amount: Decimal) -> None:
    """Update paid_amount and status from all non-refunded allocations."""
    paid = _d(installment.paid_amount) + allocations_amount
    installment.paid_amount = money(max(paid, ZERO))
    recompute_installment_status(installment)


def _d(value) -> Decimal:
    return Decimal(str(value)) if value is not None else ZERO


def recompute_installment_status(installment: FeeInstallment, today: date | None = None) -> None:
    today = today or date.today()
    payable = money(_d(installment.amount) + _d(installment.late_fee) - _d(installment.discount_amount))
    paid = _d(installment.paid_amount)
    if installment.status in (FeeInstallmentStatus.WAIVED, FeeInstallmentStatus.CANCELLED):
        return
    if paid >= payable and payable >= 0:
        installment.status = FeeInstallmentStatus.PAID
    elif paid > 0:
        installment.status = (
            FeeInstallmentStatus.OVERDUE if installment.due_date < today else FeeInstallmentStatus.PARTIAL
        )
    else:
        installment.status = (
            FeeInstallmentStatus.OVERDUE if installment.due_date < today else FeeInstallmentStatus.PENDING
        )


def _split_discount(total: Decimal, amounts: list[Decimal]) -> list[Decimal]:
    total_cents = int(money(total) * 100)
    capacities = [int(money(amount) * 100) for amount in amounts]
    shares = [0] * len(capacities)
    capacity_total = sum(capacities)
    for index, capacity in enumerate(capacities):
        if total_cents <= 0:
            break
        if index == len(capacities) - 1:
            share = min(total_cents, capacity)
        else:
            share = min(capacity, (total_cents * capacity) // capacity_total) if capacity_total else 0
        shares[index] = share
        total_cents -= share

    while total_cents > 0:
        for index in sorted(range(len(capacities)), key=lambda i: capacities[i] - shares[i], reverse=True):
            if total_cents == 0:
                break
            if shares[index] < capacities[index]:
                shares[index] += 1
                total_cents -= 1
        else:
            break

    return [Decimal(share).scaleb(-2) for share in shares]


def assign_fee_structure(
    db: Session,
    *,
    student: Student,
    structure: FeeStructure,
    negotiated_total: Decimal | None = None,
    created_by: uuid.UUID | None = None,
) -> StudentFeeAssignment:
    existing = db.scalar(
        select(StudentFeeAssignment).where(
            StudentFeeAssignment.student_id == student.id,
            StudentFeeAssignment.academic_year_id == structure.academic_year_id,
            StudentFeeAssignment.status == "active",
        )
    )
    if existing:
        raise ConflictError("Student already has an active fee assignment for this academic year")

    items_total = sum((Decimal(i.amount) for i in structure.items), ZERO)
    installments_total = sum((Decimal(i.amount) for i in structure.installments), ZERO)
    if items_total != installments_total:
        raise ValidationAppError("Fee structure is inconsistent: installment total does not match item total")

    agreed_total = money(items_total if negotiated_total is None else negotiated_total)
    if agreed_total > items_total:
        raise ValidationAppError("Negotiated fee cannot be greater than the structure total")
    discount = money(items_total - agreed_total)

    snapshot = {
        "structure_name": structure.name,
        "payment_schedule": structure.payment_schedule,
        "student_category": structure.student_category,
        "negotiated_total": as_str(agreed_total),
        "discount_amount": as_str(discount),
        "captured_at": datetime.now(timezone.utc).isoformat(),
        "items": [
            {
                "fee_component_id": str(i.fee_component_id),
                "amount": as_str(i.amount),
                "is_optional": i.is_optional,
            }
            for i in structure.items
        ],
        "installments": [
            {
                "sequence": i.sequence,
                "name": i.name,
                "due_date": i.due_date.isoformat(),
                "amount": as_str(i.amount),
            }
            for i in structure.installments
        ],
    }

    assignment = StudentFeeAssignment(
        tenant_id=student.tenant_id,
        school_id=student.school_id,
        branch_id=student.branch_id,
        student_id=student.id,
        fee_structure_id=structure.id,
        academic_year_id=structure.academic_year_id,
        total_amount=money(items_total),
        discount_amount=discount,
        net_payable=agreed_total,
        status="active",
        assigned_at=datetime.now(timezone.utc),
        structure_snapshot=snapshot,
    )
    db.add(assignment)
    db.flush()

    discounts = _split_discount(discount, [i.amount for i in structure.installments])
    for item, item_discount in zip(structure.installments, discounts):
        installment = FeeInstallment(
            tenant_id=student.tenant_id,
            assignment_id=assignment.id,
            student_id=student.id,
            sequence=item.sequence,
            name=item.name,
            due_date=item.due_date,
            amount=money(item.amount),
            late_fee=ZERO,
            discount_amount=item_discount,
            paid_amount=ZERO,
            status=FeeInstallmentStatus.PENDING.value,
        )
        recompute_installment_status(installment)
        db.add(installment)

    if discount > ZERO:
        db.add(
            FeeAdjustment(
                tenant_id=student.tenant_id,
                student_id=student.id,
                assignment_id=assignment.id,
                adjustment_type=AdjustmentType.DISCOUNT.value,
                amount=discount,
                reason="Negotiated fee",
                created_by=created_by,
            )
        )

    db.flush()
    return assignment


def allocate_payment(
    db: Session,
    *,
    payment: Payment,
    requested: list[tuple[uuid.UUID, Decimal]] | None = None,
    auto_allocate: bool = True,
) -> list[PaymentAllocation]:
    """Allocate a payment across installments. A payment may span multiple installments,
    and an installment may receive multiple partial payments."""
    remaining = money(Decimal(payment.amount))
    allocations: list[PaymentAllocation] = []
    used_installments: set[uuid.UUID] = set()

    def _add(installment: FeeInstallment, amount: Decimal) -> None:
        nonlocal remaining
        amount = money(amount)
        if amount <= 0:
            return
        if amount > remaining:
            raise ValidationAppError("Allocation exceeds remaining payment amount")
        balance = money(_d(installment.amount) + _d(installment.late_fee) - _d(installment.discount_amount) - _d(installment.paid_amount))
        if amount > balance:
            raise ValidationAppError(
                f"Allocation for installment {installment.name} exceeds its outstanding balance"
            )
        allocation = PaymentAllocation(
            tenant_id=payment.tenant_id,
            payment_id=payment.id,
            fee_installment_id=installment.id,
            amount=amount,
        )
        db.add(allocation)
        installment.paid_amount = money(_d(installment.paid_amount) + amount)
        recompute_installment_status(installment)
        remaining = money(remaining - amount)
        allocations.append(allocation)
        used_installments.add(installment.id)

    if requested:
        for installment_id, amount in requested:
            installment = db.get(FeeInstallment, installment_id)
            if installment is None or installment.tenant_id != payment.tenant_id:
                raise NotFoundError("Fee installment")
            if installment.student_id != payment.student_id:
                raise ValidationAppError("Installment does not belong to the paying student")
            if installment.id in used_installments:
                raise ValidationAppError("Duplicate installment in allocations")
            if installment.status in (FeeInstallmentStatus.WAIVED, FeeInstallmentStatus.CANCELLED):
                raise ValidationAppError("Cannot allocate to a waived or cancelled installment")
            _add(installment, amount)

    if remaining > 0 and auto_allocate:
        installments = db.scalars(
            select(FeeInstallment)
            .where(
                FeeInstallment.tenant_id == payment.tenant_id,
                FeeInstallment.student_id == payment.student_id,
                FeeInstallment.status.notin_(
                    [FeeInstallmentStatus.WAIVED.value, FeeInstallmentStatus.CANCELLED.value]
                ),
            )
            .order_by(FeeInstallment.due_date.asc(), FeeInstallment.sequence.asc())
        ).all()
        for installment in installments:
            if remaining <= 0:
                break
            if installment.id in used_installments:
                continue
            balance = money(
                _d(installment.amount)
                + _d(installment.late_fee)
                - _d(installment.discount_amount)
                - _d(installment.paid_amount)
            )
            if balance <= 0:
                continue
            _add(installment, min(balance, remaining))

    if remaining > 0:
        raise ValidationAppError(
            f"Payment has {as_str(remaining)} that could not be allocated to any installment. "
            "Adjust the amount or allocation targets."
        )
    db.flush()
    return allocations


def reverse_allocations(db: Session, *, payment: Payment, amount: Decimal) -> Decimal:
    """Reverse up to `amount` across the payment's allocations (latest first). Returns reversed total."""
    remaining = money(amount)
    allocations = sorted(payment.allocations, key=lambda a: a.created_at, reverse=True)
    for allocation in allocations:
        if remaining <= 0:
            break
        installment = db.get(FeeInstallment, allocation.fee_installment_id)
        if installment is None:
            continue
        reverse = min(money(allocation.amount), remaining)
        installment.paid_amount = money(max(_d(installment.paid_amount) - reverse, ZERO))
        recompute_installment_status(installment)
        remaining = money(remaining - reverse)
    db.flush()
    return money(amount - remaining)


def create_adjustment(
    db: Session,
    *,
    student: Student,
    adjustment_type: str,
    amount: Decimal,
    assignment: StudentFeeAssignment | None = None,
    installment: FeeInstallment | None = None,
    reason: str | None = None,
    created_by: uuid.UUID | None = None,
) -> FeeAdjustment:
    if adjustment_type not in {a.value for a in AdjustmentType}:
        raise ValidationAppError(f"Invalid adjustment type: {adjustment_type}")
    amount = money(amount)
    if amount <= 0:
        raise ValidationAppError("Adjustment amount must be positive")

    adjustment = FeeAdjustment(
        tenant_id=student.tenant_id,
        student_id=student.id,
        assignment_id=assignment.id if assignment else None,
        installment_id=installment.id if installment else None,
        adjustment_type=adjustment_type,
        amount=amount,
        reason=reason,
        created_by=created_by,
    )
    db.add(adjustment)

    if adjustment_type in (AdjustmentType.DISCOUNT.value, AdjustmentType.SCHOLARSHIP.value, AdjustmentType.WAIVER.value):
        if installment:
            installment.discount_amount = money(_d(installment.discount_amount) + amount)
            recompute_installment_status(installment)
        elif assignment:
            if adjustment_type == AdjustmentType.DISCOUNT.value:
                assignment.discount_amount = money(_d(assignment.discount_amount) + amount)
            elif adjustment_type == AdjustmentType.SCHOLARSHIP.value:
                assignment.scholarship_amount = money(_d(assignment.scholarship_amount) + amount)
            else:
                assignment.waiver_amount = money(_d(assignment.waiver_amount) + amount)
    elif adjustment_type == AdjustmentType.PENALTY.value:
        if installment:
            installment.late_fee = money(_d(installment.late_fee) + amount)
            recompute_installment_status(installment)
        elif assignment:
            assignment.penalty_amount = money(_d(assignment.penalty_amount) + amount)

    if assignment:
        assignment.net_payable = money(
            _d(assignment.total_amount)
            + _d(assignment.penalty_amount)
            - _d(assignment.discount_amount)
            - _d(assignment.scholarship_amount)
            - _d(assignment.waiver_amount)
        )
    db.flush()
    return adjustment


def mark_overdue_installments(db: Session, tenant_id: uuid.UUID | None = None) -> int:
    today = date.today()
    stmt = select(FeeInstallment).where(
        FeeInstallment.due_date < today,
        FeeInstallment.status.in_(
            [FeeInstallmentStatus.PENDING.value, FeeInstallmentStatus.PARTIAL.value]
        ),
    )
    if tenant_id:
        stmt = stmt.where(FeeInstallment.tenant_id == tenant_id)
    installments = db.scalars(stmt).all()
    for installment in installments:
        if installment.balance > 0:
            installment.status = FeeInstallmentStatus.OVERDUE
    db.flush()
    return len(installments)


def build_ledger(db: Session, *, student: Student, academic_year_id: uuid.UUID | None = None) -> dict:
    assignment_stmt = select(StudentFeeAssignment).where(StudentFeeAssignment.student_id == student.id)
    if academic_year_id:
        assignment_stmt = assignment_stmt.where(StudentFeeAssignment.academic_year_id == academic_year_id)
    assignments = db.scalars(assignment_stmt).all()
    assignment_ids = [a.id for a in assignments]

    installments: list[FeeInstallment] = []
    if assignment_ids:
        installments = list(
            db.scalars(
                select(FeeInstallment)
                .where(FeeInstallment.assignment_id.in_(assignment_ids))
                .order_by(FeeInstallment.due_date.asc())
            ).all()
        )

    payments = list(
        db.scalars(
            select(Payment)
            .where(Payment.student_id == student.id, Payment.status.in_(["success", "pending", "partially_refunded", "refunded"]))
            .order_by(Payment.paid_at.desc().nullslast(), Payment.created_at.desc())
        ).all()
    )
    adjustments = list(
        db.scalars(
            select(FeeAdjustment).where(FeeAdjustment.student_id == student.id).order_by(FeeAdjustment.created_at.desc())
        ).all()
    )
    refunds = list(
        db.scalars(
            select(Refund).where(Refund.student_id == student.id).order_by(Refund.created_at.desc())
        ).all()
    )

    total_assigned = sum((_d(a.total_amount) for a in assignments), ZERO)
    total_discount = sum((_d(a.discount_amount) for a in assignments), ZERO)
    total_scholarship = sum((_d(a.scholarship_amount) for a in assignments), ZERO)
    total_waiver = sum((_d(a.waiver_amount) for a in assignments), ZERO)
    total_penalty = sum((_d(a.penalty_amount) for a in assignments), ZERO)
    total_paid = sum((_d(i.paid_amount) for i in installments), ZERO)
    total_balance = sum((i.balance for i in installments), ZERO)
    overdue = sum((i.balance for i in installments if i.due_date < date.today() and i.balance > 0), ZERO)

    return {
        "student_id": student.id,
        "student_name": student.full_name,
        "admission_no": student.admission_no,
        "academic_year_id": academic_year_id,
        "total_assigned": as_str(total_assigned),
        "total_paid": as_str(total_paid),
        "total_balance": as_str(total_balance),
        "total_discount": as_str(total_discount),
        "total_scholarship": as_str(total_scholarship),
        "total_waiver": as_str(total_waiver),
        "total_penalty": as_str(total_penalty),
        "overdue_amount": as_str(overdue),
        "installments": [
            {
                "id": i.id,
                "sequence": i.sequence,
                "name": i.name,
                "due_date": i.due_date,
                "amount": as_str(i.amount),
                "late_fee": as_str(i.late_fee),
                "discount_amount": as_str(i.discount_amount),
                "paid_amount": as_str(i.paid_amount),
                "balance": as_str(i.balance),
                "status": i.status,
            }
            for i in installments
        ],
        "payments": [
            {
                "id": p.id,
                "amount": as_str(p.amount),
                "method": p.method,
                "status": p.status,
                "reference": p.reference,
                "receipt_no": p.receipt_no,
                "paid_at": p.paid_at.isoformat() if p.paid_at else None,
            }
            for p in payments
        ],
        "adjustments": [
            {
                "id": a.id,
                "type": a.adjustment_type,
                "amount": as_str(a.amount),
                "reason": a.reason,
                "created_at": a.created_at.isoformat(),
            }
            for a in adjustments
        ],
        "refunds": [
            {
                "id": r.id,
                "amount": as_str(r.amount),
                "status": r.status,
                "reason": r.reason,
                "created_at": r.created_at.isoformat(),
            }
            for r in refunds
        ],
    }

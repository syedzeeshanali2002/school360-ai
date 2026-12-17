from __future__ import annotations

import io
import uuid

from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse
from reportlab.lib.pagesizes import A5
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.v1._common import scoped_tenant
from app.core.config import settings
from app.core.audit import record_audit
from app.core.deps import TenantScope, get_scope, require_permissions
from app.core.exceptions import ForbiddenError, NotFoundError
from app.db.session import get_db
from app.integrations.payments import get_payment_provider
from app.models.payment import Payment
from app.models.student import Student
from app.models.tenant import School
from app.models.user import User
from app.schemas.payment import (
    OnlineOrderCreate,
    OnlineOrderOut,
    OnlineVerify,
    PaymentCreate,
    PaymentDetail,
    PaymentOut,
    RefundCreate,
)
from app.services import payment_service
from app.utils.money import as_str, money

router = APIRouter()


def _get_student(db: Session, tenant_id: uuid.UUID, student_id: uuid.UUID) -> Student:
    student = db.get(Student, student_id)
    if student is None or student.tenant_id != tenant_id:
        raise NotFoundError("Student")
    return student


def _detail(payment: Payment, student_name: str | None = None) -> PaymentDetail:
    base = PaymentDetail.model_validate(payment)
    base.student_name = student_name
    base.refunded_amount = payment.refunded_amount
    base.unallocated_amount = payment.unallocated_amount
    return base


@router.get("/payments", response_model=dict)
def list_payments(
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=200),
    student_id: uuid.UUID | None = None,
    branch_id: uuid.UUID | None = None,
    status: str | None = None,
    method: str | None = None,
    scope: TenantScope = Depends(get_scope),
    db: Session = Depends(get_db),
):
    tenant_id = scoped_tenant(scope)
    stmt = select(Payment).where(Payment.tenant_id == tenant_id)
    count_stmt = select(func.count(Payment.id)).where(Payment.tenant_id == tenant_id)
    if student_id:
        stmt = stmt.where(Payment.student_id == student_id)
        count_stmt = count_stmt.where(Payment.student_id == student_id)
    if branch_id:
        stmt = stmt.where(Payment.branch_id == branch_id)
        count_stmt = count_stmt.where(Payment.branch_id == branch_id)
    if status:
        stmt = stmt.where(Payment.status == status)
        count_stmt = count_stmt.where(Payment.status == status)
    if method:
        stmt = stmt.where(Payment.method == method)
        count_stmt = count_stmt.where(Payment.method == method)
    total = int(db.scalar(count_stmt) or 0)
    rows = db.scalars(
        stmt.order_by(Payment.created_at.desc()).offset((page - 1) * page_size).limit(page_size)
    ).all()
    items = []
    for p in rows:
        student = db.get(Student, p.student_id)
        items.append(_detail(p, student.full_name if student else None).model_dump(mode="json"))
    return {
        "items": items,
        "total": total,
        "page": page,
        "page_size": page_size,
        "pages": max(1, (total + page_size - 1) // page_size),
    }


@router.post("/payments", response_model=PaymentOut, status_code=201)
def record_payment(
    payload: PaymentCreate,
    user: User = Depends(require_permissions("payment:write")),
    scope: TenantScope = Depends(get_scope),
    db: Session = Depends(get_db),
):
    tenant_id = scoped_tenant(scope)
    student = _get_student(db, tenant_id, payload.student_id)
    allowed_methods = {"cash", "upi", "card", "netbanking", "cheque", "bank_transfer", "razorpay", "other"}
    if payload.method not in allowed_methods:
        from app.core.exceptions import ValidationAppError

        raise ValidationAppError(f"method must be one of {sorted(allowed_methods)}")
    payment = payment_service.record_manual_payment(
        db,
        tenant_id=tenant_id,
        school_id=student.school_id,
        branch_id=student.branch_id,
        student=student,
        amount=payload.amount,
        method=payload.method,
        user=user,
        reference=payload.reference,
        notes=payload.notes,
        paid_at=payload.paid_at,
        idempotency_key=payload.idempotency_key,
        allocations=[(a.fee_installment_id, a.amount) for a in payload.allocations] or None,
    )
    record_audit(db, user=user, action="payment.create", entity_type="payment", entity_id=payment.id, after={"amount": as_str(payment.amount), "method": payment.method})
    db.commit()
    db.refresh(payment)
    return payment


@router.post("/payments/online/create-order", response_model=OnlineOrderOut)
def create_online_order(
    payload: OnlineOrderCreate,
    user: User = Depends(require_permissions("payment:write")),
    scope: TenantScope = Depends(get_scope),
    db: Session = Depends(get_db),
):
    tenant_id = scoped_tenant(scope)
    student = _get_student(db, tenant_id, payload.student_id)
    payment, order = payment_service.create_online_order(
        db,
        tenant_id=tenant_id,
        school_id=student.school_id,
        branch_id=student.branch_id,
        student=student,
        amount=payload.amount,
        installment_ids=payload.installment_ids,
        user=user,
    )
    provider = get_payment_provider()
    record_audit(db, user=user, action="payment.online_order", entity_type="payment", entity_id=payment.id, after={"order_id": payment.gateway_order_id})
    db.commit()
    return OnlineOrderOut(
        provider=provider.name,
        mock=provider.is_mock,
        order_id=order.get("id", ""),
        amount=as_str(payment.amount),
        currency=order.get("currency", "INR"),
        key_id=None if provider.is_mock else settings.razorpay_key_id,
        payment_link=order.get("short_url"),
        internal_payment_id=payment.id,
    )


@router.post("/payments/online/verify", response_model=PaymentOut)
def verify_online_payment(
    payload: OnlineVerify,
    user: User = Depends(require_permissions("payment:write")),
    scope: TenantScope = Depends(get_scope),
    db: Session = Depends(get_db),
):
    tenant_id = scoped_tenant(scope)
    payment = None
    if payload.internal_payment_id:
        payment = db.get(Payment, payload.internal_payment_id)
    if payment is None:
        payment = db.scalar(select(Payment).where(Payment.gateway_order_id == payload.razorpay_order_id))
    if payment is None or payment.tenant_id != tenant_id:
        raise NotFoundError("Payment")
    payment = payment_service.confirm_online_payment(
        db,
        payment=payment,
        gateway_payment_id=payload.razorpay_payment_id,
        signature=payload.razorpay_signature,
        order_id=payload.razorpay_order_id,
    )
    record_audit(db, user=user, action="payment.online_verify", entity_type="payment", entity_id=payment.id)
    db.commit()
    db.refresh(payment)
    return payment


@router.get("/payments/{payment_id}", response_model=PaymentDetail)
def get_payment(
    payment_id: uuid.UUID, scope: TenantScope = Depends(get_scope), db: Session = Depends(get_db)
):
    payment = db.get(Payment, payment_id)
    if payment is None or payment.tenant_id != scoped_tenant(scope):
        raise NotFoundError("Payment")
    student = db.get(Student, payment.student_id)
    return _detail(payment, student.full_name if student else None)


@router.get("/payments/{payment_id}/receipt")
def download_receipt(
    payment_id: uuid.UUID, scope: TenantScope = Depends(get_scope), db: Session = Depends(get_db)
):
    payment = db.get(Payment, payment_id)
    if payment is None or payment.tenant_id != scoped_tenant(scope):
        raise NotFoundError("Payment")
    if payment.status not in ("success", "partially_refunded", "refunded"):
        raise ForbiddenError("Receipt is only available for successful payments")
    student = db.get(Student, payment.student_id)
    school = db.get(School, payment.school_id)
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A5)
    styles = getSampleStyleSheet()
    elements = [
        Paragraph(f"{school.name if school else 'School'} - Fee Receipt", styles["Title"]),
        Spacer(1, 10),
        Paragraph(f"Receipt No: {payment.receipt_no or payment.id}", styles["Normal"]),
        Paragraph(f"Date: {payment.paid_at.strftime('%d %b %Y') if payment.paid_at else ''}", styles["Normal"]),
        Spacer(1, 8),
    ]
    data = [
        ["Student", student.full_name if student else ""],
        ["Admission No", student.admission_no if student else ""],
        ["Amount", f"Rs. {as_str(payment.amount)}"],
        ["Method", payment.method.title()],
        ["Status", payment.status.title()],
        ["Reference", payment.reference or "-"],
    ]
    table = Table(data, colWidths=[110, 240])
    table.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.25, "#cbd5e1"), ("BACKGROUND", (0, 0), (0, -1), "#f1f5f9")]))
    elements.append(table)
    elements.append(Spacer(1, 12))
    elements.append(Paragraph("Computer-generated receipt.", styles["Italic"]))
    doc.build(elements)
    buffer.seek(0)
    return StreamingResponse(
        buffer,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="receipt-{payment.receipt_no or payment.id}.pdf"'},
    )


@router.post("/payments/{payment_id}/refund", status_code=201)
def refund_payment(
    payment_id: uuid.UUID,
    payload: RefundCreate,
    user: User = Depends(require_permissions("payment:write")),
    scope: TenantScope = Depends(get_scope),
    db: Session = Depends(get_db),
):
    payment = db.get(Payment, payment_id)
    if payment is None or payment.tenant_id != scoped_tenant(scope):
        raise NotFoundError("Payment")
    refund = payment_service.refund_payment(db, payment=payment, amount=payload.amount, reason=payload.reason, user=user)
    record_audit(db, user=user, action="payment.refund", entity_type="refund", entity_id=refund.id, after={"amount": as_str(refund.amount)})
    db.commit()
    return {"id": refund.id, "amount": as_str(refund.amount), "status": refund.status, "message": "Refund processed"}

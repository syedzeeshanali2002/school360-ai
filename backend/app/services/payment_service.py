from __future__ import annotations

import json
import logging
import uuid
from datetime import date, datetime, timezone
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, NotFoundError, PaymentError, ValidationAppError
from app.integrations.payments import get_payment_provider
from app.models.finance import WebhookEvent
from app.models.payment import Payment, Refund
from app.models.student import Student
from app.models.user import User
from app.services import accounting_service, fee_service
from app.utils.money import money

logger = logging.getLogger("school360.payments")

ZERO = Decimal("0.00")


def _receipt_no() -> str:
    return f"RCPT-{date.today().year}-{uuid.uuid4().hex[:10].upper()}"


def _intended_installments(notes: str | None) -> list[uuid.UUID]:
    if not notes:
        return []
    try:
        data = json.loads(notes)
        return [uuid.UUID(x) for x in data.get("installment_ids", [])]
    except Exception:
        return []


def record_manual_payment(
    db: Session,
    *,
    tenant_id: uuid.UUID,
    school_id: uuid.UUID,
    branch_id: uuid.UUID,
    student: Student,
    amount: Decimal,
    method: str,
    user: User | None,
    reference: str | None = None,
    notes: str | None = None,
    paid_at: datetime | None = None,
    idempotency_key: str | None = None,
    allocations: list[tuple[uuid.UUID, Decimal]] | None = None,
) -> Payment:
    if idempotency_key:
        existing = db.scalar(select(Payment).where(Payment.idempotency_key == idempotency_key))
        if existing:
            return existing

    amount = money(amount)
    if amount <= 0:
        raise ValidationAppError("Payment amount must be positive")

    paid_at = paid_at or datetime.now(timezone.utc)
    if paid_at.tzinfo is None:
        paid_at = paid_at.replace(tzinfo=timezone.utc)

    payment = Payment(
        tenant_id=tenant_id,
        school_id=school_id,
        branch_id=branch_id,
        student_id=student.id,
        amount=amount,
        method=method,
        status="success",
        reference=reference,
        idempotency_key=idempotency_key,
        receipt_no=_receipt_no(),
        notes=notes,
        paid_at=paid_at,
        created_by=user.id if user else None,
    )
    db.add(payment)
    db.flush()

    fee_service.allocate_payment(db, payment=payment, requested=allocations, auto_allocate=True)
    accounting_service.post_payment_entry(db, payment=payment)
    db.flush()
    return payment


def create_online_order(
    db: Session,
    *,
    tenant_id: uuid.UUID,
    school_id: uuid.UUID,
    branch_id: uuid.UUID,
    student: Student,
    amount: Decimal,
    installment_ids: list[uuid.UUID],
    currency: str = "INR",
    user: User | None = None,
) -> tuple[Payment, dict]:
    amount = money(amount)
    if amount <= 0:
        raise ValidationAppError("Payment amount must be positive")

    provider = get_payment_provider()
    payment = Payment(
        tenant_id=tenant_id,
        school_id=school_id,
        branch_id=branch_id,
        student_id=student.id,
        amount=amount,
        method="razorpay" if not provider.is_mock else "other",
        status="pending",
        receipt_no=_receipt_no(),
        notes=json.dumps({"installment_ids": [str(i) for i in installment_ids]}),
        created_by=user.id if user else None,
    )
    db.add(payment)
    db.flush()

    order = provider.create_order(
        amount=amount,
        currency=currency,
        receipt=payment.receipt_no or str(payment.id),
        notes={"student_id": str(student.id), "payment_id": str(payment.id)},
    )
    payment.gateway_order_id = order.get("id")
    db.flush()
    order["internal_payment_id"] = str(payment.id)
    order["key_id"] = None
    return payment, order


def _activate_payment(db: Session, payment: Payment, gateway_payment_id: str | None) -> None:
    if payment.status == "success":
        return
    payment.status = "success"
    payment.gateway_payment_id = gateway_payment_id
    payment.paid_at = datetime.now(timezone.utc)
    intended = _intended_installments(payment.notes)
    # Allocate to intended installments first, then auto-allocate remainder. To avoid
    # over-allocating, calculate per-installment amounts for the intended ones.
    from app.models.fee import FeeInstallment

    if intended:
        remaining = money(payment.amount)
        requested = []
        for iid in intended:
            inst = db.get(FeeInstallment, iid)
            if inst is None or inst.student_id != payment.student_id:
                continue
            take = min(inst.balance, remaining)
            if take > 0:
                requested.append((iid, take))
                remaining = money(remaining - take)
        fee_service.allocate_payment(db, payment=payment, requested=requested, auto_allocate=True)
    else:
        fee_service.allocate_payment(db, payment=payment, requested=None, auto_allocate=True)
    accounting_service.post_payment_entry(db, payment=payment)
    db.flush()


def confirm_online_payment(
    db: Session,
    *,
    payment: Payment,
    gateway_payment_id: str,
    signature: str,
    order_id: str,
) -> Payment:
    provider = get_payment_provider()
    if not provider.verify_signature(order_id=order_id, payment_id=gateway_payment_id, signature=signature):
        raise PaymentError("Invalid payment signature", code="invalid_signature")
    _activate_payment(db, payment, gateway_payment_id)
    return payment


def process_razorpay_webhook(db: Session, *, body: bytes, signature: str) -> dict:
    provider = get_payment_provider()
    if not provider.verify_webhook(body=body, signature=signature):
        raise PaymentError("Invalid webhook signature", code="invalid_webhook_signature")
    try:
        payload = json.loads(body)
    except json.JSONDecodeError:
        raise PaymentError("Invalid webhook payload", code="invalid_payload")

    event_id = payload.get("event_id") or payload.get("id") or f"{payload.get('event')}:{uuid.uuid4()}"
    existing = db.scalar(
        select(WebhookEvent).where(
            WebhookEvent.provider == "razorpay", WebhookEvent.event_id == event_id
        )
    )
    if existing:
        return {"status": "duplicate", "event_id": event_id}

    event = WebhookEvent(
        provider="razorpay",
        event_id=event_id,
        event_type=payload.get("event"),
        payload=payload,
        status="processing",
    )
    db.add(event)
    db.flush()

    try:
        entity = payload.get("payload", {}).get("payment", {}).get("entity", {})
        order_id = entity.get("order_id")
        gateway_payment_id = entity.get("id")
        payment = None
        if order_id:
            payment = db.scalar(select(Payment).where(Payment.gateway_order_id == order_id))
        if payment is None and gateway_payment_id:
            payment = db.scalar(
                select(Payment).where(Payment.gateway_payment_id == gateway_payment_id)
            )
        if payment is None:
            event.status = "ignored"
            event.error = "No matching payment"
            db.flush()
            return {"status": "ignored", "event_id": event_id}

        event_type = payload.get("event", "")
        if event_type in ("payment.captured", "order.paid"):
            _activate_payment(db, payment, gateway_payment_id)
            event.status = "processed"
        elif event_type == "payment.failed":
            payment.status = "failed"
            event.status = "processed"
        else:
            event.status = "ignored"
        event.processed_at = datetime.now(timezone.utc)
        db.flush()
        return {"status": event.status, "event_id": event_id}
    except Exception as exc:
        event.status = "failed"
        event.error = str(exc)[:1000]
        logger.exception("Webhook processing failed")
        db.flush()
        raise


def refund_payment(
    db: Session,
    *,
    payment: Payment,
    amount: Decimal,
    reason: str | None,
    user: User | None,
) -> Refund:
    amount = money(amount)
    if payment.status not in ("success", "partially_refunded"):
        raise PaymentError("Only successful payments can be refunded")
    already = payment.refunded_amount
    if amount <= 0 or already + amount > payment.amount:
        raise PaymentError("Refund exceeds refundable amount")

    refund = Refund(
        tenant_id=payment.tenant_id,
        payment_id=payment.id,
        student_id=payment.student_id,
        amount=amount,
        reason=reason,
        status="processed",
        processed_at=datetime.now(timezone.utc),
        created_by=user.id if user else None,
    )
    db.add(refund)
    fee_service.reverse_allocations(db, payment=payment, amount=amount)
    payment.status = "refunded" if already + amount == payment.amount else "partially_refunded"
    db.flush()
    accounting_service.post_refund_entry(db, refund=refund)
    db.flush()
    return refund

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, Field, model_validator

from app.schemas.common import ORMModel


class AllocationInput(BaseModel):
    fee_installment_id: UUID
    amount: Decimal = Field(gt=0, max_digits=14, decimal_places=2)


class PaymentCreate(BaseModel):
    student_id: UUID
    amount: Decimal = Field(gt=0, max_digits=14, decimal_places=2)
    method: str = "cash"
    reference: str | None = None
    notes: str | None = None
    paid_at: datetime | None = None
    idempotency_key: str | None = None
    allocations: list[AllocationInput] = []

    @model_validator(mode="after")
    def validate_allocations(self):
        if self.allocations:
            total = sum((a.amount for a in self.allocations), Decimal("0"))
            if total > self.amount:
                raise ValueError("Allocation total cannot exceed payment amount")
            ids = [a.fee_installment_id for a in self.allocations]
            if len(set(ids)) != len(ids):
                raise ValueError("Duplicate installment allocations are not allowed")
        return self


class AllocationOut(ORMModel):
    id: UUID
    fee_installment_id: UUID
    amount: Decimal


class PaymentOut(ORMModel):
    id: UUID
    student_id: UUID
    amount: Decimal
    method: str
    status: str
    reference: str | None
    receipt_no: str | None
    gateway_order_id: str | None
    gateway_payment_id: str | None
    notes: str | None
    paid_at: datetime | None
    created_at: datetime
    allocations: list[AllocationOut] = []


class PaymentDetail(PaymentOut):
    student_name: str | None = None
    refunded_amount: Decimal = Decimal("0.00")
    unallocated_amount: Decimal = Decimal("0.00")


class RefundCreate(BaseModel):
    amount: Decimal = Field(gt=0, max_digits=14, decimal_places=2)
    reason: str | None = None


class OnlineOrderCreate(BaseModel):
    student_id: UUID
    amount: Decimal = Field(gt=0, max_digits=14, decimal_places=2)
    installment_ids: list[UUID] = []


class OnlineOrderOut(BaseModel):
    provider: str
    mock: bool
    order_id: str
    amount: str
    currency: str
    key_id: str | None = None
    payment_link: str | None = None
    internal_payment_id: UUID


class OnlineVerify(BaseModel):
    razorpay_order_id: str
    razorpay_payment_id: str
    razorpay_signature: str
    internal_payment_id: UUID | None = None

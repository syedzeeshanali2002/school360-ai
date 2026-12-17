from __future__ import annotations

from datetime import date
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field

from app.schemas.common import ORMModel


class ParentMini(BaseModel):
    id: UUID
    full_name: str
    phone: str | None
    email: str | None
    relationship: str | None = None
    is_primary: bool = False


class ParentCreate(BaseModel):
    full_name: str = Field(min_length=2, max_length=150)
    email: str | None = None
    phone: str | None = None
    secondary_phone: str | None = None
    occupation: str | None = None
    address: str | None = None
    whatsapp_opted_in: bool = False


class ParentOut(ORMModel):
    id: UUID
    tenant_id: UUID
    full_name: str
    email: str | None
    phone: str | None
    secondary_phone: str | None
    occupation: str | None
    address: str | None
    relationship: str | None = None
    is_primary: bool = False


class StudentCreate(BaseModel):
    school_id: UUID
    branch_id: UUID
    class_id: UUID | None = None
    admission_no: str = Field(min_length=1, max_length=40)
    first_name: str = Field(min_length=1, max_length=80)
    last_name: str = Field(min_length=1, max_length=80)
    date_of_birth: date | None = None
    gender: Literal["male", "female", "other"] | None = None
    category: str | None = None
    status: str = "active"
    enrollment_date: date | None = None
    address: str | None = None
    notes: str | None = None
    parents: list[ParentCreate] = []


class StudentUpdate(BaseModel):
    class_id: UUID | None = None
    first_name: str | None = None
    last_name: str | None = None
    date_of_birth: date | None = None
    gender: str | None = None
    category: str | None = None
    status: str | None = None
    address: str | None = None
    notes: str | None = None


class StudentOut(ORMModel):
    id: UUID
    tenant_id: UUID
    school_id: UUID
    branch_id: UUID
    class_id: UUID | None
    admission_no: str
    first_name: str
    last_name: str
    date_of_birth: date | None
    gender: str | None
    category: str | None
    status: str
    enrollment_date: date | None
    address: str | None
    notes: str | None
    parents: list[ParentOut] = []


class StudentLedgerInstallment(BaseModel):
    id: UUID
    sequence: int
    name: str
    due_date: date
    amount: str
    late_fee: str
    discount_amount: str
    paid_amount: str
    balance: str
    status: str


class StudentLedger(BaseModel):
    student_id: UUID
    student_name: str
    admission_no: str
    academic_year_id: UUID | None
    total_assigned: str
    total_paid: str
    total_balance: str
    total_discount: str
    total_scholarship: str
    total_waiver: str
    total_penalty: str
    overdue_amount: str
    installments: list[StudentLedgerInstallment]
    payments: list[dict]
    adjustments: list[dict]
    refunds: list[dict]

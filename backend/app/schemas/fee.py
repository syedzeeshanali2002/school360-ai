from __future__ import annotations

from datetime import date
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, Field, field_validator

from app.schemas.common import ORMModel


class FeeComponentCreate(BaseModel):
    school_id: UUID
    name: str = Field(min_length=1, max_length=100)
    code: str = Field(min_length=1, max_length=40)
    is_recurring: bool = False


class FeeComponentOut(ORMModel):
    id: UUID
    school_id: UUID
    name: str
    code: str
    is_recurring: bool
    is_active: bool


class FeeItemInput(BaseModel):
    fee_component_id: UUID
    amount: Decimal = Field(ge=0, max_digits=14, decimal_places=2)
    is_optional: bool = False


class FeeInstallmentInput(BaseModel):
    sequence: int = Field(ge=1)
    name: str = Field(min_length=1, max_length=100)
    due_date: date
    amount: Decimal = Field(ge=0, max_digits=14, decimal_places=2)


class FeeStructureCreate(BaseModel):
    school_id: UUID
    branch_id: UUID
    academic_year_id: UUID
    class_id: UUID | None = None
    name: str = Field(min_length=2, max_length=150)
    student_category: str | None = None
    payment_schedule: str = "term"
    notes: str | None = None
    items: list[FeeItemInput] = Field(min_length=1)
    installments: list[FeeInstallmentInput] = Field(min_length=1)

    @field_validator("payment_schedule")
    @classmethod
    def valid_schedule(cls, v: str) -> str:
        allowed = {"annual", "half_yearly", "quarterly", "term", "monthly", "custom"}
        if v not in allowed:
            raise ValueError(f"payment_schedule must be one of {sorted(allowed)}")
        return v

    def validate_totals(self) -> None:
        items_total = sum((i.amount for i in self.items), Decimal("0"))
        inst_total = sum((i.amount for i in self.installments), Decimal("0"))
        if items_total != inst_total:
            raise ValueError(f"Installment total ({inst_total}) must equal fee items total ({items_total})")
        sequences = [i.sequence for i in self.installments]
        if len(set(sequences)) != len(sequences):
            raise ValueError("Installment sequences must be unique")


class FeeStructureOut(ORMModel):
    id: UUID
    tenant_id: UUID
    school_id: UUID
    branch_id: UUID
    academic_year_id: UUID
    class_id: UUID | None
    name: str
    student_category: str | None
    payment_schedule: str
    status: str
    is_active: bool
    notes: str | None
    items: list[dict] = []
    installments: list[dict] = []
    total_amount: Decimal = Decimal("0.00")


class FeeAssignmentCreate(BaseModel):
    student_id: UUID
    fee_structure_id: UUID
    negotiated_total: Decimal | None = Field(default=None, ge=0, max_digits=14, decimal_places=2)


class FeeAssignmentOut(ORMModel):
    id: UUID
    student_id: UUID
    fee_structure_id: UUID | None
    academic_year_id: UUID
    total_amount: Decimal
    discount_amount: Decimal
    scholarship_amount: Decimal
    waiver_amount: Decimal
    penalty_amount: Decimal
    net_payable: Decimal
    status: str
    assigned_at: object


class FeeAdjustmentCreate(BaseModel):
    student_id: UUID
    assignment_id: UUID | None = None
    installment_id: UUID | None = None
    adjustment_type: str = "adjustment"
    amount: Decimal = Field(gt=0, max_digits=14, decimal_places=2)
    reason: str | None = None


class InstallmentFilter(BaseModel):
    student_id: UUID | None = None
    branch_id: UUID | None = None
    class_id: UUID | None = None
    status: str | None = None
    academic_year_id: UUID | None = None
    due_before: date | None = None
    due_after: date | None = None

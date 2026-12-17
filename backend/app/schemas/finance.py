from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, Field

from app.schemas.common import ORMModel


class CategoryCreate(BaseModel):
    school_id: UUID
    name: str = Field(min_length=1, max_length=100)
    code: str = Field(min_length=1, max_length=40)


class CategoryOut(ORMModel):
    id: UUID
    school_id: UUID
    name: str
    code: str
    is_system: bool


class ExpenseCreate(BaseModel):
    school_id: UUID
    branch_id: UUID
    category_id: UUID | None = None
    amount: Decimal = Field(ge=0, max_digits=14, decimal_places=2)
    expense_date: date
    vendor: str | None = None
    description: str | None = None
    status: str = "paid"
    payment_date: date | None = None
    invoice_url: str | None = None


class ExpenseUpdate(BaseModel):
    category_id: UUID | None = None
    amount: Decimal | None = Field(default=None, ge=0)
    expense_date: date | None = None
    vendor: str | None = None
    description: str | None = None
    status: str | None = None
    payment_date: date | None = None
    invoice_url: str | None = None


class ExpenseOut(ORMModel):
    id: UUID
    school_id: UUID
    branch_id: UUID
    category_id: UUID | None
    amount: Decimal
    expense_date: date
    vendor: str | None
    description: str | None
    status: str
    payment_date: date | None
    invoice_url: str | None
    created_at: datetime


class RevenueCreate(BaseModel):
    school_id: UUID
    branch_id: UUID
    category_id: UUID | None = None
    amount: Decimal = Field(ge=0, max_digits=14, decimal_places=2)
    entry_date: date
    source: str | None = None
    description: str | None = None
    status: str = "received"


class RevenueOut(ORMModel):
    id: UUID
    school_id: UUID
    branch_id: UUID
    category_id: UUID | None
    amount: Decimal
    entry_date: date
    source: str | None
    description: str | None
    status: str
    created_at: datetime


class BudgetCreate(BaseModel):
    school_id: UUID
    branch_id: UUID | None = None
    academic_year_id: UUID | None = None
    category_id: UUID | None = None
    year: int = Field(ge=2000, le=2100)
    month: int = Field(ge=1, le=12)
    budgeted_amount: Decimal = Field(ge=0, max_digits=14, decimal_places=2)
    notes: str | None = None


class BudgetOut(ORMModel):
    id: UUID
    school_id: UUID
    branch_id: UUID | None
    category_id: UUID | None
    year: int
    month: int
    budgeted_amount: Decimal
    notes: str | None


class JournalLineOut(ORMModel):
    account_name: str
    debit: Decimal
    credit: Decimal


class JournalEntryOut(ORMModel):
    id: UUID
    entry_date: date
    description: str
    reference: str | None
    source_type: str | None
    source_id: UUID | None
    status: str
    lines: list[JournalLineOut] = []
    total_debit: Decimal = Decimal("0.00")
    total_credit: Decimal = Decimal("0.00")


class KPISet(BaseModel):
    total_expected_fees: str
    total_collected: str
    outstanding_fees: str
    total_expenses: str
    other_revenue: str
    operating_surplus: str
    collection_percentage: float
    overdue_fees: str
    pending_payments: str
    total_students: int
    active_installments: int


class SeriesPoint(BaseModel):
    label: str
    value: float


class DashboardCharts(BaseModel):
    monthly_revenue: list[SeriesPoint]
    monthly_expenses: list[SeriesPoint]
    fee_collection_trend: list[SeriesPoint]
    outstanding_trend: list[SeriesPoint]
    income_vs_expenses: list[dict]
    branch_performance: list[dict]
    class_collection: list[dict]
    payment_method_distribution: list[SeriesPoint]

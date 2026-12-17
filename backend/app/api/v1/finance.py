from __future__ import annotations

import uuid
from datetime import date

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.v1._common import get_branch, get_school, scoped_tenant
from app.core.audit import record_audit
from app.core.deps import TenantScope, get_scope, require_permissions
from app.core.exceptions import NotFoundError, ValidationAppError
from app.db.session import get_db
from app.models.finance import (
    Budget,
    Expense,
    ExpenseCategory,
    FinancialAccount,
    IncomeCategory,
    JournalEntry,
    RevenueEntry,
)
from app.models.user import User
from app.schemas.finance import (
    BudgetCreate,
    BudgetOut,
    CategoryCreate,
    CategoryOut,
    ExpenseCreate,
    ExpenseOut,
    ExpenseUpdate,
    JournalEntryOut,
    RevenueCreate,
    RevenueOut,
)
from app.services import accounting_service
from app.utils.money import as_str, money

router = APIRouter()


@router.get("/expense-categories", response_model=list[CategoryOut])
def list_expense_categories(
    school_id: uuid.UUID | None = None,
    scope: TenantScope = Depends(get_scope),
    db: Session = Depends(get_db),
):
    tenant_id = scoped_tenant(scope)
    stmt = select(ExpenseCategory).where(ExpenseCategory.tenant_id == tenant_id).order_by(ExpenseCategory.name)
    if school_id:
        stmt = stmt.where(ExpenseCategory.school_id == school_id)
    return db.scalars(stmt).all()


@router.post("/expense-categories", response_model=CategoryOut, status_code=201)
def create_expense_category(
    payload: CategoryCreate,
    user: User = Depends(require_permissions("expense:write")),
    scope: TenantScope = Depends(get_scope),
    db: Session = Depends(get_db),
):
    tenant_id = scoped_tenant(scope)
    get_school(db, scope, payload.school_id)
    category = ExpenseCategory(
        tenant_id=tenant_id, school_id=payload.school_id, name=payload.name, code=payload.code
    )
    db.add(category)
    record_audit(db, user=user, action="expense_category.create", entity_type="expense_category", entity_id=category.id)
    db.commit()
    db.refresh(category)
    return category


@router.get("/expenses", response_model=dict)
def list_expenses(
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=200),
    school_id: uuid.UUID | None = None,
    branch_id: uuid.UUID | None = None,
    category_id: uuid.UUID | None = None,
    status: str | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    scope: TenantScope = Depends(get_scope),
    db: Session = Depends(get_db),
):
    tenant_id = scoped_tenant(scope)
    stmt = select(Expense).where(Expense.tenant_id == tenant_id)
    count_stmt = select(func.count(Expense.id)).where(Expense.tenant_id == tenant_id)
    for condition in [
        (Expense.school_id == school_id) if school_id else None,
        (Expense.branch_id == branch_id) if branch_id else None,
        (Expense.category_id == category_id) if category_id else None,
        (Expense.status == status) if status else None,
        (Expense.expense_date >= date_from) if date_from else None,
        (Expense.expense_date <= date_to) if date_to else None,
    ]:
        if condition is not None:
            stmt = stmt.where(condition)
            count_stmt = count_stmt.where(condition)
    total = int(db.scalar(count_stmt) or 0)
    rows = db.scalars(
        stmt.order_by(Expense.expense_date.desc()).offset((page - 1) * page_size).limit(page_size)
    ).all()
    return {
        "items": [ExpenseOut.model_validate(r).model_dump(mode="json") for r in rows],
        "total": total,
        "page": page,
        "page_size": page_size,
        "pages": max(1, (total + page_size - 1) // page_size),
    }


@router.post("/expenses", response_model=ExpenseOut, status_code=201)
def create_expense(
    payload: ExpenseCreate,
    user: User = Depends(require_permissions("expense:write")),
    scope: TenantScope = Depends(get_scope),
    db: Session = Depends(get_db),
):
    tenant_id = scoped_tenant(scope)
    get_school(db, scope, payload.school_id)
    get_branch(db, scope, payload.branch_id)
    category = None
    if payload.category_id:
        category = db.get(ExpenseCategory, payload.category_id)
        if category is None or category.tenant_id != tenant_id:
            raise ValidationAppError("Invalid expense category")
    expense = Expense(
        tenant_id=tenant_id,
        school_id=payload.school_id,
        branch_id=payload.branch_id,
        category_id=payload.category_id,
        amount=money(payload.amount),
        expense_date=payload.expense_date,
        vendor=payload.vendor,
        description=payload.description,
        status=payload.status,
        payment_date=payload.payment_date,
        invoice_url=payload.invoice_url,
        created_by=user.id,
    )
    db.add(expense)
    db.flush()
    accounting_service.post_expense_entry(db, expense=expense, category_name=category.name if category else None)
    record_audit(db, user=user, action="expense.create", entity_type="expense", entity_id=expense.id, after={"amount": as_str(expense.amount)})
    db.commit()
    db.refresh(expense)
    return expense


@router.patch("/expenses/{expense_id}", response_model=ExpenseOut)
def update_expense(
    expense_id: uuid.UUID,
    payload: ExpenseUpdate,
    user: User = Depends(require_permissions("expense:write")),
    scope: TenantScope = Depends(get_scope),
    db: Session = Depends(get_db),
):
    expense = db.get(Expense, expense_id)
    if expense is None or expense.tenant_id != scoped_tenant(scope):
        raise NotFoundError("Expense")
    before = {"amount": as_str(expense.amount), "status": expense.status}
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(expense, field, value)
    record_audit(db, user=user, action="expense.update", entity_type="expense", entity_id=expense.id, before=before, after=payload.model_dump(exclude_unset=True, mode="json"))
    db.commit()
    db.refresh(expense)
    return expense


@router.get("/income-categories", response_model=list[CategoryOut])
def list_income_categories(
    school_id: uuid.UUID | None = None,
    scope: TenantScope = Depends(get_scope),
    db: Session = Depends(get_db),
):
    tenant_id = scoped_tenant(scope)
    stmt = select(IncomeCategory).where(IncomeCategory.tenant_id == tenant_id).order_by(IncomeCategory.name)
    if school_id:
        stmt = stmt.where(IncomeCategory.school_id == school_id)
    return db.scalars(stmt).all()


@router.post("/income-categories", response_model=CategoryOut, status_code=201)
def create_income_category(
    payload: CategoryCreate,
    user: User = Depends(require_permissions("revenue:write")),
    scope: TenantScope = Depends(get_scope),
    db: Session = Depends(get_db),
):
    tenant_id = scoped_tenant(scope)
    get_school(db, scope, payload.school_id)
    category = IncomeCategory(
        tenant_id=tenant_id, school_id=payload.school_id, name=payload.name, code=payload.code
    )
    db.add(category)
    db.commit()
    db.refresh(category)
    return category


@router.get("/revenue", response_model=dict)
def list_revenue(
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=200),
    school_id: uuid.UUID | None = None,
    branch_id: uuid.UUID | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    scope: TenantScope = Depends(get_scope),
    db: Session = Depends(get_db),
):
    tenant_id = scoped_tenant(scope)
    stmt = select(RevenueEntry).where(RevenueEntry.tenant_id == tenant_id)
    count_stmt = select(func.count(RevenueEntry.id)).where(RevenueEntry.tenant_id == tenant_id)
    for condition in [
        (RevenueEntry.school_id == school_id) if school_id else None,
        (RevenueEntry.branch_id == branch_id) if branch_id else None,
        (RevenueEntry.entry_date >= date_from) if date_from else None,
        (RevenueEntry.entry_date <= date_to) if date_to else None,
    ]:
        if condition is not None:
            stmt = stmt.where(condition)
            count_stmt = count_stmt.where(condition)
    total = int(db.scalar(count_stmt) or 0)
    rows = db.scalars(
        stmt.order_by(RevenueEntry.entry_date.desc()).offset((page - 1) * page_size).limit(page_size)
    ).all()
    return {
        "items": [RevenueOut.model_validate(r).model_dump(mode="json") for r in rows],
        "total": total,
        "page": page,
        "page_size": page_size,
        "pages": max(1, (total + page_size - 1) // page_size),
    }


@router.post("/revenue", response_model=RevenueOut, status_code=201)
def create_revenue(
    payload: RevenueCreate,
    user: User = Depends(require_permissions("revenue:write")),
    scope: TenantScope = Depends(get_scope),
    db: Session = Depends(get_db),
):
    tenant_id = scoped_tenant(scope)
    get_school(db, scope, payload.school_id)
    get_branch(db, scope, payload.branch_id)
    category = None
    if payload.category_id:
        category = db.get(IncomeCategory, payload.category_id)
        if category is None or category.tenant_id != tenant_id:
            raise ValidationAppError("Invalid income category")
    revenue = RevenueEntry(
        tenant_id=tenant_id,
        school_id=payload.school_id,
        branch_id=payload.branch_id,
        category_id=payload.category_id,
        amount=money(payload.amount),
        entry_date=payload.entry_date,
        source=payload.source,
        description=payload.description,
        status=payload.status,
        created_by=user.id,
    )
    db.add(revenue)
    db.flush()
    accounting_service.post_revenue_entry(db, revenue=revenue, category_name=category.name if category else None)
    record_audit(db, user=user, action="revenue.create", entity_type="revenue", entity_id=revenue.id, after={"amount": as_str(revenue.amount)})
    db.commit()
    db.refresh(revenue)
    return revenue


@router.get("/budgets")
def list_budgets(
    school_id: uuid.UUID | None = None,
    year: int | None = None,
    scope: TenantScope = Depends(get_scope),
    db: Session = Depends(get_db),
):
    tenant_id = scoped_tenant(scope)
    stmt = select(Budget).where(Budget.tenant_id == tenant_id)
    if school_id:
        stmt = stmt.where(Budget.school_id == school_id)
    if year:
        stmt = stmt.where(Budget.year == year)
    rows = db.scalars(stmt.order_by(Budget.year.desc(), Budget.month.desc())).all()
    result = []
    for b in rows:
        actual = db.scalar(
            select(func.coalesce(func.sum(Expense.amount), 0)).where(
                Expense.tenant_id == tenant_id,
                Expense.school_id == b.school_id,
                Expense.category_id == b.category_id,
                func.extract("year", Expense.expense_date) == b.year,
                func.extract("month", Expense.expense_date) == b.month,
                Expense.status != "cancelled",
            )
        ) or 0
        result.append(
            {
                "id": b.id,
                "school_id": b.school_id,
                "branch_id": b.branch_id,
                "category_id": b.category_id,
                "year": b.year,
                "month": b.month,
                "budgeted_amount": as_str(b.budgeted_amount),
                "actual_amount": as_str(actual),
                "variance": as_str(money(b.budgeted_amount) - money(actual)),
            }
        )
    return result


@router.post("/budgets", response_model=BudgetOut, status_code=201)
def create_budget(
    payload: BudgetCreate,
    user: User = Depends(require_permissions("expense:write")),
    scope: TenantScope = Depends(get_scope),
    db: Session = Depends(get_db),
):
    tenant_id = scoped_tenant(scope)
    get_school(db, scope, payload.school_id)
    if payload.branch_id:
        get_branch(db, scope, payload.branch_id)
    budget = Budget(
        tenant_id=tenant_id,
        school_id=payload.school_id,
        branch_id=payload.branch_id,
        academic_year_id=payload.academic_year_id,
        category_id=payload.category_id,
        year=payload.year,
        month=payload.month,
        budgeted_amount=money(payload.budgeted_amount),
        notes=payload.notes,
    )
    db.add(budget)
    db.commit()
    db.refresh(budget)
    return budget


@router.get("/journal-entries", response_model=list[JournalEntryOut])
def list_journal_entries(
    school_id: uuid.UUID | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    scope: TenantScope = Depends(get_scope),
    db: Session = Depends(get_db),
):
    tenant_id = scoped_tenant(scope)
    stmt = select(JournalEntry).where(JournalEntry.tenant_id == tenant_id)
    if school_id:
        stmt = stmt.where(JournalEntry.school_id == school_id)
    if date_from:
        stmt = stmt.where(JournalEntry.entry_date >= date_from)
    if date_to:
        stmt = stmt.where(JournalEntry.entry_date <= date_to)
    entries = db.scalars(stmt.order_by(JournalEntry.entry_date.desc(), JournalEntry.created_at.desc()).limit(500)).all()
    return [
        JournalEntryOut(
            id=e.id,
            entry_date=e.entry_date,
            description=e.description,
            reference=e.reference,
            source_type=e.source_type,
            source_id=e.source_id,
            status=e.status,
            lines=e.lines,
            total_debit=money(e.total_debit),
            total_credit=money(e.total_credit),
        )
        for e in entries
    ]

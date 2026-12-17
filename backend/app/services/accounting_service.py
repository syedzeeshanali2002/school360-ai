from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.finance import JournalEntry, JournalEntryLine
from app.utils.money import money

ZERO = Decimal("0.00")


def _exists(db: Session, *, school_id: uuid.UUID, source_type: str, source_id: uuid.UUID) -> bool:
    return (
        db.scalar(
            select(JournalEntry.id).where(
                JournalEntry.school_id == school_id,
                JournalEntry.source_type == source_type,
                JournalEntry.source_id == source_id,
            )
        )
        is not None
    )


def post_journal_entry(
    db: Session,
    *,
    tenant_id: uuid.UUID,
    school_id: uuid.UUID,
    branch_id: uuid.UUID | None,
    entry_date: date,
    description: str,
    lines: list[tuple[str, Decimal, Decimal]],
    source_type: str | None = None,
    source_id: uuid.UUID | None = None,
    reference: str | None = None,
    created_by: uuid.UUID | None = None,
) -> JournalEntry:
    total_debit = sum((money(debit) for _, debit, _ in lines), ZERO)
    total_credit = sum((money(credit) for _, _, credit in lines), ZERO)
    if total_debit != total_credit:
        raise ValueError(f"Unbalanced journal entry: debit {total_debit} != credit {total_credit}")

    entry = JournalEntry(
        tenant_id=tenant_id,
        school_id=school_id,
        branch_id=branch_id,
        entry_date=entry_date,
        description=description,
        reference=reference,
        source_type=source_type,
        source_id=source_id,
        status="posted",
        created_by=created_by,
    )
    db.add(entry)
    db.flush()
    for account_name, debit, credit in lines:
        db.add(
            JournalEntryLine(
                tenant_id=tenant_id,
                journal_entry_id=entry.id,
                account_name=account_name,
                debit=money(debit),
                credit=money(credit),
            )
        )
    db.flush()
    return entry


def _method_account(method: str) -> str:
    if method in ("cash",):
        return "Cash"
    return "Bank"


def post_payment_entry(db: Session, *, payment) -> JournalEntry | None:
    if _exists(db, school_id=payment.school_id, source_type="payment", source_id=payment.id):
        return None
    amount = money(payment.amount)
    return post_journal_entry(
        db,
        tenant_id=payment.tenant_id,
        school_id=payment.school_id,
        branch_id=payment.branch_id,
        entry_date=(payment.paid_at.date() if payment.paid_at else date.today()),
        description=f"Fee payment received ({payment.method})",
        reference=payment.receipt_no or payment.reference,
        lines=[
            (_method_account(payment.method), amount, ZERO),
            ("Fee Income", ZERO, amount),
        ],
        source_type="payment",
        source_id=payment.id,
        created_by=payment.created_by,
    )


def post_refund_entry(db: Session, *, refund) -> JournalEntry | None:
    if _exists(db, school_id=refund.payment.school_id, source_type="refund", source_id=refund.id):
        return None
    amount = money(refund.amount)
    return post_journal_entry(
        db,
        tenant_id=refund.tenant_id,
        school_id=refund.payment.school_id,
        branch_id=refund.payment.branch_id,
        entry_date=(refund.processed_at.date() if refund.processed_at else date.today()),
        description="Fee refund issued",
        reference=str(refund.id),
        lines=[
            ("Fee Income", amount, ZERO),
            (_method_account(refund.payment.method), ZERO, amount),
        ],
        source_type="refund",
        source_id=refund.id,
        created_by=refund.created_by,
    )


def post_expense_entry(db: Session, *, expense, category_name: str | None) -> JournalEntry | None:
    if _exists(db, school_id=expense.school_id, source_type="expense", source_id=expense.id):
        return None
    if expense.status not in ("paid", "approved"):
        return None
    amount = money(expense.amount)
    return post_journal_entry(
        db,
        tenant_id=expense.tenant_id,
        school_id=expense.school_id,
        branch_id=expense.branch_id,
        entry_date=expense.payment_date or expense.expense_date,
        description=f"Expense: {category_name or 'General'}",
        reference=expense.vendor,
        lines=[
            (f"Expense - {category_name or 'General'}", amount, ZERO),
            ("Cash/Bank", ZERO, amount),
        ],
        source_type="expense",
        source_id=expense.id,
        created_by=expense.created_by,
    )


def post_revenue_entry(db: Session, *, revenue, category_name: str | None) -> JournalEntry | None:
    if _exists(db, school_id=revenue.school_id, source_type="revenue", source_id=revenue.id):
        return None
    if revenue.status != "received":
        return None
    amount = money(revenue.amount)
    return post_journal_entry(
        db,
        tenant_id=revenue.tenant_id,
        school_id=revenue.school_id,
        branch_id=revenue.branch_id,
        entry_date=revenue.entry_date,
        description=f"Revenue: {category_name or 'Other income'}",
        reference=revenue.source,
        lines=[
            ("Cash/Bank", amount, ZERO),
            (f"Revenue - {category_name or 'Other income'}", ZERO, amount),
        ],
        source_type="revenue",
        source_id=revenue.id,
        created_by=revenue.created_by,
    )

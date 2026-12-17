from __future__ import annotations

import uuid
from datetime import date, datetime, timezone
from decimal import Decimal

from sqlalchemy import Select, case, func, select
from sqlalchemy.orm import Session

from app.models.fee import FeeInstallment, StudentFeeAssignment
from app.models.finance import Expense, ExpenseCategory, RevenueEntry
from app.models.payment import Payment
from app.models.student import Student
from app.models.tenant import Branch, SchoolClass
from app.utils.money import as_str, money

ZERO = Decimal("0.00")


def _month_start(d: date) -> date:
    return d.replace(day=1)


def _add_months(d: date, months: int) -> date:
    total = d.year * 12 + (d.month - 1) + months
    year, month = divmod(total, 12)
    return date(year, month + 1, 1)


def _installment_base(
    *,
    tenant_id: uuid.UUID,
    school_id: uuid.UUID | None,
    branch_id: uuid.UUID | None,
    academic_year_id: uuid.UUID | None,
    date_from: date | None,
    date_to: date | None,
) -> Select:
    stmt = (
        select(FeeInstallment)
        .join(StudentFeeAssignment, FeeInstallment.assignment_id == StudentFeeAssignment.id)
        .where(FeeInstallment.tenant_id == tenant_id)
    )
    if school_id:
        stmt = stmt.where(StudentFeeAssignment.school_id == school_id)
    if branch_id:
        stmt = stmt.where(StudentFeeAssignment.branch_id == branch_id)
    if academic_year_id:
        stmt = stmt.where(StudentFeeAssignment.academic_year_id == academic_year_id)
    if date_from:
        stmt = stmt.where(FeeInstallment.due_date >= date_from)
    if date_to:
        stmt = stmt.where(FeeInstallment.due_date <= date_to)
    return stmt


def dashboard_summary(
    db: Session,
    *,
    tenant_id: uuid.UUID,
    school_id: uuid.UUID | None = None,
    branch_id: uuid.UUID | None = None,
    academic_year_id: uuid.UUID | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
) -> dict:
    base = _installment_base(
        tenant_id=tenant_id,
        school_id=school_id,
        branch_id=branch_id,
        academic_year_id=academic_year_id,
        date_from=date_from,
        date_to=date_to,
    ).subquery()

    today = date.today()
    expected_expr = func.coalesce(func.sum(base.c.amount + base.c.late_fee - base.c.discount_amount), 0)
    collected_expr = func.coalesce(func.sum(base.c.paid_amount), 0)
    outstanding_expr = func.coalesce(
        func.sum(base.c.amount + base.c.late_fee - base.c.discount_amount - base.c.paid_amount), 0
    )
    overdue_expr = func.coalesce(
        func.sum(
            case(
                (
                    (base.c.due_date < today)
                    & (
                        base.c.amount
                        + base.c.late_fee
                        - base.c.discount_amount
                        - base.c.paid_amount
                        > 0
                    ),
                    base.c.amount + base.c.late_fee - base.c.discount_amount - base.c.paid_amount,
                ),
                else_=0,
            )
        ),
        0,
    )
    agg = db.execute(
        select(expected_expr, collected_expr, outstanding_expr, overdue_expr).select_from(base)
    ).one()
    total_expected, collected, outstanding, overdue = (money(v) for v in agg)

    expense_stmt = select(func.coalesce(func.sum(Expense.amount), 0)).where(
        Expense.tenant_id == tenant_id, Expense.status != "cancelled"
    )
    revenue_stmt = select(func.coalesce(func.sum(RevenueEntry.amount), 0)).where(
        RevenueEntry.tenant_id == tenant_id, RevenueEntry.status == "received"
    )
    if school_id:
        expense_stmt = expense_stmt.where(Expense.school_id == school_id)
        revenue_stmt = revenue_stmt.where(RevenueEntry.school_id == school_id)
    if branch_id:
        expense_stmt = expense_stmt.where(Expense.branch_id == branch_id)
        revenue_stmt = revenue_stmt.where(RevenueEntry.branch_id == branch_id)
    if date_from:
        expense_stmt = expense_stmt.where(Expense.expense_date >= date_from)
        revenue_stmt = revenue_stmt.where(RevenueEntry.entry_date >= date_from)
    if date_to:
        expense_stmt = expense_stmt.where(Expense.expense_date <= date_to)
        revenue_stmt = revenue_stmt.where(RevenueEntry.entry_date <= date_to)
    expenses = money(db.scalar(expense_stmt) or 0)
    other_revenue = money(db.scalar(revenue_stmt) or 0)

    student_stmt = select(func.count(Student.id)).where(
        Student.tenant_id == tenant_id, Student.status == "active"
    )
    if school_id:
        student_stmt = student_stmt.where(Student.school_id == school_id)
    if branch_id:
        student_stmt = student_stmt.where(Student.branch_id == branch_id)
    total_students = int(db.scalar(student_stmt) or 0)

    pending_stmt = select(func.coalesce(func.sum(Payment.amount), 0)).where(
        Payment.tenant_id == tenant_id, Payment.status == "pending"
    )
    if school_id:
        pending_stmt = pending_stmt.where(Payment.school_id == school_id)
    if branch_id:
        pending_stmt = pending_stmt.where(Payment.branch_id == branch_id)
    pending_payments = money(db.scalar(pending_stmt) or 0)

    active_installments = int(
        db.scalar(
            select(func.count()).select_from(base).where(
                base.c.amount + base.c.late_fee - base.c.discount_amount - base.c.paid_amount > 0
            )
        )
        or 0
    )
    collection_pct = float((collected / total_expected * 100) if total_expected > 0 else 0)
    surplus = money(collected + other_revenue - expenses)

    return {
        "total_expected_fees": as_str(total_expected),
        "total_collected": as_str(collected),
        "outstanding_fees": as_str(outstanding),
        "total_expenses": as_str(expenses),
        "other_revenue": as_str(other_revenue),
        "operating_surplus": as_str(surplus),
        "collection_percentage": round(collection_pct, 2),
        "overdue_fees": as_str(overdue),
        "pending_payments": as_str(pending_payments),
        "total_students": total_students,
        "active_installments": active_installments,
    }


def dashboard_charts(
    db: Session,
    *,
    tenant_id: uuid.UUID,
    school_id: uuid.UUID | None = None,
    branch_id: uuid.UUID | None = None,
    academic_year_id: uuid.UUID | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    months: int = 12,
) -> dict:
    today = date.today()
    start = _month_start(_add_months(today, -(months - 1)))
    end = date_to or today
    if date_from and date_from > start:
        start = _month_start(date_from)

    months_axis = []
    cursor = start
    while cursor <= end:
        months_axis.append(cursor)
        cursor = _add_months(cursor, 1)
    labels = [m.strftime("%b %Y") for m in months_axis]

    def _series(stmt: Select, label_map: dict[str, float]) -> list[dict]:
        out = []
        for m in months_axis:
            key = m.strftime("%Y-%m")
            out.append({"label": m.strftime("%b %Y"), "value": round(label_map.get(key, 0.0), 2)})
        return out

    pay_month = func.to_char(func.date_trunc("month", Payment.paid_at), "YYYY-MM")
    pay_stmt = (
        select(pay_month.label("m"), func.coalesce(func.sum(Payment.amount), 0))
        .where(
            Payment.tenant_id == tenant_id,
            Payment.status.in_(["success", "partially_refunded", "refunded"]),
            Payment.paid_at.isnot(None),
            Payment.paid_at >= start,
        )
        .group_by(pay_month)
    )
    if school_id:
        pay_stmt = pay_stmt.where(Payment.school_id == school_id)
    if branch_id:
        pay_stmt = pay_stmt.where(Payment.branch_id == branch_id)
    pay_map = {row[0]: float(row[1]) for row in db.execute(pay_stmt).all()}

    exp_month = func.to_char(func.date_trunc("month", Expense.expense_date), "YYYY-MM")
    exp_stmt = (
        select(exp_month.label("m"), func.coalesce(func.sum(Expense.amount), 0))
        .where(Expense.tenant_id == tenant_id, Expense.status != "cancelled", Expense.expense_date >= start)
        .group_by(exp_month)
    )
    if school_id:
        exp_stmt = exp_stmt.where(Expense.school_id == school_id)
    if branch_id:
        exp_stmt = exp_stmt.where(Expense.branch_id == branch_id)
    exp_map = {row[0]: float(row[1]) for row in db.execute(exp_stmt).all()}

    rev_month = func.to_char(func.date_trunc("month", RevenueEntry.entry_date), "YYYY-MM")
    rev_stmt = (
        select(rev_month.label("m"), func.coalesce(func.sum(RevenueEntry.amount), 0))
        .where(
            RevenueEntry.tenant_id == tenant_id,
            RevenueEntry.status == "received",
            RevenueEntry.entry_date >= start,
        )
        .group_by(rev_month)
    )
    if school_id:
        rev_stmt = rev_stmt.where(RevenueEntry.school_id == school_id)
    if branch_id:
        rev_stmt = rev_stmt.where(RevenueEntry.branch_id == branch_id)
    rev_map = {row[0]: float(row[1]) for row in db.execute(rev_stmt).all()}

    inst_base = (
        select(
            FeeInstallment.id.label("installment_id"),
            FeeInstallment.assignment_id.label("assignment_id"),
            FeeInstallment.student_id.label("student_id"),
            FeeInstallment.due_date.label("due_date"),
            FeeInstallment.amount.label("amount"),
            FeeInstallment.late_fee.label("late_fee"),
            FeeInstallment.discount_amount.label("discount_amount"),
            FeeInstallment.paid_amount.label("paid_amount"),
            StudentFeeAssignment.branch_id.label("branch_id"),
        )
        .join(StudentFeeAssignment, FeeInstallment.assignment_id == StudentFeeAssignment.id)
        .where(FeeInstallment.tenant_id == tenant_id)
    )
    if school_id:
        inst_base = inst_base.where(StudentFeeAssignment.school_id == school_id)
    if branch_id:
        inst_base = inst_base.where(StudentFeeAssignment.branch_id == branch_id)
    if academic_year_id:
        inst_base = inst_base.where(StudentFeeAssignment.academic_year_id == academic_year_id)
    inst_sub = inst_base.subquery()

    inst_month = func.to_char(func.date_trunc("month", inst_sub.c.due_date), "YYYY-MM")
    collected_month = select(
        inst_month.label("m"),
        func.coalesce(func.sum(inst_sub.c.paid_amount), 0),
    ).group_by(inst_month)
    coll_map = {row[0]: float(row[1]) for row in db.execute(collected_month).all()}

    outstanding_month = select(
        inst_month.label("m"),
        func.coalesce(
            func.sum(
                inst_sub.c.amount
                + inst_sub.c.late_fee
                - inst_sub.c.discount_amount
                - inst_sub.c.paid_amount
            ),
            0,
        ),
    ).group_by(inst_month)
    out_map = {row[0]: float(row[1]) for row in db.execute(outstanding_month).all()}

    income_vs = []
    for m in months_axis:
        key = m.strftime("%Y-%m")
        income_vs.append(
            {
                "label": m.strftime("%b %Y"),
                "income": round(pay_map.get(key, 0) + rev_map.get(key, 0), 2),
                "expense": round(exp_map.get(key, 0), 2),
            }
        )

    branch_rows = db.execute(
        select(
            Branch.id,
            Branch.name,
            func.coalesce(
                func.sum(inst_sub.c.amount + inst_sub.c.late_fee - inst_sub.c.discount_amount), 0
            ),
            func.coalesce(func.sum(inst_sub.c.paid_amount), 0),
        )
        .outerjoin(inst_sub, inst_sub.c.branch_id == Branch.id)
        .where(Branch.tenant_id == tenant_id)
        .group_by(Branch.id, Branch.name)
        .order_by(Branch.name)
    ).all()
    branch_performance = [
        {
            "branch_id": str(r[0]),
            "branch": r[1],
            "expected": as_str(r[2]),
            "collected": as_str(r[3]),
            "outstanding": as_str(money(r[2]) - money(r[3])),
        }
        for r in branch_rows
    ]

    class_rows = db.execute(
        select(
            SchoolClass.id,
            SchoolClass.name,
            SchoolClass.section,
            func.coalesce(
                func.sum(inst_sub.c.amount + inst_sub.c.late_fee - inst_sub.c.discount_amount), 0
            ),
            func.coalesce(func.sum(inst_sub.c.paid_amount), 0),
        )
        .join(Student, Student.class_id == SchoolClass.id)
        .join(inst_sub, inst_sub.c.student_id == Student.id)
        .where(SchoolClass.tenant_id == tenant_id)
        .group_by(SchoolClass.id, SchoolClass.name, SchoolClass.section)
        .order_by(SchoolClass.name)
    ).all()
    class_collection = [
        {
            "class_id": str(r[0]),
            "class": f"{r[1]}{(' - ' + r[2]) if r[2] else ''}",
            "expected": as_str(r[3]),
            "collected": as_str(r[4]),
            "outstanding": as_str(money(r[3]) - money(r[4])),
        }
        for r in class_rows
    ]

    method_stmt = (
        select(Payment.method, func.coalesce(func.sum(Payment.amount), 0))
        .where(
            Payment.tenant_id == tenant_id,
            Payment.status.in_(["success", "partially_refunded", "refunded"]),
            Payment.paid_at >= start,
        )
        .group_by(Payment.method)
    )
    if school_id:
        method_stmt = method_stmt.where(Payment.school_id == school_id)
    if branch_id:
        method_stmt = method_stmt.where(Payment.branch_id == branch_id)
    method_rows = db.execute(method_stmt).all()
    method_distribution = [{"label": r[0].title(), "value": round(float(r[1]), 2)} for r in method_rows]

    return {
        "monthly_revenue": _series(pay_stmt, pay_map),
        "monthly_expenses": _series(exp_stmt, exp_map),
        "fee_collection_trend": _series(collected_month, coll_map),
        "outstanding_trend": _series(outstanding_month, out_map),
        "income_vs_expenses": income_vs,
        "branch_performance": branch_performance,
        "class_collection": class_collection,
        "payment_method_distribution": method_distribution,
    }


def expense_breakdown(
    db: Session, *, tenant_id: uuid.UUID, school_id: uuid.UUID | None = None, date_from: date | None = None, date_to: date | None = None
) -> list[dict]:
    stmt = (
        select(
            ExpenseCategory.name,
            func.coalesce(func.sum(Expense.amount), 0),
        )
        .join(ExpenseCategory, Expense.category_id == ExpenseCategory.id, isouter=True)
        .where(Expense.tenant_id == tenant_id, Expense.status != "cancelled")
        .group_by(ExpenseCategory.name)
        .order_by(func.sum(Expense.amount).desc())
    )
    if school_id:
        stmt = stmt.where(Expense.school_id == school_id)
    if date_from:
        stmt = stmt.where(Expense.expense_date >= date_from)
    if date_to:
        stmt = stmt.where(Expense.expense_date <= date_to)
    return [{"category": r[0] or "Uncategorised", "amount": as_str(r[1])} for r in db.execute(stmt).all()]


def monthly_collection(db: Session, *, tenant_id: uuid.UUID, school_id: uuid.UUID | None = None) -> list[dict]:
    stmt = (
        select(
            func.to_char(func.date_trunc("month", Payment.paid_at), "YYYY-MM").label("m"),
            func.coalesce(func.sum(Payment.amount), 0),
        )
        .where(
            Payment.tenant_id == tenant_id,
            Payment.status.in_(["success", "partially_refunded", "refunded"]),
            Payment.paid_at.isnot(None),
        )
        .group_by("m")
        .order_by("m")
    )
    if school_id:
        stmt = stmt.where(Payment.school_id == school_id)
    return [{"month": r[0], "collected": as_str(r[1])} for r in db.execute(stmt).all()]

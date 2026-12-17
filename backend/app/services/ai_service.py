from __future__ import annotations

import uuid
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.integrations.ai import get_ai_provider
from app.models.fee import FeeInstallment, StudentFeeAssignment
from app.models.finance import Expense, ExpenseCategory, RevenueEntry
from app.models.payment import Payment
from app.models.student import Student
from app.models.tenant import Branch, SchoolClass
from app.services import analytics_service
from app.utils.money import as_str, money

ZERO = Decimal("0.00")


def _inr(value) -> str:
    return f"Rs. {as_str(value)}"


def _month_start(d: date) -> date:
    return d.replace(day=1)


def _classify(question: str) -> str:
    q = question.lower()
    def has(*words: str) -> bool:
        return any(w in q for w in words)

    if has("forecast", "predict", "next month", "expected revenue", "projection"):
        return "forecast"
    if has("compare", "last year", "year over year", "yoy", "versus last"):
        return "comparison"
    if has("anomaly", "unusual", "spike", "irregular"):
        return "anomaly"
    if has("highest expense", "most expense", "expense analysis", "where are we spending"):
        return "expense_analysis"
    if has("branch") and has("expense"):
        return "branch_expenses"
    if has("class") and has("pending", "outstanding", "due"):
        return "top_class_pending"
    if has("overdue", "defaulter", "defaulters", "late payment"):
        return "overdue_students"
    if has("outstanding", "pending fee", "unpaid", "due amount", "balance"):
        return "outstanding"
    if has("expense", "spend", "cost", "salaries"):
        return "expenses"
    if has("surplus", "profit", "operating"):
        return "surplus"
    if has("report", "summary", "financial statement", "overview"):
        return "report"
    if has("expected fee", "total fee", "billed", "assigned fee"):
        return "expected_fees"
    if has("revenue", "income", "collected", "collection", "earn"):
        return "revenue"
    return "report"


def _sum_payments(db: Session, tenant_id, *, start: date | None, end: date | None, school_id=None, branch_id=None):
    stmt = select(func.coalesce(func.sum(Payment.amount), 0)).where(
        Payment.tenant_id == tenant_id, Payment.status.in_(["success", "partially_refunded", "refunded"])
    )
    if start:
        stmt = stmt.where(Payment.paid_at >= datetime.combine(start, datetime.min.time(), tzinfo=timezone.utc))
    if end:
        stmt = stmt.where(Payment.paid_at <= datetime.combine(end, datetime.max.time(), tzinfo=timezone.utc))
    if school_id:
        stmt = stmt.where(Payment.school_id == school_id)
    if branch_id:
        stmt = stmt.where(Payment.branch_id == branch_id)
    return money(db.scalar(stmt) or 0)


def _sum_expenses(db: Session, tenant_id, *, start=None, end=None, school_id=None, branch_id=None):
    stmt = select(func.coalesce(func.sum(Expense.amount), 0)).where(
        Expense.tenant_id == tenant_id, Expense.status != "cancelled"
    )
    if start:
        stmt = stmt.where(Expense.expense_date >= start)
    if end:
        stmt = stmt.where(Expense.expense_date <= end)
    if school_id:
        stmt = stmt.where(Expense.school_id == school_id)
    if branch_id:
        stmt = stmt.where(Expense.branch_id == branch_id)
    return money(db.scalar(stmt) or 0)


def _sum_other_revenue(db: Session, tenant_id, *, start=None, end=None, school_id=None):
    stmt = select(func.coalesce(func.sum(RevenueEntry.amount), 0)).where(
        RevenueEntry.tenant_id == tenant_id, RevenueEntry.status == "received"
    )
    if start:
        stmt = stmt.where(RevenueEntry.entry_date >= start)
    if end:
        stmt = stmt.where(RevenueEntry.entry_date <= end)
    if school_id:
        stmt = stmt.where(RevenueEntry.school_id == school_id)
    return money(db.scalar(stmt) or 0)


def _outstanding_total(db: Session, tenant_id, school_id=None, branch_id=None):
    stmt = (
        select(
            func.coalesce(
                func.sum(
                    FeeInstallment.amount + FeeInstallment.late_fee - FeeInstallment.discount_amount - FeeInstallment.paid_amount
                ),
                0,
            )
        )
        .join(StudentFeeAssignment, FeeInstallment.assignment_id == StudentFeeAssignment.id)
        .where(
            FeeInstallment.tenant_id == tenant_id,
            FeeInstallment.status.notin_(["paid", "waived", "cancelled"]),
        )
    )
    if school_id:
        stmt = stmt.where(StudentFeeAssignment.school_id == school_id)
    if branch_id:
        stmt = stmt.where(StudentFeeAssignment.branch_id == branch_id)
    return money(db.scalar(stmt) or 0)


def _expected_total(db: Session, tenant_id, school_id=None, branch_id=None):
    stmt = (
        select(
            func.coalesce(
                func.sum(FeeInstallment.amount + FeeInstallment.late_fee - FeeInstallment.discount_amount), 0
            )
        )
        .join(StudentFeeAssignment, FeeInstallment.assignment_id == StudentFeeAssignment.id)
        .where(FeeInstallment.tenant_id == tenant_id)
    )
    if school_id:
        stmt = stmt.where(StudentFeeAssignment.school_id == school_id)
    if branch_id:
        stmt = stmt.where(StudentFeeAssignment.branch_id == branch_id)
    return money(db.scalar(stmt) or 0)


def _overdue_students(db: Session, tenant_id, school_id=None, limit: int = 10):
    stmt = (
        select(
            Student.id,
            Student.first_name,
            Student.last_name,
            Student.admission_no,
            func.coalesce(
                func.sum(
                    FeeInstallment.amount + FeeInstallment.late_fee - FeeInstallment.discount_amount - FeeInstallment.paid_amount
                ),
                0,
            ).label("due"),
        )
        .join(FeeInstallment, FeeInstallment.student_id == Student.id)
        .where(
            FeeInstallment.tenant_id == tenant_id,
            FeeInstallment.due_date < date.today(),
            FeeInstallment.status.notin_(["paid", "waived", "cancelled"]),
        )
        .group_by(Student.id, Student.first_name, Student.last_name, Student.admission_no)
        .having(
            func.sum(
                FeeInstallment.amount + FeeInstallment.late_fee - FeeInstallment.discount_amount - FeeInstallment.paid_amount
            )
            > 0
        )
        .order_by(func.sum(FeeInstallment.amount + FeeInstallment.late_fee - FeeInstallment.discount_amount - FeeInstallment.paid_amount).desc())
        .limit(limit)
    )
    if school_id:
        stmt = stmt.where(Student.school_id == school_id)
    rows = db.execute(stmt).all()
    return [
        {"student": f"{r[1]} {r[2]}", "admission_no": r[3], "outstanding": as_str(r[4])} for r in rows
    ]


def _top_class_pending(db: Session, tenant_id, school_id=None):
    stmt = (
        select(
            SchoolClass.name,
            SchoolClass.section,
            func.coalesce(
                func.sum(
                    FeeInstallment.amount + FeeInstallment.late_fee - FeeInstallment.discount_amount - FeeInstallment.paid_amount
                ),
                0,
            ).label("due"),
        )
        .join(Student, Student.class_id == SchoolClass.id)
        .join(FeeInstallment, FeeInstallment.student_id == Student.id)
        .where(
            FeeInstallment.tenant_id == tenant_id,
            FeeInstallment.status.notin_(["paid", "waived", "cancelled"]),
        )
        .group_by(SchoolClass.id, SchoolClass.name, SchoolClass.section)
        .order_by(func.sum(FeeInstallment.amount + FeeInstallment.late_fee - FeeInstallment.discount_amount - FeeInstallment.paid_amount).desc())
        .limit(10)
    )
    if school_id:
        stmt = stmt.where(SchoolClass.school_id == school_id)
    return [
        {"class": f"{r[0]}{(' - ' + r[1]) if r[1] else ''}", "outstanding": as_str(r[2])}
        for r in db.execute(stmt).all()
    ]


def _branch_expenses(db: Session, tenant_id, start=None, end=None, school_id=None):
    stmt = (
        select(Branch.name, func.coalesce(func.sum(Expense.amount), 0))
        .join(Expense, Expense.branch_id == Branch.id)
        .where(Branch.tenant_id == tenant_id, Expense.status != "cancelled")
        .group_by(Branch.id, Branch.name)
        .order_by(func.sum(Expense.amount).desc())
    )
    if start:
        stmt = stmt.where(Expense.expense_date >= start)
    if end:
        stmt = stmt.where(Expense.expense_date <= end)
    if school_id:
        stmt = stmt.where(Expense.school_id == school_id)
    return [{"branch": r[0], "amount": as_str(r[1])} for r in db.execute(stmt).all()]


def _expense_analysis(db: Session, tenant_id, start, end, school_id=None):
    stmt = (
        select(ExpenseCategory.name, func.coalesce(func.sum(Expense.amount), 0))
        .join(Expense, Expense.category_id == ExpenseCategory.id)
        .where(Expense.tenant_id == tenant_id, Expense.status != "cancelled", Expense.expense_date >= start, Expense.expense_date <= end)
        .group_by(ExpenseCategory.id, ExpenseCategory.name)
        .order_by(func.sum(Expense.amount).desc())
    )
    if school_id:
        stmt = stmt.where(Expense.school_id == school_id)
    rows = db.execute(stmt).all()
    total = sum((money(r[1]) for r in rows), ZERO)
    out = []
    for name, amt in rows:
        amt = money(amt)
        out.append(
            {
                "category": name,
                "amount": as_str(amt),
                "share": round(float(amt / total * 100) if total > 0 else 0, 1),
            }
        )
    return out


def _forecast(db: Session, tenant_id, school_id=None):
    collections = analytics_service.monthly_collection(db, tenant_id=tenant_id, school_id=school_id)
    last = collections[-3:] if collections else []
    values = [Decimal(c["collected"]) for c in last]
    projection = money(sum(values) / len(values)) if values else ZERO
    next_month = (_month_start(date.today()) + timedelta(days=32)).replace(day=1)
    return {
        "method": "average of last 3 months of collected fees",
        "history": collections[-6:],
        "next_month": next_month.isoformat(),
        "projected_collection": as_str(projection),
    }


def _comparison(db: Session, tenant_id, school_id=None):
    today = date.today()
    start_current = date(today.year, 1, 1)
    start_prev = date(today.year - 1, 1, 1)
    end_prev = date(today.year - 1, today.month, today.day)
    current = {
        "fees_collected": as_str(_sum_payments(db, tenant_id, start=start_current, end=today, school_id=school_id)),
        "expenses": as_str(_sum_expenses(db, tenant_id, start=start_current, end=today, school_id=school_id)),
    }
    previous = {
        "fees_collected": as_str(_sum_payments(db, tenant_id, start=start_prev, end=end_prev, school_id=school_id)),
        "expenses": as_str(_sum_expenses(db, tenant_id, start=start_prev, end=end_prev, school_id=school_id)),
    }
    return {"period_current": f"{start_current} to {today}", "period_previous": f"{start_prev} to {end_prev}", "current": current, "previous": previous}


def _anomaly(db: Session, tenant_id, school_id=None):
    today = date.today()
    current_start = _month_start(today)
    prev_end = current_start - timedelta(days=1)
    prev_start = _month_start(prev_end)
    current = {r["category"]: Decimal(r["amount"]) for r in _expense_analysis(db, tenant_id, current_start, today, school_id)}
    previous = {r["category"]: Decimal(r["amount"]) for r in _expense_analysis(db, tenant_id, prev_start, prev_end, school_id)}
    flags = []
    for category, amount in current.items():
        prev = previous.get(category, ZERO)
        if prev > 0:
            change = float((amount - prev) / prev * 100)
            if abs(change) >= 50:
                flags.append({"category": category, "current": as_str(amount), "previous": as_str(prev), "change_pct": round(change, 1)})
    return {"flags": flags, "note": "Flags categories with >=50% month-over-month change"}


def ask(db: Session, *, tenant_id: uuid.UUID, school_id: uuid.UUID | None, question: str, branch_id: uuid.UUID | None = None) -> dict:
    intent = _classify(question)
    today = date.today()
    month_start = _month_start(today)
    data: dict = {}
    answer_parts: list[str] = []
    follow_ups: list[str] = [
        "Which class has the highest pending fees?",
        "How much fee did we collect this month?",
        "What is our expected revenue next month?",
    ]

    if intent == "revenue":
        collected = _sum_payments(db, tenant_id, start=month_start, end=today, school_id=school_id, branch_id=branch_id)
        ytd = _sum_payments(db, tenant_id, start=date(today.year, 1, 1), end=today, school_id=school_id, branch_id=branch_id)
        other = _sum_other_revenue(db, tenant_id, start=month_start, end=today, school_id=school_id)
        data = {
            "this_month_fee_collection": as_str(collected),
            "year_to_date_collection": as_str(ytd),
            "other_revenue_this_month": as_str(other),
        }
        answer_parts.append(
            f"This month's fee collection is {_inr(collected)}. Year-to-date fee collection is {_inr(ytd)}, "
            f"and other revenue this month is {_inr(other)}."
        )
    elif intent == "outstanding":
        outstanding = _outstanding_total(db, tenant_id, school_id=school_id, branch_id=branch_id)
        expected = _expected_total(db, tenant_id, school_id=school_id, branch_id=branch_id)
        pct = float(outstanding / expected * 100) if expected > 0 else 0
        data = {"total_expected": as_str(expected), "outstanding": as_str(outstanding), "outstanding_pct": round(pct, 2)}
        answer_parts.append(
            f"Total outstanding fees are {_inr(outstanding)}, which is {pct:.1f}% of the expected {_inr(expected)}."
        )
    elif intent == "overdue_students":
        students = _overdue_students(db, tenant_id, school_id=school_id)
        data = {"overdue_students": students}
        if students:
            answer_parts.append(
                f"{len(students)} students have overdue balances. The largest is {students[0]['student']} "
                f"(admission {students[0]['admission_no']}) with {_inr(students[0]['outstanding'])} outstanding."
            )
        else:
            answer_parts.append("There are no students with overdue fee balances. Excellent collection health.")
    elif intent == "top_class_pending":
        classes = _top_class_pending(db, tenant_id, school_id=school_id)
        data = {"class_pending": classes}
        if classes:
            answer_parts.append(
                f"The class with the highest pending fees is {classes[0]['class']} with {_inr(classes[0]['outstanding'])} outstanding."
            )
        else:
            answer_parts.append("No class currently has pending fees.")
    elif intent == "expenses":
        total = _sum_expenses(db, tenant_id, start=month_start, end=today, school_id=school_id, branch_id=branch_id)
        breakdown = _expense_analysis(db, tenant_id, month_start, today, school_id)
        data = {"this_month_expenses": as_str(total), "breakdown": breakdown}
        top = breakdown[0]["category"] if breakdown else "n/a"
        answer_parts.append(
            f"Expenses this month total {_inr(total)}. The largest category is {top}." if breakdown
            else f"Expenses this month total {_inr(total)} with no categorised entries yet."
        )
    elif intent == "expense_analysis":
        breakdown = _expense_analysis(db, tenant_id, month_start, today, school_id)
        data = {"breakdown": breakdown}
        if breakdown:
            answer_parts.append(
                f"The largest expense category this month is {breakdown[0]['category']} at {_inr(breakdown[0]['amount'])} "
                f"({breakdown[0]['share']}% of spend)."
            )
        else:
            answer_parts.append("No expenses recorded this month yet.")
    elif intent == "branch_expenses":
        rows = _branch_expenses(db, tenant_id, month_start, today, school_id)
        data = {"branch_expenses": rows}
        if rows:
            answer_parts.append(f"{rows[0]['branch']} has the highest expenses this month at {_inr(rows[0]['amount'])}.")
        else:
            answer_parts.append("No branch-level expenses recorded this month.")
    elif intent == "forecast":
        forecast = _forecast(db, tenant_id, school_id)
        data = forecast
        answer_parts.append(
            f"Based on the {forecast['method']}, next month's projected fee collection is "
            f"{_inr(forecast['projected_collection'])} (for {forecast['next_month']}). "
            "This is a statistical estimate, not a guarantee."
        )
    elif intent == "comparison":
        comparison = _comparison(db, tenant_id, school_id)
        data = comparison
        cur = Decimal(comparison["current"]["fees_collected"])
        prev = Decimal(comparison["previous"]["fees_collected"])
        change = float((cur - prev) / prev * 100) if prev > 0 else None
        change_txt = f"{change:+.1f}%" if change is not None else "not comparable (no prior data)"
        answer_parts.append(
            f"Fee collection for {comparison['period_current']} is {_inr(cur)} versus {_inr(prev)} "
            f"for {comparison['period_previous']} ({change_txt})."
        )
    elif intent == "anomaly":
        anomaly = _anomaly(db, tenant_id, school_id)
        data = anomaly
        if anomaly["flags"]:
            answer_parts.append(
                "Potential expense anomalies detected: "
                + "; ".join(f"{f['category']} {f['change_pct']:+.1f}%" for f in anomaly["flags"])
                + "."
            )
        else:
            answer_parts.append("No significant expense anomalies (>=50% month-over-month change) were detected.")
    elif intent == "expected_fees":
        expected = _expected_total(db, tenant_id, school_id=school_id, branch_id=branch_id)
        collected = _sum_payments(db, tenant_id, start=None, end=None, school_id=school_id, branch_id=branch_id)
        data = {"expected": as_str(expected), "collected": as_str(collected)}
        answer_parts.append(f"Total assigned (billed) fees are {_inr(expected)} and {_inr(collected)} has been collected so far.")
    elif intent == "surplus":
        collected = _sum_payments(db, tenant_id, start=month_start, end=today, school_id=school_id, branch_id=branch_id)
        expenses = _sum_expenses(db, tenant_id, start=month_start, end=today, school_id=school_id, branch_id=branch_id)
        other = _sum_other_revenue(db, tenant_id, start=month_start, end=today, school_id=school_id)
        surplus = money(collected + other - expenses)
        data = {"collected": as_str(collected), "other_revenue": as_str(other), "expenses": as_str(expenses), "surplus": as_str(surplus)}
        answer_parts.append(f"Operating surplus this month is {_inr(surplus)} ({_inr(collected)} fees + {_inr(other)} other revenue - {_inr(expenses)} expenses).")
    else:  # report
        summary = analytics_service.dashboard_summary(db, tenant_id=tenant_id, school_id=school_id, branch_id=branch_id)
        data = summary
        answer_parts.append(
            "Financial summary: expected fees {e}, collected {c} ({p}%), outstanding {o}, expenses {x}, "
            "other revenue {r}, operating surplus {s}.".format(
                e=_inr(summary["total_expected_fees"]),
                c=_inr(summary["total_collected"]),
                p=summary["collection_percentage"],
                o=_inr(summary["outstanding_fees"]),
                x=_inr(summary["total_expenses"]),
                r=_inr(summary["other_revenue"]),
                s=_inr(summary["operating_surplus"]),
            )
        )

    deterministic = " ".join(answer_parts)
    provider = get_ai_provider()
    if not provider.is_mock:
        try:
            deterministic = provider.generate_text(
                system=(
                    "You are School360 AI's financial analyst. Answer ONLY using the provided JSON data. "
                    "Do not invent numbers. Be concise and professional. Currency is INR."
                ),
                prompt=f"Question: {question}\nGrounded data: {data}\n\nWrite the final answer.",
            )
        except Exception:
            pass

    return {
        "answer": deterministic,
        "intent": intent,
        "data": data,
        "provider": provider.name,
        "suggested_follow_ups": follow_ups,
    }

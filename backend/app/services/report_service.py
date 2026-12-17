from __future__ import annotations

import csv
import io
import uuid
from datetime import date
from decimal import Decimal

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.exceptions import ValidationAppError
from app.models.finance import Expense, ExpenseCategory, RevenueEntry
from app.models.fee import FeeInstallment, StudentFeeAssignment
from app.models.marketing import AdmissionLead
from app.models.payment import Payment
from app.models.student import Student
from app.utils.money import as_str


def _students(db: Session, tenant_id, school_id=None, branch_id=None):
    stmt = select(Student).where(Student.tenant_id == tenant_id)
    if school_id:
        stmt = stmt.where(Student.school_id == school_id)
    if branch_id:
        stmt = stmt.where(Student.branch_id == branch_id)
    return db.scalars(stmt.order_by(Student.admission_no)).all()


def _rows(kind: str, db: Session, *, tenant_id, school_id=None, branch_id=None, date_from=None, date_to=None):
    if kind == "student_fees":
        rows = [["Admission No", "Student", "Branch ID", "Assigned", "Paid", "Balance", "Status"]]
        for student in _students(db, tenant_id, school_id, branch_id):
            assignments = db.scalars(
                select(StudentFeeAssignment).where(StudentFeeAssignment.student_id == student.id)
            ).all()
            assigned = sum((Decimal(a.total_amount) for a in assignments), Decimal("0"))
            paid = Decimal("0")
            balance = Decimal("0")
            if assignments:
                installments = db.scalars(
                    select(FeeInstallment).where(
                        FeeInstallment.assignment_id.in_([a.id for a in assignments])
                    )
                ).all()
                paid = sum((Decimal(i.paid_amount) for i in installments), Decimal("0"))
                balance = sum((i.balance for i in installments), Decimal("0"))
            rows.append(
                [student.admission_no, student.full_name, str(student.branch_id), as_str(assigned), as_str(paid), as_str(balance), student.status]
            )
        return rows

    if kind == "outstanding":
        stmt = (
            select(FeeInstallment, Student)
            .join(Student, FeeInstallment.student_id == Student.id)
            .where(
                FeeInstallment.tenant_id == tenant_id,
                FeeInstallment.amount + FeeInstallment.late_fee - FeeInstallment.discount_amount - FeeInstallment.paid_amount > 0,
            )
            .order_by(FeeInstallment.due_date)
        )
        if school_id:
            stmt = stmt.where(Student.school_id == school_id)
        if branch_id:
            stmt = stmt.where(Student.branch_id == branch_id)
        rows = [["Admission No", "Student", "Installment", "Due Date", "Amount", "Paid", "Balance", "Status"]]
        for inst, student in db.execute(stmt).all():
            rows.append(
                [student.admission_no, student.full_name, inst.name, inst.due_date.isoformat(), as_str(inst.amount), as_str(inst.paid_amount), as_str(inst.balance), inst.status]
            )
        return rows

    if kind == "payments":
        stmt = select(Payment).where(Payment.tenant_id == tenant_id)
        if school_id:
            stmt = stmt.where(Payment.school_id == school_id)
        if branch_id:
            stmt = stmt.where(Payment.branch_id == branch_id)
        if date_from:
            stmt = stmt.where(func.date(Payment.paid_at) >= date_from)
        if date_to:
            stmt = stmt.where(func.date(Payment.paid_at) <= date_to)
        rows = [["Receipt", "Student ID", "Amount", "Method", "Status", "Paid At", "Reference"]]
        for p in db.scalars(stmt.order_by(Payment.paid_at.desc().nullslast())).all():
            rows.append([p.receipt_no or "", str(p.student_id), as_str(p.amount), p.method, p.status, p.paid_at.isoformat() if p.paid_at else "", p.reference or ""])
        return rows

    if kind == "expenses":
        stmt = (
            select(Expense, ExpenseCategory.name)
            .join(ExpenseCategory, Expense.category_id == ExpenseCategory.id, isouter=True)
            .where(Expense.tenant_id == tenant_id)
        )
        if school_id:
            stmt = stmt.where(Expense.school_id == school_id)
        if branch_id:
            stmt = stmt.where(Expense.branch_id == branch_id)
        if date_from:
            stmt = stmt.where(Expense.expense_date >= date_from)
        if date_to:
            stmt = stmt.where(Expense.expense_date <= date_to)
        rows = [["Date", "Category", "Vendor", "Amount", "Status", "Description"]]
        for expense, cat in db.execute(stmt.order_by(Expense.expense_date.desc())).all():
            rows.append([expense.expense_date.isoformat(), cat or "Uncategorised", expense.vendor or "", as_str(expense.amount), expense.status, (expense.description or "")[:200]])
        return rows

    if kind == "revenue":
        stmt = select(RevenueEntry).where(RevenueEntry.tenant_id == tenant_id)
        if school_id:
            stmt = stmt.where(RevenueEntry.school_id == school_id)
        if branch_id:
            stmt = stmt.where(RevenueEntry.branch_id == branch_id)
        if date_from:
            stmt = stmt.where(RevenueEntry.entry_date >= date_from)
        if date_to:
            stmt = stmt.where(RevenueEntry.entry_date <= date_to)
        rows = [["Date", "Source", "Amount", "Status", "Description"]]
        for r in db.scalars(stmt.order_by(RevenueEntry.entry_date.desc())).all():
            rows.append([r.entry_date.isoformat(), r.source or "", as_str(r.amount), r.status, (r.description or "")[:200]])
        return rows

    if kind == "branch_summary":
        rows = [["Branch", "Expected Fees", "Collected", "Outstanding", "Expenses"]]
        branch_stmt = select(StudentFeeAssignment.branch_id, func.sum(StudentFeeAssignment.total_amount)).where(StudentFeeAssignment.tenant_id == tenant_id)
        if school_id:
            branch_stmt = branch_stmt.where(StudentFeeAssignment.school_id == school_id)
        expected = {r[0]: Decimal(r[1]) for r in db.execute(branch_stmt.group_by(StudentFeeAssignment.branch_id)).all()}
        from app.models.tenant import Branch

        for branch in db.scalars(select(Branch).where(Branch.tenant_id == tenant_id)).all():
            exp = expected.get(branch.id, Decimal("0"))
            collected = db.scalar(
                select(func.coalesce(func.sum(Payment.amount), 0)).where(
                    Payment.tenant_id == tenant_id, Payment.branch_id == branch.id, Payment.status.in_(["success", "partially_refunded", "refunded"])
                )
            ) or 0
            expenses = db.scalar(
                select(func.coalesce(func.sum(Expense.amount), 0)).where(
                    Expense.tenant_id == tenant_id, Expense.branch_id == branch.id, Expense.status != "cancelled"
                )
            ) or 0
            rows.append([branch.name, as_str(exp), as_str(collected), as_str(Decimal(exp) - Decimal(collected)), as_str(expenses)])
        return rows

    if kind == "leads":
        stmt = select(AdmissionLead).where(AdmissionLead.tenant_id == tenant_id)
        if school_id:
            stmt = stmt.where(AdmissionLead.school_id == school_id)
        if branch_id:
            stmt = stmt.where(AdmissionLead.branch_id == branch_id)
        rows = [["Student", "Parent", "Phone", "Stage", "Source", "Estimated Value", "Created"]]
        for lead in db.scalars(stmt.order_by(AdmissionLead.created_at.desc())).all():
            rows.append([lead.student_name, lead.parent_name, lead.phone, lead.stage, lead.source, as_str(lead.estimated_value), lead.created_at.isoformat()])
        return rows

    raise ValidationAppError(f"Unknown report kind: {kind}")


def _to_csv(rows: list[list]) -> bytes:
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerows(rows)
    return buffer.getvalue().encode("utf-8")


def _to_xlsx(rows: list[list], title: str) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = title[:31]
    header_fill = PatternFill("solid", fgColor="0F766E")
    for col_idx, value in enumerate(rows[0] if rows else [], start=1):
        cell = ws.cell(row=1, column=col_idx, value=value)
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = header_fill
    for row in rows[1:]:
        ws.append(row)
    for i, column in enumerate(ws.columns, start=1):
        max_len = max(len(str(c.value)) if c.value is not None else 0 for c in column)
        ws.column_dimensions[ws.cell(row=1, column=i).column_letter].width = min(max_len + 3, 50)
    buffer = io.BytesIO()
    wb.save(buffer)
    return buffer.getvalue()


def _to_pdf(rows: list[list], title: str) -> bytes:
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=landscape(A4), title=title)
    styles = getSampleStyleSheet()
    elements = [Paragraph(title, styles["Title"]), Spacer(1, 12)]
    if rows:
        table = Table(rows, repeatRows=1)
        table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0f766e")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 7),
                    ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#cbd5e1")),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f1f5f9")]),
                ]
            )
        )
        elements.append(table)
    else:
        elements.append(Paragraph("No data available for the selected filters.", styles["Normal"]))
    doc.build(elements)
    return buffer.getvalue()


def generate_report(
    db: Session,
    *,
    kind: str,
    fmt: str,
    tenant_id: uuid.UUID,
    school_id: uuid.UUID | None = None,
    branch_id: uuid.UUID | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
) -> tuple[bytes, str, str]:
    rows = _rows(
        kind,
        db,
        tenant_id=tenant_id,
        school_id=school_id,
        branch_id=branch_id,
        date_from=date_from,
        date_to=date_to,
    )
    stem = f"{kind}_{date.today().isoformat()}"
    if fmt == "csv":
        return _to_csv(rows), f"{stem}.csv", "text/csv"
    if fmt == "xlsx":
        return (
            _to_xlsx(rows, kind.replace("_", " ").title()),
            f"{stem}.xlsx",
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
    if fmt == "pdf":
        return _to_pdf(rows, kind.replace("_", " ").title()), f"{stem}.pdf", "application/pdf"
    raise ValidationAppError("fmt must be one of csv, xlsx, pdf")

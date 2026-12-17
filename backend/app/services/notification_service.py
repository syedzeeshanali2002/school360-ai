from __future__ import annotations

import logging
import uuid
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.integrations.whatsapp import get_whatsapp_provider
from app.models.fee import FeeInstallment, StudentFeeAssignment
from app.models.notification import (
    NotificationLog,
    NotificationPreference,
    ReminderRule,
    WhatsAppTemplate,
)
from app.models.student import Parent, Student, student_parents
from app.models.tenant import School
from app.services import fee_service
from app.utils.money import as_str

logger = logging.getLogger("school360.reminders")

DEFAULT_PRE_DUE = [60, 30, 15, 5, 0]
DEFAULT_OVERDUE = [1, 3, 7, 15, 30, 45]

DEFAULT_TEMPLATE_BODY = (
    "Dear {{parent_name}},\n\n"
    "This is a friendly reminder that the fee installment of Rs. {{amount}} for "
    "{{student_name}} is due on {{due_date}}.\n\n"
    "Please complete the payment using the link below:\n{{payment_link}}\n\n"
    "Thank you,\n{{school_name}}"
)

VARIABLES = ["parent_name", "student_name", "amount", "due_date", "payment_link", "school_name"]


def ensure_school_defaults(db: Session, *, tenant_id: uuid.UUID, school_id: uuid.UUID) -> None:
    template = db.scalar(
        select(WhatsAppTemplate).where(
            WhatsAppTemplate.school_id == school_id,
            WhatsAppTemplate.meta_template_name == "fee_reminder",
        )
    )
    if template is None:
        template = WhatsAppTemplate(
            tenant_id=tenant_id,
            school_id=school_id,
            name="Fee Reminder",
            meta_template_name="fee_reminder",
            language="en",
            category="UTILITY",
            body=DEFAULT_TEMPLATE_BODY,
            variables=VARIABLES,
            status="approved",
            is_active=True,
        )
        db.add(template)
        db.flush()

    existing = {
        (r.reminder_type, r.timing_days)
        for r in db.scalars(select(ReminderRule).where(ReminderRule.school_id == school_id)).all()
    }
    for days in DEFAULT_PRE_DUE:
        if ("pre_due", days) not in existing:
            db.add(
                ReminderRule(
                    tenant_id=tenant_id,
                    school_id=school_id,
                    name=f"Pre-due {days} days" if days else "Due date reminder",
                    reminder_type="pre_due",
                    timing_days=days,
                    send_time=time(9, 0),
                    channel="whatsapp",
                    template_id=template.id,
                    is_active=True,
                )
            )
    for days in DEFAULT_OVERDUE:
        if ("overdue", days) not in existing:
            db.add(
                ReminderRule(
                    tenant_id=tenant_id,
                    school_id=school_id,
                    name=f"Overdue {days} day(s)",
                    reminder_type="overdue",
                    timing_days=days,
                    send_time=time(9, 0),
                    channel="whatsapp",
                    template_id=template.id,
                    is_active=True,
                )
            )
    db.flush()


def _target_due_date(rule: ReminderRule, today: date) -> date:
    if rule.reminder_type == "pre_due":
        return today + timedelta(days=rule.timing_days)
    return today - timedelta(days=rule.timing_days)


def _payment_link(installment_id: uuid.UUID) -> str:
    base = settings.backend_cors_origins[0] if settings.backend_cors_origins else "http://localhost:3000"
    return f"{base}/pay/{installment_id}"


def _render(template: WhatsAppTemplate, values: dict[str, str]) -> str:
    body = template.body
    for key, val in values.items():
        body = body.replace("{{" + key + "}}", val)
    return body


def build_and_queue_reminders(
    db: Session,
    *,
    tenant_id: uuid.UUID,
    school_id: uuid.UUID,
    today: date | None = None,
    rule_id: uuid.UUID | None = None,
) -> dict:
    today = today or date.today()
    rules_stmt = select(ReminderRule).where(
        ReminderRule.tenant_id == tenant_id,
        ReminderRule.school_id == school_id,
        ReminderRule.is_active.is_(True),
    )
    if rule_id:
        rules_stmt = rules_stmt.where(ReminderRule.id == rule_id)
    rules = db.scalars(rules_stmt).all()

    queued = 0
    skipped = 0
    details: list[dict] = []

    for rule in rules:
        target_date = _target_due_date(rule, today)
        installments = db.scalars(
            select(FeeInstallment)
            .join(StudentFeeAssignment, FeeInstallment.assignment_id == StudentFeeAssignment.id)
            .where(
                FeeInstallment.tenant_id == tenant_id,
                FeeInstallment.due_date == target_date,
                FeeInstallment.reminders_paused.is_(False),
                FeeInstallment.status.notin_(["paid", "waived", "cancelled"]),
                StudentFeeAssignment.school_id == school_id,
            )
        ).all()

        for installment in installments:
            if installment.balance <= 0:
                skipped += 1
                continue
            student = db.get(Student, installment.student_id)
            if student is None:
                skipped += 1
                continue
            parent_rows = db.execute(
                select(Parent).join(student_parents, student_parents.c.parent_id == Parent.id).where(
                    student_parents.c.student_id == student.id
                )
            ).scalars().all()
            if not parent_rows:
                skipped += 1
                details.append({"installment_id": str(installment.id), "reason": "no_parent"})
                continue

            template = db.get(WhatsAppTemplate, rule.template_id) if rule.template_id else None
            if template is None:
                template = db.scalar(
                    select(WhatsAppTemplate).where(
                        WhatsAppTemplate.school_id == school_id,
                        WhatsAppTemplate.meta_template_name == "fee_reminder",
                    )
                )
            if template is None:
                skipped += 1
                details.append({"installment_id": str(installment.id), "reason": "no_template"})
                continue

            for parent in parent_rows:
                pref = db.scalar(
                    select(NotificationPreference).where(NotificationPreference.parent_id == parent.id)
                )
                opted_in = bool(pref and pref.whatsapp_opted_in)
                if rule.channel == "whatsapp" and not (pref and pref.whatsapp_opted_in):
                    skipped += 1
                    details.append({"installment_id": str(installment.id), "parent_id": str(parent.id), "reason": "not_opted_in"})
                    continue
                if rule.channel == "email" and not (pref and pref.email_opted_in):
                    skipped += 1
                    details.append({"installment_id": str(installment.id), "parent_id": str(parent.id), "reason": "not_opted_in"})
                    continue
                if not parent.phone and rule.channel == "whatsapp":
                    skipped += 1
                    details.append({"installment_id": str(installment.id), "parent_id": str(parent.id), "reason": "no_phone"})
                    continue

                dedupe_key = (
                    f"{installment.id}:{rule.id}:{parent.id}:{rule.channel}:{installment.due_date.isoformat()}"
                )
                exists = db.scalar(select(NotificationLog).where(NotificationLog.dedupe_key == dedupe_key))
                if exists:
                    skipped += 1
                    continue

                values = {
                    "parent_name": parent.full_name,
                    "student_name": student.full_name,
                    "amount": as_str(installment.balance),
                    "due_date": installment.due_date.strftime("%d %b %Y"),
                    "payment_link": _payment_link(installment.id),
                    "school_name": db.scalar(select(School.name).where(School.id == school_id)) or "School",
                }
                log = NotificationLog(
                    tenant_id=tenant_id,
                    school_id=school_id,
                    student_id=student.id,
                    parent_id=parent.id,
                    installment_id=installment.id,
                    template_id=template.id,
                    rule_id=rule.id,
                    channel=rule.channel,
                    recipient=parent.phone or parent.email or "",
                    status="queued",
                    payload={
                        "template": template.meta_template_name,
                        "language": template.language,
                        "body": _render(template, values),
                        "variables": [values.get(v, "") for v in template.variables],
                        "opted_in": opted_in,
                    },
                    dedupe_key=dedupe_key,
                    scheduled_for=datetime.now(timezone.utc),
                )
                db.add(log)
                queued += 1
    db.flush()
    return {"queued": queued, "skipped": skipped, "details": details}


def dispatch_queued(db: Session, *, limit: int = 100, max_attempts: int = 3) -> dict:
    provider = get_whatsapp_provider()
    logs = db.scalars(
        select(NotificationLog)
        .where(
            NotificationLog.status == "queued",
            NotificationLog.attempts < max_attempts,
        )
        .order_by(NotificationLog.scheduled_for.asc().nulls_first())
        .limit(limit)
    ).all()

    sent = 0
    failed = 0
    skipped = 0
    for log in logs:
        log.attempts += 1
        if log.installment_id:
            installment = db.get(FeeInstallment, log.installment_id)
            if installment is None or installment.balance <= 0 or installment.reminders_paused:
                log.status = "skipped"
                log.error = "No outstanding balance or reminders paused"
                skipped += 1
                db.flush()
                continue
        if not log.recipient:
            log.status = "failed"
            log.error = "Missing recipient"
            failed += 1
            db.flush()
            continue
        payload = log.payload or {}
        try:
            result = provider.send_template(
                to=log.recipient,
                template_name=payload.get("template", "fee_reminder"),
                language=payload.get("language", "en"),
                variables=payload.get("variables", []),
                payment_link=None,
            )
            log.status = "sent"
            log.external_id = result.get("id")
            log.sent_at = datetime.now(timezone.utc)
            log.error = None
            sent += 1
        except Exception as exc:  # pragma: no cover - network path
            log.status = "queued" if log.attempts < max_attempts else "failed"
            log.error = str(exc)[:1000]
            failed += 1
            logger.warning("Reminder send failed (attempt %s): %s", log.attempts, exc)
        db.flush()

    return {"sent": sent, "failed": failed, "skipped": skipped}


def update_status_from_webhook(db: Session, *, external_id: str, status: str) -> bool:
    log = db.scalar(select(NotificationLog).where(NotificationLog.external_id == external_id))
    if log is None:
        return False
    now = datetime.now(timezone.utc)
    if status == "delivered":
        log.status = "delivered"
        log.delivered_at = now
    elif status == "read":
        log.status = "read"
        log.read_at = now
        if log.delivered_at is None:
            log.delivered_at = now
    elif status == "failed":
        log.status = "failed"
    db.flush()
    return True


def run_due_reminders_for_all(db: Session, today: date | None = None) -> dict:
    schools = db.scalars(select(School).where(School.is_active.is_(True))).all()
    totals = {"queued": 0, "skipped": 0, "sent": 0, "failed": 0}
    for school in schools:
        result = build_and_queue_reminders(db, tenant_id=school.tenant_id, school_id=school.id, today=today)
        totals["queued"] += result["queued"]
        totals["skipped"] += result["skipped"]
    dispatched = dispatch_queued(db, limit=500)
    totals["sent"] = dispatched["sent"]
    totals["failed"] = dispatched["failed"]
    return totals

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.v1._common import get_school, scoped_tenant
from app.core.audit import record_audit
from app.core.deps import TenantScope, get_scope, require_permissions
from app.core.exceptions import NotFoundError
from app.db.session import get_db
from app.models.fee import FeeInstallment
from app.models.notification import NotificationLog, ReminderRule, WhatsAppTemplate
from app.models.student import Student
from app.models.user import User
from app.schemas.notification import (
    DispatchResponse,
    NotificationLogOut,
    PauseRemindersRequest,
    RuleCreate,
    RuleOut,
    RuleUpdate,
    TemplateCreate,
    TemplateOut,
)
from app.services import notification_service

router = APIRouter()


@router.get("/reminders/templates", response_model=list[TemplateOut])
def list_templates(
    school_id: uuid.UUID | None = None,
    scope: TenantScope = Depends(get_scope),
    db: Session = Depends(get_db),
):
    tenant_id = scoped_tenant(scope)
    stmt = select(WhatsAppTemplate).where(WhatsAppTemplate.tenant_id == tenant_id).order_by(WhatsAppTemplate.name)
    if school_id:
        stmt = stmt.where(WhatsAppTemplate.school_id == school_id)
    return db.scalars(stmt).all()


@router.post("/reminders/templates", response_model=TemplateOut, status_code=201)
def create_template(
    payload: TemplateCreate,
    user: User = Depends(require_permissions("whatsapp:write")),
    scope: TenantScope = Depends(get_scope),
    db: Session = Depends(get_db),
):
    tenant_id = scoped_tenant(scope)
    get_school(db, scope, payload.school_id)
    template = WhatsAppTemplate(
        tenant_id=tenant_id,
        school_id=payload.school_id,
        name=payload.name,
        meta_template_name=payload.meta_template_name,
        language=payload.language,
        category=payload.category,
        body=payload.body,
        variables=payload.variables,
        status="draft",
    )
    db.add(template)
    record_audit(db, user=user, action="whatsapp_template.create", entity_type="whatsapp_template", entity_id=template.id)
    db.commit()
    db.refresh(template)
    return template


@router.get("/reminders/rules", response_model=list[RuleOut])
def list_rules(
    school_id: uuid.UUID | None = None,
    scope: TenantScope = Depends(get_scope),
    db: Session = Depends(get_db),
):
    tenant_id = scoped_tenant(scope)
    stmt = select(ReminderRule).where(ReminderRule.tenant_id == tenant_id).order_by(
        ReminderRule.reminder_type, ReminderRule.timing_days
    )
    if school_id:
        stmt = stmt.where(ReminderRule.school_id == school_id)
    return db.scalars(stmt).all()


@router.post("/reminders/rules", response_model=RuleOut, status_code=201)
def create_rule(
    payload: RuleCreate,
    user: User = Depends(require_permissions("whatsapp:write")),
    scope: TenantScope = Depends(get_scope),
    db: Session = Depends(get_db),
):
    tenant_id = scoped_tenant(scope)
    get_school(db, scope, payload.school_id)
    rule = ReminderRule(
        tenant_id=tenant_id,
        school_id=payload.school_id,
        name=payload.name,
        reminder_type=payload.reminder_type,
        timing_days=payload.timing_days,
        send_time=payload.send_time,
        channel=payload.channel,
        template_id=payload.template_id,
        is_active=payload.is_active,
    )
    db.add(rule)
    record_audit(db, user=user, action="reminder_rule.create", entity_type="reminder_rule", entity_id=rule.id)
    db.commit()
    db.refresh(rule)
    return rule


@router.patch("/reminders/rules/{rule_id}", response_model=RuleOut)
def update_rule(
    rule_id: uuid.UUID,
    payload: RuleUpdate,
    user: User = Depends(require_permissions("whatsapp:write")),
    scope: TenantScope = Depends(get_scope),
    db: Session = Depends(get_db),
):
    rule = db.get(ReminderRule, rule_id)
    if rule is None or rule.tenant_id != scoped_tenant(scope):
        raise NotFoundError("Reminder rule")
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(rule, field, value)
    record_audit(db, user=user, action="reminder_rule.update", entity_type="reminder_rule", entity_id=rule.id)
    db.commit()
    db.refresh(rule)
    return rule


@router.get("/reminders/logs", response_model=dict)
def list_logs(
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    school_id: uuid.UUID | None = None,
    student_id: uuid.UUID | None = None,
    status: str | None = None,
    scope: TenantScope = Depends(get_scope),
    db: Session = Depends(get_db),
):
    tenant_id = scoped_tenant(scope)
    stmt = select(NotificationLog).where(NotificationLog.tenant_id == tenant_id)
    count_stmt = select(func.count(NotificationLog.id)).where(NotificationLog.tenant_id == tenant_id)
    for condition in [
        (NotificationLog.school_id == school_id) if school_id else None,
        (NotificationLog.student_id == student_id) if student_id else None,
        (NotificationLog.status == status) if status else None,
    ]:
        if condition is not None:
            stmt = stmt.where(condition)
            count_stmt = count_stmt.where(condition)
    total = int(db.scalar(count_stmt) or 0)
    rows = db.scalars(
        stmt.order_by(NotificationLog.created_at.desc()).offset((page - 1) * page_size).limit(page_size)
    ).all()
    return {
        "items": [NotificationLogOut.model_validate(r).model_dump(mode="json") for r in rows],
        "total": total,
        "page": page,
        "page_size": page_size,
        "pages": max(1, (total + page_size - 1) // page_size),
    }


@router.post("/reminders/dispatch", response_model=DispatchResponse)
def dispatch_reminders(
    school_id: uuid.UUID,
    run_for_date: str | None = None,
    user: User = Depends(require_permissions("whatsapp:write")),
    scope: TenantScope = Depends(get_scope),
    db: Session = Depends(get_db),
):
    tenant_id = scoped_tenant(scope)
    get_school(db, scope, school_id)
    from datetime import date as date_cls

    target = date_cls.fromisoformat(run_for_date) if run_for_date else date_cls.today()
    result = notification_service.build_and_queue_reminders(
        db, tenant_id=tenant_id, school_id=school_id, today=target
    )
    dispatched = notification_service.dispatch_queued(db, limit=500)
    record_audit(db, user=user, action="reminders.dispatch", entity_type="school", entity_id=school_id, after={"queued": result["queued"], "sent": dispatched["sent"]})
    db.commit()
    return DispatchResponse(
        queued=result["queued"],
        skipped=result["skipped"],
        details=result["details"][:50],
    )


@router.post("/reminders/pause")
def pause_reminders(
    payload: PauseRemindersRequest,
    user: User = Depends(require_permissions("whatsapp:write")),
    scope: TenantScope = Depends(get_scope),
    db: Session = Depends(get_db),
):
    tenant_id = scoped_tenant(scope)
    count = 0
    if payload.installment_id:
        installment = db.get(FeeInstallment, payload.installment_id)
        if installment is None or installment.tenant_id != tenant_id:
            raise NotFoundError("Fee installment")
        installment.reminders_paused = payload.paused
        count = 1
    elif payload.student_id:
        student = db.get(Student, payload.student_id)
        if student is None or student.tenant_id != tenant_id:
            raise NotFoundError("Student")
        installments = db.scalars(
            select(FeeInstallment).where(
                FeeInstallment.student_id == payload.student_id,
                FeeInstallment.status.notin_(["paid", "waived", "cancelled"]),
            )
        ).all()
        for installment in installments:
            installment.reminders_paused = payload.paused
        count = len(installments)
    else:
        from app.core.exceptions import ValidationAppError

        raise ValidationAppError("Provide student_id or installment_id")
    record_audit(db, user=user, action="reminders.pause" if payload.paused else "reminders.resume", entity_type="fee_installment", after={"count": count})
    db.commit()
    return {"message": "Reminders paused" if payload.paused else "Reminders resumed", "affected": count}

from __future__ import annotations

import uuid
from datetime import date, datetime, timezone
from decimal import Decimal

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.v1._common import get_branch, get_school, scoped_tenant
from app.core.audit import record_audit
from app.core.deps import TenantScope, get_scope, require_permissions
from app.core.exceptions import ForbiddenError, NotFoundError, ValidationAppError
from app.db.session import get_db
from app.integrations.ai import get_ai_provider
from app.models.audit import AIArtifact
from app.models.marketing import AdmissionLead, LeadActivity, MarketingCampaign
from app.models.notification import NotificationPreference
from app.models.student import Parent, Student, student_parents
from app.models.user import User
from app.schemas.marketing import (
    AIContentRequest,
    AIArtifactOut,
    AIPosterRequest,
    ApprovalRequest,
    CampaignCreate,
    CampaignOut,
    CampaignUpdate,
    LeadActivityCreate,
    LeadCreate,
    LeadOut,
    LeadUpdate,
)
from app.utils.money import as_str, money

router = APIRouter()

CONTENT_SYSTEM = (
    "You are School360 AI's marketing copywriter for schools. Write clear, warm, professional content. "
    "Do not invent fees, dates, or guarantees. Keep it ready for human review."
)


@router.get("/marketing/campaigns", response_model=list[CampaignOut])
def list_campaigns(
    school_id: uuid.UUID | None = None,
    status: str | None = None,
    scope: TenantScope = Depends(get_scope),
    db: Session = Depends(get_db),
):
    tenant_id = scoped_tenant(scope)
    stmt = select(MarketingCampaign).where(MarketingCampaign.tenant_id == tenant_id)
    if school_id:
        stmt = stmt.where(MarketingCampaign.school_id == school_id)
    if status:
        stmt = stmt.where(MarketingCampaign.status == status)
    return db.scalars(stmt.order_by(MarketingCampaign.created_at.desc())).all()


@router.post("/marketing/campaigns", response_model=CampaignOut, status_code=201)
def create_campaign(
    payload: CampaignCreate,
    user: User = Depends(require_permissions("marketing:write")),
    scope: TenantScope = Depends(get_scope),
    db: Session = Depends(get_db),
):
    tenant_id = scoped_tenant(scope)
    get_school(db, scope, payload.school_id)
    campaign = MarketingCampaign(
        tenant_id=tenant_id,
        school_id=payload.school_id,
        name=payload.name,
        campaign_type=payload.campaign_type,
        channel=payload.channel,
        status="draft",
        start_date=payload.start_date,
        end_date=payload.end_date,
        budget=money(payload.budget),
        target_audience=payload.target_audience,
        description=payload.description,
        content=payload.content,
        created_by=user.id,
    )
    db.add(campaign)
    record_audit(db, user=user, action="campaign.create", entity_type="marketing_campaign", entity_id=campaign.id)
    db.commit()
    db.refresh(campaign)
    return campaign


@router.patch("/marketing/campaigns/{campaign_id}", response_model=CampaignOut)
def update_campaign(
    campaign_id: uuid.UUID,
    payload: CampaignUpdate,
    user: User = Depends(require_permissions("marketing:write")),
    scope: TenantScope = Depends(get_scope),
    db: Session = Depends(get_db),
):
    campaign = db.get(MarketingCampaign, campaign_id)
    if campaign is None or campaign.tenant_id != scoped_tenant(scope):
        raise NotFoundError("Campaign")
    updates = payload.model_dump(exclude_unset=True)
    new_status = updates.get("status")
    if new_status == "approved":
        from app.core.permissions import role_has_permission

        if not role_has_permission(user.role_code, "marketing:approve", is_super_admin=user.is_super_admin):
            raise ForbiddenError("You cannot approve campaigns")
        campaign.approved_by = user.id
        campaign.approved_at = datetime.now(timezone.utc)
    for field, value in updates.items():
        if field == "budget" and value is not None:
            value = money(value)
        if field == "spend" and value is not None:
            value = money(value)
        setattr(campaign, field, value)
    record_audit(db, user=user, action="campaign.update", entity_type="marketing_campaign", entity_id=campaign.id, after={"status": campaign.status})
    db.commit()
    db.refresh(campaign)
    return campaign


@router.get("/marketing/campaigns/{campaign_id}/performance")
def campaign_performance(
    campaign_id: uuid.UUID,
    scope: TenantScope = Depends(get_scope),
    db: Session = Depends(get_db),
):
    campaign = db.get(MarketingCampaign, campaign_id)
    if campaign is None or campaign.tenant_id != scoped_tenant(scope):
        raise NotFoundError("Campaign")
    leads = db.scalars(select(AdmissionLead).where(AdmissionLead.campaign_id == campaign_id)).all()
    enrolled = [l for l in leads if l.stage == "enrolled"]
    pipeline_value = sum((Decimal(l.estimated_value) for l in leads), Decimal("0"))
    won_value = sum((Decimal(l.estimated_value) for l in enrolled), Decimal("0"))
    spend = Decimal(campaign.spend)
    roi = ((won_value - spend) / spend * 100) if spend > 0 else None
    return {
        "campaign_id": campaign.id,
        "name": campaign.name,
        "leads": len(leads),
        "enrolled": len(enrolled),
        "conversion_rate": round(len(enrolled) / len(leads) * 100, 2) if leads else 0,
        "pipeline_value": as_str(pipeline_value),
        "won_value": as_str(won_value),
        "spend": as_str(spend),
        "roi_percentage": round(float(roi), 2) if roi is not None else None,
    }


@router.post("/marketing/ai/content", response_model=AIArtifactOut, status_code=201)
def generate_content(
    payload: AIContentRequest,
    user: User = Depends(require_permissions("marketing:write")),
    scope: TenantScope = Depends(get_scope),
    db: Session = Depends(get_db),
):
    tenant_id = scoped_tenant(scope)
    get_school(db, scope, payload.school_id)
    provider = get_ai_provider()
    prompt = (
        f"Type: {payload.artifact_type}. Tone: {payload.tone}. Language: {payload.language}.\n"
        f"Brief: {payload.prompt}"
    )
    try:
        content = provider.generate_text(system=CONTENT_SYSTEM, prompt=prompt)
    except Exception as exc:
        raise ValidationAppError(f"AI generation failed: {exc}")
    artifact = AIArtifact(
        tenant_id=tenant_id,
        school_id=payload.school_id,
        campaign_id=payload.campaign_id,
        artifact_type=payload.artifact_type,
        title=payload.artifact_type.replace("_", " ").title(),
        prompt=payload.prompt,
        content=content,
        provider=provider.name,
        status="pending_approval",
        created_by=user.id,
    )
    db.add(artifact)
    record_audit(db, user=user, action="ai_content.generate", entity_type="ai_artifact", entity_id=artifact.id)
    db.commit()
    db.refresh(artifact)
    return artifact


@router.post("/marketing/ai/poster", response_model=AIArtifactOut, status_code=201)
def generate_poster(
    payload: AIPosterRequest,
    user: User = Depends(require_permissions("marketing:write")),
    scope: TenantScope = Depends(get_scope),
    db: Session = Depends(get_db),
):
    tenant_id = scoped_tenant(scope)
    get_school(db, scope, payload.school_id)
    provider = get_ai_provider()
    try:
        image_url = provider.generate_image(prompt=payload.prompt)
    except Exception as exc:
        raise ValidationAppError(f"Image generation failed: {exc}")
    artifact = AIArtifact(
        tenant_id=tenant_id,
        school_id=payload.school_id,
        campaign_id=payload.campaign_id,
        artifact_type=f"{payload.poster_type}_poster",
        title=f"{payload.poster_type.title()} Poster",
        prompt=payload.prompt,
        image_url=image_url,
        provider=provider.name,
        status="pending_approval",
        created_by=user.id,
    )
    db.add(artifact)
    record_audit(db, user=user, action="ai_poster.generate", entity_type="ai_artifact", entity_id=artifact.id)
    db.commit()
    db.refresh(artifact)
    return artifact


@router.get("/marketing/ai/artifacts", response_model=list[AIArtifactOut])
def list_artifacts(
    school_id: uuid.UUID | None = None,
    status: str | None = None,
    scope: TenantScope = Depends(get_scope),
    db: Session = Depends(get_db),
):
    tenant_id = scoped_tenant(scope)
    stmt = select(AIArtifact).where(AIArtifact.tenant_id == tenant_id)
    if school_id:
        stmt = stmt.where(AIArtifact.school_id == school_id)
    if status:
        stmt = stmt.where(AIArtifact.status == status)
    return db.scalars(stmt.order_by(AIArtifact.created_at.desc())).all()


@router.post("/marketing/ai/artifacts/{artifact_id}/approve", response_model=AIArtifactOut)
def approve_artifact(
    artifact_id: uuid.UUID,
    payload: ApprovalRequest,
    user: User = Depends(require_permissions("marketing:approve")),
    scope: TenantScope = Depends(get_scope),
    db: Session = Depends(get_db),
):
    artifact = db.get(AIArtifact, artifact_id)
    if artifact is None or artifact.tenant_id != scoped_tenant(scope):
        raise NotFoundError("AI artifact")
    artifact.status = "approved" if payload.approved else "rejected"
    if payload.approved:
        artifact.approved_by = user.id
        artifact.approved_at = datetime.now(timezone.utc)
    record_audit(db, user=user, action="ai_artifact.approve" if payload.approved else "ai_artifact.reject", entity_type="ai_artifact", entity_id=artifact.id)
    db.commit()
    db.refresh(artifact)
    return artifact


@router.get("/marketing/leads", response_model=dict)
def list_leads(
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=200),
    school_id: uuid.UUID | None = None,
    stage: str | None = None,
    campaign_id: uuid.UUID | None = None,
    search: str | None = None,
    scope: TenantScope = Depends(get_scope),
    db: Session = Depends(get_db),
):
    tenant_id = scoped_tenant(scope)
    stmt = select(AdmissionLead).where(AdmissionLead.tenant_id == tenant_id)
    count_stmt = select(func.count(AdmissionLead.id)).where(AdmissionLead.tenant_id == tenant_id)
    for condition in [
        (AdmissionLead.school_id == school_id) if school_id else None,
        (AdmissionLead.stage == stage) if stage else None,
        (AdmissionLead.campaign_id == campaign_id) if campaign_id else None,
    ]:
        if condition is not None:
            stmt = stmt.where(condition)
            count_stmt = count_stmt.where(condition)
    if search:
        term = f"%{search.strip()}%"
        condition = AdmissionLead.student_name.ilike(term) | AdmissionLead.parent_name.ilike(term) | AdmissionLead.phone.ilike(term)
        stmt = stmt.where(condition)
        count_stmt = count_stmt.where(condition)
    total = int(db.scalar(count_stmt) or 0)
    rows = db.scalars(
        stmt.order_by(AdmissionLead.created_at.desc()).offset((page - 1) * page_size).limit(page_size)
    ).all()
    return {
        "items": [LeadOut.model_validate(r).model_dump(mode="json") for r in rows],
        "total": total,
        "page": page,
        "page_size": page_size,
        "pages": max(1, (total + page_size - 1) // page_size),
    }


@router.post("/marketing/leads", response_model=LeadOut, status_code=201)
def create_lead(
    payload: LeadCreate,
    user: User = Depends(require_permissions("admissions:write")),
    scope: TenantScope = Depends(get_scope),
    db: Session = Depends(get_db),
):
    tenant_id = scoped_tenant(scope)
    get_school(db, scope, payload.school_id)
    if payload.branch_id:
        get_branch(db, scope, payload.branch_id)
    lead = AdmissionLead(
        tenant_id=tenant_id,
        school_id=payload.school_id,
        branch_id=payload.branch_id,
        campaign_id=payload.campaign_id,
        student_name=payload.student_name,
        parent_name=payload.parent_name,
        phone=payload.phone,
        email=payload.email,
        grade_interested=payload.grade_interested,
        source=payload.source,
        stage=payload.stage,
        estimated_value=money(payload.estimated_value),
        notes=payload.notes,
    )
    db.add(lead)
    record_audit(db, user=user, action="lead.create", entity_type="admission_lead", entity_id=lead.id)
    db.commit()
    db.refresh(lead)
    return lead


@router.patch("/marketing/leads/{lead_id}", response_model=LeadOut)
def update_lead(
    lead_id: uuid.UUID,
    payload: LeadUpdate,
    user: User = Depends(require_permissions("admissions:write")),
    scope: TenantScope = Depends(get_scope),
    db: Session = Depends(get_db),
):
    lead = db.get(AdmissionLead, lead_id)
    if lead is None or lead.tenant_id != scoped_tenant(scope):
        raise NotFoundError("Lead")
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(lead, field, value)
    record_audit(db, user=user, action="lead.update", entity_type="admission_lead", entity_id=lead.id, after={"stage": lead.stage})
    db.commit()
    db.refresh(lead)
    return lead


@router.post("/marketing/leads/{lead_id}/activities", status_code=201)
def add_lead_activity(
    lead_id: uuid.UUID,
    payload: LeadActivityCreate,
    user: User = Depends(require_permissions("admissions:write")),
    scope: TenantScope = Depends(get_scope),
    db: Session = Depends(get_db),
):
    lead = db.get(AdmissionLead, lead_id)
    if lead is None or lead.tenant_id != scoped_tenant(scope):
        raise NotFoundError("Lead")
    activity = LeadActivity(
        tenant_id=lead.tenant_id,
        lead_id=lead.id,
        activity_type=payload.activity_type,
        notes=payload.notes,
        created_by=user.id,
    )
    db.add(activity)
    db.commit()
    return {"id": activity.id, "message": "Activity recorded"}


@router.post("/marketing/leads/{lead_id}/convert", status_code=201)
def convert_lead(
    lead_id: uuid.UUID,
    admission_no: str,
    class_id: uuid.UUID | None = None,
    user: User = Depends(require_permissions("student:write")),
    scope: TenantScope = Depends(get_scope),
    db: Session = Depends(get_db),
):
    lead = db.get(AdmissionLead, lead_id)
    if lead is None or lead.tenant_id != scoped_tenant(scope):
        raise NotFoundError("Lead")
    if lead.converted_student_id:
        raise ValidationAppError("Lead has already been converted")
    if not lead.branch_id:
        raise ValidationAppError("Lead has no branch assigned")
    student = Student(
        tenant_id=lead.tenant_id,
        school_id=lead.school_id,
        branch_id=lead.branch_id,
        class_id=class_id,
        admission_no=admission_no,
        first_name=lead.student_name.split(" ")[0],
        last_name=" ".join(lead.student_name.split(" ")[1:]) or ".",
        status="active",
        enrollment_date=date.today(),
    )
    db.add(student)
    db.flush()
    parent = Parent(
        tenant_id=lead.tenant_id,
        full_name=lead.parent_name,
        email=lead.email,
        phone=lead.phone,
    )
    db.add(parent)
    db.flush()
    db.add(NotificationPreference(tenant_id=lead.tenant_id, parent_id=parent.id, whatsapp_opted_in=False))
    db.execute(
        student_parents.insert().values(
            student_id=student.id, parent_id=parent.id, relationship="guardian", is_primary=True
        )
    )
    lead.stage = "enrolled"
    lead.converted_student_id = student.id
    lead.converted_at = datetime.now(timezone.utc)
    record_audit(db, user=user, action="lead.convert", entity_type="admission_lead", entity_id=lead.id, after={"student_id": str(student.id)})
    db.commit()
    return {"message": "Lead converted to student", "student_id": student.id, "admission_no": admission_no}

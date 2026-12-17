from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, Field

from app.schemas.common import ORMModel


class CampaignCreate(BaseModel):
    school_id: UUID
    name: str = Field(min_length=2, max_length=150)
    campaign_type: str = "admission"
    channel: str = "whatsapp"
    start_date: date | None = None
    end_date: date | None = None
    budget: Decimal = Field(default=Decimal("0"), ge=0)
    target_audience: str | None = None
    description: str | None = None
    content: dict = {}


class CampaignUpdate(BaseModel):
    name: str | None = None
    status: str | None = None
    start_date: date | None = None
    end_date: date | None = None
    budget: Decimal | None = None
    spend: Decimal | None = None
    target_audience: str | None = None
    description: str | None = None
    content: dict | None = None
    scheduled_for: datetime | None = None


class CampaignOut(ORMModel):
    id: UUID
    school_id: UUID
    name: str
    campaign_type: str
    channel: str
    status: str
    start_date: date | None
    end_date: date | None
    budget: Decimal
    spend: Decimal
    target_audience: str | None
    content: dict
    description: str | None
    scheduled_for: datetime | None
    created_at: datetime


class LeadCreate(BaseModel):
    school_id: UUID
    branch_id: UUID | None = None
    campaign_id: UUID | None = None
    student_name: str = Field(min_length=1, max_length=150)
    parent_name: str = Field(min_length=1, max_length=150)
    phone: str = Field(min_length=6, max_length=32)
    email: str | None = None
    grade_interested: str | None = None
    source: str = "website"
    stage: str = "new"
    estimated_value: Decimal = Field(default=Decimal("0"), ge=0)
    notes: str | None = None


class LeadUpdate(BaseModel):
    stage: str | None = None
    assigned_to: UUID | None = None
    notes: str | None = None
    estimated_value: Decimal | None = None
    next_follow_up_at: datetime | None = None
    campaign_id: UUID | None = None


class LeadOut(ORMModel):
    id: UUID
    school_id: UUID
    branch_id: UUID | None
    campaign_id: UUID | None
    student_name: str
    parent_name: str
    phone: str
    email: str | None
    grade_interested: str | None
    source: str
    stage: str
    assigned_to: UUID | None
    estimated_value: Decimal
    notes: str | None
    next_follow_up_at: datetime | None
    converted_student_id: UUID | None
    created_at: datetime


class LeadActivityCreate(BaseModel):
    activity_type: str = "note"
    notes: str | None = None


class AIContentRequest(BaseModel):
    school_id: UUID
    artifact_type: str = "social_caption"
    prompt: str = Field(min_length=3, max_length=2000)
    tone: str = "professional"
    language: str = "en"
    campaign_id: UUID | None = None


class AIPosterRequest(BaseModel):
    school_id: UUID
    prompt: str = Field(min_length=3, max_length=1500)
    poster_type: str = "admission"
    campaign_id: UUID | None = None


class AIArtifactOut(ORMModel):
    id: UUID
    school_id: UUID
    artifact_type: str
    title: str | None
    prompt: str | None
    content: str | None
    image_url: str | None
    provider: str
    status: str
    created_at: datetime


class ApprovalRequest(BaseModel):
    approved: bool = True
    note: str | None = None

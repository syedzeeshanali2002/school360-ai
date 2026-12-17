from __future__ import annotations

from datetime import date, datetime, time
from uuid import UUID

from pydantic import BaseModel, Field

from app.schemas.common import ORMModel


class TemplateCreate(BaseModel):
    school_id: UUID
    name: str = Field(min_length=2, max_length=120)
    meta_template_name: str = Field(min_length=2, max_length=150)
    language: str = "en"
    category: str = "UTILITY"
    body: str = Field(min_length=1)
    variables: list[str] = []


class TemplateOut(ORMModel):
    id: UUID
    school_id: UUID
    name: str
    meta_template_name: str
    language: str
    category: str
    body: str
    variables: list
    status: str
    is_active: bool


class RuleCreate(BaseModel):
    school_id: UUID
    name: str = Field(min_length=2, max_length=120)
    reminder_type: str = Field(default="pre_due", pattern="^(pre_due|overdue)$")
    timing_days: int = Field(ge=-365, le=365)
    send_time: time = time(9, 0)
    channel: str = "whatsapp"
    template_id: UUID | None = None
    is_active: bool = True


class RuleUpdate(BaseModel):
    name: str | None = None
    timing_days: int | None = Field(default=None, ge=-365, le=365)
    send_time: time | None = None
    is_active: bool | None = None
    template_id: UUID | None = None


class RuleOut(ORMModel):
    id: UUID
    school_id: UUID
    name: str
    reminder_type: str
    timing_days: int
    send_time: time
    channel: str
    template_id: UUID | None
    is_active: bool


class NotificationLogOut(ORMModel):
    id: UUID
    student_id: UUID | None
    parent_id: UUID | None
    installment_id: UUID | None
    channel: str
    recipient: str
    status: str
    error: str | None
    scheduled_for: datetime | None
    sent_at: datetime | None
    delivered_at: datetime | None
    read_at: datetime | None
    attempts: int
    created_at: datetime


class PauseRemindersRequest(BaseModel):
    student_id: UUID | None = None
    installment_id: UUID | None = None
    paused: bool = True


class DispatchResponse(BaseModel):
    queued: int
    skipped: int
    details: list[dict] = []

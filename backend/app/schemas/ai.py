from __future__ import annotations

from datetime import date
from uuid import UUID

from pydantic import BaseModel, Field


class AskRequest(BaseModel):
    question: str = Field(min_length=3, max_length=1000)
    school_id: UUID | None = None
    branch_id: UUID | None = None
    academic_year_id: UUID | None = None
    date_from: date | None = None
    date_to: date | None = None


class AskResponse(BaseModel):
    answer: str
    intent: str
    data: dict
    provider: str
    suggested_follow_ups: list[str] = []

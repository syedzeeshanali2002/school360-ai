from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Generic, TypeVar
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

T = TypeVar("T")


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class Message(BaseModel):
    message: str


class PageMeta(BaseModel):
    total: int
    page: int
    page_size: int
    pages: int


class Paginated(BaseModel, Generic[T]):
    items: list[T]
    total: int
    page: int
    page_size: int
    pages: int


class MoneyMixin(BaseModel):
    @staticmethod
    def money(value: Decimal | None) -> Decimal:
        return (value or Decimal("0.00")).quantize(Decimal("0.01"))


class IDName(ORMModel):
    id: UUID
    name: str


class AuditOut(ORMModel):
    id: UUID
    action: str
    entity_type: str
    entity_id: UUID | None
    created_at: datetime

from __future__ import annotations

from datetime import date
from uuid import UUID

from pydantic import BaseModel, Field

from app.schemas.common import ORMModel


class SchoolCreate(BaseModel):
    name: str = Field(min_length=2, max_length=200)
    code: str = Field(min_length=1, max_length=40)
    address: str | None = None
    city: str | None = None
    state: str | None = None
    pincode: str | None = None
    phone: str | None = None
    email: str | None = None
    timezone: str = "Asia/Kolkata"
    currency: str = "INR"


class SchoolUpdate(BaseModel):
    name: str | None = None
    address: str | None = None
    city: str | None = None
    state: str | None = None
    pincode: str | None = None
    phone: str | None = None
    email: str | None = None
    timezone: str | None = None
    currency: str | None = None
    is_active: bool | None = None


class SchoolOut(ORMModel):
    id: UUID
    tenant_id: UUID
    name: str
    code: str
    address: str | None
    city: str | None
    state: str | None
    pincode: str | None
    phone: str | None
    email: str | None
    timezone: str
    currency: str
    logo_url: str | None
    is_active: bool


class BranchCreate(BaseModel):
    school_id: UUID
    name: str = Field(min_length=1, max_length=150)
    code: str = Field(min_length=1, max_length=40)
    address: str | None = None
    phone: str | None = None


class BranchUpdate(BaseModel):
    name: str | None = None
    address: str | None = None
    phone: str | None = None
    is_active: bool | None = None


class BranchOut(ORMModel):
    id: UUID
    tenant_id: UUID
    school_id: UUID
    name: str
    code: str
    address: str | None
    phone: str | None
    is_active: bool


class AcademicYearCreate(BaseModel):
    school_id: UUID
    name: str = Field(min_length=1, max_length=80)
    start_date: date
    end_date: date
    is_current: bool = False


class AcademicYearOut(ORMModel):
    id: UUID
    tenant_id: UUID
    school_id: UUID
    name: str
    start_date: date
    end_date: date
    is_current: bool


class ClassCreate(BaseModel):
    school_id: UUID
    branch_id: UUID
    academic_year_id: UUID
    name: str = Field(min_length=1, max_length=80)
    section: str | None = None
    grade_level: int | None = None
    capacity: int | None = None


class ClassOut(ORMModel):
    id: UUID
    tenant_id: UUID
    school_id: UUID
    branch_id: UUID
    academic_year_id: UUID
    name: str
    section: str | None
    grade_level: int | None
    capacity: int | None

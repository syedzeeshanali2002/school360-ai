from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin

MONEY = Numeric(14, 2)
ZERO = Decimal("0.00")


class FeeComponent(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "fee_components"

    tenant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tenants.id", ondelete="CASCADE"), index=True)
    school_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("schools.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    code: Mapped[str] = mapped_column(String(40), nullable=False)
    is_recurring: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    __table_args__ = (UniqueConstraint("school_id", "code", name="uq_fee_component_school_code"),)


class FeeStructure(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "fee_structures"

    tenant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tenants.id", ondelete="CASCADE"), index=True)
    school_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("schools.id", ondelete="CASCADE"), index=True)
    branch_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("branches.id", ondelete="CASCADE"), index=True)
    academic_year_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("academic_years.id", ondelete="CASCADE"), index=True
    )
    class_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("school_classes.id", ondelete="CASCADE"), index=True
    )
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    student_category: Mapped[str | None] = mapped_column(String(40))
    payment_schedule: Mapped[str] = mapped_column(String(32), nullable=False, default="term")
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="draft")
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    notes: Mapped[str | None] = mapped_column(Text)

    items: Mapped[list["FeeStructureItem"]] = relationship(
        back_populates="structure", cascade="all, delete-orphan", lazy="selectin"
    )
    installments: Mapped[list["FeeStructureInstallment"]] = relationship(
        back_populates="structure",
        cascade="all, delete-orphan",
        lazy="selectin",
        order_by="FeeStructureInstallment.sequence",
    )

    @property
    def total_amount(self) -> Decimal:
        return sum((Decimal(i.amount) for i in self.items), ZERO)


class FeeStructureItem(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "fee_structure_items"

    tenant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tenants.id", ondelete="CASCADE"), index=True)
    fee_structure_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("fee_structures.id", ondelete="CASCADE"), index=True
    )
    fee_component_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("fee_components.id", ondelete="RESTRICT"), index=True
    )
    amount: Mapped[Decimal] = mapped_column(MONEY, nullable=False, default=ZERO)
    is_optional: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    structure: Mapped["FeeStructure"] = relationship(back_populates="items")


class FeeStructureInstallment(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "fee_structure_installments"

    tenant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tenants.id", ondelete="CASCADE"), index=True)
    fee_structure_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("fee_structures.id", ondelete="CASCADE"), index=True
    )
    sequence: Mapped[int] = mapped_column(Integer, nullable=False)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    due_date: Mapped[date] = mapped_column(Date, nullable=False)
    amount: Mapped[Decimal] = mapped_column(MONEY, nullable=False, default=ZERO)

    structure: Mapped["FeeStructure"] = relationship(back_populates="installments")

    __table_args__ = (
        UniqueConstraint("fee_structure_id", "sequence", name="uq_fee_installment_structure_sequence"),
    )


class StudentFeeAssignment(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "student_fee_assignments"

    tenant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tenants.id", ondelete="CASCADE"), index=True)
    school_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("schools.id", ondelete="CASCADE"), index=True)
    branch_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("branches.id", ondelete="CASCADE"), index=True)
    student_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("students.id", ondelete="CASCADE"), index=True)
    fee_structure_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("fee_structures.id", ondelete="SET NULL"), index=True
    )
    academic_year_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("academic_years.id", ondelete="CASCADE"), index=True
    )
    total_amount: Mapped[Decimal] = mapped_column(MONEY, nullable=False, default=ZERO)
    discount_amount: Mapped[Decimal] = mapped_column(MONEY, nullable=False, default=ZERO)
    scholarship_amount: Mapped[Decimal] = mapped_column(MONEY, nullable=False, default=ZERO)
    waiver_amount: Mapped[Decimal] = mapped_column(MONEY, nullable=False, default=ZERO)
    penalty_amount: Mapped[Decimal] = mapped_column(MONEY, nullable=False, default=ZERO)
    net_payable: Mapped[Decimal] = mapped_column(MONEY, nullable=False, default=ZERO)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="active")
    assigned_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    structure_snapshot: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)

    installments: Mapped[list["FeeInstallment"]] = relationship(
        back_populates="assignment",
        cascade="all, delete-orphan",
        lazy="selectin",
        order_by="FeeInstallment.sequence",
    )

    __table_args__ = (
        UniqueConstraint("student_id", "academic_year_id", name="uq_fee_assignment_student_year"),
    )


class FeeInstallment(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "fee_installments"

    tenant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tenants.id", ondelete="CASCADE"), index=True)
    assignment_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("student_fee_assignments.id", ondelete="CASCADE"), index=True
    )
    student_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("students.id", ondelete="CASCADE"), index=True)
    sequence: Mapped[int] = mapped_column(Integer, nullable=False)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    due_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    amount: Mapped[Decimal] = mapped_column(MONEY, nullable=False, default=ZERO)
    discount_amount: Mapped[Decimal] = mapped_column(MONEY, nullable=False, default=ZERO)
    late_fee: Mapped[Decimal] = mapped_column(MONEY, nullable=False, default=ZERO)
    paid_amount: Mapped[Decimal] = mapped_column(MONEY, nullable=False, default=ZERO)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="pending", index=True)
    reminders_paused: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    assignment: Mapped["StudentFeeAssignment"] = relationship(back_populates="installments")

    __table_args__ = (
        UniqueConstraint("assignment_id", "sequence", name="uq_fee_installment_assignment_sequence"),
        CheckConstraint("amount >= 0", name="fee_installment_amount_non_negative"),
        CheckConstraint("paid_amount >= 0", name="fee_installment_paid_non_negative"),
    )

    @property
    def balance(self) -> Decimal:
        return (
            Decimal(self.amount or 0)
            + Decimal(self.late_fee or 0)
            - Decimal(self.discount_amount or 0)
            - Decimal(self.paid_amount or 0)
        )

    @property
    def is_overdue(self) -> bool:
        return self.status in ("pending", "partial", "overdue") and self.balance > 0 and self.due_date < date.today()


class FeeAdjustment(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "fee_adjustments"

    tenant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tenants.id", ondelete="CASCADE"), index=True)
    student_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("students.id", ondelete="CASCADE"), index=True)
    assignment_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("student_fee_assignments.id", ondelete="CASCADE"), index=True
    )
    installment_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("fee_installments.id", ondelete="CASCADE"), index=True
    )
    adjustment_type: Mapped[str] = mapped_column(String(24), nullable=False)
    amount: Mapped[Decimal] = mapped_column(MONEY, nullable=False)
    reason: Mapped[str | None] = mapped_column(Text)
    created_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))

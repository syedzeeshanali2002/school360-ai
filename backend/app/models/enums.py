from __future__ import annotations

from enum import StrEnum


class TenantStatus(StrEnum):
    TRIAL = "trial"
    ACTIVE = "active"
    SUSPENDED = "suspended"
    CANCELLED = "cancelled"


class PlanCode(StrEnum):
    STARTER = "starter"
    GROWTH = "growth"
    ENTERPRISE = "enterprise"


class RoleCode(StrEnum):
    SUPER_ADMIN = "super_admin"
    SCHOOL_OWNER = "school_owner"
    PRINCIPAL = "principal"
    ACCOUNTANT = "accountant"
    ADMISSIONS_MANAGER = "admissions_manager"
    MARKETING_MANAGER = "marketing_manager"
    TEACHER = "teacher"
    PARENT = "parent"


class StudentStatus(StrEnum):
    ACTIVE = "active"
    INACTIVE = "inactive"
    GRADUATED = "graduated"
    TRANSFERRED = "transferred"
    WITHDRAWN = "withdrawn"


class FeeInstallmentStatus(StrEnum):
    PENDING = "pending"
    PARTIAL = "partial"
    PAID = "paid"
    OVERDUE = "overdue"
    WAIVED = "waived"
    CANCELLED = "cancelled"


class AssignmentStatus(StrEnum):
    ACTIVE = "active"
    CLOSED = "closed"
    CANCELLED = "cancelled"


class PaymentMethod(StrEnum):
    CASH = "cash"
    UPI = "upi"
    CARD = "card"
    NETBANKING = "netbanking"
    CHEQUE = "cheque"
    BANK_TRANSFER = "bank_transfer"
    RAZORPAY = "razorpay"
    OTHER = "other"


class PaymentStatus(StrEnum):
    PENDING = "pending"
    SUCCESS = "success"
    FAILED = "failed"
    REFUNDED = "refunded"
    PARTIALLY_REFUNDED = "partially_refunded"


class AdjustmentType(StrEnum):
    DISCOUNT = "discount"
    SCHOLARSHIP = "scholarship"
    WAIVER = "waiver"
    PENALTY = "penalty"
    ADJUSTMENT = "adjustment"


class ReminderTiming(StrEnum):
    PRE_DUE = "pre_due"
    OVERDUE = "overdue"


class NotificationStatus(StrEnum):
    QUEUED = "queued"
    SENT = "sent"
    DELIVERED = "delivered"
    READ = "read"
    FAILED = "failed"
    SKIPPED = "skipped"


class Channel(StrEnum):
    WHATSAPP = "whatsapp"
    EMAIL = "email"
    SMS = "sms"


class CampaignStatus(StrEnum):
    DRAFT = "draft"
    PENDING_APPROVAL = "pending_approval"
    APPROVED = "approved"
    SCHEDULED = "scheduled"
    RUNNING = "running"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


class LeadStage(StrEnum):
    NEW = "new"
    CONTACTED = "contacted"
    VISIT_SCHEDULED = "visit_scheduled"
    APPLICATION = "application"
    TRIAL = "trial"
    ENROLLED = "enrolled"
    LOST = "lost"


class AIArtifactStatus(StrEnum):
    DRAFT = "draft"
    PENDING_APPROVAL = "pending_approval"
    APPROVED = "approved"
    REJECTED = "rejected"
    PUBLISHED = "published"

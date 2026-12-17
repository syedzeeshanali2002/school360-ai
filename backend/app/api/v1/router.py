from __future__ import annotations

from fastapi import APIRouter

from app.api.v1 import (
    ai,
    auth,
    dashboard,
    fees,
    finance,
    marketing,
    notifications,
    payments,
    reports,
    schools,
    students,
    users,
    webhooks,
)

api_router = APIRouter()
api_router.include_router(auth.router, prefix="/auth", tags=["auth"])
api_router.include_router(schools.router, tags=["schools"])
api_router.include_router(students.router, tags=["students"])
api_router.include_router(fees.router, tags=["fees"])
api_router.include_router(payments.router, tags=["payments"])
api_router.include_router(finance.router, tags=["finance"])
api_router.include_router(dashboard.router, tags=["dashboard"])
api_router.include_router(notifications.router, tags=["notifications"])
api_router.include_router(marketing.router, tags=["marketing"])
api_router.include_router(ai.router, tags=["ai"])
api_router.include_router(reports.router, tags=["reports"])
api_router.include_router(users.router, tags=["users"])
api_router.include_router(webhooks.router, tags=["webhooks"])

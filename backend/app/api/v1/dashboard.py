from __future__ import annotations

import uuid
from datetime import date

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.v1._common import scoped_tenant
from app.core.deps import TenantScope, get_scope, require_permissions
from app.db.session import get_db
from app.schemas.finance import DashboardCharts, KPISet
from app.services import analytics_service

router = APIRouter()


def _resolve_branch(scope: TenantScope, branch_id: uuid.UUID | None) -> uuid.UUID | None:
    if scope.branch_ids is not None and branch_id is None and len(scope.branch_ids) == 1:
        return scope.branch_ids[0]
    return branch_id


@router.get("/dashboard/summary", response_model=KPISet)
def summary(
    school_id: uuid.UUID | None = None,
    branch_id: uuid.UUID | None = None,
    academic_year_id: uuid.UUID | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    _=Depends(require_permissions("dashboard:read")),
    scope: TenantScope = Depends(get_scope),
    db: Session = Depends(get_db),
):
    tenant_id = scoped_tenant(scope)
    data = analytics_service.dashboard_summary(
        db,
        tenant_id=tenant_id,
        school_id=school_id or scope.school_id,
        branch_id=_resolve_branch(scope, branch_id),
        academic_year_id=academic_year_id,
        date_from=date_from,
        date_to=date_to,
    )
    return KPISet(**data)


@router.get("/dashboard/charts", response_model=DashboardCharts)
def charts(
    school_id: uuid.UUID | None = None,
    branch_id: uuid.UUID | None = None,
    academic_year_id: uuid.UUID | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    months: int = 12,
    _=Depends(require_permissions("dashboard:read")),
    scope: TenantScope = Depends(get_scope),
    db: Session = Depends(get_db),
):
    tenant_id = scoped_tenant(scope)
    data = analytics_service.dashboard_charts(
        db,
        tenant_id=tenant_id,
        school_id=school_id or scope.school_id,
        branch_id=_resolve_branch(scope, branch_id),
        academic_year_id=academic_year_id,
        date_from=date_from,
        date_to=date_to,
        months=max(3, min(months, 36)),
    )
    return DashboardCharts(**data)


@router.get("/dashboard/expense-breakdown")
def expense_breakdown(
    school_id: uuid.UUID | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    _=Depends(require_permissions("dashboard:read")),
    scope: TenantScope = Depends(get_scope),
    db: Session = Depends(get_db),
):
    return analytics_service.expense_breakdown(
        db,
        tenant_id=scoped_tenant(scope),
        school_id=school_id or scope.school_id,
        date_from=date_from,
        date_to=date_to,
    )


@router.get("/dashboard/monthly-collection")
def monthly_collection(
    school_id: uuid.UUID | None = None,
    _=Depends(require_permissions("dashboard:read")),
    scope: TenantScope = Depends(get_scope),
    db: Session = Depends(get_db),
):
    return analytics_service.monthly_collection(
        db, tenant_id=scoped_tenant(scope), school_id=school_id or scope.school_id
    )
